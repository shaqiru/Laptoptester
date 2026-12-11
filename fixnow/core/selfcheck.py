"""Pemeriksaan mandiri (`FixNowDiagnostics.exe --self-check`): memastikan build lengkap tanpa membuka jendela.

Memeriksa tiga hal, lalu keluar dengan kode 0 (semua baik) atau 1 (ada yang gagal):

1. Semua modul tab dapat diimpor (menangkap modul yang terlewat PyInstaller, termasuk impor lazy).
2. Berkas data yang dibundel ada (ikon, DLL LibreHardwareMonitor, folder Suara).
3. `SensorHub` dapat dibuat, dijalankan, dan dihentikan (memuat pythonnet dan pembaca sensor).

Hasil ditulis ke log (`fixnow.log`) dan ke stdout; exe tanpa konsol tidak punya stdout, jadi kode keluar dan log
adalah sumber kebenarannya.
"""
from __future__ import annotations

import importlib
import logging
import os
import pkgutil
import sys
import time
from typing import Callable, Iterable

log = logging.getLogger("fixnow.selfcheck")

# Modul fitur yang diimpor `MainWindow`, sebagian di dalam fungsi (lazy).
CORE_MODULES = (
    "main",
    "about_laptop_feature",
    "crash_analyzer_feature",
    "endurance_feature",
    "report_generator",
    "experimental_thermal",
    "driver_feature",
    "network_feature",
    "port_test_feature",
)
# Paket yang seluruh submodulnya harus bisa diimpor bila ada (struktur paket `fixnow`).
PACKAGES = ("fixnow.tabs", "fixnow.reporting", "fixnow.sensors", "fixnow.ui", "fixnow.core")
from fixnow.edition import CURRENT as EDITION

REQUIRED_DATA = ("app_icon.ico", "app_icon.png", os.path.join("_lhm_lib", "LibreHardwareMonitorLib.dll"), EDITION.sound_dir)
HUB_START_TIMEOUT_S = 10.0


def _package_modules(package_name: str) -> list[str]:
    try:
        package = importlib.import_module(package_name)
    except ModuleNotFoundError:
        return []  # paket belum ada di struktur ini
    names = [package_name]
    for info in pkgutil.iter_modules(getattr(package, "__path__", [])):
        names.append(f"{package_name}.{info.name}")
    return names


def check_imports(extra: Iterable[str] = ()) -> list[str]:
    failures = []
    names = list(CORE_MODULES) + list(extra)
    for package in PACKAGES:
        names.extend(_package_modules(package))
    for name in dict.fromkeys(names):
        if name == "main" and getattr(sys, "frozen", False):
            continue  # di exe, skrip masuk berjalan sebagai __main__ dan sudah termuat; tidak ada modul "main"
        try:
            importlib.import_module(name)
        except Exception as exc:  # noqa: BLE001 - tujuan fungsi ini melaporkan setiap kegagalan impor
            failures.append(f"impor {name} gagal: {type(exc).__name__}: {exc}")
            log.error("Self-check: impor %s gagal", name, exc_info=True)
    return failures


def check_data_files(resolve: Callable[[str], str] | None = None) -> list[str]:
    if resolve is None:
        from fixnow.core.paths import resource_path as resolve
    return [f"berkas data tidak ada: {rel}" for rel in REQUIRED_DATA if not os.path.exists(resolve(rel))]


def check_sensor_hub(hub_factory: Callable | None = None) -> list[str]:
    from fixnow.sensors.hub import SensorSnapshot

    failures = []
    hub = None
    try:
        if hub_factory is None:
            from fixnow.sensors.hub import SensorHub

            hub = SensorHub()
        else:
            hub = hub_factory()
        hub.start()
        deadline = time.monotonic() + HUB_START_TIMEOUT_S
        while time.monotonic() < deadline and not hub.snapshot().ready:
            time.sleep(0.1)
        snapshot = hub.snapshot()
        if not hub.running:
            failures.append("SensorHub berhenti sendiri setelah dijalankan")
        if not isinstance(snapshot, SensorSnapshot):
            failures.append("SensorHub tidak mengembalikan SensorSnapshot")
        log.info("Self-check: SensorHub aktif, sumber siap: %s", sorted(snapshot.ready))
    except Exception as exc:  # noqa: BLE001 - kegagalan apa pun pada hub dilaporkan sebagai kegagalan self-check
        failures.append(f"SensorHub gagal: {type(exc).__name__}: {exc}")
        log.error("Self-check: SensorHub gagal", exc_info=True)
    finally:
        if hub is not None:
            hub.stop()
    return failures


def run_self_check(extra_modules: Iterable[str] = (), hub_factory: Callable | None = None) -> int:
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication(sys.argv[:1])
    failures = check_imports(extra_modules) + check_data_files() + check_sensor_hub(hub_factory)
    if failures:
        for failure in failures:
            log.error("Self-check GAGAL: %s", failure)
            print(f"GAGAL: {failure}")
        return 1
    log.info("Self-check lulus")
    print("OK")
    return 0
