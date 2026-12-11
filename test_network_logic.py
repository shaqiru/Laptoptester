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
    def __init__(self, ifaces=(), conn=None, khz=None, open_error=None, entries=(), bss_error=None, scan_error=None):
        self.ifaces, self.conn, self.khz, self.open_error = list(ifaces), conn, khz, open_error
        self.entries, self.bss_error, self.scan_error = list(entries), bss_error, scan_error
        self.closed = False
        self.scanned = []

    def bss_entries(self, guid):
        if self.bss_error is not None:
            raise wlan.WlanError(self.bss_error, "WlanGetNetworkBssList")
        return self.entries

    def scan(self, guid):
        self.scanned.append(guid)
        if self.scan_error is not None:
            raise wlan.WlanError(self.scan_error, "WlanScan")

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
    nearby = wlan.NearbyReading([wlan.NearbyNetwork("TetanggaSebelah", 90, -50, "5 GHz", False, 1)])
    tab = SimpleNamespace(adapters=adapters, network_result=result,
                          wifi=SimpleNamespace(ssid="RumahBudi_5G"), nearby=nearby)
    item = rg.network_report_item(SimpleNamespace(tab_network=tab), {"devices": []})
    html_doc = rg.generate_report_html({}, [item])
    for secret in ("192.168.101.23", "AA:BB:CC:DD:EE:FF", "RumahBudi", "WiFi-RumahBudi", "TetanggaSebelah"):
        assert secret not in html_doc
    assert "Koneksi normal" in html_doc and "Wi-Fi: terhubung (866 Mbps)" in html_doc


def test_report_row_before_device_scan_does_not_say_scanning():
    from types import SimpleNamespace

    import report_generator as rg

    item = rg.network_report_item(SimpleNamespace(tab_network=SimpleNamespace(adapters=[], network_result=None)),
                                  rg.default_pnp_health())
    assert "Memindai" not in item["description"] and "Belum diuji" in item["description"]


# --- Wi-Fi di sekitar (design D10) -------------------------------------------------------------
def _bss(ssid, quality, rssi, khz=2_437_000, bssid=None):
    return wlan.BssEntry(ssid.encode(), bssid or bytes([9] * 6), rssi, quality, khz)


NEARBY = [
    _bss("Kantor", 60, -70, 2_437_000, bytes([1] * 6)),
    _bss("Kantor", 85, -55, 5_180_000, bytes([2] * 6)),
    _bss("Tetangga", 30, -82),
    _bss("", 70, -60),
    _bss("Rumah", 97, -44, 2_412_000, BSSID),
]


def test_group_networks_strongest_ap_per_name_sorted_by_signal():
    nets = wlan.group_networks(NEARBY, [BSSID])
    assert [n.name for n in nets] == ["Rumah", "Kantor", wlan.HIDDEN_NETWORK, "Tetangga"]
    kantor = nets[1]
    assert (kantor.signal_pct, kantor.rssi_dbm, kantor.bands, kantor.ap_count) == (85, -55, "2,4 GHz, 5 GHz", 2)
    assert nets[0].connected and not any(n.connected for n in nets[1:])


def test_group_networks_ignores_empty_connected_bssid():
    nets = wlan.group_networks([_bss("X", 50, -70, bssid=bytes(6))], [bytes(6)])
    assert not nets[0].connected


def test_read_nearby_reads_cache_without_scanning():
    api = FakeWlan([("g", "AX201", True)], conn=(97, 7, 144000, BSSID), entries=NEARBY)
    r = wlan.read_nearby(api, sleep=lambda s: None)
    assert r.error is None and len(r.networks) == 4 and r.networks[0].connected
    assert api.scanned == [] and api.closed


def test_read_nearby_scan_waits_and_can_be_cancelled():
    import threading

    api = FakeWlan([("g", "AX201", False)], entries=NEARBY)
    r = wlan.read_nearby(api, scan=True, wait_s=0.05, sleep=lambda s: None)
    assert api.scanned == ["g"] and len(r.networks) == 4
    cancel = threading.Event()
    cancel.set()
    assert wlan.read_nearby(FakeWlan([("g", "AX201", False)], entries=NEARBY), scan=True, cancel=cancel) is None


def test_read_nearby_failed_scan_still_reads_cache():
    api = FakeWlan([("g", "AX201", False)], entries=NEARBY, scan_error=21)
    r = wlan.read_nearby(api, scan=True, wait_s=0, sleep=lambda s: None)
    assert r.error is None and len(r.networks) == 4


def test_read_nearby_location_denied_is_explained():
    r = wlan.read_nearby(FakeWlan([("g", "AX201", True)], bss_error=wlan.ERROR_ACCESS_DENIED))
    assert r.access_denied and "Lokasi" in r.error and r.networks == []


def test_read_nearby_no_adapter_and_service_stopped():
    assert wlan.read_nearby(FakeWlan([])).has_adapter is False
    r = wlan.read_nearby(FakeWlan(open_error=wlan.ERROR_SERVICE_NOT_ACTIVE))
    assert "WlanSvc" in r.error


def test_read_nearby_never_logs_network_names(caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    wlan.read_nearby(FakeWlan([("g", "AX201", True)], conn=(97, 7, 1, BSSID), entries=NEARBY, scan_error=21),
                     scan=True, wait_s=0, sleep=lambda s: None)
    assert "Kantor" not in caplog.text and "Rumah" not in caplog.text

