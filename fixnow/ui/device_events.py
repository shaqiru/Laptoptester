"""Pemantau colok/cabut perangkat lewat ``WM_DEVICECHANGE`` (design D5, spec port-testing).

``DeviceEventMonitor.start(hwnd)`` mendaftarkan ``RegisterDeviceNotification`` untuk antarmuka USB device dan monitor
pada jendela utama, lalu memasang filter native event di QApplication. Volume (kartu SD, flashdisk) disiarkan
Windows ke semua jendela tingkat atas tanpa pendaftaran. ``stop()`` mencabut semuanya; pemantau hanya aktif selama
sesi uji port berjalan. Parser pesan adalah fungsi murni agar dapat diuji dengan pesan sintetis.
"""
from __future__ import annotations

import ctypes
import logging
import string
from ctypes import wintypes
from dataclasses import dataclass
from typing import List, Optional

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtWidgets import QApplication

log = logging.getLogger("fixnow.ports")

WM_DEVICECHANGE = 0x0219
DBT_DEVICEARRIVAL = 0x8000
DBT_DEVICEREMOVECOMPLETE = 0x8004
DBT_DEVTYP_VOLUME = 0x00000002
DBT_DEVTYP_DEVICEINTERFACE = 0x00000005
DEVICE_NOTIFY_WINDOW_HANDLE = 0x00000000

GUID_DEVINTERFACE_USB_DEVICE = "{A5DCBF10-6530-11D2-901F-00C04FB951ED}"
GUID_DEVINTERFACE_MONITOR = "{E6F07B5F-EE97-4A90-B076-33F57BF4EAA7}"

ARRIVED = "arrived"
REMOVED = "removed"
KIND_USB = "usb"
KIND_MONITOR = "monitor"
KIND_VOLUME = "volume"


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text: str) -> "GUID":
        raw = bytes.fromhex(text.strip("{}").replace("-", ""))
        g = cls()
        g.Data1 = int.from_bytes(raw[0:4], "big")
        g.Data2 = int.from_bytes(raw[4:6], "big")
        g.Data3 = int.from_bytes(raw[6:8], "big")
        for i, b in enumerate(raw[8:16]):
            g.Data4[i] = b
        return g

    def __str__(self) -> str:
        d4 = bytes(self.Data4)
        return "{%08X-%04X-%04X-%s-%s}" % (self.Data1, self.Data2, self.Data3, d4[:2].hex().upper(),
                                           d4[2:].hex().upper())


class DEV_BROADCAST_HDR(ctypes.Structure):
    _fields_ = [("dbch_size", wintypes.DWORD), ("dbch_devicetype", wintypes.DWORD),
                ("dbch_reserved", wintypes.DWORD)]


class DEV_BROADCAST_DEVICEINTERFACE_W(ctypes.Structure):
    _fields_ = [("dbcc_size", wintypes.DWORD), ("dbcc_devicetype", wintypes.DWORD),
                ("dbcc_reserved", wintypes.DWORD), ("dbcc_classguid", GUID), ("dbcc_name", ctypes.c_wchar * 1)]


class DEV_BROADCAST_VOLUME(ctypes.Structure):
    _fields_ = [("dbcv_size", wintypes.DWORD), ("dbcv_devicetype", wintypes.DWORD),
                ("dbcv_reserved", wintypes.DWORD), ("dbcv_unitmask", wintypes.DWORD), ("dbcv_flags", wintypes.WORD)]


@dataclass(frozen=True)
class DeviceChange:
    event: str  # ARRIVED / REMOVED
    kind: str  # KIND_USB / KIND_MONITOR / KIND_VOLUME
    ident: str  # ID instance perangkat (USB\VID_...\SN) atau huruf drive ("E:")


def instance_id_from_symlink(symlink: str) -> str:
    r"""``\\?\USB#VID_0781&PID_5581#4C53#{a5dc...}`` -> ``USB\VID_0781&PID_5581\4C53``."""
    s = symlink
    for prefix in ("\\\\?\\", "\\??\\"):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    if "#{" in s:
        s = s[:s.rindex("#{")]
    return s.replace("#", "\\").upper()


def drives_from_mask(mask: int) -> List[str]:
    return [f"{letter}:" for i, letter in enumerate(string.ascii_uppercase) if mask & (1 << i)]


