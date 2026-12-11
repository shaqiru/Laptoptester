"""Kecepatan koneksi perangkat USB lewat IOCTL hub (design D6, spec port-testing).

Langkah: ID instance perangkat -> devnode (cfgmgr32) -> naik ke hub induk sambil mencatat nomor port (``CM_DRP_ADDRESS``)
-> buka antarmuka hub (``GUID_DEVINTERFACE_USB_HUB``) -> ``IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX`` (Speed:
Low/Full/High/Super) dan ``..._EX_V2`` (bendera SuperSpeed). Semua tanpa hak Administrator. Bila satu langkah gagal,
hasilnya ``UNREADABLE``: port tetap dapat Lulus, hanya kecepatannya yang tidak ditampilkan.
"""
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from dataclasses import dataclass
from typing import Optional

log = logging.getLogger("fixnow.ports")

UNREADABLE = "Kecepatan tidak terbaca"
USB2_ON_USB3_WARNING = "Perangkat USB 3 tersambung di kecepatan USB 2.0: port ini kemungkinan hanya USB 2.0"

# USB_DEVICE_SPEED
SPEED_LOW, SPEED_FULL, SPEED_HIGH, SPEED_SUPER = 0, 1, 2, 3
_SPEED_NAMES = {SPEED_LOW: "USB 1.1 (Low Speed)", SPEED_FULL: "USB 1.1", SPEED_HIGH: "USB 2.0",
                SPEED_SUPER: "USB 3.x"}

# USB_NODE_CONNECTION_INFORMATION_EX_V2_FLAGS
FLAG_OPERATING_SUPERSPEED = 0x1
FLAG_SUPERSPEED_CAPABLE = 0x2
FLAG_OPERATING_SUPERSPEED_PLUS = 0x4
USB_PROTOCOL_300 = 0x4


@dataclass(frozen=True)
class UsbSpeed:
    text: str  # "USB 3.x", "USB 2.0", ... atau UNREADABLE
    warning: str = ""

    @property
    def readable(self) -> bool:
        return self.text != UNREADABLE


def classify(speed: Optional[int], v2_flags: Optional[int]) -> UsbSpeed:
    """Murni: dari ``Speed`` (EX) dan ``Flags`` (EX_V2, None bila IOCTL V2 tidak didukung) ke teks dan peringatan."""
    if v2_flags is not None and v2_flags & FLAG_OPERATING_SUPERSPEED_PLUS:
        return UsbSpeed("USB 3.x (SuperSpeed+)")
    if (v2_flags is not None and v2_flags & FLAG_OPERATING_SUPERSPEED) or speed == SPEED_SUPER:
        return UsbSpeed("USB 3.x")
    name = _SPEED_NAMES.get(speed) if speed is not None else None
    if name is None:
        return UsbSpeed(UNREADABLE)
    warning = USB2_ON_USB3_WARNING if (v2_flags is not None and v2_flags & FLAG_SUPERSPEED_CAPABLE) else ""
    return UsbSpeed(name, warning)


# --- cfgmgr32 ---------------------------------------------------------------------------------
CR_SUCCESS = 0
CM_DRP_ADDRESS = 0x0000001D
GUID_DEVINTERFACE_USB_HUB = "{F18A0E88-C30C-11D0-8815-00A0C906BED8}"


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


def _guid(text: str) -> _GUID:
    raw = bytes.fromhex(text.strip("{}").replace("-", ""))
    g = _GUID(int.from_bytes(raw[0:4], "big"), int.from_bytes(raw[4:6], "big"), int.from_bytes(raw[6:8], "big"))
    for i, b in enumerate(raw[8:16]):
        g.Data4[i] = b
    return g


def _cfg():
    return ctypes.WinDLL("cfgmgr32.dll")


def _locate(instance_id: str) -> Optional[int]:
    devinst = wintypes.DWORD()
    if _cfg().CM_Locate_DevNodeW(ctypes.byref(devinst), ctypes.c_wchar_p(instance_id), 0) != CR_SUCCESS:
        return None
    return devinst.value


def _parent(devinst: int) -> Optional[int]:
    parent = wintypes.DWORD()
    if _cfg().CM_Get_Parent(ctypes.byref(parent), wintypes.DWORD(devinst), 0) != CR_SUCCESS:
        return None
    return parent.value


def _instance_id(devinst: int) -> Optional[str]:
    buf = ctypes.create_unicode_buffer(512)
    if _cfg().CM_Get_Device_IDW(wintypes.DWORD(devinst), buf, len(buf), 0) != CR_SUCCESS:
        return None
    return buf.value


def _address(devinst: int) -> Optional[int]:
    value = wintypes.DWORD()
    size = wintypes.ULONG(ctypes.sizeof(value))
    rc = _cfg().CM_Get_DevNode_Registry_PropertyW(wintypes.DWORD(devinst), CM_DRP_ADDRESS, None,
                                                   ctypes.byref(value), ctypes.byref(size), 0)
    return value.value if rc == CR_SUCCESS else None


