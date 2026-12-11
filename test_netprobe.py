"""Probe uji koneksi (spec network-connectivity): pembatalan, gateway kosong, DNS berbatas waktu, ping loopback."""
import threading
import time

import pytest

from fixnow.core import netprobe as p
from fixnow.core import network as net


class SlowPinger:
    """Setiap ping makan waktu penuh batas waktu (1 detik) tanpa balasan, seperti tujuan yang mati."""

    def __init__(self, delay=1.0, rtt=None):
        self.delay, self.rtt, self.closed, self.calls = delay, rtt, False, []

    def ping(self, ip, timeout_ms=net.PROBE_TIMEOUT_MS):
        self.calls.append(ip)
        time.sleep(self.delay)
        return self.rtt

    def close(self):
        self.closed = True


def test_probe_to_loopback_succeeds():
    pinger = p.IcmpPinger()
    try:
        stats = p.probe(pinger, "127.0.0.1", "loopback", count=3, interval_s=0)
    finally:
        pinger.close()
    assert stats.received == 3 and stats.loss_pct == 0.0


def test_cancel_during_slow_probes_stops_within_1_5_seconds():
    pinger = SlowPinger(delay=1.0)
    cancel = threading.Event()
    threading.Timer(0.3, cancel.set).start()
    started = time.monotonic()
    with pytest.raises(p.Cancelled):
        p.run_connection_test(cancel=cancel, pinger_factory=lambda: pinger, gateway_finder=lambda: "192.0.2.1",
                              dns_checker=lambda cancel: True)
    assert time.monotonic() - started < 1.5
    assert pinger.closed


def test_no_gateway_tests_only_internet_targets():
    pinger = SlowPinger(delay=0, rtt=5.0)
    steps = []
    r = p.run_connection_test(progress=lambda text, pct: steps.append(pct), pinger_factory=lambda: pinger,
                              gateway_finder=lambda: None, dns_checker=lambda cancel: True, interval_s=0)
    assert r.gateway is None and len(r.internet) == 2
    assert set(pinger.calls) == {ip for ip, _ in net.INTERNET_TARGETS}
    assert r.verdict().code == net.NORMAL
    assert steps[0] == 0 and steps[-1] == 100 and steps == sorted(steps)


def test_gateway_is_probed_first_with_its_label():
    pinger = SlowPinger(delay=0, rtt=2.0)
    r = p.run_connection_test(pinger_factory=lambda: pinger, gateway_finder=lambda: "192.0.2.1",
                              dns_checker=lambda cancel: False, interval_s=0)
    assert pinger.calls[0] == "192.0.2.1" and r.gateway.label == net.GATEWAY_LABEL
    assert r.verdict().code == net.DNS_PROBLEM


def test_dns_check_gives_up_after_timeout():
    def hang(*args):
        time.sleep(5)

    started = time.monotonic()
    assert p.check_dns(timeout_s=0.5, resolver=hang) is False
    assert time.monotonic() - started < 1.0


def test_dns_check_can_be_cancelled():
    cancel = threading.Event()
    threading.Timer(0.2, cancel.set).start()
    with pytest.raises(p.Cancelled):
        p.check_dns(timeout_s=3, cancel=cancel, resolver=lambda *a: time.sleep(5))


def test_dns_failure_and_success():
    def fail(*args):
        raise OSError("no such host")

    assert p.check_dns(resolver=fail) is False
    assert p.check_dns(resolver=lambda *a: [("addr",)]) is True


def test_ip_conversion_roundtrip():
    assert p._ulong_to_ip(p._ip_to_ulong("192.168.101.1")) == "192.168.101.1"
