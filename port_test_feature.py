"""Tab Uji Port (spec port-testing).

Sesi terpandu: pengguna memilih satu port, mencolokkan perangkat, dan port itu Lulus saat perangkat yang cocok
terdeteksi (USB lewat WM_DEVICECHANGE, monitor lewat screenAdded, card reader lewat event volume, jack audio lewat
enumerasi waveOut dengan konfirmasi nada uji). Pemantauan hanya aktif selama sesi dan berhenti saat pindah tab atau
aplikasi ditutup; hasil yang sudah dicatat tetap tersimpan di ``port_session`` untuk laporan PDF.
"""
from __future__ import annotations

import logging
import time
from typing import Callable, List, Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from fixnow.core import port_probes as pp
from fixnow.core import port_session as ps
from fixnow.ui import device_events as de
from fixnow.ui.theme import tq
from fixnow.ui.widgets import set_badge

log = logging.getLogger("fixnow.ui")

TICK_MS = 1000
MONITOR_FALLBACK_MS = 2000
START_TEXT = "Mulai Uji Port"
RESUME_TEXT = "Lanjutkan Uji Port"
STOP_TEXT = "Selesai"
INTRO_TEXT = ("Tekan Mulai, lalu pilih Uji pada satu port dan colokkan perangkat ke port itu (flashdisk, monitor, "
              "headset, atau kartu SD). Perangkat yang sudah tercolok sebelumnya tidak dihitung.")
_PROMPTS = {
    ps.USB: "Colokkan flashdisk atau perangkat USB lain ke port ini.",
    ps.VIDEO: "Sambungkan monitor atau TV lewat port ini.",
    ps.AUDIO: "Colokkan headset atau earphone ke jack ini.",
    ps.CARD: "Masukkan kartu SD ke card reader.",
}


def _usb_arrival(instance_id: str, name_reader: Callable, speed_reader: Callable) -> ps.Arrival:
    speed = speed_reader(instance_id)
    return ps.Arrival(ps.ARRIVAL_USB, instance_id, name_reader(instance_id), speed.text, speed.warning)


def _default_speed(instance_id: str):
    from fixnow.core.usb_speed import read_usb_speed

    return read_usb_speed(instance_id)


