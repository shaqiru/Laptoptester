"""Tab Uji Port (spec port-testing) dengan pemantau, jam, dan pembaca tiruan."""
from types import SimpleNamespace

from PySide6.QtCore import QObject, Signal

import port_test_feature as pt
from fixnow.core import port_session as ps
from fixnow.core.usb_speed import UsbSpeed
from fixnow.ui import device_events as de


class FakeMonitor(QObject):
    changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.active = False
        self.starts = self.stops = 0

    def start(self, hwnd):
        self.active = True
        self.starts += 1
        return True

    def stop(self):
        self.active = False
        self.stops += 1


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class FakeSound:
    def __init__(self):
        self.played, self.stopped = [], 0

    def play(self, channel):
        self.played.append(channel)
        return True, "tone", 1.0

    def stop(self):
        self.stopped += 1


USB3 = UsbSpeed("USB 3.x")


def _tab(qtbot, waves=None, speed=USB3):
    clock, monitor, sound = Clock(), FakeMonitor(), FakeSound()
    waves = waves if waves is not None else [["Speakers"]]
    tab = pt.PortTestTab(sound_engine=sound, monitor=monitor, clock=clock,
                         wave_reader=lambda: list(waves[0]), name_reader=lambda i: f"Nama {i}",
                         speed_reader=lambda i: speed,
                         volume_reader=lambda d: ps.Arrival(ps.ARRIVAL_VOLUME, d, f"SD ({d})", "31,9 GB")
                         if d == "E:" else None)
    qtbot.addWidget(tab)
    return tab, monitor, clock, sound, waves


def _index(tab, kind):
    return next(i for i, p in enumerate(tab.port_session.ports) if p.kind == kind)


def _usb(ident="USB\\VID_1&PID_2\\SN"):
    return de.DeviceChange(de.ARRIVED, de.KIND_USB, ident)


def test_start_session_lists_default_ports_untested(qtbot):
    tab, monitor, *_ = _tab(qtbot)
    tab.start_session()
    assert monitor.active and tab.btn_session.text() == pt.STOP_TEXT
    assert {p.kind for p in tab.port_session.ports} == {ps.USB, ps.VIDEO, ps.AUDIO, ps.CARD}
    assert all(b.text().endswith(ps.NOT_TESTED) for _e, b, *_r in tab._row_widgets)


def test_usb_arrival_passes_active_port_with_name_and_speed(qtbot):
    tab, monitor, *_ = _tab(qtbot)
    tab.begin_port(0)
    assert "Sedang menguji: USB 1" in tab.lbl_active.text()
    monitor.changed.emit(_usb())
    port = tab.port_session.ports[0]
    assert port.status == ps.PASS and port.device == "Nama USB\\VID_1&PID_2\\SN" and port.detail == "USB 3.x"
    assert tab._row_widgets[0][1].property("state") == "success"


def test_usb3_device_at_usb2_shows_warning(qtbot):
    tab, monitor, *_ = _tab(qtbot, speed=UsbSpeed("USB 2.0", "Perangkat USB 3 tersambung di kecepatan USB 2.0"))
    tab.begin_port(0)
    monitor.changed.emit(_usb())
    assert tab._row_widgets[0][1].property("state") == "warning"
    assert "kecepatan USB 2.0" in tab._row_widgets[0][2].text()


def test_hint_after_20_seconds_then_mark_failed(qtbot):
    tab, _m, clock, *_ = _tab(qtbot)
    tab.begin_port(1)
    clock.t += 19
    tab._tick()
    assert not tab.lbl_hint.isVisibleTo(tab)
    clock.t += 1
    tab._tick()
    assert tab.lbl_hint.isVisibleTo(tab) and "Coba perangkat lain" in tab.lbl_hint.text()
    tab.mark(1, ps.FAIL)
    assert tab.port_session.ports[1].status == ps.FAIL and tab.lbl_summary.property("state") == "danger"


def test_card_reader_passes_on_removable_volume_only(qtbot):
    tab, monitor, *_ = _tab(qtbot)
    card = _index(tab, ps.CARD)
    tab.begin_port(card)
    monitor.changed.emit(_usb())  # pembaca kartu USB: kedatangan USB tidak dihitung untuk card reader
    monitor.changed.emit(de.DeviceChange(de.ARRIVED, de.KIND_VOLUME, "D:"))  # bukan removable
    assert tab.port_session.ports[card].status == ps.NOT_TESTED
    monitor.changed.emit(de.DeviceChange(de.ARRIVED, de.KIND_VOLUME, "E:"))
    assert tab.port_session.ports[card].status == ps.PASS and tab.port_session.ports[card].detail == "31,9 GB"


