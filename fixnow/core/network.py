"""Logika murni modul Jaringan (spec network-connectivity): kategori sinyal, statistik ping, dan kesimpulan uji.

Tidak ada I/O di sini; pengukuran (ICMP, WLAN, DNS) ada di ``fixnow/core/netprobe.py`` dan ``fixnow/core/wlan.py``.
Data di modul ini sengaja tidak memuat alamat IP, MAC, atau SSID agar aman dipakai untuk laporan PDF.
"""
from __future__ import annotations

import html
import statistics
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

GATEWAY_LABEL = "Router (gateway)"
INTERNET_TARGETS = (("1.1.1.1", "Internet (1.1.1.1)"), ("8.8.8.8", "Internet (8.8.8.8)"))
# Domain yang juga dipakai Windows sendiri untuk mengecek koneksi (NCSI), jadi tidak menambah pihak luar baru.
DNS_TEST_HOST = "www.msftconnecttest.com"

PROBES_PER_TARGET = 10
PROBE_TIMEOUT_MS = 1000
PROBE_INTERVAL_S = 0.2
DNS_TIMEOUT_S = 3.0

# Paket hilang di atas batas ini membuat koneksi yang menjawab tetap disebut tidak stabil.
UNSTABLE_LOSS_PCT = 20.0

NORMAL = "normal"
UNSTABLE = "unstable"
DNS_PROBLEM = "dns"
NO_INTERNET = "no_internet"
NO_LOCAL = "no_local"


# --- sinyal Wi-Fi ------------------------------------------------------------------------------
def signal_category(percent: Optional[int]) -> tuple[str, str]:
    """(kategori, state) untuk kualitas sinyal 0-100. None berarti tidak terhubung/tidak terbaca."""
    if percent is None:
        return "-", "idle"
    if percent >= 75:
        return "Sangat baik", "success"
    if percent >= 40:
        return "Baik", "success"
    if percent >= 20:
        return "Lemah", "warning"
    return "Sangat lemah", "warning"


WEAK_SIGNAL_NOTE = "Sinyal lemah: koneksi lambat bisa disebabkan jarak ke router, bukan kerusakan laptop."


def band_from_khz(center_khz: Optional[int]) -> Optional[str]:
    """Pita dari frekuensi tengah kanal (kHz, dari WLAN_BSS_ENTRY.ulChCenterFrequency)."""
    if not center_khz:
        return None
    mhz = center_khz / 1000
    if 2400 <= mhz < 2500:
        return "2,4 GHz"
    if 5150 <= mhz < 5925:
        return "5 GHz"
    if 5925 <= mhz <= 7125:
        return "6 GHz"
    return None


# DOT11_PHY_TYPE -> standar Wi-Fi
_PHY_NAMES = {
    4: "802.11a",
    5: "802.11b",
    6: "802.11g",
    7: "Wi-Fi 4 (802.11n)",
    8: "Wi-Fi 5 (802.11ac)",
    9: "802.11ad",
    10: "Wi-Fi 6 (802.11ax)",
    11: "Wi-Fi 7 (802.11be)",
}


def phy_name(phy_type: Optional[int]) -> Optional[str]:
    return _PHY_NAMES.get(phy_type) if phy_type is not None else None


# --- statistik ping ----------------------------------------------------------------------------
@dataclass(frozen=True)
class ProbeStats:
    """Hasil ping ke satu tujuan. ``rtts_ms`` hanya berisi balasan yang berhasil."""

    label: str
    sent: int
    rtts_ms: Sequence[float] = field(default_factory=tuple)

    @property
    def received(self) -> int:
        return len(self.rtts_ms)

    @property
    def answered(self) -> bool:
        return self.received > 0

    @property
    def loss_pct(self) -> float:
        if self.sent <= 0:
            return 100.0
        return round(100.0 * (self.sent - self.received) / self.sent, 1)

    @property
    def avg_ms(self) -> Optional[float]:
        return round(statistics.fmean(self.rtts_ms), 1) if self.rtts_ms else None

    @property
    def jitter_ms(self) -> Optional[float]:
        """Rata-rata selisih absolut antar balasan berurutan (RFC 3550 disederhanakan)."""
        if len(self.rtts_ms) < 2:
            return 0.0 if self.rtts_ms else None
        diffs = [abs(b - a) for a, b in zip(self.rtts_ms[:-1], self.rtts_ms[1:], strict=True)]
        return round(statistics.fmean(diffs), 1)

    def summary(self) -> str:
        if not self.answered:
            return "Tidak menjawab"
        return f"{self.avg_ms:.0f} ms, jitter {self.jitter_ms:.0f} ms, paket hilang {self.loss_pct:.0f}%"


@dataclass(frozen=True)
class Verdict:
    code: str
    text: str
    state: str
    note: str = ""


