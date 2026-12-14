"""Pengaturan ikon native Windows (class icon, WM_SETICON, dan properti AppUserModel taskbar).

Qt6 mendaftarkan kelas jendela (`Qt6...QWindowOwnDCIcon`) dengan mencari resource string ``"IDI_ICON1"``,
sedangkan PyInstaller menyematkan ikon `.exe` pada ID integer ``1``. Tanpa override `GCLP_HICON` dan
properti `PKEY_AppUserModel_RelaunchIconResource`, Windows Taskbar dapat jatuh ke ikon generik
`IDI_APPLICATION` saat `SetCurrentProcessExplicitAppUserModelID` aktif.
"""
from __future__ import annotations

import ctypes
import logging
import os
import sys
from ctypes import wintypes

from PySide6.QtWidgets import QApplication, QWidget

from fixnow.__version__ import APP_ID
from fixnow.edition import CURRENT as EDITION

log = logging.getLogger("fixnow.ui")

_IMAGE_ICON = 1
_LR_LOADFROMFILE = 0x00000010
_LR_DEFAULTSIZE = 0x00000040
_SM_CXICON = 11
_SM_CYICON = 12
_SM_CXSMICON = 49
_SM_CYSMICON = 50
_GCLP_HICON = -14
_GCLP_HICONSM = -34
_WM_SETICON = 0x0080
_ICON_SMALL = 0
_ICON_BIG = 1
_VT_LPWSTR = 31

_HICON_CACHE: dict[tuple[str, int, int], int] = {}


def app_user_model_id() -> str:
    """AppUserModelID Windows sesuai edisi (Publik vs Teknisi)."""
    return APP_ID if not EDITION.is_teknisi else f"{APP_ID}.teknisi"


def apply_process_app_id() -> bool:
    """Tetapkan AppUserModelID proses agar Taskbar tidak mengelompokkan ke host Python."""
    if sys.platform != "win32":
        return False
    try:
        hr = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_user_model_id())
        return hr == 0
    except (OSError, AttributeError):
        log.debug("SetCurrentProcessExplicitAppUserModelID gagal", exc_info=True)
        return False


def _load_hicon(ico_path: str, width: int, height: int) -> int:
    """Muat HICON dari berkas `.ico` (atau resource ID 1 pada executable beku) dan cache hasilnya."""
    key = (os.path.abspath(ico_path) if ico_path else "", width, height)
    cached = _HICON_CACHE.get(key)
    if cached:
        return cached

    user32 = ctypes.windll.user32
    user32.LoadImageW.argtypes = [
        wintypes.HINSTANCE,
        wintypes.LPCWSTR,
        wintypes.UINT,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.LoadImageW.restype = wintypes.HANDLE

    handle = 0
    if ico_path and os.path.exists(ico_path):
        handle = user32.LoadImageW(None, ico_path, _IMAGE_ICON, width, height, _LR_LOADFROMFILE) or 0

    if not handle and getattr(sys, "frozen", False):
        kernel32 = ctypes.windll.kernel32
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        hmod = kernel32.GetModuleHandleW(None)
        if hmod:
            handle = user32.LoadImageW(hmod, ctypes.cast(1, wintypes.LPCWSTR), _IMAGE_ICON, width, height, _LR_DEFAULTSIZE) or 0

    if handle:
        _HICON_CACHE[key] = int(handle)
    return int(handle)


def _set_window_aumid_properties(hwnd: int, app_id: str, icon_resource: str) -> bool:
    """Pasang PKEY_AppUserModel_ID & RelaunchIconResource pada jendela agar Taskbar punya fallback ikon."""
    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class _PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]

    class _PROPVARIANT(ctypes.Structure):
        _fields_ = [
            ("vt", wintypes.USHORT),
            ("wReserved1", wintypes.WORD),
            ("wReserved2", wintypes.WORD),
            ("wReserved3", wintypes.WORD),
            ("pwszVal", wintypes.LPWSTR),
            ("pad", ctypes.c_void_p),
        ]

    iid_propstore = _GUID(0x886D8EEB, 0x8CF2, 0x4446, (ctypes.c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99))
    aumid_fmtid = _GUID(0x9F4C2855, 0x9F79, 0x4B39, (ctypes.c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3))
    pkey_aumid = _PROPERTYKEY(aumid_fmtid, 5)
    pkey_relaunch_icon = _PROPERTYKEY(aumid_fmtid, 3)

    shell32 = ctypes.windll.shell32
    shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
    shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long

    store = ctypes.c_void_p()
    if shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(iid_propstore), ctypes.byref(store)) != 0 or not store:
        return False

    vtbl = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    release = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(vtbl[2])
    set_value = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT)
    )(vtbl[6])
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
    try:
        pv_id = _PROPVARIANT(_VT_LPWSTR, 0, 0, 0, app_id)
        if set_value(store, ctypes.byref(pkey_aumid), ctypes.byref(pv_id)) != 0:
            return False
        if icon_resource:
            pv_icon = _PROPVARIANT(_VT_LPWSTR, 0, 0, 0, icon_resource)
            set_value(store, ctypes.byref(pkey_relaunch_icon), ctypes.byref(pv_icon))
        return commit(store) == 0
    finally:
        release(store)


def apply_window_taskbar_icon(window: QWidget, ico_path: str, app_id: str | None = None) -> bool:
    """Terapkan ikon jendela Win32 (GCLP_HICON, WM_SETICON, dan properti AppUserModel) sebelum ditampilkan."""
    if sys.platform != "win32":
        return False
    app = QApplication.instance()
    if app is not None and app.platformName() != "windows":
        return False

    try:
        hwnd = int(window.winId())
        if not hwnd:
            return False

        user32 = ctypes.windll.user32
        cx_big = max(int(user32.GetSystemMetrics(_SM_CXICON)), 32)
        cy_big = max(int(user32.GetSystemMetrics(_SM_CYICON)), 32)
        cx_sm = max(int(user32.GetSystemMetrics(_SM_CXSMICON)), 16)
        cy_sm = max(int(user32.GetSystemMetrics(_SM_CYSMICON)), 16)

        hicon_big = _load_hicon(ico_path, cx_big, cy_big)
        hicon_sm = _load_hicon(ico_path, cx_sm, cy_sm)

        user32.SetClassLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        user32.SetClassLongPtrW.restype = ctypes.c_void_p
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.SendMessageW.restype = ctypes.c_ssize_t

        if hicon_big:
            user32.SetClassLongPtrW(hwnd, _GCLP_HICON, hicon_big)
            user32.SendMessageW(hwnd, _WM_SETICON, _ICON_BIG, hicon_big)
        if hicon_sm:
            user32.SetClassLongPtrW(hwnd, _GCLP_HICONSM, hicon_sm)
            user32.SendMessageW(hwnd, _WM_SETICON, _ICON_SMALL, hicon_sm)

        icon_res = f"{sys.executable},0" if getattr(sys, "frozen", False) else (os.path.abspath(ico_path) if ico_path else "")
        _set_window_aumid_properties(hwnd, app_id or app_user_model_id(), icon_res)
        return bool(hicon_big or hicon_sm)
    except (OSError, ValueError, AttributeError, ctypes.ArgumentError):
        log.debug("apply_window_taskbar_icon gagal", exc_info=True)
        return False
