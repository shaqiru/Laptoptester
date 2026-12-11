"""Logika murni sesi Uji Port (spec port-testing): daftar port, port aktif, atribusi kedatangan, ringkasan.

Tidak ada I/O di sini. Sumber event (``WM_DEVICECHANGE``, ``screenAdded``, enumerasi ``waveOut``) ada di
``fixnow/ui/device_events.py`` dan tab ``port_test_feature.py``; semuanya menyerahkan ``Arrival`` ke sesi ini.
"""
from __future__ import annotations

import html
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set

# Jenis port
USB = "usb"
VIDEO = "video"
AUDIO = "audio"
CARD = "card"
KIND_LABELS = {USB: "USB", VIDEO: "Video keluar", AUDIO: "Jack audio", CARD: "Card reader"}

# Jenis kedatangan perangkat
ARRIVAL_USB = "usb"
ARRIVAL_MONITOR = "monitor"
ARRIVAL_AUDIO = "audio"
ARRIVAL_VOLUME = "volume"

# Kedatangan yang menjadi bukti untuk tiap jenis port. Flashdisk memicu kedatangan USB dan volume sekaligus; hanya
# jenis yang cocok dengan port aktif yang dihitung, sehingga card reader dan port USB tidak saling tertukar.
ACCEPTS = {USB: {ARRIVAL_USB}, VIDEO: {ARRIVAL_MONITOR}, AUDIO: {ARRIVAL_AUDIO}, CARD: {ARRIVAL_VOLUME}}

NOT_TESTED = "Belum diuji"
PASS = "Lulus"
FAIL = "Gagal"
SKIP = "Dilewati"
STATUSES = (NOT_TESTED, PASS, FAIL, SKIP)
STATE_OF = {NOT_TESTED: "idle", PASS: "success", FAIL: "danger", SKIP: "warning"}

NO_DEVICE_HINT_S = 20.0
NO_DEVICE_HINT = ("Belum ada perangkat terdeteksi. Coba perangkat lain atau colok ulang dengan mantap; "
                  "bila tetap tidak terdeteksi, tandai port ini Gagal.")

DEFAULT_PORTS = (("USB 1", USB), ("USB 2", USB), ("Video keluar (HDMI)", VIDEO), ("Jack audio", AUDIO),
                 ("Card reader", CARD))


@dataclass(frozen=True)
class Arrival:
    kind: str
    device_id: str
    name: str
    detail: str = ""  # mis. "USB 3.x", "1920x1080", "29,7 GB"
    warning: str = ""  # mis. port USB 3 berjalan di kecepatan USB 2.0


@dataclass
class Port:
    label: str
    kind: str
    status: str = NOT_TESTED
    device: str = ""
    detail: str = ""
    warning: str = ""

    @property
    def state(self) -> str:
        if self.status == PASS and self.warning:
            return "warning"
        return STATE_OF[self.status]

    def describe(self) -> str:
        return ", ".join(p for p in (self.device, self.detail) if p)


@dataclass
class Summary:
    counts: Dict[str, int]
    failed: List[str]
    state: str
    text: str


