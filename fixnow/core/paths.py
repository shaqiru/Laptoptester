"""Lokasi data pengguna aplikasi (log dan berkas lain yang ditulis aplikasi)."""
import os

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
