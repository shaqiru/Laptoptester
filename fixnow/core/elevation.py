"""Hak Administrator: pemeriksaan dan peluncuran ulang. Aplikasi berjalan tanpa admin (manifest asInvoker)."""
import ctypes
import logging
import os
import sys
from dataclasses import dataclass

log = logging.getLogger("fixnow.core")

SHELLEXECUTE_SUCCESS_MIN = 33  # nilai kembali ShellExecuteW > 32 berarti berhasil
SE_ERR_ACCESSDENIED = 5  # ShellExecuteW: akses ditolak, termasuk saat pengguna menolak UAC


@dataclass(frozen=True)
class Availability:
    """Kondisi sebuah modul: dapat dipakai penuh, atau terbatas karena butuh hak Administrator.

    `needs_admin` berarti modul tetap berfungsi, tetapi sebagian data hanya lengkap dengan admin; tab
    menampilkan penanda "Butuh Administrator" dan tombol jalankan ulang.
    """

    ok: bool = True
    reason: str = ""
    needs_admin: bool = False


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (OSError, AttributeError):
        log.debug("is_admin gagal", exc_info=True)
        return False


def run_elevated(exe: str, params: str = "") -> int:
    """Jalankan program lain lewat UAC (`ShellExecuteW` "runas") tanpa menunggu ia selesai.

    Mengembalikan kode `ShellExecuteW`: > 32 berarti berhasil; 5 (SE_ERR_ACCESSDENIED) biasanya berarti
    pengguna menolak UAC. Melempar OSError bila Shell API tidak tersedia.
    """
    try:
        return int(ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params or None, None, 1))
    except AttributeError as exc:
        raise OSError("ShellExecuteW tidak tersedia") from exc


def relaunch_as_admin() -> bool:
    """Luncurkan instance baru dengan hak Administrator (UAC). True bila peluncuran diterima.

    False bila pengguna menolak UAC atau peluncuran gagal; pemanggil tetap memakai instance ini.
    """
    exe = sys.executable
    frozen = getattr(sys, "frozen", False) or hasattr(sys, "_MEIPASS")
    params = "" if frozen else f'"{os.path.abspath(sys.argv[0])}"' if sys.argv and sys.argv[0] else ""
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    except (OSError, AttributeError):
        log.warning("relaunch_as_admin gagal", exc_info=True)
        return False
    ok = rc >= SHELLEXECUTE_SUCCESS_MIN
    log.info("Jalankan ulang sebagai Administrator: %s (kode %s)", "diterima" if ok else "dibatalkan/gagal", rc)
    return ok
