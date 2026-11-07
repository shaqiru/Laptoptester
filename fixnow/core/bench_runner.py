"""Sisi induk benchmark CPU: menjalankan, memantau, dan menghentikan proses pekerja.

Jalur utama: satu proses pekerja per thread logis (`bench_worker`) sehingga semua inti terbebani oleh pekerjaan
integer, floating point, dan memori tanpa terhalang GIL. Bila proses tidak dapat dijalankan (memori sangat sedikit,
dicegah kebijakan), jatuh ke thread dengan kernel hash yang melepas GIL; hasilnya ditandai mode "thread" dan
skornya tidak sebanding dengan mode proses.
"""
import hashlib
import logging
import os
import subprocess
import sys
import threading
import time
import zlib
from typing import List, Optional

from fixnow.core import bench_worker as bw

log = logging.getLogger("fixnow.core")

MODE_PROCESS = "proses"
MODE_THREAD = "thread"
SPAWN_GRACE_S = 5.0
WORKER_MEMORY_MB = 50  # terukur ~48 MB per pekerja di build beku (hook PyInstaller memuat QtCore)
MEMORY_HEADROOM = 1.5
STOP_WAIT_S = 2.0

_CREATE_NO_WINDOW = 0x08000000
_BELOW_NORMAL_PRIORITY = 0x00004000


def worker_command(shm_name: str, index: int) -> List[str]:
    """Perintah proses pekerja. Build beku memakai exe itu sendiri; mode pengembangan memakai modul pekerja langsung."""
    if getattr(sys, "frozen", False):
        return [sys.executable, bw.FLAG_ARG, shm_name, str(index)]
    return [sys.executable, "-m", "fixnow.core.bench_worker", shm_name, str(index)]


class ProcessBenchmarkRunner:
    mode = MODE_PROCESS

    def __init__(self, workers: int):
        self.workers = max(1, workers)
        self._shm = None
        self._procs: List[subprocess.Popen] = []
        self._beat = 0
        self._started_at = 0.0
        self._progressed = set()  # pekerja yang pernah terlihat menghasilkan unit kerja

    def start(self) -> None:
        from multiprocessing import shared_memory
        self._shm = shared_memory.SharedMemory(create=True, size=bw.shm_size(self.workers))
        self._shm.buf[:bw.shm_size(self.workers)] = bytes(bw.shm_size(self.workers))
        flags = _CREATE_NO_WINDOW | _BELOW_NORMAL_PRIORITY if os.name == "nt" else 0
        cwd = None if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        try:
            for i in range(self.workers):
                self._procs.append(subprocess.Popen(
                    worker_command(self._shm.name, i), creationflags=flags, cwd=cwd,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                ))
        except Exception:
            self.stop()
            raise
        self._started_at = time.monotonic()
        self.beat()

    def beat(self) -> None:
        """Detak jantung induk: pekerja berhenti sendiri bila detak berhenti lebih dari 10 detik."""
        if self._shm is not None:
            self._beat += 1
            bw._write_u64(self._shm.buf, bw.HEARTBEAT_SLOT, self._beat)

    def total_units(self) -> int:
        if self._shm is None:
            return 0
        return sum(bw._read_u64(self._shm.buf, bw.COUNTER_BASE + i) for i in range(self.workers))

    def healthy(self) -> bool:
        """Semua pekerja hidup, dan (setelah masa tenggang) semuanya sudah menghasilkan unit kerja."""
        if not self._procs or any(p.poll() is not None for p in self._procs):
            return False
        if time.monotonic() - self._started_at > SPAWN_GRACE_S and self._shm is not None:
            for i in range(self.workers):
                if i not in self._progressed and bw._read_u64(self._shm.buf, bw.COUNTER_BASE + i) > 0:
                    self._progressed.add(i)
            return len(self._progressed) == self.workers
        return True

    def stop(self) -> None:
        if self._shm is not None:
            try:
                bw._write_u64(self._shm.buf, bw.STOP_SLOT, 1)
            except (ValueError, BufferError):
                log.debug("ProcessBenchmarkRunner.stop: bendera berhenti gagal ditulis", exc_info=True)
        deadline = time.monotonic() + STOP_WAIT_S
        for p in self._procs:
            try:
                p.wait(timeout=max(0.05, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                p.terminate()
        for p in self._procs:
            try:
                p.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                p.kill()
        self._procs = []
        if self._shm is not None:
            try:
                self._shm.close()
                self._shm.unlink()
            except (OSError, BufferError, FileNotFoundError):
                log.debug("ProcessBenchmarkRunner.stop: shm gagal dilepas", exc_info=True)
            self._shm = None

    def alive_count(self) -> int:
        return sum(1 for p in self._procs if p.poll() is None)


class ThreadBenchmarkRunner:
    """Cadangan: thread dengan kernel hash/zlib yang melepas GIL. Tanpa floating point; skor tidak sebanding dengan proses."""
    mode = MODE_THREAD

    def __init__(self, workers: int):
        self.workers = max(1, workers)
        self._stop = threading.Event()
        self._counts = [0] * self.workers
        self._threads: List[threading.Thread] = []

    def _loop(self, index: int) -> None:
        chunk = (b"FIXNOW_CPU_BENCH_BLOCK_" * 4000)
        while not self._stop.is_set():
            hashlib.sha512(chunk).digest()
            hashlib.blake2b(chunk).digest()
            zlib.compress(chunk, 3)
            self._counts[index] += 1

    def start(self) -> None:
        for i in range(self.workers):
            t = threading.Thread(target=self._loop, args=(i,), daemon=True)
            t.start()
            self._threads.append(t)

    def beat(self) -> None:
        pass

    def total_units(self) -> int:
        return sum(self._counts)

    def healthy(self) -> bool:
        return all(t.is_alive() for t in self._threads)

    def stop(self) -> None:
        self._stop.set()
        for t in self._threads:
            t.join(timeout=STOP_WAIT_S)
        self._threads = []

    def alive_count(self) -> int:
        return sum(1 for t in self._threads if t.is_alive())


def enough_memory_for_processes(workers: int) -> bool:
    """RAM kosong cukup untuk semua proses pekerja (dengan ruang cadangan). Tidak terbaca dianggap cukup."""
    try:
        import psutil
        available_mb = psutil.virtual_memory().available / (1024 * 1024)
    except Exception:  # noqa: BLE001 - tidak dapat membaca memori: jangan menghalangi jalur utama
        return True
    return available_mb >= workers * WORKER_MEMORY_MB * MEMORY_HEADROOM


def start_runner(workers: int, prefer_process: bool = True):
    """Mulai pekerja; proses lebih dulu, thread bila proses tidak dapat dijalankan. Mengembalikan runner yang sudah jalan."""
    if prefer_process and not enough_memory_for_processes(workers):
        log.warning("RAM kosong tidak cukup untuk %d proses pekerja benchmark, memakai mode thread", workers)
        prefer_process = False
    if prefer_process:
        runner: Optional[ProcessBenchmarkRunner] = ProcessBenchmarkRunner(workers)
        try:
            runner.start()
            return runner
        except Exception:  # noqa: BLE001 - kegagalan spawn apa pun jatuh ke mode thread, dicatat
            log.warning("Proses pekerja benchmark gagal dijalankan, memakai mode thread", exc_info=True)
    fallback = ThreadBenchmarkRunner(workers)
    fallback.start()
    return fallback
