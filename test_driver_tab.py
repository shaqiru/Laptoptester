"""Tab Driver & Perangkat (spec device-driver-health) dengan hub dan pemindai tiruan, tanpa WMI."""
import time
from types import SimpleNamespace

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel

import driver_feature as df


class FakeHub(QObject):
    snapshot_ready = Signal(object)

    def __init__(self, devices=None):
        super().__init__()
        self.devices = devices

    def snapshot(self):
        return SimpleNamespace(pnp_health={"devices": self.devices} if self.devices is not None else {})

    def publish(self, devices):
        self.devices = devices
        self.snapshot_ready.emit(self.snapshot())


def _dev(name, cls, code=0, hw=()):
    return {"name": name, "pnp_class": cls, "code": code, "device_id": name, "hardware_ids": list(hw)}


PROBLEMS = [
    _dev("Realtek Audio", "MEDIA", 10),
    _dev("Unknown device", "", 28, hw=["ACPI\\VEN_ABC&DEV_0001"]),
    _dev("Intel Bluetooth", "Bluetooth", 22),
    _dev("Webcam", "Camera", 0),
]


def _texts(widget):
    return [lbl.text() for lbl in widget.findChildren(QLabel)]


def _tab(qtbot, devices=None, scanner=None):
    hub = FakeHub(devices)
    tab = df.DriverDeviceTab(sensor_hub=hub, scanner=scanner)
    qtbot.addWidget(tab)
    return tab, hub


def test_problem_devices_are_grouped_with_codes_and_hardware_id(qtbot):
    tab, _ = _tab(qtbot, PROBLEMS)
    texts = _texts(tab)
    assert tab.lbl_overall.property("state") == "danger"
    assert "2 perangkat bermasalah" in tab.lbl_overall.text()
    assert "Bermasalah (1)" in texts and "Tanpa driver (1)" in texts and "Dinonaktifkan (1)" in texts
    assert any("Code 10: Perangkat tidak dapat dimulai" in t for t in texts)
    assert any("Code 28: Driver belum terpasang" in t for t in texts)
    assert "Hardware ID: ACPI\\VEN_ABC&DEV_0001" in texts
    badge, detail = tab._class_rows["Bluetooth"]
    assert badge.property("state") == "warning" and detail.text() == "1 dinonaktifkan"
    assert tab._class_rows["Kamera"][0].property("state") == "success"


def test_only_disabled_devices_is_a_warning_not_danger(qtbot):
    tab, _ = _tab(qtbot, [_dev("Intel Bluetooth", "Bluetooth", 22), _dev("Wi-Fi", "Net")])
    assert tab.lbl_overall.property("state") == "warning"


def test_all_ok_shows_success_and_device_count(qtbot):
    tab, _ = _tab(qtbot, [_dev("Wi-Fi", "Net"), _dev("Webcam", "Camera"), _dev("System Firmware", "Firmware")])
    assert tab.lbl_overall.property("state") == "success"
    assert df.ALL_OK_TEXT in tab.lbl_overall.text()
    assert "3 perangkat diperiksa" in tab.lbl_checked.text()
    assert tab._class_rows["Bluetooth"][0].property("state") == "idle"  # kelas kosong: tidak ditemukan, bukan bahaya


def test_without_data_the_tab_says_it_is_scanning(qtbot):
    tab, _ = _tab(qtbot, None)
    assert tab.device_report is None
    assert df.SCANNING_TEXT in tab.lbl_overall.text()


def test_new_hub_data_is_applied_once(qtbot):
    tab, hub = _tab(qtbot, None)
    rows = [_dev("Wi-Fi", "Net")]
    hub.publish(rows)
    first = tab.device_report
    assert first is not None and first.total == 1
    hub.snapshot_ready.emit(hub.snapshot())  # data hub yang sama: tidak dirender ulang
    assert tab.device_report is first
    hub.publish(PROBLEMS)
    assert tab.device_report.total == len(PROBLEMS)


def test_rescan_applies_scanner_result(qtbot):
    tab, _ = _tab(qtbot, [_dev("Wi-Fi", "Net")], scanner=lambda cancel: PROBLEMS)
    tab.rescan()
    qtbot.waitUntil(lambda: not tab.is_scanning and tab.device_report.total == len(PROBLEMS), timeout=3000)
    assert tab.btn_rescan.isEnabled() and tab.btn_rescan.text() == "Pindai Ulang"


def test_failed_rescan_keeps_previous_result(qtbot):
    def boom(cancel):
        raise OSError("WMI mati")

    tab, _ = _tab(qtbot, [_dev("Wi-Fi", "Net")], scanner=boom)
    tab.rescan()
    qtbot.waitUntil(lambda: tab.btn_rescan.isEnabled(), timeout=3000)
    assert tab.device_report.total == 1
    assert "Pindai ulang gagal: WMI mati" in tab.lbl_checked.text()


def test_shutdown_cancels_a_running_rescan_quickly(qtbot):
    def slow(cancel):
        from fixnow.core.devices import ScanCancelled

        for _ in range(200):  # 10 detik bila tidak dibatalkan
            if cancel.is_set():
                raise ScanCancelled()
            time.sleep(0.05)
        return PROBLEMS

    tab, _ = _tab(qtbot, [_dev("Wi-Fi", "Net")], scanner=slow)
    tab.rescan()
    assert tab.is_scanning
    started = time.monotonic()
    tab.shutdown()
    assert time.monotonic() - started < 2.0
    assert not tab.scan_worker.isRunning()
    assert tab.device_report.total == 1  # hasil pemindaian yang dibatalkan tidak dipakai


def test_device_names_are_not_rendered_as_html(qtbot):
    tab, _ = _tab(qtbot, [_dev("<b>Evil</b> device", "MEDIA", 10)])
    assert "<b>Evil</b> device" in _texts(tab)
