"""Logika murni modul Jaringan (spec network-connectivity), tanpa jaringan sungguhan."""
import pytest

from fixnow.core import network as net


def _ok(label, rtts=(10, 12, 11, 13, 10, 12, 11, 10, 12, 11), sent=10):
    return net.ProbeStats(label, sent, tuple(rtts))


def _dead(label, sent=10):
    return net.ProbeStats(label, sent, ())


def _result(gateway="ok", internet="ok", dns=True):
    gw = {"ok": _ok(net.GATEWAY_LABEL), "dead": _dead(net.GATEWAY_LABEL), None: None}[gateway]
    inet = [(_ok if internet == "ok" else _dead)(label) for _ip, label in net.INTERNET_TARGETS]
    return net.ConnectionResult(gw, inet, dns)


@pytest.mark.parametrize("pct, category, state", [
    (100, "Sangat baik", "success"), (75, "Sangat baik", "success"), (74, "Baik", "success"),
    (40, "Baik", "success"), (39, "Lemah", "warning"), (19, "Sangat lemah", "warning"), (None, "-", "idle"),
])
def test_signal_category(pct, category, state):
    assert net.signal_category(pct) == (category, state)


@pytest.mark.parametrize("khz, band", [(2_437_000, "2,4 GHz"), (5_180_000, "5 GHz"), (5_955_000, "6 GHz"),
                                       (None, None), (0, None), (60_000_000, None)])
def test_band_from_center_frequency(khz, band):
    assert net.band_from_khz(khz) == band


def test_phy_names():
    assert net.phy_name(10) == "Wi-Fi 6 (802.11ax)" and net.phy_name(8) == "Wi-Fi 5 (802.11ac)"
    assert net.phy_name(99) is None and net.phy_name(None) is None


def test_probe_stats_average_jitter_and_loss():
    s = net.ProbeStats("x", 10, (10, 20, 10, 20, 10))
    assert s.avg_ms == 14.0 and s.jitter_ms == 10.0 and s.loss_pct == 50.0 and s.answered
    assert "14 ms" in s.summary() and "paket hilang 50%" in s.summary()
    dead = _dead("x")
    assert dead.avg_ms is None and dead.jitter_ms is None and dead.loss_pct == 100.0
    assert dead.summary() == "Tidak menjawab"
    assert net.ProbeStats("x", 0, ()).loss_pct == 100.0


def test_normal_connection():
    v = _result().verdict()
    assert (v.code, v.text, v.state, v.note) == (net.NORMAL, "Koneksi normal", "success", "")


def test_gateway_answers_internet_does_not():
    v = _result(internet="dead").verdict()
    assert v.code == net.NO_INTERNET and v.state == "warning"
    assert "router tidak tersambung ke internet" in v.text


@pytest.mark.parametrize("gateway", [None, "dead"])
def test_no_local_network(gateway):
    v = _result(gateway=gateway, internet="dead").verdict()
    assert v.code == net.NO_LOCAL and v.state == "danger"
    assert "tidak terhubung ke jaringan lokal" in v.text


def test_gateway_refuses_ping_but_internet_answers_is_normal_and_not_danger():
    r = _result(gateway="dead")
    v = r.verdict()
    assert v.code == net.NORMAL and v.text == "Koneksi normal" and "Router tidak menjawab ping" in v.note
    assert r.row_state(r.gateway) == "idle"


def test_dead_gateway_row_is_danger_when_internet_is_also_dead():
    r = _result(gateway="dead", internet="dead")
    assert r.row_state(r.gateway) == "danger"


def test_dns_failure_with_working_internet():
    v = _result(dns=False).verdict()
    assert v.code == net.DNS_PROBLEM and v.state == "warning" and "DNS" in v.text


def test_heavy_packet_loss_is_unstable():
    lossy = [net.ProbeStats(label, 10, (10, 11, 12)) for _ip, label in net.INTERNET_TARGETS]
    r = net.ConnectionResult(_ok(net.GATEWAY_LABEL), lossy, True)
    assert r.verdict().code == net.UNSTABLE and r.verdict().state == "warning"
    assert r.row_state(lossy[0]) == "warning"


def test_one_internet_target_is_enough():
    r = net.ConnectionResult(_ok(net.GATEWAY_LABEL), [_ok("a"), _dead("b")], True)
    assert r.verdict().code == net.NORMAL


def _dev(cls, code=0):
    return {"name": "BT", "pnp_class": cls, "code": code, "device_id": "x", "hardware_ids": []}


@pytest.mark.parametrize("devices, text, state", [
    (None, "Memindai perangkat...", "info"),
    ([_dev("Net")], "Tidak terdeteksi", "idle"),
    ([_dev("Bluetooth"), _dev("Bluetooth")], "Aktif", "success"),
    ([_dev("Bluetooth", 22)], "Dinonaktifkan", "warning"),
])
def test_bluetooth_status(devices, text, state):
    assert net.bluetooth_status(devices) == (text, state)


