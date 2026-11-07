"""Deteksi PawnIO, driver bertanda tangan yang dipasang pengguna agar LibreHardwareMonitor 0.9.6 dapat membaca suhu die.

Hanya membaca registri; tidak memasang, memuat, atau menjalankan apa pun. Aplikasi tidak membundel driver
(lihat docs/sensor-driver.md).
"""
from __future__ import annotations

import functools
import logging
import winreg

log = logging.getLogger("fixnow.sensors")

PAWNIO_URL = "https://pawnio.eu"

# Layanan driver yang didaftarkan pemasang PawnIO, dan entri "Apps & features"-nya.
_REGISTRY_KEYS = (
    r"SYSTEM\CurrentControlSet\Services\PawnIO",
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO",
)


def detect_pawnio(open_key=winreg.OpenKey, hklm=winreg.HKEY_LOCAL_MACHINE) -> bool:
    """True bila salah satu kunci registri PawnIO ada. Kesalahan baca dianggap "tidak terpasang"."""
    for path in _REGISTRY_KEYS:
        try:
            with open_key(hklm, path):
                return True
        except FileNotFoundError:
            continue
        except OSError:
            log.debug("Pembacaan registri PawnIO gagal: %s", path, exc_info=True)
    return False


@functools.lru_cache(maxsize=1)
def is_pawnio_installed() -> bool:
    """Hasil deteksi disimpan selama proses berjalan: pemasangan baru butuh aplikasi dijalankan ulang."""
    return detect_pawnio()


def install_hint(installed: bool) -> str:
    """Kalimat petunjuk untuk suhu die yang tidak tersedia, sesuai status PawnIO."""
    if installed:
        return "PawnIO terdeteksi; jalankan aplikasi sebagai Administrator agar suhu die terbaca."
    return f"Untuk suhu die CPU Intel generasi lama, pasang PawnIO dari {PAWNIO_URL} lalu jalankan sebagai Administrator."
