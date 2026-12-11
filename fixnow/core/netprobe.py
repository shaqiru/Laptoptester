"""Pengukuran uji koneksi (spec network-connectivity): ICMP lewat iphlpapi, gateway, dan DNS.

Semua fungsi menerima ``cancel`` (threading.Event) dan berhenti di antara probe; satu probe paling lama
``PROBE_TIMEOUT_MS``, jadi pembatalan selesai dalam waktu sekitar satu detik. Tidak ada proses eksternal
(``ping.exe``/``netsh``) karena keluarannya terlokalisasi dan sulit dihentikan dengan rapi.
"""
from __future__ import annotations

import ctypes
import logging
import socket
import threading
from ctypes import wintypes
from typing import Callable, List, Optional

from fixnow.core import network as net

log = logging.getLogger("fixnow.network")

IP_SUCCESS = 0
_PAYLOAD = b"FixNowDiagnostic" * 2  # 32 byte, sama dengan ping.exe


class Cancelled(Exception):
    """Uji koneksi dihentikan (pindah tab atau aplikasi ditutup)."""


def _check(cancel: Optional[threading.Event]):
    if cancel is not None and cancel.is_set():
        raise Cancelled()


def _ip_to_ulong(ip: str) -> int:
    # IPAddr disimpan dalam urutan jaringan; byte inet_aton dibaca apa adanya ke memori ULONG.
    return int.from_bytes(socket.inet_aton(ip), "little")


def _ulong_to_ip(value: int) -> str:
    return socket.inet_ntoa(int(value).to_bytes(4, "little"))


# --- ICMP ------------------------------------------------------------------------------------
class IP_OPTION_INFORMATION(ctypes.Structure):
    _fields_ = [("Ttl", ctypes.c_ubyte), ("Tos", ctypes.c_ubyte), ("Flags", ctypes.c_ubyte),
                ("OptionsSize", ctypes.c_ubyte), ("OptionsData", ctypes.c_void_p)]


class ICMP_ECHO_REPLY(ctypes.Structure):
    _fields_ = [("Address", wintypes.ULONG), ("Status", wintypes.ULONG), ("RoundTripTime", wintypes.ULONG),
                ("DataSize", wintypes.USHORT), ("Reserved", wintypes.USHORT), ("Data", ctypes.c_void_p),
                ("Options", IP_OPTION_INFORMATION)]


