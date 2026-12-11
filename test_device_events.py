"""Pemantau WM_DEVICECHANGE (design D5) dengan pesan sintetis."""
import ctypes

from fixnow.ui import device_events as de

SYMLINK = "\\\\?\\USB#VID_0781&PID_5581#4C530001#{a5dcbf10-6530-11d2-901f-00c04fb951ed}"


def _interface_buffer(guid: str, name: str):
    size = de.DEV_BROADCAST_DEVICEINTERFACE_W.dbcc_name.offset + (len(name) + 1) * 2
    buf = ctypes.create_string_buffer(size)
    dbi = de.DEV_BROADCAST_DEVICEINTERFACE_W.from_buffer(buf)
    dbi.dbcc_size = size
    dbi.dbcc_devicetype = de.DBT_DEVTYP_DEVICEINTERFACE
    dbi.dbcc_classguid = de.GUID.parse(guid)
    ctypes.memmove(ctypes.addressof(buf) + de.DEV_BROADCAST_DEVICEINTERFACE_W.dbcc_name.offset,
                   ctypes.create_unicode_buffer(name), (len(name) + 1) * 2)
    return buf


def _volume_buffer(mask: int):
    vol = de.DEV_BROADCAST_VOLUME()
    vol.dbcv_size = ctypes.sizeof(vol)
    vol.dbcv_devicetype = de.DBT_DEVTYP_VOLUME
    vol.dbcv_unitmask = mask
    return vol


def test_usb_arrival_is_parsed_to_instance_id():
    buf = _interface_buffer(de.GUID_DEVINTERFACE_USB_DEVICE, SYMLINK)
    changes = de.parse_device_change(de.DBT_DEVICEARRIVAL, ctypes.addressof(buf))
    assert changes == [de.DeviceChange(de.ARRIVED, de.KIND_USB, "USB\\VID_0781&PID_5581\\4C530001")]


def test_monitor_removal_is_parsed():
    buf = _interface_buffer(de.GUID_DEVINTERFACE_MONITOR, "\\\\?\\DISPLAY#DEL4123#5&1a&0&UID4352#{e6f07b5f-ee97-4a90-b076-33f57bf4eaa7}")
    [change] = de.parse_device_change(de.DBT_DEVICEREMOVECOMPLETE, ctypes.addressof(buf))
    assert change.event == de.REMOVED and change.kind == de.KIND_MONITOR and change.ident.startswith("DISPLAY\\DEL4123")


def test_volume_arrival_lists_drive_letters():
    vol = _volume_buffer((1 << 4) | (1 << 5))  # E: dan F:
    changes = de.parse_device_change(de.DBT_DEVICEARRIVAL, ctypes.addressof(vol))
    assert [c.ident for c in changes] == ["E:", "F:"] and all(c.kind == de.KIND_VOLUME for c in changes)


def test_unrelated_messages_are_ignored():
    buf = _interface_buffer("{4D36E96C-E325-11CE-BFC1-08002BE10318}", "\\\\?\\HDAUDIO#x#{x}")
    assert de.parse_device_change(de.DBT_DEVICEARRIVAL, ctypes.addressof(buf)) == []
    assert de.parse_device_change(0x0007, 0) == []  # DBT_DEVNODES_CHANGED tanpa data
    assert de.parse_device_change(de.DBT_DEVICEARRIVAL, 0) == []


_REAL_WINDOW_SCRIPT = r"""
import ctypes
from ctypes import wintypes
from PySide6.QtWidgets import QApplication, QWidget
import test_device_events as t
from fixnow.ui import device_events as de

app = QApplication([])
assert app.platformName() == "windows", app.platformName()
w = QWidget()
hwnd = int(w.winId())  # HWND asli tanpa menampilkan jendela
m = de.DeviceEventMonitor()
seen = []
m.changed.connect(seen.append)
assert m.start(hwnd) and len(m._handles) == 2
buf = t._interface_buffer(de.GUID_DEVINTERFACE_USB_DEVICE, t.SYMLINK)
u = ctypes.WinDLL("user32.dll")
u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u.SendMessageW(hwnd, de.WM_DEVICECHANGE, de.DBT_DEVICEARRIVAL, ctypes.addressof(buf))
assert [c.ident for c in seen] == ["USB\\VID_0781&PID_5581\\4C530001"], seen
m.stop()
assert not m.active and m._handles == []
u.SendMessageW(hwnd, de.WM_DEVICECHANGE, de.DBT_DEVICEARRIVAL, ctypes.addressof(buf))
assert len(seen) == 1
print("OK")
"""


def test_monitor_receives_a_real_wm_devicechange_sent_to_a_native_window():
    """Pytest memakai platform offscreen (tanpa HWND), jadi jalur native diuji di proses anak berplatform windows."""
    import os
    import subprocess
    import sys

    root = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, QT_QPA_PLATFORM="windows")
    proc = subprocess.run([sys.executable, "-c", _REAL_WINDOW_SCRIPT], cwd=root, env=env, capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode == 0 and "OK" in proc.stdout, proc.stderr[-1500:]


def test_device_name_falls_back_to_the_id():
    assert de.device_name("USB\\VID_FFFF&PID_FFFF\\TIDAK_ADA") == "USB\\VID_FFFF&PID_FFFF\\TIDAK_ADA"
