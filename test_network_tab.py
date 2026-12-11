"""Tab Jaringan (spec network-connectivity) dengan hub, adapter, Wi-Fi, dan pengukur tiruan."""
import time
from types import SimpleNamespace

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel

import network_feature as nf
from fixnow.core import network as net
from fixnow.core.wlan import LOCATION_DENIED_TEXT, NearbyNetwork, NearbyReading, WifiInfo, WifiReading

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


NEARBY = NearbyReading([
    NearbyNetwork("Rumah", 97, -44, "2,4 GHz", True, 1),
    NearbyNetwork("<b>Tetangga</b>", 30, -82, "5 GHz", False, 1),
])


class Nearby:
    """Pembaca daftar Wi-Fi tiruan: mencatat pemanggilan; pindaian dapat dibuat lama."""

    def __init__(self, reading=NEARBY, scan_delay=0.0):
        self.reading, self.scan_delay, self.calls = reading, scan_delay, []

    def __call__(self, scan, cancel):
        self.calls.append(scan)
        if scan:
            end = time.monotonic() + self.scan_delay
            while time.monotonic() < end:
                if cancel.is_set():
                    return None
                time.sleep(0.02)
        return self.reading


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _tab(qtbot, adapters=WIFI_ADAPTER, wifi=None, runner=None, devices=None, nearby=None, clock=None):
    tab = nf.NetworkTab(sensor_hub=FakeHub(devices), adapter_reader=lambda: adapters,
                        wifi_reader=lambda: wifi, test_runner=runner or _runner(None),
                        nearby_reader=nearby or Nearby(), clock=clock or Clock())
    qtbot.addWidget(tab)
    return tab


def _texts(w):
    return [lbl.text() for lbl in w.findChildren(QLabel)]


def test_connected_adapter_shows_link_speed(qtbot):
    tab = _tab(qtbot)
    assert any("Terhubung, 866 Mbps" in t for t in _texts(tab))
    assert tab.lbl_adapter_hint.text() == ""


def test_missing_wifi_adapter_is_danger_and_points_to_device_manager(qtbot):
    eth = [{"name": "Ethernet", "kind": "Ethernet", "connected": True, "speed_mbps": 1000}]
    tab = _tab(qtbot, adapters=eth)
    assert any(nf.NO_WIFI_TEXT in t for t in _texts(tab))
    assert "Device Manager" in tab.lbl_adapter_hint.text()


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


# --- Wi-Fi di sekitar ---------------------------------------------------------------------------
def _nearby_labels(tab):
    grid = tab.nearby_grid
    return [grid.itemAt(i).widget() for i in range(grid.count()) if isinstance(grid.itemAt(i).widget(), QLabel)]


def test_nearby_list_shows_signal_dbm_band_and_connected_marker(qtbot):
    tab = _tab(qtbot)
    tab.nearby = NEARBY
    tab._render_nearby()
    texts = [w.text() for w in _nearby_labels(tab)]
    assert texts[:2] == ["Rumah", "97%"] and "-44 dBm | 2,4 GHz | Sangat baik" in texts
    assert "Terhubung" in " ".join(texts) and "2 jaringan tertangkap, 1 dengan sinyal" in tab.lbl_nearby_summary.text()
    from PySide6.QtWidgets import QProgressBar

    bars = tab.findChildren(QProgressBar)
    assert sorted(b.property("state") for b in bars if b is not tab.progress) == ["success", "warning"]


def test_nearby_names_are_plain_text(qtbot):
    tab = _tab(qtbot)
    tab.nearby = NEARBY
    tab._render_nearby()
    name = next(w for w in _nearby_labels(tab) if "Tetangga" in w.text())
    assert name.textFormat() == nf.Qt.TextFormat.PlainText and name.text() == "<b>Tetangga</b>"


def test_nearby_location_denied_offers_settings_button(qtbot):
    tab = _tab(qtbot)
    tab.nearby = NearbyReading([], LOCATION_DENIED_TEXT, access_denied=True)
    tab._render_nearby()
    assert tab.lbl_nearby_summary.text() == LOCATION_DENIED_TEXT and not tab.btn_location.isHidden()
    assert tab.nearby_grid.count() == 0
    tab.nearby = NearbyReading([])
    tab._render_nearby()
    assert tab.lbl_nearby_summary.text() == nf.NEARBY_EMPTY_TEXT and tab.btn_location.isHidden()


def test_showing_tab_reads_cache_then_scans_once_when_stale(qtbot):
    reader, clock = Nearby(), Clock()
    tab = _tab(qtbot, nearby=reader, clock=clock)
    tab.show()
    qtbot.waitUntil(lambda: reader.calls == [False, True] and not tab.is_scanning, timeout=3000)
    qtbot.waitUntil(lambda: tab.btn_scan.isEnabled() and tab.btn_scan.text() == "Pindai Ulang", timeout=3000)
    tab.hide()
    clock.t += 10  # pindaian masih baru: buka ulang tab hanya membaca cache
    tab.show()
    qtbot.waitUntil(lambda: len(reader.calls) == 3 and not tab.is_scanning, timeout=3000)
    qtbot.wait(100)
    assert reader.calls == [False, True, False]


def test_scan_is_blocked_during_connection_test_and_cancelled_when_test_starts(qtbot):
    reader = Nearby(scan_delay=10)
    tab = _tab(qtbot, nearby=reader, runner=_runner(None, delay=10))
    tab.refresh_nearby(scan=True)
    assert tab.is_scanning and not tab.btn_scan.isEnabled()
    started = time.monotonic()
    tab.start_test()
    assert time.monotonic() - started < 1.5 and not tab.is_scanning
    assert not tab.btn_scan.isEnabled()
    tab.refresh_nearby(scan=True)
    assert not tab.is_scanning and reader.calls == [True]
    tab.stop_test()
    assert tab.btn_scan.isEnabled()


def test_shutdown_cancels_a_running_scan_quickly(qtbot):
    tab = _tab(qtbot, nearby=Nearby(scan_delay=10))
    tab.refresh_nearby(scan=True)
    started = time.monotonic()
    tab.shutdown()
    assert time.monotonic() - started < 1.5 and not tab.nearby_worker.isRunning()

