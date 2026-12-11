"""Spike kecepatan USB (tugas 5.1): baca kecepatan semua perangkat USB yang terpasang tanpa hak Administrator.

    .venv\\Scripts\\python.exe tools\\usb_speed_spike.py

Mencetak satu baris per perangkat USB (ID instance, nama, kecepatan, peringatan) dan ringkasan berhasil/gagal,
serta nama host controller agar hasilnya dapat dicatat di docs/compat-notes.md.
"""
import ctypes
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fixnow.core.usb_speed import UNREADABLE, read_usb_speed  # noqa: E402
from fixnow.ui.device_events import device_name  # noqa: E402


def main():
    import wmi

    c = wmi.WMI()
    is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
    print(f"Administrator: {'ya' if is_admin else 'tidak'}")
    for hc in c.Win32_USBController(["Name"]):
        print(f"Host controller: {hc.Name}")
    ok = fail = 0
    for dev in c.Win32_PnPEntity(["PNPDeviceID"]):
        dev_id = dev.PNPDeviceID or ""
        if not dev_id.startswith("USB\\VID_") or "&MI_" in dev_id:
            continue
        t = time.perf_counter()
        speed = read_usb_speed(dev_id)
        ms = (time.perf_counter() - t) * 1000
        ok += speed.text != UNREADABLE
        fail += speed.text == UNREADABLE
        warn = f" | {speed.warning}" if speed.warning else ""
        print(f"{speed.text:<22} {ms:5.1f} ms  {device_name(dev_id)}  [{dev_id}]{warn}")
    print(f"Terbaca: {ok}, tidak terbaca: {fail}")


if __name__ == "__main__":
    main()