@dataclass(frozen=True)
class ConnectionResult:
    """Hasil satu uji koneksi. ``gateway`` None berarti tidak ada gateway yang ditemukan."""

    gateway: Optional[ProbeStats]
    internet: Sequence[ProbeStats]
    dns_ok: Optional[bool]

    @property
    def internet_answered(self) -> bool:
        return any(p.answered for p in self.internet)

    @property
    def internet_loss_pct(self) -> float:
        answered = [p for p in self.internet if p.answered]
        return min(p.loss_pct for p in answered) if answered else 100.0

    def verdict(self) -> Verdict:
        gateway_ok = self.gateway is not None and self.gateway.answered
        if self.internet_answered:
            if self.dns_ok is False:
                return Verdict(DNS_PROBLEM, "Internet terhubung, tetapi nama domain tidak dapat dicari: "
                                            "masalah ada di pengaturan DNS", "warning")
            note = "" if gateway_ok else "Router tidak menjawab ping. Ini wajar pada sebagian router."
            loss = self.internet_loss_pct
            if loss > UNSTABLE_LOSS_PCT:
                return Verdict(UNSTABLE, f"Koneksi tidak stabil (paket hilang {loss:.0f}%)", "warning", note)
            return Verdict(NORMAL, "Koneksi normal", "success", note)
        if gateway_ok:
            return Verdict(NO_INTERNET, "Laptop terhubung ke router, tetapi router tidak tersambung ke internet",
                           "warning")
        return Verdict(NO_LOCAL, "Laptop tidak terhubung ke jaringan lokal", "danger")

    def row_state(self, stats: ProbeStats) -> str:
        """State baris satu tujuan. Gateway yang diam tidak berbahaya bila internet menjawab (spec)."""
        if stats.answered:
            return "warning" if stats.loss_pct > UNSTABLE_LOSS_PCT else "success"
        if stats is self.gateway and self.internet_answered:
            return "idle"
        return "danger"

    def rows(self) -> List[ProbeStats]:
        return ([self.gateway] if self.gateway is not None else []) + list(self.internet)


# --- Bluetooth --------------------------------------------------------------------------------
def bluetooth_status(devices: Optional[Sequence[dict]]) -> tuple[str, str]:
    """(teks, state) dari daftar perangkat ``devices`` (fixnow.core.devices). None = belum dipindai."""
    from fixnow.core import devices as dv

    if devices is None:
        return "Memindai perangkat...", "info"
    report = dv.DeviceReport.from_dicts([d for d in devices if d.get("pnp_class") == "Bluetooth"])
    if report.total == 0:
        return "Tidak terdeteksi", "idle"
    broken = report.errors + report.no_driver
    if broken:
        d = broken[0]
        return f"Driver bermasalah (Code {d.code}: {d.meaning})", "danger"
    if report.disabled and len(report.disabled) == report.total:
        return "Dinonaktifkan", "warning"
    return "Aktif", "success"


# --- laporan PDF ------------------------------------------------------------------------------
REPORT_COMPONENT = "Jaringan"
_STATE_TAG = {"success": "tag-success", "warning": "tag-warning", "danger": "tag-danger"}


def report_row(adapters: Sequence[dict], bluetooth: tuple[str, str], result: Optional[ConnectionResult]) -> dict:
    """Baris tabel PDF "Jaringan" (spec diagnostic-report-pdf). Tanpa IP, MAC, atau SSID.

    ``adapters`` memakai bentuk ``get_network_adapters_fast`` (name, kind, connected, speed_mbps); nama koneksi
    tidak dicetak, hanya jenisnya.
    """
    from fixnow.core.benchmark import NOT_TESTED

    def _adapter_line(kind: str) -> str:
        same = [a for a in adapters if a.get("kind") == kind]
        if not same:
            return f"{kind}: tidak terdeteksi"
        best = next((a for a in same if a.get("connected")), same[0])
        if not best.get("connected"):
            return f"{kind}: tidak terhubung"
        speed = int(best.get("speed_mbps") or 0)
        return f"{kind}: terhubung ({speed} Mbps)" if speed else f"{kind}: terhubung"

    lines = []
    if result is None:
        lines.append(f"<span style='font-weight:600'>Uji koneksi: {NOT_TESTED}</span>")
    else:
        v = result.verdict()
        tag = _STATE_TAG.get(v.state, "tag-warning")
        lines.append(f"<span class='{tag}'>{html.escape(v.text)}</span>")
        for stats in result.rows():
            lines.append(f"&bull; {html.escape(stats.label)}: {html.escape(stats.summary())}")
        if result.dns_ok is not None:
            lines.append(f"&bull; DNS: {'berhasil' if result.dns_ok else 'gagal'}")
        if v.note:
            lines.append(f"&bull; {html.escape(v.note)}")
    wifi_missing = not any(a.get("kind") == "Wi-Fi" for a in adapters)
    lines.append(f"&bull; {_adapter_line('Wi-Fi')} | {_adapter_line('Ethernet')}")
    lines.append(f"&bull; Bluetooth: {html.escape(bluetooth[0])}")
    if wifi_missing:
        lines.append("&bull; <span class='tag-danger'>Adapter Wi-Fi tidak terdeteksi</span>")
    return {"component": REPORT_COMPONENT, "description": "<br>".join(lines)}