def _hub_interface_path(hub_instance_id: str) -> Optional[str]:
    cfg = _cfg()
    guid = _guid(GUID_DEVINTERFACE_USB_HUB)
    size = wintypes.ULONG()
    if cfg.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid),
                                              ctypes.c_wchar_p(hub_instance_id), 0) != CR_SUCCESS or size.value <= 1:
        return None
    buf = ctypes.create_unicode_buffer(size.value)
    if cfg.CM_Get_Device_Interface_ListW(ctypes.byref(guid), ctypes.c_wchar_p(hub_instance_id), buf, size.value,
                                         0) != CR_SUCCESS:
        return None
    return buf.value or None


# --- IOCTL hub ---------------------------------------------------------------------------------
def _ctl_code(function: int) -> int:
    FILE_DEVICE_USB, METHOD_BUFFERED, FILE_ANY_ACCESS = 0x22, 0, 0
    return (FILE_DEVICE_USB << 16) | (FILE_ANY_ACCESS << 14) | (function << 2) | METHOD_BUFFERED


IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX = _ctl_code(274)
IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX_V2 = _ctl_code(279)


class USB_DEVICE_DESCRIPTOR(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("bLength", ctypes.c_ubyte), ("bDescriptorType", ctypes.c_ubyte), ("bcdUSB", wintypes.USHORT),
                ("bDeviceClass", ctypes.c_ubyte), ("bDeviceSubClass", ctypes.c_ubyte),
                ("bDeviceProtocol", ctypes.c_ubyte), ("bMaxPacketSize0", ctypes.c_ubyte),
                ("idVendor", wintypes.USHORT), ("idProduct", wintypes.USHORT), ("bcdDevice", wintypes.USHORT),
                ("iManufacturer", ctypes.c_ubyte), ("iProduct", ctypes.c_ubyte), ("iSerialNumber", ctypes.c_ubyte),
                ("bNumConfigurations", ctypes.c_ubyte)]


class USB_NODE_CONNECTION_INFORMATION_EX(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("ConnectionIndex", wintypes.ULONG), ("DeviceDescriptor", USB_DEVICE_DESCRIPTOR),
                ("CurrentConfigurationValue", ctypes.c_ubyte), ("Speed", ctypes.c_ubyte),
                ("DeviceIsHub", ctypes.c_ubyte), ("DeviceAddress", wintypes.USHORT),
                ("NumberOfOpenPipes", wintypes.ULONG), ("ConnectionStatus", wintypes.ULONG),
                ("PipeList", ctypes.c_ubyte * (32 * 16))]  # ruang untuk daftar pipe agar IOCTL tidak gagal


class USB_NODE_CONNECTION_INFORMATION_EX_V2(ctypes.Structure):
    _fields_ = [("ConnectionIndex", wintypes.ULONG), ("Length", wintypes.ULONG),
                ("SupportedUsbProtocols", wintypes.ULONG), ("Flags", wintypes.ULONG)]


GENERIC_WRITE = 0x40000000
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value


def _query_hub(hub_path: str, port: int) -> tuple[Optional[int], Optional[int]]:
    k32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE]
    k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k32.CreateFileW(hub_path, GENERIC_WRITE, FILE_SHARE_WRITE, None, OPEN_EXISTING, 0, None)
    if not handle or handle == INVALID_HANDLE_VALUE:
        log.debug("Hub %s tidak dapat dibuka: %s", hub_path, ctypes.get_last_error())
        return None, None
    try:
        returned = wintypes.DWORD()
        info = USB_NODE_CONNECTION_INFORMATION_EX(ConnectionIndex=port)
        speed = None
        if k32.DeviceIoControl(handle, IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX, ctypes.byref(info),
                               ctypes.sizeof(info), ctypes.byref(info), ctypes.sizeof(info), ctypes.byref(returned),
                               None):
            speed = int(info.Speed)
        v2 = USB_NODE_CONNECTION_INFORMATION_EX_V2(ConnectionIndex=port,
                                                   Length=ctypes.sizeof(USB_NODE_CONNECTION_INFORMATION_EX_V2),
                                                   SupportedUsbProtocols=USB_PROTOCOL_300)
        flags = None
        if k32.DeviceIoControl(handle, IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX_V2, ctypes.byref(v2),
                               ctypes.sizeof(v2), ctypes.byref(v2), ctypes.sizeof(v2), ctypes.byref(returned), None):
            flags = int(v2.Flags)
        return speed, flags
    finally:
        k32.CloseHandle(handle)


def read_usb_speed(instance_id: str, max_levels: int = 4) -> UsbSpeed:
    """Kecepatan perangkat USB ``instance_id``. Tidak pernah melempar; kegagalan menjadi ``UNREADABLE``."""
    try:
        child = _locate(instance_id)
        for _ in range(max_levels):
            if child is None:
                break
            parent = _parent(child)
            if parent is None:
                break
            parent_id = _instance_id(parent)
            hub_path = _hub_interface_path(parent_id) if parent_id else None
            if hub_path:
                port = _address(child)
                if not port:
                    break
                speed, flags = _query_hub(hub_path, port)
                return classify(speed, flags)
            child = parent  # antarmuka perangkat komposit (MI_xx): naik satu tingkat lagi
    except OSError:
        log.debug("read_usb_speed gagal untuk %s", instance_id, exc_info=True)
    return UsbSpeed(UNREADABLE)
