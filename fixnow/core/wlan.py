"""Pembaca status Wi-Fi lewat WLAN API Windows (wlanapi.dll, ctypes).

Hanya membaca: kualitas sinyal, pita (dari frekuensi tengah kanal BSS yang sedang dipakai), standar Wi-Fi, dan
kecepatan terima. SSID dan BSSID tidak pernah disimpan di hasil; BSSID hanya dipakai sesaat untuk mencocokkan entri
BSS. Bila layanan WLAN (WlanSvc) mati atau tidak ada adapter Wi-Fi, hasilnya menjelaskan hal itu tanpa melempar.
"""
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from dataclasses import dataclass
from typing import List, Optional

from fixnow.core.network import band_from_khz, phy_name

log = logging.getLogger("fixnow.network")

ERROR_SUCCESS = 0
ERROR_SERVICE_NOT_ACTIVE = 1062
WLAN_STATE_CONNECTED = 1
OPCODE_CURRENT_CONNECTION = 7
DOT11_BSS_TYPE_ANY = 3


@dataclass(frozen=True)
class WifiInfo:
    """Satu adapter Wi-Fi. ``signal_pct`` None bila tidak terhubung atau tidak terbaca."""

    description: str
    connected: bool
    signal_pct: Optional[int] = None
    band: Optional[str] = None
    standard: Optional[str] = None
    rx_mbps: Optional[int] = None


@dataclass(frozen=True)
class WifiReading:
    interfaces: List[WifiInfo]
    error: Optional[str] = None  # alasan bila WLAN API tidak dapat dibaca sama sekali

    @property
    def connected(self) -> Optional[WifiInfo]:
        return next((i for i in self.interfaces if i.connected), None)


# --- struktur WLAN API ------------------------------------------------------------------------
class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class WLAN_INTERFACE_INFO(ctypes.Structure):
    _fields_ = [("InterfaceGuid", GUID), ("strInterfaceDescription", ctypes.c_wchar * 256),
                ("isState", wintypes.DWORD)]


class WLAN_INTERFACE_INFO_LIST(ctypes.Structure):
    _fields_ = [("dwNumberOfItems", wintypes.DWORD), ("dwIndex", wintypes.DWORD),
                ("InterfaceInfo", WLAN_INTERFACE_INFO * 1)]


class DOT11_SSID(ctypes.Structure):
    _fields_ = [("uSSIDLength", wintypes.ULONG), ("ucSSID", ctypes.c_ubyte * 32)]


class WLAN_ASSOCIATION_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("dot11Ssid", DOT11_SSID), ("dot11BssType", wintypes.DWORD), ("dot11Bssid", ctypes.c_ubyte * 6),
                ("dot11PhyType", wintypes.DWORD), ("uDot11PhyIndex", wintypes.ULONG),
                ("wlanSignalQuality", wintypes.ULONG), ("ulRxRate", wintypes.ULONG), ("ulTxRate", wintypes.ULONG)]


class WLAN_SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("bSecurityEnabled", wintypes.BOOL), ("bOneXEnabled", wintypes.BOOL),
                ("dot11AuthAlgorithm", wintypes.DWORD), ("dot11CipherAlgorithm", wintypes.DWORD)]


class WLAN_CONNECTION_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("isState", wintypes.DWORD), ("wlanConnectionMode", wintypes.DWORD),
                ("strProfileName", ctypes.c_wchar * 256), ("wlanAssociationAttributes", WLAN_ASSOCIATION_ATTRIBUTES),
                ("wlanSecurityAttributes", WLAN_SECURITY_ATTRIBUTES)]


class WLAN_RATE_SET(ctypes.Structure):
    _fields_ = [("uRateSetLength", wintypes.ULONG), ("usRateSet", wintypes.USHORT * 126)]


class WLAN_BSS_ENTRY(ctypes.Structure):
    _fields_ = [("dot11Ssid", DOT11_SSID), ("uPhyId", wintypes.ULONG), ("dot11Bssid", ctypes.c_ubyte * 6),
                ("dot11BssType", wintypes.DWORD), ("dot11BssPhyType", wintypes.DWORD), ("lRssi", wintypes.LONG),
                ("uLinkQuality", wintypes.ULONG), ("bInRegDomain", wintypes.BOOLEAN),
                ("usBeaconPeriod", wintypes.USHORT), ("ullTimestamp", ctypes.c_ulonglong),
                ("ullHostTimestamp", ctypes.c_ulonglong), ("usCapabilityInformation", wintypes.USHORT),
                ("ulChCenterFrequency", wintypes.ULONG), ("wlanRateSet", WLAN_RATE_SET),
                ("ulIeOffset", wintypes.ULONG), ("ulIeSize", wintypes.ULONG)]


class WLAN_BSS_LIST(ctypes.Structure):
    _fields_ = [("dwTotalSize", wintypes.DWORD), ("dwNumberOfItems", wintypes.DWORD),
                ("wlanBssEntries", WLAN_BSS_ENTRY * 1)]


class WlanError(OSError):
    pass