def parse_device_change(wparam: int, lparam: int) -> List[DeviceChange]:
    """Urai satu ``WM_DEVICECHANGE``. ``lparam`` adalah alamat struktur DEV_BROADCAST_*; 0 berarti tanpa data."""
    if wparam == DBT_DEVICEARRIVAL:
        event = ARRIVED
    elif wparam == DBT_DEVICEREMOVECOMPLETE:
        event = REMOVED
    else:
        return []
    if not lparam:
        return []
    hdr = DEV_BROADCAST_HDR.from_address(lparam)
    if hdr.dbch_devicetype == DBT_DEVTYP_DEVICEINTERFACE:
        dbi = DEV_BROADCAST_DEVICEINTERFACE_W.from_address(lparam)
        guid = str(dbi.dbcc_classguid).upper()
        kind = {GUID_DEVINTERFACE_USB_DEVICE: KIND_USB, GUID_DEVINTERFACE_MONITOR: KIND_MONITOR}.get(guid)
        if kind is None:
            return []
        name = ctypes.wstring_at(lparam + DEV_BROADCAST_DEVICEINTERFACE_W.dbcc_name.offset)
        return [DeviceChange(event, kind, instance_id_from_symlink(name))]
    if hdr.dbch_devicetype == DBT_DEVTYP_VOLUME:
        vol = DEV_BROADCAST_VOLUME.from_address(lparam)
        return [DeviceChange(event, KIND_VOLUME, d) for d in drives_from_mask(vol.dbcv_unitmask)]
    return []


# --- nama perangkat (cfgmgr32, tanpa WMI, tanpa hak admin) ------------------------------------
CR_SUCCESS = 0
CM_DRP_DEVICEDESC = 0x00000001
CM_DRP_FRIENDLYNAME = 0x0000000D


def device_name(instance_id: str) -> str:
    """Nama ramah perangkat dari ID instance; ID itu sendiri bila tidak terbaca."""
    try:
        cfg = ctypes.WinDLL("cfgmgr32.dll")
        devinst = wintypes.DWORD()
        if cfg.CM_Locate_DevNodeW(ctypes.byref(devinst), ctypes.c_wchar_p(instance_id), 0) != CR_SUCCESS:
            return instance_id
        for prop in (CM_DRP_FRIENDLYNAME, CM_DRP_DEVICEDESC):
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.ULONG(ctypes.sizeof(buf))
            rc = cfg.CM_Get_DevNode_Registry_PropertyW(devinst, prop, None, buf, ctypes.byref(size), 0)
            if rc == CR_SUCCESS and buf.value:
                return buf.value
    except OSError:
        log.debug("device_name gagal untuk %s", instance_id, exc_info=True)
    return instance_id


# --- pemantau ----------------------------------------------------------------------------------
class _NativeFilter(QAbstractNativeEventFilter):
    def __init__(self, monitor: "DeviceEventMonitor"):
        super().__init__()
        self._monitor = monitor

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", "windows_generic_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_DEVICECHANGE:
                self._monitor.handle(msg.wParam, msg.lParam)
        return False, 0


class DeviceEventMonitor(QObject):
    """Meneruskan colok/cabut USB, monitor, dan volume sebagai sinyal ``changed(DeviceChange)``."""

    changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._filter: Optional[_NativeFilter] = None
        self._handles: List[int] = []

    @property
    def active(self) -> bool:
        return self._filter is not None

    def handle(self, wparam: int, lparam: int):
        for change in parse_device_change(int(wparam or 0), int(lparam or 0)):
            log.info("Perangkat %s: %s %s", change.event, change.kind, change.ident)
            self.changed.emit(change)

    def start(self, hwnd: int) -> bool:
        if self.active:
            return True
        app = QApplication.instance()
        if app is None:
            return False
        self._filter = _NativeFilter(self)
        app.installNativeEventFilter(self._filter)
        user32 = ctypes.WinDLL("user32.dll", use_last_error=True)
        user32.RegisterDeviceNotificationW.restype = wintypes.HANDLE
        user32.RegisterDeviceNotificationW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        for guid in (GUID_DEVINTERFACE_USB_DEVICE, GUID_DEVINTERFACE_MONITOR):
            flt = DEV_BROADCAST_DEVICEINTERFACE_W()
            flt.dbcc_size = ctypes.sizeof(DEV_BROADCAST_DEVICEINTERFACE_W)
            flt.dbcc_devicetype = DBT_DEVTYP_DEVICEINTERFACE
            flt.dbcc_classguid = GUID.parse(guid)
            h = user32.RegisterDeviceNotificationW(hwnd, ctypes.byref(flt), DEVICE_NOTIFY_WINDOW_HANDLE)
            if h:
                self._handles.append(h)
            else:
                log.warning("RegisterDeviceNotification %s gagal: %s", guid, ctypes.get_last_error())
        return True

    def stop(self):
        if self._filter is not None:
            app = QApplication.instance()
            if app is not None:
                app.removeNativeEventFilter(self._filter)
            self._filter = None
        if self._handles:
            user32 = ctypes.WinDLL("user32.dll")
            user32.UnregisterDeviceNotification.argtypes = [wintypes.HANDLE]
            for h in self._handles:
                user32.UnregisterDeviceNotification(h)
            self._handles = []