@dataclass
class PortSession:
    ports: List[Port] = field(default_factory=lambda: [Port(label, kind) for label, kind in DEFAULT_PORTS])
    active: Optional[int] = None
    waiting_since: Optional[float] = None
    baseline: Set[str] = field(default_factory=set)
    running: bool = False

    # --- daftar port ------------------------------------------------------------------------
    def add_port(self, label: str, kind: str) -> int:
        if kind not in KIND_LABELS:
            raise ValueError(f"Jenis port tidak dikenal: {kind!r}")
        self.ports.append(Port(label.strip() or KIND_LABELS[kind], kind))
        return len(self.ports) - 1

    def rename(self, index: int, label: str):
        label = label.strip()
        if label:
            self.ports[index].label = label

    # --- jalannya sesi ----------------------------------------------------------------------
    def start(self, baseline_ids: Iterable[str] = ()):
        """Mulai (atau lanjutkan) sesi. Perangkat yang sudah ada tidak menjadi bukti lulus."""
        self.running = True
        self.baseline = set(baseline_ids)
        self.active = None
        self.waiting_since = None

    def stop(self):
        """Hentikan pemantauan; hasil yang sudah dicatat tetap ada."""
        self.running = False
        self.active = None
        self.waiting_since = None

    def begin(self, index: int, now: float):
        """Jadikan ``index`` port yang sedang diuji. Status lama (mis. Gagal) bertahan sampai ada hasil baru."""
        if not self.running:
            raise RuntimeError("Sesi uji port belum dimulai")
        self.active = index
        self.waiting_since = now

    def on_arrival(self, arrival: Arrival) -> Optional[int]:
        """Catat kedatangan ke port aktif bila jenisnya cocok. Mengembalikan indeks port yang Lulus atau None."""
        if not self.running or self.active is None:
            return None
        if arrival.device_id and arrival.device_id in self.baseline:
            return None
        port = self.ports[self.active]
        if arrival.kind not in ACCEPTS[port.kind]:
            return None
        port.status = PASS
        port.device = arrival.name
        port.detail = arrival.detail
        port.warning = arrival.warning
        index, self.active, self.waiting_since = self.active, None, None
        return index

    def on_removal(self, device_id: str):
        """Perangkat lama yang dicabut lalu dicolok ulang selama sesi dihitung sebagai kedatangan baru."""
        self.baseline.discard(device_id)

    def mark(self, index: int, status: str):
        """Tandai manual (Gagal, Dilewati, atau Lulus untuk konfirmasi nada uji jack audio)."""
        if status not in STATUSES:
            raise ValueError(f"Status tidak dikenal: {status!r}")
        port = self.ports[index]
        port.status = status
        if status != PASS:
            port.device = port.detail = port.warning = ""
        if self.active == index:
            self.active, self.waiting_since = None, None

    def needs_hint(self, now: float) -> bool:
        return (self.active is not None and self.waiting_since is not None
                and now - self.waiting_since >= NO_DEVICE_HINT_S)

    # --- ringkasan --------------------------------------------------------------------------
    def summary(self) -> Summary:
        counts = {s: sum(1 for p in self.ports if p.status == s) for s in STATUSES}
        failed = [p.label for p in self.ports if p.status == FAIL]
        tested = counts[PASS] + counts[FAIL] + counts[SKIP]
        if failed:
            state, text = "danger", f"{len(failed)} port gagal: {', '.join(failed)}"
        elif tested == 0:
            state, text = "idle", "Belum ada port yang diuji"
        elif counts[NOT_TESTED]:
            state, text = "info", f"{counts[NOT_TESTED]} port belum diuji"
        else:
            state, text = "success", "Semua port yang diuji berfungsi"
        return Summary(counts, failed, state, text)

    @property
    def has_results(self) -> bool:
        return any(p.status != NOT_TESTED for p in self.ports)


# --- laporan PDF ------------------------------------------------------------------------------
REPORT_COMPONENT = "Port & Konektor"


def report_row(session: Optional[PortSession]) -> dict:
    """Baris tabel PDF "Port & Konektor" (spec diagnostic-report-pdf)."""
    from fixnow.core.benchmark import NOT_TESTED as REPORT_NOT_TESTED

    if session is None or not session.has_results:
        return {"component": REPORT_COMPONENT,
                "description": f"<span style='font-weight:600'>{REPORT_NOT_TESTED}</span>"}
    s = session.summary()
    c = s.counts
    if s.failed:
        head = f"<span class='tag-danger'>{len(s.failed)} Port Gagal</span>"
    elif c[NOT_TESTED]:
        head = f"<span style='font-weight:600'>{c[PASS]} Port Lulus, {c[NOT_TESTED]} Belum Diuji</span>"
    else:
        head = "<span class='tag-success'>Semua Port yang Diuji Berfungsi</span>"
    lines = [head, f"&bull; Lulus {c[PASS]}, Gagal {c[FAIL]}, Dilewati {c[SKIP]}, Belum diuji {c[NOT_TESTED]}"]
    for p in session.ports:
        if p.status == FAIL:
            lines.append(f"&bull; Gagal: {html.escape(p.label)}")
        elif p.status == PASS and p.warning:
            lines.append(f"&bull; {html.escape(p.label)}: {html.escape(p.warning)}")
    return {"component": REPORT_COMPONENT, "description": "<br>".join(lines)}