def test_monitor_passes_on_screen_added(qtbot):
    tab, *_ = _tab(qtbot)
    video = _index(tab, ps.VIDEO)
    tab.begin_port(video)
    size = SimpleNamespace(width=lambda: 1920, height=lambda: 1080)
    screen = SimpleNamespace(devicePixelRatio=lambda: 1.0, size=lambda: size, model=lambda: "DELL P2419H",
                             name=lambda: "\\\\.\\DISPLAY2")
    tab._on_screen_added(screen)
    port = tab.port_session.ports[video]
    assert port.status == ps.PASS and port.describe() == "DELL P2419H, 1920x1080"


def test_audio_jack_new_output_passes(qtbot):
    tab, _m, clock, _s, waves = _tab(qtbot)
    audio = _index(tab, ps.AUDIO)
    tab.begin_port(audio)
    waves[0] = ["Speakers", "Headphones"]
    clock.t += 1
    tab._tick()
    assert tab.port_session.ports[audio].status == ps.PASS
    assert tab.port_session.ports[audio].device == "Headphones"


def test_audio_jack_without_report_asks_manual_tone_confirmation(qtbot):
    tab, _m, clock, sound, _w = _tab(qtbot)
    audio = _index(tab, ps.AUDIO)
    tab.begin_port(audio)
    clock.t += 10
    tab._tick()
    assert tab.audio_box.isVisibleTo(tab) and "nada uji" in tab.lbl_hint.text()
    tab.btn_tone.click()
    assert sound.played == ["both"]
    tab.btn_not_heard.click()
    assert tab.port_session.ports[audio].status == ps.FAIL and sound.stopped >= 1
    tab.begin_port(audio)
    clock.t += 10
    tab._tick()
    tab.btn_heard.click()
    assert tab.port_session.ports[audio].status == ps.PASS


def test_skip_is_not_a_failure_and_summary_names_failed_port(qtbot):
    tab, *_ = _tab(qtbot)
    tab.start_session()
    tab.mark(_index(tab, ps.CARD), ps.SKIP)
    assert tab.lbl_summary.property("state") == "info"
    tab.mark(0, ps.FAIL)
    assert "USB 1" in tab.lbl_summary.text()


def test_ports_can_be_added_and_renamed(qtbot):
    tab, *_ = _tab(qtbot)
    tab.cmb_kind.setCurrentIndex(tab.cmb_kind.findData(ps.USB))
    tab.txt_new.setText("USB kanan")
    tab.btn_add.click()
    assert tab.port_session.ports[-1].label == "USB kanan"
    edit = tab._row_widgets[0][0]
    edit.setText("USB kiri 1")
    edit.editingFinished.emit()
    assert tab.port_session.ports[0].label == "USB kiri 1"


def test_stop_monitoring_keeps_results_and_ignores_later_events(qtbot):
    tab, monitor, *_ = _tab(qtbot)
    tab.begin_port(0)
    monitor.changed.emit(_usb())
    tab.begin_port(1)
    tab.stop_monitoring()
    assert not monitor.active and not tab.timer.isActive() and tab.btn_session.text() == pt.RESUME_TEXT
    monitor.changed.emit(_usb("USB\\OTHER"))
    assert tab.port_session.ports[0].status == ps.PASS and tab.port_session.ports[1].status == ps.NOT_TESTED


def test_shutdown_stops_monitor_and_tone(qtbot):
    tab, monitor, _c, sound, _w = _tab(qtbot)
    tab.start_session()
    tab.shutdown()
    assert not monitor.active and sound.stopped >= 1 and not tab.timer.isActive()


def test_device_removed_then_replugged_counts(qtbot):
    tab, monitor, *_ = _tab(qtbot)
    tab.start_session()
    tab.port_session.baseline = {"USB\\OLD"}
    tab.begin_port(0)
    monitor.changed.emit(_usb("USB\\OLD"))
    assert tab.port_session.ports[0].status == ps.NOT_TESTED
    monitor.changed.emit(de.DeviceChange(de.REMOVED, de.KIND_USB, "USB\\OLD"))
    monitor.changed.emit(_usb("USB\\OLD"))
    assert tab.port_session.ports[0].status == ps.PASS
