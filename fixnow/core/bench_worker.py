"""Proses pekerja benchmark CPU: kernel campuran integer, floating point, dan memori.

Sengaja tidak mengimpor Qt, psutil, atau modul aplikasi lain: tiap pekerja adalah proses Python kecil. Pekerja
dijalankan sebagai `<exe> --bench-worker <nama_shm> <indeks>` (lihat `main.py` dan `bench_runner.py`), bukan lewat
`multiprocessing`, supaya build PyInstaller tidak mengimpor ulang seluruh aplikasi di tiap proses anak.

Tata letak memori bersama (uint64 asli mesin): [0] bendera berhenti, [1] detak jantung dari induk,
[2 + i] penghitung unit kerja pekerja ke-i. Pekerja berhenti bila bendera berhenti menyala atau detak jantung
induk tidak berubah lebih dari `HEARTBEAT_TIMEOUT_S` (induk mati atau macet), sehingga tidak ada proses yatim.
"""
import math
import sys
import time

STOP_SLOT = 0
HEARTBEAT_SLOT = 1
COUNTER_BASE = 2
SLOT_BYTES = 8
HEARTBEAT_TIMEOUT_S = 10.0
FLAG_ARG = "--bench-worker"

_INT_ROUNDS = 6000
_FLOAT_ROUNDS = 2500
_MEM_BYTES = 192 * 1024
_MASK = 0xFFFFFFFF


def shm_size(workers: int) -> int:
    return SLOT_BYTES * (COUNTER_BASE + workers)


def run_unit(buf: bytearray, seed: int = 1) -> float:
    """Satu unit kerja tetap: integer (LCG + xorshift), floating point (sin/sqrt), memori (salin + balik blok).

    Mengembalikan nilai yang bergantung pada semua bagian agar interpreter tidak dapat membuang pekerjaan.
    """
    x = seed & _MASK
    for _ in range(_INT_ROUNDS):
        x = (x * 1664525 + 1013904223) & _MASK
        x ^= (x << 13) & _MASK
        x ^= x >> 17
        x ^= (x << 5) & _MASK

    acc = 0.0
    f = (x % 1000) / 1000.0 + 0.5
    for i in range(1, _FLOAT_ROUNDS):
        acc += math.sin(f * i) * math.sqrt(i) / (1.0 + acc * acc * 1e-9)

    n = len(buf)
    half = n // 2
    buf[:half] = buf[half:half * 2]
    buf[half:half * 2] = buf[:half][::-1]
    buf[0] = (buf[0] + x) & 0xFF
    return acc + buf[half]


def _slots(view):
    """Pandangan uint64 asli atas memori bersama. Akses satu elemen adalah satu operasi 8 byte sejajar, sehingga tidak
    ada pembacaan "sobek" (mis. 255 -> 256 terbaca 0 atau 511) antara pekerja yang menulis dan induk yang membaca."""
    return view if getattr(view, "format", "B") == "Q" else view.cast("Q")


def _read_u64(view, slot: int) -> int:
    return _slots(view)[slot]


def _write_u64(view, slot: int, value: int) -> None:
    _slots(view)[slot] = value


def worker_loop(view, index: int, heartbeat_timeout_s: float = HEARTBEAT_TIMEOUT_S) -> int:
    """Jalankan unit kerja sampai bendera berhenti menyala atau induk tidak lagi berdetak. Mengembalikan jumlah unit."""
    buf = bytearray(range(256)) * (_MEM_BYTES // 256)
    slot = COUNTER_BASE + index
    done = 0
    last_beat = _read_u64(view, HEARTBEAT_SLOT)
    last_change = time.monotonic()
    seed = index + 1
    while True:
        if _read_u64(view, STOP_SLOT):
            break
        run_unit(buf, seed)
        seed += 1
        done += 1
        _write_u64(view, slot, done)
        if done % 8 == 0:
            beat = _read_u64(view, HEARTBEAT_SLOT)
            now = time.monotonic()
            if beat != last_beat:
                last_beat, last_change = beat, now
            elif now - last_change > heartbeat_timeout_s:
                break
    return done


def run_cli(argv=None) -> int:
    """Titik masuk proses anak: `--bench-worker <nama_shm> <indeks>`. Kode keluar 0 normal, 2 argumen salah, 3 gagal."""
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        at = argv.index(FLAG_ARG)
        name, index = argv[at + 1], int(argv[at + 2])
    except (ValueError, IndexError):
        return 2
    try:
        from multiprocessing import shared_memory
        shm = shared_memory.SharedMemory(name=name)
    except Exception:  # noqa: BLE001 - anak tidak punya logger; induk melihat kode keluar
        return 3
    try:
        worker_loop(shm.buf, index)
    finally:
        shm.close()
    return 0


if __name__ == "__main__":
    sys.exit(run_cli(["--bench-worker"] + sys.argv[1:]))