class WlanApi:
    """Pembungkus tipis wlanapi.dll. Antarmuka yang sama dipalsukan di uji."""

    def __init__(self):
        self._dll = ctypes.WinDLL("wlanapi.dll")
        self._handle = wintypes.HANDLE()

    def open(self):
        negotiated = wintypes.DWORD()
        rc = self._dll.WlanOpenHandle(2, None, ctypes.byref(negotiated), ctypes.byref(self._handle))
        if rc != ERROR_SUCCESS:
            raise WlanError(rc, "WlanOpenHandle")

    def close(self):
        if self._handle:
            self._dll.WlanCloseHandle(self._handle, None)
            self._handle = wintypes.HANDLE()

    def interfaces(self):
        """[(guid, deskripsi, connected)]"""
        ptr = ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)()
        rc = self._dll.WlanEnumInterfaces(self._handle, None, ctypes.byref(ptr))
        if rc != ERROR_SUCCESS:
            raise WlanError(rc, "WlanEnumInterfaces")
        try:
            n = ptr.contents.dwNumberOfItems
            items = ctypes.cast(ctypes.addressof(ptr.contents.InterfaceInfo),
                                ctypes.POINTER(WLAN_INTERFACE_INFO * n)).contents if n else []
            out = []
            for it in items:
                guid = GUID()
                ctypes.pointer(guid)[0] = it.InterfaceGuid
                out.append((guid, it.strInterfaceDescription, it.isState == WLAN_STATE_CONNECTED))
            return out
        finally:
            self._dll.WlanFreeMemory(ptr)

    def connection(self, guid):
        """(signal_pct, phy_type, rx_kbps, bssid_bytes) untuk koneksi aktif, atau None."""
        size = wintypes.DWORD()
        data = ctypes.c_void_p()
        rc = self._dll.WlanQueryInterface(self._handle, ctypes.byref(guid), OPCODE_CURRENT_CONNECTION, None,
                                          ctypes.byref(size), ctypes.byref(data), None)
        if rc != ERROR_SUCCESS:
            log.debug("WlanQueryInterface rc=%s", rc)
            return None
        try:
            attrs = ctypes.cast(data, ctypes.POINTER(WLAN_CONNECTION_ATTRIBUTES)).contents
            a = attrs.wlanAssociationAttributes
            return int(a.wlanSignalQuality), int(a.dot11PhyType), int(a.ulRxRate), bytes(a.dot11Bssid)
        finally:
            self._dll.WlanFreeMemory(data)

    def bss_center_khz(self, guid, bssid: bytes) -> Optional[int]:
        """Frekuensi tengah kanal BSS dengan BSSID ``bssid`` dari cache pindaian terakhir Windows."""
        ptr = ctypes.POINTER(WLAN_BSS_LIST)()
        rc = self._dll.WlanGetNetworkBssList(self._handle, ctypes.byref(guid), None, DOT11_BSS_TYPE_ANY, False,
                                             None, ctypes.byref(ptr))
        if rc != ERROR_SUCCESS:
            log.debug("WlanGetNetworkBssList rc=%s", rc)
            return None
        try:
            n = ptr.contents.dwNumberOfItems
            if not n:
                return None
            entries = ctypes.cast(ctypes.addressof(ptr.contents.wlanBssEntries),
                                  ctypes.POINTER(WLAN_BSS_ENTRY * n)).contents
            for e in entries:
                if bytes(e.dot11Bssid) == bssid:
                    return int(e.ulChCenterFrequency)
            return None
        finally:
            self._dll.WlanFreeMemory(ptr)


def read_wifi(api=None) -> WifiReading:
    """Baca semua adapter Wi-Fi. Tidak pernah melempar; kegagalan dijelaskan di ``error``."""
    try:
        api = api or WlanApi()
        api.open()
    except WlanError as exc:
        if exc.args and exc.args[0] == ERROR_SERVICE_NOT_ACTIVE:
            return WifiReading([], "Layanan WLAN Windows (WlanSvc) tidak berjalan")
        return WifiReading([], f"WLAN API gagal dibuka (kode {exc.args[0] if exc.args else '?'})")
    except OSError as exc:
        return WifiReading([], f"WLAN API tidak tersedia: {exc}")
    try:
        out = []
        for guid, desc, connected in api.interfaces():
            if not connected:
                out.append(WifiInfo(desc, False))
                continue
            conn = api.connection(guid)
            if conn is None:
                out.append(WifiInfo(desc, True))
                continue
            signal, phy, rx_kbps, bssid = conn
            band = None
            if any(bssid):  # BSSID kosong bila Windows menyembunyikannya (izin lokasi): pita tidak dicari
                band = band_from_khz(api.bss_center_khz(guid, bssid))
            out.append(WifiInfo(desc, True, max(0, min(100, signal)), band, phy_name(phy),
                                rx_kbps // 1000 if rx_kbps else None))
        return WifiReading(out)
    except WlanError as exc:
        return WifiReading([], f"WLAN API gagal dibaca (kode {exc.args[0] if exc.args else '?'})")
    finally:
        try:
            api.close()
        except Exception:  # noqa: BLE001
            log.debug("WlanCloseHandle gagal", exc_info=True)
