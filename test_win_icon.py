"""Uji pengaturan ikon class jendela & taskbar Windows (`fixnow.ui.win_icon`)."""
import os
import subprocess
import sys
import unittest
from unittest import mock

from PySide6.QtWidgets import QMainWindow

from fixnow.__version__ import APP_ID
from fixnow.core.paths import resource_path
from fixnow.ui import win_icon


class TestWinIcon(unittest.TestCase):
    def test_app_user_model_id_follows_edition(self):
        with mock.patch.object(win_icon, "EDITION") as ed:
            ed.is_teknisi = False
            self.assertEqual(win_icon.app_user_model_id(), APP_ID)
            ed.is_teknisi = True
            self.assertEqual(win_icon.app_user_model_id(), f"{APP_ID}.teknisi")

    def test_offscreen_platform_returns_false_safely(self):
        win = QMainWindow()
        try:
            self.assertFalse(win_icon.apply_window_taskbar_icon(win, resource_path("app_icon.ico")))
        finally:
            win.close()

    @unittest.skipUnless(sys.platform == "win32", "Khusus Windows")
    def test_load_hicon_decodes_ico_sizes(self):
        ico = resource_path("app_icon.ico")
        h16 = win_icon._load_hicon(ico, 16, 16)
        h32 = win_icon._load_hicon(ico, 32, 32)
        self.assertTrue(h16)
        self.assertTrue(h32)

    @unittest.skipUnless(sys.platform == "win32", "Khusus Windows")
    def test_windows_qpa_sets_class_icon_wm_icon_and_aumid(self):
        script = """
import ctypes
from ctypes import wintypes
from PySide6.QtWidgets import QApplication, QMainWindow
from fixnow.core.paths import resource_path
from fixnow.ui.win_icon import apply_process_app_id, apply_window_taskbar_icon, app_user_model_id

apply_process_app_id()
app = QApplication([])
win = QMainWindow()
ok = apply_window_taskbar_icon(win, resource_path("app_icon.ico"))
assert ok, "apply_window_taskbar_icon returned False"

hwnd = int(win.winId())
user32 = ctypes.windll.user32
user32.GetClassLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetClassLongPtrW.restype = ctypes.c_void_p
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = ctypes.c_ssize_t

cls_big = user32.GetClassLongPtrW(hwnd, -14)
cls_sm = user32.GetClassLongPtrW(hwnd, -34)
wm_big = user32.SendMessageW(hwnd, 0x007F, 1, 0)
wm_sm = user32.SendMessageW(hwnd, 0x007F, 0, 0)
assert cls_big and cls_big == wm_big, (cls_big, wm_big)
assert cls_sm and cls_sm == wm_sm, (cls_sm, wm_sm)

import win32gui, win32ui
info = win32gui.GetIconInfo(cls_big)
bits = win32ui.CreateBitmapFromHandle(info[4]).GetBitmapBits(True)
blue_px = sum(1 for i in range(0, len(bits), 4) if bits[i + 3] > 128 and bits[i] > 180 and bits[i + 2] < 80)
win32gui.DeleteObject(info[3])
win32gui.DeleteObject(info[4])
assert blue_px > 0, f"expected FixNow blue pixels, got {blue_px}"

from win32com.propsys import propsys, pscon
ps = propsys.SHGetPropertyStoreForWindow(hwnd, propsys.IID_IPropertyStore)
assert ps.GetValue(pscon.PKEY_AppUserModel_ID).GetValue() == app_user_model_id()
assert ps.GetValue(pscon.PKEY_AppUserModel_RelaunchIconResource).GetValue()
win.close()
"""
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "windows"
        proc = subprocess.run(
            [sys.executable, "-c", script],
            env=env,
            cwd=os.path.dirname(os.path.abspath(__file__)),
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, f"stdout={proc.stdout}\nstderr={proc.stderr}")


if __name__ == "__main__":
    unittest.main()
