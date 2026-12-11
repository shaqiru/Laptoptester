"""Pendeteksi untuk port non-USB (design D7, spec port-testing): monitor, card reader, dan jack audio.

- Monitor: ``QScreen`` dari ``QGuiApplication.screenAdded`` -> nama dan resolusi fisik.
- Card reader: huruf drive dari event volume -> hanya drive removable yang dihitung, dengan kapasitasnya.
- Jack audio: daftar perangkat keluaran ``waveOut`` dibaca tiap detik; nama baru berarti jack melapor colok. Bila
  10 detik tanpa perubahan, tab meminta konfirmasi manual dengan nada uji.
"""
from __future__ import annotations

import ctypes
import logging
import shutil
from ctypes import wintypes
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence

from fixnow.core.port_session import ARRIVAL_AUDIO, ARRIVAL_MONITOR, ARRIVAL_VOLUME, Arrival

log = logging.getLogger("fixnow.ports")

DRIVE_REMOVABLE = 2
AUDIO_MANUAL_AFTER_S = 10.0


# --- monitor -----------------------------------------------------------------------------------
def screen_arrival(screen) -> Arrival:
    """Arrival dari QScreen. Resolusi fisik = ukuran logis x devicePixelRatio."""
    ratio = screen.devicePixelRatio() or 1.0
    size = screen.size()
    width, height = round(size.width() * ratio), round(size.height() * ratio)
    # Nama model dari EDID. manufacturer() tidak dipakai: pada laptop uji isinya potongan EDID ("Inc").
    name = (screen.model() or "").strip() or "Monitor eksternal"
    return Arrival(ARRIVAL_MONITOR, f"screen:{screen.name()}", name, f"{width}x{height}")


# --- card reader -------------------------------------------------------------------------------
def format_gb(num_bytes: int) -> str:
    gb = num_bytes / 1_000_000_000
    return f"{gb:.1f} GB".replace(".", ",")


def _drive_type(drive: str) -> int:
    return ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(drive.rstrip("\\") + "\\"))


def _volume_label(drive: str) -> str:
    buf = ctypes.create_unicode_buffer(261)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(drive.rstrip("\\") + "\\"), buf, len(buf),
                                                      None, None, None, None, 0)
    return buf.value if ok else ""


def volume_arrival(drive: str, drive_type: Callable[[str], int] = _drive_type,
                   capacity: Callable[[str], int] = lambda d: shutil.disk_usage(d + "\\").total,
                   label: Callable[[str], str] = _volume_label) -> Optional[Arrival]:
    """Arrival untuk volume ``drive`` ("E:") bila removable; None untuk disk tetap/jaringan atau bila tak terbaca."""
    try:
        if drive_type(drive) != DRIVE_REMOVABLE:
            return None
        try:
            detail = format_gb(capacity(drive))
        except OSError:
            detail = "Kapasitas tidak terbaca"
        name = label(drive) or "Kartu memori"
        return Arrival(ARRIVAL_VOLUME, f"volume:{drive}", f"{name} ({drive})", detail)
    except OSError:
        log.debug("volume_arrival gagal untuk %s", drive, exc_info=True)
        return None


# --- jack audio --------------------------------------------------------------------------------
class WAVEOUTCAPSW(ctypes.Structure):
    _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                ("szPname", ctypes.c_wchar * 32), ("dwFormats", wintypes.DWORD), ("wChannels", wintypes.WORD),
                ("wReserved1", wintypes.WORD), ("dwSupport", wintypes.DWORD)]


def wave_out_devices() -> List[str]:
    """Nama perangkat keluaran audio yang aktif saat ini (winmm)."""
    winmm = ctypes.windll.winmm
    names = []
    for i in range(winmm.waveOutGetNumDevs()):
        caps = WAVEOUTCAPSW()
        if winmm.waveOutGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            names.append(caps.szPname)
    return names


@dataclass
class AudioJackWatcher:
    """Murni: bandingkan daftar perangkat keluaran dengan baseline saat port jack mulai diuji."""

    baseline: Sequence[str]
    started_at: float
    seen: List[str] = field(default_factory=list)

    def poll(self, current: Sequence[str]) -> Optional[Arrival]:
        remaining = list(self.baseline)
        for name in current:
            if name in remaining:
                remaining.remove(name)  # jumlah nama yang sama tetap dihitung (mis. dua "Speakers")
                continue
            if name not in self.seen:
                self.seen.append(name)
                return Arrival(ARRIVAL_AUDIO, f"wave:{name}", name)
        return None

    def needs_manual(self, now: float) -> bool:
        return now - self.started_at >= AUDIO_MANUAL_AFTER_S
