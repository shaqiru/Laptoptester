"""Tab Jaringan (spec network-connectivity).

Kartu adapter (psutil, cepat), kartu Wi-Fi (WLAN API, disegarkan tiap 5 detik hanya saat tab terlihat), kartu
Bluetooth (data ``devices`` dari SensorHub), dan uji koneksi atas permintaan di thread sendiri yang berhenti saat
pindah tab atau aplikasi ditutup. Tidak ada alamat IP, MAC, atau SSID yang ditampilkan atau disimpan.
"""
from __future__ import annotations

import logging
import threading
from typing import Callable, List, Optional

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from fixnow.core import network as net
from fixnow.sensors.hub import default_hub
from fixnow.ui.theme import tq
from fixnow.ui.widgets import set_badge

log = logging.getLogger("fixnow.ui")

WIFI_REFRESH_MS = 5000
NOT_CONNECTED_TEXT = "Tidak terhubung ke jaringan Wi-Fi"
NO_WIFI_TEXT = "Adapter Wi-Fi tidak terdeteksi"


def _default_adapters() -> List[dict]:
    from about_laptop_feature import get_network_adapters_fast

    return get_network_adapters_fast()


def _default_wifi():
    from fixnow.core.wlan import read_wifi

    return read_wifi()


def _default_test(cancel, progress):
    from fixnow.core.netprobe import run_connection_test

    return run_connection_test(cancel=cancel, progress=progress)


class _CallWorker(QThread):
    """Jalankan satu fungsi tanpa argumen di thread sendiri; hasil lewat ``done``."""

    done = Signal(object)

    def __init__(self, fn: Callable):
        super().__init__()
        self._fn = fn

    def run(self):
        try:
            result = self._fn()
        except Exception:  # noqa: BLE001 - pembacaan gagal ditampilkan sebagai "tidak terbaca"
            log.debug("Pembacaan jaringan gagal", exc_info=True)
            result = None
        self.done.emit(result)


class ConnectionTestWorker(QThread):
    progress = Signal(str, int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, runner: Callable):
        super().__init__()
        self.cancel_event = threading.Event()
        self._runner = runner

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        from fixnow.core.netprobe import Cancelled

        try:
            result = self._runner(self.cancel_event, lambda text, pct: self.progress.emit(text, pct))
        except Cancelled:
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("Uji koneksi gagal", exc_info=True)
            if not self.cancel_event.is_set():
                self.failed.emit(str(exc) or type(exc).__name__)
            return
        if not self.cancel_event.is_set():
            self.done.emit(result)


def _card(title: str):
    card = QFrame()
    card.setProperty("class", "Card")
    lay = QVBoxLayout(card)
    lbl = QLabel(title)
    lbl.setProperty("class", "MetricLabel")
    lay.addWidget(lbl)
    return card, lay


def _muted(text: str = "") -> QLabel:
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(tq("color: $text_muted;"))
    return lbl