def test_bluetooth_driver_error_shows_code():
    text, state = net.bluetooth_status([_dev("Bluetooth"), _dev("Bluetooth", 43)])
    assert state == "danger" and "Code 43" in text


ADAPTERS = [{"name": "Wi-Fi", "kind": "Wi-Fi", "connected": True, "speed_mbps": 866}]


def test_report_row_without_connection_test_says_not_tested():
    desc = net.report_row(ADAPTERS, ("Aktif", "success"), None)["description"]
    assert "Uji koneksi: Belum diuji" in desc and "Wi-Fi: terhubung (866 Mbps)" in desc
    assert "Ethernet: tidak terdeteksi" in desc and "Bluetooth: Aktif" in desc
    assert "tag-success" not in desc


def test_report_row_with_no_internet_is_warning():
    desc = net.report_row(ADAPTERS, ("Aktif", "success"), _result(internet="dead"))["description"]
    assert "tag-warning" in desc and "router tidak tersambung ke internet" in desc


def test_report_row_flags_missing_wifi_adapter():
    eth = [{"name": "Ethernet", "kind": "Ethernet", "connected": True, "speed_mbps": 1000}]
    desc = net.report_row(eth, ("Tidak terdeteksi", "idle"), None)["description"]
    assert "Adapter Wi-Fi tidak terdeteksi" in desc and "Ethernet: terhubung (1000 Mbps)" in desc


# --- pembaca WLAN dengan API tiruan -------------------------------------------------------------
from fixnow.core import wlan  # noqa: E402

BSSID = bytes([1, 2, 3, 4, 5, 6])


class FakeWlan:
    def __init__(self, ifaces=(), conn=None, khz=None, open_error=None):
        self.ifaces, self.conn, self.khz, self.open_error = list(ifaces), conn, khz, open_error
        self.closed = False

    def open(self):
        if self.open_error is not None:
            raise wlan.WlanError(self.open_error, "WlanOpenHandle")

    def close(self):
        self.closed = True

    def interfaces(self):
        return self.ifaces

    def connection(self, guid):
        return self.conn

    def bss_center_khz(self, guid, bssid):
        assert bssid == BSSID
        return self.khz


def test_wlan_connected_reads_signal_band_standard_and_rate():
    api = FakeWlan([("g", "Intel AX201", True)], conn=(87, 10, 866_000, BSSID), khz=5_180_000)
    r = wlan.read_wifi(api)
    assert r.error is None and api.closed
    assert r.connected == wlan.WifiInfo("Intel AX201", True, 87, "5 GHz", "Wi-Fi 6 (802.11ax)", 866)


def test_wlan_disconnected_adapter_has_no_signal_value():
    r = wlan.read_wifi(FakeWlan([("g", "Intel AX201", False)]))
    assert r.connected is None and r.interfaces[0].signal_pct is None


def test_wlan_hidden_bssid_skips_band_lookup():
    api = FakeWlan([("g", "AX201", True)], conn=(50, 8, 0, bytes(6)))
    info = wlan.read_wifi(api).connected
    assert info.signal_pct == 50 and info.band is None and info.rx_mbps is None


def test_wlan_service_stopped_is_explained():
    r = wlan.read_wifi(FakeWlan(open_error=wlan.ERROR_SERVICE_NOT_ACTIVE))
    assert r.interfaces == [] and "WlanSvc" in r.error


def test_wlan_no_adapter():
    r = wlan.read_wifi(FakeWlan([]))
    assert r.error is None and r.interfaces == [] and r.connected is None


def test_wlan_result_never_contains_ssid():
    assert "ssid" not in {f.lower() for f in wlan.WifiInfo.__dataclass_fields__}


# --- baris laporan PDF tanpa data pribadi ------------------------------------------------------
def test_report_html_never_contains_ip_mac_or_ssid():
    from types import SimpleNamespace

    import report_generator as rg

    adapters = [{"name": "WiFi-RumahBudi", "kind": "Wi-Fi", "connected": True, "speed_mbps": 866,
                 "ip": "192.168.101.23", "mac": "AA:BB:CC:DD:EE:FF", "ssid": "RumahBudi_5G"}]
    result = _result(gateway="ok")
    tab = SimpleNamespace(adapters=adapters, network_result=result,
                          wifi=SimpleNamespace(ssid="RumahBudi_5G"))
    item = rg.network_report_item(SimpleNamespace(tab_network=tab), {"devices": []})
    html_doc = rg.generate_report_html({}, [item])
    for secret in ("192.168.101.23", "AA:BB:CC:DD:EE:FF", "RumahBudi", "WiFi-RumahBudi"):
        assert secret not in html_doc
    assert "Koneksi normal" in html_doc and "Wi-Fi: terhubung (866 Mbps)" in html_doc


def test_report_row_before_device_scan_does_not_say_scanning():
    from types import SimpleNamespace

    import report_generator as rg

    item = rg.network_report_item(SimpleNamespace(tab_network=SimpleNamespace(adapters=[], network_result=None)),
                                  rg.default_pnp_health())
    assert "Memindai" not in item["description"] and "Belum diuji" in item["description"]
