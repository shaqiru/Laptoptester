"""Lokasi data pengguna aplikasi (log dan berkas lain yang ditulis aplikasi)."""
import os
import sys

APP_DIR_NAME = "FixNow"
ENV_OVERRIDE = "FIXNOW_DATA_DIR"


def data_dir() -> str:
    """Folder data aplikasi, dibuat bila belum ada.

    Default `%LOCALAPPDATA%\\FixNow`. `FIXNOW_DATA_DIR` menggantikannya, mis. untuk mode portabel
    di flashdisk atau untuk uji.
    """
    base = os.environ.get(ENV_OVERRIDE)
    if not base:
        local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        base = os.path.join(local, APP_DIR_NAME)
    os.makedirs(base, exist_ok=True)
    return base


def logs_dir() -> str:
    path = os.path.join(data_dir(), "logs")
    os.makedirs(path, exist_ok=True)
    return path


def project_root() -> str:
    """Folder induk paket `fixnow` (tempat `main.py`, `Suara`, dan `_lhm_lib` berada saat dijalankan dari sumber)."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def resource_path(relative_path: str) -> str:
    """Path aset yang berlaku untuk sumber maupun PyInstaller (`sys._MEIPASS`)."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    file_path = os.path.join(project_root(), relative_path)
    if os.path.exists(file_path):
        return file_path
    return os.path.join(os.path.abspath("."), relative_path)
