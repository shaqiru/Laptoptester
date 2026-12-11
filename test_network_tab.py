"""Tab Jaringan (spec network-connectivity) dengan hub, adapter, Wi-Fi, dan pengukur tiruan."""
import time
from types import SimpleNamespace

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel

import network_feature as nf
from fixnow.core import network as net
from fixnow.core.wlan import WifiInfo, WifiReading

WIFI_ADAPTER = [{"name": "Wi-Fi", "kind": "Wi-Fi", "connected": True, "speed_mbps": 866}]


class FakeHub(QObject):
    snapshot_ready = Signal(object)

    def __init__(self, devices=None):
        super().__init__()
        self.devices = devices

    def snapshot(self):
        return SimpleNamespace(pnp_health={"devices": self.devices} if self.devices is not None else {})


def _ok(label):
    return net.ProbeStats(label, 10, (10.0,) * 10)


def _dead(label):
    return net.ProbeStats(label, 10, ())


def _runner(result, delay=0.0):
    def run(cancel, progress):
        progress("Menguji...", 50)
        end = time.monotonic() + delay
        while time.monotonic() < end:
            if cancel.is_set():
                from fixnow.core.netprobe import Cancelled
                raise Cancelled()
            time.sleep(0.02)
        return result
    return run


def _tab(qtbot, adapters=WIFI_ADAPTER, wifi=None, runner=None, devices=None):
    tab = nf.NetworkTab(sensor_hub=FakeHub(devices), adapter_reader=lambda: adapters,
                        wifi_reader=lambda: wifi, test_runner=runner or _runner(None))
    qtbot.addWidget(tab)
    return tab


def _texts(w):
    return [lbl.text() for lbl in w.findChildren(QLabel)]


def test_connected_adapter_shows_link_speed(qtbot):
    tab = _tab(qtbot)
    assert any("Terhubung, 866 Mbps" in t for t in _texts(tab))
    assert tab.lbl_adapter_hint.text() == ""


def test_missing_wifi_adapter_is_danger_and_points_to_driver_tab(qtbot):
    eth = [{"name": "Ethernet", "kind": "Ethernet", "connected": True, "speed_mbps": 1000}]
    tab = _tab(qtbot, adapters=eth)
    assert any(nf.NO_WIFI_TEXT in t for t in _texts(tab))
    assert "Driver & Perangkat" in tab.lbl_adapter_hint.text()


def test_weak_signal_is_warning_with_distance_note(qtbot):
    tab = _tab(qtbot)
    tab._on_wifi(WifiReading([WifiInfo("AX201", True, 30, "5 GHz", "Wi-Fi 6 (802.11ax)", 120)]))
    assert tab.lbl_signal.text() == "30%" and tab.badge_signal.property("state") == "warning"
    assert "jarak ke router" in tab.lbl_wifi_detail.text() and "5 GHz" in tab.lbl_wifi_detail.text()


def test_disconnected_wifi_shows_dash_not_zero(qtbot):
    tab = _tab(qtbot)
    tab._on_wifi(WifiReading([WifiInfo("AX201", False)]))
    assert tab.lbl_signal.text() == "-" and tab.lbl_wifi_detail.text() == nf.NOT_CONNECTED_TEXT


def test_wifi_is_read_in_background_when_shown(qtbot):
    reading = WifiReading([WifiInfo("AX201", True, 87, "2,4 GHz", "Wi-Fi 4 (802.11n)", 39)])
    tab = _tab(qtbot, wifi=reading)
    tab.show()
    qtbot.waitUntil(lambda: tab.lbl_signal.text() == "87%", timeout=3000)
    assert tab.wifi_timer.isActive()
    tab.hide()
    assert not tab.wifi_timer.isActive()


def test_bluetooth_status_comes_from_hub_devices(qtbot):
    dev = {"name": "Intel BT", "pnp_class": "Bluetooth", "code": 43, "device_id": "x", "hardware_ids": []}
    tab = _tab(qtbot, devices=[dev])
    assert tab.badge_bt.property("state") == "danger" and "Code 43" in tab.badge_bt.text()
    tab2 = _tab(qtbot, devices=[])
    assert tab2.badge_bt.property("state") == "idle" and "Tidak terdeteksi" in tab2.badge_bt.text()


def test_connection_test_shows_rows_and_verdict(qtbot):
    result = net.ConnectionResult(_dead(net.GATEWAY_LABEL), [_ok("Internet (1.1.1.1)"), _ok("Internet (8.8.8.8)")],
                                  True)
    tab = _tab(qtbot, runner=_runner(result))
    tab.start_test()
    qtbot.waitUntil(lambda: tab.network_result is result, timeout=3000)
    assert "Koneksi normal" in tab.lbl_verdict.text() and tab.lbl_verdict.property("state") == "success"
    assert "Router tidak menjawab ping" in tab.lbl_note.text()
    texts = _texts(tab)
    assert any("Tidak menjawab" in t for t in texts) and any("Berhasil" in t for t in texts)
    assert not tab.progress.isVisible() and tab.btn_test.text() == "Uji Koneksi"


def test_no_gateway_row_is_shown(qtbot):
    result = net.ConnectionResult(None, [_dead("a"), _dead("b")], None)
    tab = _tab(qtbot, runner=_runner(result))
    tab.start_test()
    qtbot.waitUntil(lambda: tab.network_result is result, timeout=3000)
    assert tab.lbl_verdict.property("state") == "danger"
    assert any("Tidak ditemukan" in t for t in _texts(tab))


def test_stop_and_shutdown_cancel_a_running_test_quickly(qtbot):
    tab = _tab(qtbot, runner=_runner("never", delay=10))
    tab.start_test()
    assert tab.is_testing and tab.btn_test.text() == "Hentikan Uji"
    started = time.monotonic()
    tab.stop_test()
    assert time.monotonic() - started < 1.5 and not tab.is_testing
    assert tab.network_result is None and "dihentikan" in tab.lbl_verdict.text()

    tab.start_test()
    started = time.monotonic()
    tab.shutdown()
    assert time.monotonic() - started < 1.5 and not tab.test_worker.isRunning()


def test_ui_has_no_ip_mac_or_ssid_text(qtbot):
    tab = _tab(qtbot)
    joined = " ".join(_texts(tab)).lower()
    assert "ssid" not in joined and "mac" not in joined and "192.168" not in joined
