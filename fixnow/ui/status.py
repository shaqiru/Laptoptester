"""Satu-satunya tempat yang memetakan hasil pengukuran ke state semantik.

Tab Thermal, GPU, dan TEST 24 JAM mengklasifikasikan suhu lewat sini, sehingga pembacaan yang sama selalu
mendapat gaya yang sama.
"""
from __future__ import annotations

from fixnow.sensors import pawnio

# (mulai peringatan, mulai bahaya) dalam derajat Celsius
TEMP_THRESHOLDS = {
    "cpu": (60.0, 88.0),
    "gpu": (65.0, 88.0),
}


def temp_state(temp_c: float | None, kind: str = "cpu", ambient: bool = False) -> str:
    """State untuk pembacaan suhu. Sensor suhu ruangan (ambient) tidak pernah dianggap mengkhawatirkan."""
    if temp_c is None or ambient:
        return "idle"
    warn, danger = TEMP_THRESHOLDS[kind]
    if temp_c >= danger:
        return "danger"
    if temp_c >= warn:
        return "warning"
    return "success"


TEMP_UNAVAILABLE = "Tidak tersedia"
_ADMIN_HINT = "Jalankan sebagai Administrator untuk pembacaan akurat."


def temp_unavailable(source: str | None, admin: bool, pawnio_installed: bool | None = None) -> tuple[str, str]:
    """(nilai, keterangan) untuk suhu CPU yang tidak ada. Dipakai tab Thermal, GPU, dan TEST 24 JAM agar teksnya sama.

    `source` adalah alasan dari pembaca suhu (mis. zona ACPI konstan). Sensor yang masih menghubungkan
    tidak disebut "Tidak tersedia" karena belum tentu gagal. `pawnio_installed` None berarti tidak diperiksa;
    False menambahkan petunjuk memasang PawnIO.
    """
    reason = (source or "").strip()
    if reason.startswith("Menghubungkan"):
        return "--", reason
    if not reason or reason == "Sensor Terbatas":
        reason = "Sensor suhu CPU tidak terbaca"
    if pawnio_installed is False:
        reason = f"{reason}. {pawnio.install_hint(False)}"
    elif not admin:
        reason = f"{reason}. {_ADMIN_HINT}"
    return TEMP_UNAVAILABLE, reason


def percent_state(pct: float, warn: float = 50.0, danger: float = 80.0) -> str:
    """State untuk persentase yang makin tinggi makin buruk (mis. level mikrofon)."""
    if pct > danger:
        return "danger"
    if pct > warn:
        return "warning"
    return "success"


def health_state(health_pct: float) -> str:
    """State untuk kesehatan baterai atau drive (persentase tinggi = baik)."""
    if health_pct >= 80:
        return "success"
    if health_pct >= 60:
        return "warning"
    return "danger"


def battery_level_state(pct: float) -> str:
    """State untuk level baterai terisi (persentase rendah = buruk)."""
    if pct <= 20:
        return "danger"
    if pct <= 50:
        return "warning"
    return "success"


def drive_temp_state(temp_c: float | None) -> str:
    """State untuk suhu drive (SSD/NVMe): biru normal, peringatan mulai 50 C, bahaya mulai 60 C."""
    if temp_c is None:
        return "idle"
    if temp_c >= 60:
        return "danger"
    if temp_c >= 50:
        return "warning"
    return "info"
