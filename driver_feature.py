"""Tab Driver & Perangkat (spec device-driver-health).

Menampilkan perangkat Device Manager yang error, tanpa driver, atau dinonaktifkan, serta ringkasan per kelas.
Data awal berasal dari snapshot SensorHub (sumber DEVICE); tombol Pindai Ulang menjalankan pemindaian sendiri di
thread terpisah yang dapat dibatalkan. Tab ini hanya membaca dan tidak pernah mengubah driver atau perangkat.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from fixnow.core import devices as dv
from fixnow.sensors.hub import default_hub
from fixnow.ui.theme import tq
from fixnow.ui.widgets import set_badge, set_state

log = logging.getLogger("fixnow.ui")

SCANNING_TEXT = "Memindai perangkat..."
ALL_OK_TEXT = "Semua perangkat berfungsi normal"

# State dan teks badge per status perangkat. Nonaktif bukan bahaya (spec); tanpa driver dibedakan dari error.
_ROW_STYLE = {
    dv.ERROR: ("danger", "Error"),
    dv.NO_DRIVER: ("info", "Tanpa driver"),
    dv.DISABLED: ("warning", "Dinonaktifkan"),
}
_GROUPS = (
    (dv.ERROR, "Bermasalah"),
    (dv.NO_DRIVER, "Tanpa driver"),
    (dv.DISABLED, "Dinonaktifkan"),
)


class DeviceScanWorker(QThread):
    """Pindai ulang Device Manager di thread sendiri. Hasil tidak dikirim bila dibatalkan."""

    done = Signal(list)
    failed = Signal(str)

    def __init__(self, scanner: Optional[Callable] = None):
        super().__init__()
        self.cancel_event = threading.Event()
        self._scanner = scanner

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        from fixnow.sensors import wmi_pool

        rows = None
        try:
            if self._scanner is not None:
                rows = self._scanner(self.cancel_event)
            else:
                wmi_pool.ensure_com()
                rows = dv.read_pnp_devices(cancel=self.cancel_event)
        except dv.ScanCancelled:
            return
        except Exception as exc:  # noqa: BLE001 - kegagalan WMI ditampilkan, bukan dilempar
            log.warning("DeviceScanWorker gagal", exc_info=True)
            if not self.cancel_event.is_set():
                self.failed.emit(str(exc) or type(exc).__name__)
            return
        finally:
            if self._scanner is None:
                wmi_pool.release()
        if not self.cancel_event.is_set():
            self.done.emit(rows)


def _plain_label(text: str, css: str = "", selectable: bool = False) -> QLabel:
    lbl = QLabel(text)
    lbl.setTextFormat(Qt.TextFormat.PlainText)  # nama perangkat berasal dari driver: jangan ditafsir sebagai HTML
    lbl.setWordWrap(True)
    if css:
        lbl.setStyleSheet(tq(css))
    if selectable:
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lbl


class DriverDeviceTab(QWidget):
    def __init__(self, sensor_hub=None, scanner: Optional[Callable] = None, parent=None):
        super().__init__(parent)
        self.hub = sensor_hub or default_hub()
        self._scanner = scanner
        self.device_report: Optional[dv.DeviceReport] = None
        self.last_scan_time: Optional[float] = None
        self.scan_worker: Optional[DeviceScanWorker] = None
        self._hub_rows_id: Optional[int] = None
        self._shutting_down = False
        self._class_rows = {}

        self.init_ui()
        self._show_scanning()
        self.hub.snapshot_ready.connect(self._on_snapshot)
        self._on_snapshot(self.hub.snapshot())

    # --- tata letak -------------------------------------------------------------------------
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QFrame()
        header.setObjectName("TabHeader")  # selector wajib: stylesheet tanpa selector ikut menimpa tombol PrimaryBtn
        header.setStyleSheet("#TabHeader { background: transparent; border: none; }")
        h = QHBoxLayout(header)
        h.setContentsMargins(0, 4, 0, 6)
        title = QLabel("Driver & Perangkat")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setProperty("class", "CardTitle")
        h.addWidget(title)
        h.addSpacing(12)
        self.lbl_overall = QLabel()
        h.addWidget(self.lbl_overall)
        h.addStretch()
        self.btn_rescan = QPushButton("Pindai Ulang")
        self.btn_rescan.setProperty("class", "PrimaryBtn")
        self.btn_rescan.clicked.connect(self.rescan)
        h.addWidget(self.btn_rescan)
        layout.addWidget(header)

        # Ringkasan per kelas
        summary_card = QFrame()
        summary_card.setProperty("class", "Card")
        s = QVBoxLayout(summary_card)
        lbl = QLabel("Ringkasan per Kelas")
        lbl.setProperty("class", "MetricLabel")
        s.addWidget(lbl)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        for row, (label, _members) in enumerate(dv.SUMMARY_CLASSES):
            name = QLabel(label)
            name.setStyleSheet(tq("font-weight: 600; color: $slate_700;"))
            badge = QLabel()
            set_badge(badge, "idle", "-")
            detail = _plain_label("-", "color: $text_muted;")
            grid.addWidget(name, row, 0)
            grid.addWidget(badge, row, 1)
            grid.addWidget(detail, row, 2)
            self._class_rows[label] = (badge, detail)
        grid.setColumnStretch(2, 1)
        s.addLayout(grid)
        layout.addWidget(summary_card)

        # Daftar perangkat bermasalah
        self.problem_card = QFrame()
        self.problem_card.setProperty("class", "Card")
        p = QVBoxLayout(self.problem_card)
        lbl = QLabel("Perangkat Bermasalah")
        lbl.setProperty("class", "MetricLabel")
        p.addWidget(lbl)
        self.lbl_checked = _plain_label("", "color: $text_muted;")
        p.addWidget(self.lbl_checked)
        self.problem_list = QVBoxLayout()
        self.problem_list.setSpacing(8)
        p.addLayout(self.problem_list)
        layout.addWidget(self.problem_card)
        layout.addStretch()

    # --- data -------------------------------------------------------------------------------
    def _on_snapshot(self, snap):
        if self._shutting_down or self.is_scanning:
            return
        rows = (getattr(snap, "pnp_health", None) or {}).get("devices")
        if rows is None or id(rows) == self._hub_rows_id:
            return  # belum dipindai, atau data hub yang sama sudah tampil
        self._hub_rows_id = id(rows)
        self.apply_rows(rows)

    def apply_rows(self, rows: List[dict]):
        self.device_report = dv.DeviceReport.from_dicts(rows)
        self.last_scan_time = time.time()
        self._render()

    @property
    def is_scanning(self) -> bool:
        return self.scan_worker is not None and self.scan_worker.isRunning()

    def rescan(self):
        if self._shutting_down or self.is_scanning:
            return
        self.scan_worker = DeviceScanWorker(self._scanner)
        self.scan_worker.done.connect(self._on_scan_done)
        self.scan_worker.failed.connect(self._on_scan_failed)
        self.btn_rescan.setEnabled(False)
        self.btn_rescan.setText("Memindai...")
        set_badge(self.lbl_overall, "info", SCANNING_TEXT)
        self.scan_worker.start()

    def _scan_finished(self):
        self.btn_rescan.setEnabled(True)
        self.btn_rescan.setText("Pindai Ulang")

    def _on_scan_done(self, rows):
        if self._shutting_down:
            return
        self._scan_finished()
        self.apply_rows(rows)

    def _on_scan_failed(self, message: str):
        if self._shutting_down:
            return
        self._scan_finished()
        if self.device_report is None:
            set_badge(self.lbl_overall, "warning", "Pemindaian gagal")
            self.lbl_checked.setText(f"Device Manager tidak dapat dibaca: {message}")
        else:
            self._render()
            self.lbl_checked.setText(self.lbl_checked.text() + f" Pindai ulang gagal: {message}")

    def shutdown(self, timeout_ms: int = 2000):
        """Batalkan pindai ulang; pemindaian berhenti di antara item WMI (kurang dari 0,5 detik)."""
        self._shutting_down = True
        try:
            self.hub.snapshot_ready.disconnect(self._on_snapshot)
        except (RuntimeError, TypeError):
            pass
        worker = self.scan_worker
        if worker is not None and worker.isRunning():
            worker.cancel()
            if not worker.wait(timeout_ms):
                log.warning("DriverDeviceTab.shutdown: pemindai belum berhenti setelah %d ms", timeout_ms)

    # --- tampilan ---------------------------------------------------------------------------
    def _show_scanning(self):
        set_badge(self.lbl_overall, "info", SCANNING_TEXT)
        self.lbl_checked.setText(SCANNING_TEXT)

    def _clear_problem_list(self):
        while self.problem_list.count():
            item = self.problem_list.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

    def _render(self):
        rep = self.device_report
        if rep is None:
            self._show_scanning()
            return

        for summary in rep.class_summaries():
            badge, detail = self._class_rows[summary.label]
            set_badge(badge, summary.state, summary.status)
            detail.setText(summary.detail)

        self._clear_problem_list()
        if rep.all_ok:
            set_badge(self.lbl_overall, "success", ALL_OK_TEXT)
            self.lbl_checked.setText(f"{ALL_OK_TEXT}. {rep.total} perangkat diperiksa.")
            return

        n_err = len(rep.errors) + len(rep.no_driver)
        if n_err:
            set_badge(self.lbl_overall, "danger", f"{n_err} perangkat bermasalah")
        else:
            set_badge(self.lbl_overall, "warning", f"{len(rep.disabled)} perangkat dinonaktifkan")
        self.lbl_checked.setText(f"{rep.total} perangkat diperiksa.")

        for status, heading in _GROUPS:
            items = rep.with_status(status)
            if not items:
                continue
            head = QLabel(f"{heading} ({len(items)})")
            head.setStyleSheet(tq("font-weight: 700; color: $slate_700; margin-top: 4px;"))
            self.problem_list.addWidget(head)
            for device in items:
                self.problem_list.addWidget(self._device_row(device))

    def _device_row(self, device: dv.Device) -> QFrame:
        state, badge_label = _ROW_STYLE[device.status]
        row = QFrame()
        row.setObjectName("DeviceRow")
        row.setStyleSheet(tq("#DeviceRow { border: 1px solid $border; border-radius: 6px; background: $surface; }"))
        outer = QHBoxLayout(row)
        outer.setContentsMargins(10, 8, 10, 8)
        badge = QLabel()
        set_badge(badge, state, badge_label)
        badge.setAlignment(Qt.AlignmentFlag.AlignTop)
        outer.addWidget(badge)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(_plain_label(device.name, "font-weight: 600; color: $slate_800;"))
        cls = dv.summary_class_of(device.pnp_class) or device.pnp_class or "Kelas tidak diketahui"
        text.addWidget(_plain_label(f"{cls} | Code {device.code}: {device.meaning}", "color: $slate_600;"))
        if device.status == dv.NO_DRIVER and device.hardware_ids:
            text.addWidget(_plain_label(f"Hardware ID: {device.hardware_ids[0]}",
                                        "color: $text_muted; font-family: Consolas, monospace;", selectable=True))
        outer.addLayout(text, 1)
        set_state(row, state)
        return row