class IcmpPinger:
    """Satu handle ICMP; ``ping`` mengembalikan RTT (ms) atau None bila tidak ada balasan."""

    def __init__(self):
        self._dll = ctypes.WinDLL("iphlpapi.dll", use_last_error=True)
        self._dll.IcmpCreateFile.restype = wintypes.HANDLE
        self._dll.IcmpSendEcho.argtypes = [wintypes.HANDLE, wintypes.ULONG, ctypes.c_void_p, wintypes.WORD,
                                           ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
        self._dll.IcmpSendEcho.restype = wintypes.DWORD
        self._dll.IcmpCloseHandle.argtypes = [wintypes.HANDLE]
        self._handle = self._dll.IcmpCreateFile()
        if not self._handle or self._handle == wintypes.HANDLE(-1).value:
            raise OSError(ctypes.get_last_error(), "IcmpCreateFile")
        self._request = ctypes.create_string_buffer(_PAYLOAD, len(_PAYLOAD))
        self._reply_size = ctypes.sizeof(ICMP_ECHO_REPLY) + len(_PAYLOAD) + 8
        self._reply = ctypes.create_string_buffer(self._reply_size)

    def ping(self, ip: str, timeout_ms: int = net.PROBE_TIMEOUT_MS) -> Optional[float]:
        n = self._dll.IcmpSendEcho(self._handle, _ip_to_ulong(ip), self._request, len(_PAYLOAD), None,
                                   self._reply, self._reply_size, timeout_ms)
        if n == 0:
            return None
        reply = ICMP_ECHO_REPLY.from_buffer(self._reply)
        if reply.Status != IP_SUCCESS:
            return None
        return float(reply.RoundTripTime)

    def close(self):
        if self._handle:
            self._dll.IcmpCloseHandle(self._handle)
            self._handle = None


def probe(pinger, ip: str, label: str, count: int = net.PROBES_PER_TARGET,
          cancel: Optional[threading.Event] = None, interval_s: float = net.PROBE_INTERVAL_S) -> net.ProbeStats:
    rtts: List[float] = []
    for i in range(count):
        _check(cancel)
        rtt = pinger.ping(ip)
        if rtt is not None:
            rtts.append(rtt)
        if i < count - 1:
            if cancel is not None:
                if cancel.wait(interval_s):
                    raise Cancelled()
            elif interval_s:
                threading.Event().wait(interval_s)
    return net.ProbeStats(label, count, tuple(rtts))


# --- gateway ---------------------------------------------------------------------------------
class MIB_IPFORWARDROW(ctypes.Structure):
    _fields_ = [(name, wintypes.DWORD) for name in (
        "dwForwardDest", "dwForwardMask", "dwForwardPolicy", "dwForwardNextHop", "dwForwardIfIndex",
        "dwForwardType", "dwForwardProto", "dwForwardAge", "dwForwardNextHopAS", "dwForwardMetric1",
        "dwForwardMetric2", "dwForwardMetric3", "dwForwardMetric4", "dwForwardMetric5")]


def _gateway_from_route(dest: str = "1.1.1.1") -> Optional[str]:
    row = MIB_IPFORWARDROW()
    rc = ctypes.WinDLL("iphlpapi.dll").GetBestRoute(_ip_to_ulong(dest), 0, ctypes.byref(row))
    if rc != 0 or not row.dwForwardNextHop:
        return None
    return _ulong_to_ip(row.dwForwardNextHop)


def _gateway_from_wmi() -> Optional[str]:
    from fixnow.sensors import wmi_pool

    c = wmi_pool.connection()
    for cfg in c.Win32_NetworkAdapterConfiguration(["DefaultIPGateway"], IPEnabled=True):
        for gw in getattr(cfg, "DefaultIPGateway", None) or ():
            if gw and ":" not in gw and gw != "0.0.0.0":
                return gw
    return None


def find_gateway() -> Optional[str]:
    """Alamat IPv4 gateway untuk menuju internet, atau None bila tidak ada rute keluar."""
    try:
        gw = _gateway_from_route()
        if gw:
            return gw
    except OSError:
        log.debug("GetBestRoute gagal", exc_info=True)
    try:
        return _gateway_from_wmi()
    except Exception:  # noqa: BLE001
        log.debug("Gateway dari WMI gagal", exc_info=True)
        return None


# --- DNS -------------------------------------------------------------------------------------
def check_dns(host: str = net.DNS_TEST_HOST, timeout_s: float = net.DNS_TIMEOUT_S,
              cancel: Optional[threading.Event] = None, resolver: Callable = socket.getaddrinfo) -> bool:
    """True bila ``host`` dapat diresolusi dalam ``timeout_s``. getaddrinfo tidak dapat dibatalkan, jadi dijalankan
    di thread daemon dan ditinggal bila waktu habis atau uji dibatalkan."""
    done = threading.Event()
    outcome = {"ok": False}

    def _resolve():
        try:
            outcome["ok"] = bool(resolver(host, 80, socket.AF_INET, socket.SOCK_STREAM))
        except OSError:
            outcome["ok"] = False
        finally:
            done.set()

    threading.Thread(target=_resolve, name="fixnow-dns-check", daemon=True).start()
    waited = 0.0
    while waited < timeout_s:
        _check(cancel)
        if done.wait(0.1):
            return outcome["ok"]
        waited += 0.1
    return False


# --- uji lengkap -----------------------------------------------------------------------------
def run_connection_test(cancel: Optional[threading.Event] = None,
                        progress: Optional[Callable[[str, int], None]] = None,
                        pinger_factory: Callable = IcmpPinger,
                        gateway_finder: Callable[[], Optional[str]] = find_gateway,
                        dns_checker: Callable = check_dns,
                        interval_s: float = net.PROBE_INTERVAL_S) -> net.ConnectionResult:
    """Ping gateway dan dua tujuan internet, lalu cek DNS. ``progress(teks, persen)`` dipanggil dari thread ini."""
    def _report(text: str, pct: int):
        if progress is not None:
            progress(text, pct)

    _report("Mencari router...", 0)
    gateway_ip = gateway_finder()
    _check(cancel)
    targets = ([(gateway_ip, net.GATEWAY_LABEL)] if gateway_ip else []) + list(net.INTERNET_TARGETS)
    steps = len(targets) + 1
    pinger = pinger_factory()
    try:
        results = []
        for i, (ip, label) in enumerate(targets):
            _report(f"Menguji {label}...", int(100 * i / steps))
            results.append(probe(pinger, ip, label, cancel=cancel, interval_s=interval_s))
    finally:
        pinger.close()
    _report("Memeriksa DNS...", int(100 * len(targets) / steps))
    dns_ok = dns_checker(cancel=cancel)
    _report("Selesai", 100)
    gateway = results[0] if gateway_ip else None
    internet = results[1:] if gateway_ip else results
    return net.ConnectionResult(gateway, internet, dns_ok)