class PortTestTab(QWidget):
    def __init__(self, sound_engine=None, monitor=None, clock: Callable[[], float] = time.monotonic,
                 wave_reader: Callable[[], List[str]] = pp.wave_out_devices,
                 name_reader: Callable[[str], str] = de.device_name, speed_reader: Callable = _default_speed,
                 volume_reader: Callable = pp.volume_arrival, parent=None):
        super().__init__(parent)
        self.port_session = ps.PortSession()
        self.sound_engine = sound_engine
        self.monitor = monitor or de.DeviceEventMonitor(self)
        self.monitor.changed.connect(self._on_device_change)
        self._clock = clock
        self._wave_reader = wave_reader
        self._name_reader = name_reader
        self._speed_reader = speed_reader
        self._volume_reader = volume_reader
        self._jack: Optional[pp.AudioJackWatcher] = None
        self._screens_connected = False
        self._shutting_down = False
        self._row_widgets = []

        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)
        self.init_ui()
        self._render()

    # --- tata letak -------------------------------------------------------------------------
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QFrame()
        header.setObjectName("TabHeader")  # selector wajib: stylesheet tanpa selector ikut menimpa tombol
        header.setStyleSheet("#TabHeader { background: transparent; border: none; }")
        h = QHBoxLayout(header)
        h.setContentsMargins(0, 4, 0, 6)
        title = QLabel("Uji Port")
        title.setProperty("class", "CardTitle")
        h.addWidget(title)
        h.addSpacing(12)
        self.lbl_summary = QLabel()
        h.addWidget(self.lbl_summary)
        h.addStretch()
        self.btn_session = QPushButton(START_TEXT)
        self.btn_session.setProperty("class", "PrimaryBtn")
        self.btn_session.clicked.connect(self.toggle_session)
        h.addWidget(self.btn_session)
        layout.addWidget(header)

        # Panel port aktif
        active = QFrame()
        active.setProperty("class", "Card")
        a = QVBoxLayout(active)
        self.lbl_active = QLabel(INTRO_TEXT)
        self.lbl_active.setWordWrap(True)
        self.lbl_active.setStyleSheet(tq("font-weight: 600; color: $slate_700;"))
        a.addWidget(self.lbl_active)
        self.lbl_hint = QLabel()
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet(tq("color: $warning_text;"))
        self.lbl_hint.setVisible(False)
        a.addWidget(self.lbl_hint)
        audio_row = QHBoxLayout()
        audio_row.setContentsMargins(0, 0, 0, 0)
        self.btn_tone = QPushButton("Putar Nada Uji")
        self.btn_tone.setProperty("class", "SecondaryBtn")
        self.btn_tone.clicked.connect(self.play_tone)
        self.btn_heard = QPushButton("Terdengar")
        self.btn_heard.setProperty("class", "SecondaryBtn")
        self.btn_heard.clicked.connect(lambda: self._confirm_audio(True))
        self.btn_not_heard = QPushButton("Tidak Terdengar")
        self.btn_not_heard.setProperty("class", "SecondaryBtn")
        self.btn_not_heard.clicked.connect(lambda: self._confirm_audio(False))
        for b in (self.btn_tone, self.btn_heard, self.btn_not_heard):
            audio_row.addWidget(b)
        audio_row.addStretch()
        self.audio_box = QWidget()
        self.audio_box.setLayout(audio_row)
        self.audio_box.setVisible(False)
        a.addWidget(self.audio_box)
        layout.addWidget(active)

        # Daftar port
        card = QFrame()
        card.setProperty("class", "Card")
        c = QVBoxLayout(card)
        lbl = QLabel("Daftar Port")
        lbl.setProperty("class", "MetricLabel")
        c.addWidget(lbl)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(8)
        c.addLayout(self.grid)
        add_row = QHBoxLayout()
        self.cmb_kind = QComboBox()
        for kind, label in ps.KIND_LABELS.items():
            self.cmb_kind.addItem(label, kind)
        self.txt_new = QLineEdit()
        self.txt_new.setPlaceholderText("Label port baru, mis. USB kanan")
        self.btn_add = QPushButton("Tambah Port")
        self.btn_add.setProperty("class", "SecondaryBtn")
        self.btn_add.clicked.connect(self.add_port)
        add_row.addWidget(self.cmb_kind)
        add_row.addWidget(self.txt_new, 1)
        add_row.addWidget(self.btn_add)
        c.addLayout(add_row)
        layout.addWidget(card)
        layout.addStretch()

    # --- sesi -------------------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self.port_session.running

    def toggle_session(self):
        if self.running:
            self.stop_monitoring()
        else:
            self.start_session()

    def start_session(self):
        if self._shutting_down or self.running:
            return
        self.port_session.start()
        if not self.monitor.start(int(self.window().winId())):
            log.warning("PortTestTab: pemantau perangkat tidak dapat dimulai")
        app = QGuiApplication.instance()
        if app is not None and not self._screens_connected:
            app.screenAdded.connect(self._on_screen_added)
            self._screens_connected = True
        self.timer.start()
        self._render()

    def stop_monitoring(self):
        """Hentikan pemantauan (tombol Selesai, pindah tab, atau tutup aplikasi). Hasil tetap tersimpan."""
        self.timer.stop()
        self.monitor.stop()
        if self._screens_connected:
            try:
                QGuiApplication.instance().screenAdded.disconnect(self._on_screen_added)
            except (RuntimeError, TypeError, AttributeError):
                pass
            self._screens_connected = False
        self._jack = None
        was_running = self.running
        self.port_session.stop()
        self._stop_tone()
        if was_running and not self._shutting_down:
            self._render()

    def shutdown(self):
        self._shutting_down = True
        self.stop_monitoring()

    def begin_port(self, index: int):
        if not self.running:
            self.start_session()
        if not self.running:
            return
        self.port_session.begin(index, self._clock())
        port = self.port_session.ports[index]
        self._jack = None
        if port.kind == ps.AUDIO:
            try:
                baseline = self._wave_reader()
            except OSError:
                baseline = []
            self._jack = pp.AudioJackWatcher(baseline, self._clock())
        self._render()

    def mark(self, index: int, status: str):
        self.port_session.mark(index, status)
        if self.port_session.active is None:
            self._jack = None
        self._render()

    def add_port(self):
        self.port_session.add_port(self.txt_new.text(), self.cmb_kind.currentData())
        self.txt_new.clear()
        self._render()

    # --- event perangkat --------------------------------------------------------------------
    def _accept(self, arrival: Optional[ps.Arrival]):
        if arrival is None or self._shutting_down:
            return
        index = self.port_session.on_arrival(arrival)
        if index is not None:
            log.info("Port %s lulus: %s %s", self.port_session.ports[index].label, arrival.name, arrival.detail)
            self._jack = None
            self._render()

    def _on_device_change(self, change: de.DeviceChange):
        if self._shutting_down or not self.running:
            return
        if change.event == de.REMOVED:
            self.port_session.on_removal(change.ident)
            return
        if change.kind == de.KIND_USB:
            self._accept(_usb_arrival(change.ident, self._name_reader, self._speed_reader))
        elif change.kind == de.KIND_VOLUME:
            self._accept(self._volume_reader(change.ident))
        elif change.kind == de.KIND_MONITOR:
            # screenAdded biasanya datang dengan resolusi; ini cadangan bila Qt tidak melapor dalam 2 detik.
            QTimer.singleShot(MONITOR_FALLBACK_MS, self, lambda ident=change.ident: self._accept(
                ps.Arrival(ps.ARRIVAL_MONITOR, ident, self._name_reader(ident))))

    def _on_screen_added(self, screen):
        if self.running:
            self._accept(pp.screen_arrival(screen))

    def _tick(self):
        session = self.port_session
        if self._shutting_down or session.active is None:
            return
        port = session.ports[session.active]
        now = self._clock()
        if port.kind == ps.AUDIO and self._jack is not None:
            try:
                self._accept(self._jack.poll(self._wave_reader()))
            except OSError:
                log.debug("Enumerasi waveOut gagal", exc_info=True)
            if self._jack is not None and self._jack.needs_manual(now) and not self.audio_box.isVisibleTo(self):
                self._render()
            return
        if session.needs_hint(now) and not self.lbl_hint.isVisibleTo(self):
            self._render()

    # --- jack audio manual ------------------------------------------------------------------
    def play_tone(self):
        if self.sound_engine is None:
            return
        try:
            self.sound_engine.play("both")
        except Exception:  # noqa: BLE001
            log.warning("Nada uji gagal diputar", exc_info=True)

    def _stop_tone(self):
        if self.sound_engine is None:
            return
        try:
            self.sound_engine.stop()
        except Exception:  # noqa: BLE001
            log.debug("Menghentikan nada uji gagal", exc_info=True)

    def _confirm_audio(self, heard: bool):
        index = self.port_session.active
        if index is None:
            return
        self._stop_tone()
        self.port_session.mark(index, ps.PASS if heard else ps.FAIL)
        if heard:
            self.port_session.ports[index].device = "Dikonfirmasi lewat nada uji"
        self._jack = None
        self._render()

    # --- tampilan ---------------------------------------------------------------------------
    def _clear_grid(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self._row_widgets = []

    def _render(self):
        session = self.port_session
        summary = session.summary()
        set_badge(self.lbl_summary, summary.state, summary.text)
        self.btn_session.setText(STOP_TEXT if self.running else (RESUME_TEXT if session.has_results else START_TEXT))

        now = self._clock()
        active = session.active
        if active is None:
            self.lbl_active.setText("Pilih Uji pada port berikutnya." if self.running else INTRO_TEXT)
            self.lbl_hint.setVisible(False)
            self.audio_box.setVisible(False)
        else:
            port = session.ports[active]
            self.lbl_active.setText(f"Sedang menguji: {port.label}. {_PROMPTS[port.kind]}")
            show_manual = port.kind == ps.AUDIO and self._jack is not None and self._jack.needs_manual(now)
            self.audio_box.setVisible(show_manual)
            if show_manual:
                self.lbl_hint.setText("Windows tidak melaporkan colok di jack ini. Putar nada uji, lalu pilih "
                                      "apakah suaranya terdengar di headset.")
            else:
                self.lbl_hint.setText(ps.NO_DEVICE_HINT)
            self.lbl_hint.setVisible(show_manual or (port.kind != ps.AUDIO and session.needs_hint(now)))

        self._clear_grid()
        for r, port in enumerate(session.ports):
            edit = QLineEdit(port.label)
            edit.setMinimumWidth(150)
            edit.editingFinished.connect(lambda i=r, e=edit: session.rename(i, e.text()))
            kind = QLabel(ps.KIND_LABELS[port.kind])
            kind.setStyleSheet(tq("color: $text_muted;"))
            badge = QLabel()
            if r == active:
                set_badge(badge, "info", "Sedang diuji")
            else:
                set_badge(badge, port.state, port.status)
            detail_text = port.describe()
            if port.warning:
                detail_text = f"{detail_text}. {port.warning}" if detail_text else port.warning
            detail = QLabel(detail_text)
            detail.setWordWrap(True)
            detail.setStyleSheet(tq("color: $slate_600;"))
            btn_test = QPushButton("Uji" if port.status == ps.NOT_TESTED else "Uji Ulang")
            btn_test.setProperty("class", "SecondaryBtn")
            btn_test.setEnabled(r != active)
            btn_test.clicked.connect(lambda _=False, i=r: self.begin_port(i))
            btn_fail = QPushButton("Gagal")
            btn_fail.setProperty("class", "SecondaryBtn")
            btn_fail.clicked.connect(lambda _=False, i=r: self.mark(i, ps.FAIL))
            btn_skip = QPushButton("Lewati")
            btn_skip.setProperty("class", "SecondaryBtn")
            btn_skip.clicked.connect(lambda _=False, i=r: self.mark(i, ps.SKIP))
            for col, w in enumerate((edit, kind, badge, detail, btn_test, btn_fail, btn_skip)):
                self.grid.addWidget(w, r, col)
            self._row_widgets.append((edit, badge, detail, btn_test, btn_fail, btn_skip))
        self.grid.setColumnStretch(3, 1)