class NetworkTab(QWidget):
    def __init__(self, sensor_hub=None, adapter_reader: Optional[Callable] = None,
                 wifi_reader: Optional[Callable] = None, test_runner: Optional[Callable] = None, parent=None):
        super().__init__(parent)
        self.hub = sensor_hub or default_hub()
        self._adapter_reader = adapter_reader or _default_adapters
        self._wifi_reader = wifi_reader or _default_wifi
        self._test_runner = test_runner or _default_test
        self.adapters: List[dict] = []
        self.wifi = None
        self.bluetooth = net.bluetooth_status(None)
        self.network_result: Optional[net.ConnectionResult] = None
        self.test_worker: Optional[ConnectionTestWorker] = None
        self._wifi_worker: Optional[_CallWorker] = None
        self._shutting_down = False
        self._probe_rows = []

        self.init_ui()
        self.refresh_adapters()
        self.hub.snapshot_ready.connect(self._on_snapshot)
        self._on_snapshot(self.hub.snapshot())

        self.wifi_timer = QTimer(self)
        self.wifi_timer.setInterval(WIFI_REFRESH_MS)
        self.wifi_timer.timeout.connect(self.refresh_wifi)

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
        title = QLabel("Jaringan")
        title.setProperty("class", "CardTitle")
        h.addWidget(title)
        h.addStretch()
        self.btn_test = QPushButton("Uji Koneksi")
        self.btn_test.setProperty("class", "PrimaryBtn")
        self.btn_test.clicked.connect(self.toggle_test)
        h.addWidget(self.btn_test)
        layout.addWidget(header)

        top_row = QWidget()
        top_row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)  # baris setinggi isinya
        top = QHBoxLayout(top_row)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(16)
        # Adapter
        card, lay = _card("Adapter Jaringan")
        self.adapter_grid = QGridLayout()
        self.adapter_grid.setHorizontalSpacing(12)
        lay.addLayout(self.adapter_grid)
        self.lbl_adapter_hint = _muted()
        lay.addWidget(self.lbl_adapter_hint)
        lay.addStretch()  # isi rata atas; ketiga kartu setinggi kartu tertinggi
        top.addWidget(card, 1)
        # Wi-Fi
        card, lay = _card("Sinyal Wi-Fi")
        row = QHBoxLayout()
        self.lbl_signal = QLabel("-")
        self.lbl_signal.setProperty("class", "MetricValue")
        row.addWidget(self.lbl_signal)
        row.addSpacing(12)
        self.badge_signal = QLabel()
        set_badge(self.badge_signal, "idle", "-")
        row.addWidget(self.badge_signal)
        row.addStretch()
        lay.addLayout(row)
        self.lbl_wifi_detail = _muted("Membaca status Wi-Fi...")
        lay.addWidget(self.lbl_wifi_detail)
        lay.addStretch()  # isi rata atas; ketiga kartu setinggi kartu tertinggi
        top.addWidget(card, 1)
        # Bluetooth
        card, lay = _card("Bluetooth")
        self.badge_bt = QLabel()
        set_badge(self.badge_bt, *reversed(self.bluetooth))
        lay.addWidget(self.badge_bt, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addStretch()  # isi rata atas; ketiga kartu setinggi kartu tertinggi
        top.addWidget(card, 1)
        layout.addWidget(top_row)

        # Uji koneksi
        card, lay = _card("Uji Koneksi")
        self.lbl_verdict = QLabel()
        set_badge(self.lbl_verdict, "idle", "Belum diuji")
        lay.addWidget(self.lbl_verdict, 0, Qt.AlignmentFlag.AlignLeft)
        self.lbl_note = _muted("Ping ke router dan dua server internet (1.1.1.1, 8.8.8.8), lalu cek DNS. "
                               "Sekitar 6 detik.")
        lay.addWidget(self.lbl_note)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        lay.addWidget(self.progress)
        self.lbl_progress = _muted()
        self.lbl_progress.setVisible(False)
        lay.addWidget(self.lbl_progress)
        self.probe_grid = QGridLayout()
        self.probe_grid.setHorizontalSpacing(16)
        self.probe_grid.setVerticalSpacing(6)
        lay.addLayout(self.probe_grid)
        layout.addWidget(card)
        layout.addStretch()

    # --- adapter & Wi-Fi --------------------------------------------------------------------
    def refresh_adapters(self):
        try:
            self.adapters = list(self._adapter_reader() or [])
        except Exception:  # noqa: BLE001
            log.debug("Daftar adapter gagal", exc_info=True)
            self.adapters = []
        while self.adapter_grid.count():
            item = self.adapter_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for r, a in enumerate(self.adapters):
            kind, conn_name = a.get("kind"), a.get("name")
            name = QLabel(kind if conn_name in (None, "", kind) else f"{kind} ({conn_name})")
            name.setStyleSheet(tq("font-weight: 600; color: $slate_700;"))
            badge = QLabel()
            if a.get("connected"):
                speed = int(a.get("speed_mbps") or 0)
                set_badge(badge, "success", f"Terhubung, {speed} Mbps" if speed else "Terhubung")
            else:
                set_badge(badge, "idle", "Tidak terhubung")
            self.adapter_grid.addWidget(name, r, 0)
            self.adapter_grid.addWidget(badge, r, 1)
        has_wifi = any(a.get("kind") == "Wi-Fi" for a in self.adapters)
        if not has_wifi:
            badge = QLabel()
            set_badge(badge, "danger", NO_WIFI_TEXT)
            self.adapter_grid.addWidget(badge, len(self.adapters), 0, 1, 2)
            self.lbl_adapter_hint.setText("Periksa tab Driver & Perangkat: adapter mungkin dinonaktifkan atau "
                                          "drivernya belum terpasang.")
        else:
            self.lbl_adapter_hint.setText("")

    def refresh_wifi(self):
        if self._shutting_down or (self._wifi_worker is not None and self._wifi_worker.isRunning()):
            return
        self._wifi_worker = _CallWorker(self._wifi_reader)
        self._wifi_worker.done.connect(self._on_wifi)
        self._wifi_worker.start()

    def _on_wifi(self, reading):
        if self._shutting_down:
            return
        self.wifi = reading
        if reading is None or (reading.error and not reading.interfaces):
            self.lbl_signal.setText("-")
            set_badge(self.badge_signal, "idle", "Tidak terbaca")
            self.lbl_wifi_detail.setText(getattr(reading, "error", None) or "Status Wi-Fi tidak dapat dibaca")
            return
        if not reading.interfaces:
            self.lbl_signal.setText("-")
            set_badge(self.badge_signal, "danger", NO_WIFI_TEXT)
            self.lbl_wifi_detail.setText("")
            return
        info = reading.connected
        if info is None:
            self.lbl_signal.setText("-")
            set_badge(self.badge_signal, "idle", "-")
            self.lbl_wifi_detail.setText(NOT_CONNECTED_TEXT)
            return
        category, state = net.signal_category(info.signal_pct)
        self.lbl_signal.setText(f"{info.signal_pct}%" if info.signal_pct is not None else "-")
        set_badge(self.badge_signal, state, category)
        parts = [p for p in (info.band, info.standard,
                             f"terima {info.rx_mbps} Mbps" if info.rx_mbps else None) if p]
        detail = " | ".join(parts) or info.description
        if state == "warning":
            detail += "\n" + net.WEAK_SIGNAL_NOTE
        self.lbl_wifi_detail.setText(detail)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._shutting_down:
            self.refresh_adapters()
            self.refresh_wifi()
            self.wifi_timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.wifi_timer.stop()

    # --- Bluetooth --------------------------------------------------------------------------
    def _on_snapshot(self, snap):
        if self._shutting_down:
            return
        devices = (getattr(snap, "pnp_health", None) or {}).get("devices")
        status = net.bluetooth_status(devices)
        if status != self.bluetooth or devices is None:
            self.bluetooth = status
            set_badge(self.badge_bt, status[1], status[0])

    # --- uji koneksi ------------------------------------------------------------------------
    @property
    def is_testing(self) -> bool:
        return self.test_worker is not None and self.test_worker.isRunning()

    def toggle_test(self):
        if self.is_testing:
            self.stop_test()
        else:
            self.start_test()

    def start_test(self):
        if self._shutting_down or self.is_testing:
            return
        self.test_worker = ConnectionTestWorker(self._test_runner)
        self.test_worker.progress.connect(self._on_progress)
        self.test_worker.done.connect(self._on_test_done)
        self.test_worker.failed.connect(self._on_test_failed)
        self.btn_test.setText("Hentikan Uji")
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.lbl_progress.setVisible(True)
        self.lbl_progress.setText("Memulai...")
        set_badge(self.lbl_verdict, "info", "Menguji koneksi...")
        self.test_worker.start()

    def stop_test(self, timeout_ms: int = 1500):
        """Hentikan uji yang berjalan (pindah tab atau tombol Hentikan). Hasil sebelumnya tetap dipakai."""
        worker = self.test_worker
        if worker is None or not worker.isRunning():
            return
        worker.cancel()
        if not worker.wait(timeout_ms):
            log.warning("NetworkTab: uji koneksi belum berhenti setelah %d ms", timeout_ms)
        self._test_finished()
        if not self._shutting_down:
            if self.network_result is not None:
                self._render_result()
            else:
                set_badge(self.lbl_verdict, "idle", "Uji dihentikan")

    def _test_finished(self):
        self.btn_test.setText("Uji Koneksi")
        self.progress.setVisible(False)
        self.lbl_progress.setVisible(False)

    def _on_progress(self, text: str, pct: int):
        if self._shutting_down:
            return
        self.progress.setValue(pct)
        self.lbl_progress.setText(text)

    def _on_test_failed(self, message: str):
        if self._shutting_down:
            return
        self._test_finished()
        set_badge(self.lbl_verdict, "warning", "Uji koneksi gagal")
        self.lbl_note.setText(message)
        self.lbl_note.setVisible(True)

    def _on_test_done(self, result):
        if self._shutting_down:
            return
        self._test_finished()
        self.network_result = result
        self._render_result()

    def _render_result(self):
        result = self.network_result
        v = result.verdict()
        set_badge(self.lbl_verdict, v.state, v.text)
        self.lbl_note.setText(v.note)
        self.lbl_note.setVisible(bool(v.note))  # tanpa catatan: jangan sisakan celah kosong
        while self.probe_grid.count():
            item = self.probe_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        rows = [(s.label, result.row_state(s), s.summary()) for s in result.rows()]
        if result.gateway is None:
            rows.insert(0, (net.GATEWAY_LABEL, "danger" if not result.internet_answered else "idle",
                            "Tidak ditemukan"))
        if result.dns_ok is not None:
            rows.append(("DNS", "success" if result.dns_ok else "danger",
                         "Berhasil" if result.dns_ok else "Gagal"))
        for r, (label, state, text) in enumerate(rows):
            name = QLabel(label)
            name.setStyleSheet(tq("font-weight: 600; color: $slate_700;"))
            badge = QLabel()
            set_badge(badge, state, text)
            self.probe_grid.addWidget(name, r, 0)
            self.probe_grid.addWidget(badge, r, 1)
        self.probe_grid.setColumnStretch(2, 1)

    # --- siklus hidup -----------------------------------------------------------------------
    def shutdown(self, timeout_ms: int = 1500):
        self.stop_test(timeout_ms)
        self._shutting_down = True
        self.wifi_timer.stop()
        try:
            self.hub.snapshot_ready.disconnect(self._on_snapshot)
        except (RuntimeError, TypeError):
            pass
        worker = self._wifi_worker
        if worker is not None and worker.isRunning() and not worker.wait(timeout_ms):
            log.warning("NetworkTab: pembacaan Wi-Fi belum selesai setelah %d ms", timeout_ms)
