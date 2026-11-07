"""SensorHub disuntik ke tab: satu sumber data, tanpa WMI di thread GUI, tanpa impor melingkar ke main."""
import os
import unittest
from unittest import mock

import wmi
from PySide6.QtWidgets import QApplication

import main
import report_generator
from endurance_feature import EnduranceTestTab
from fixnow.sensors import hub as hubmod
from fixnow.sensors.battery import BatteryData
from fixnow.sensors.hub import SensorHub
from test_sensor_hub import FakeSource

ROOT = os.path.dirname(os.path.abspath(__file__))


def make_hub(thermal=None, **extra_sources):
    sources = [
        FakeSource(hubmod.THERMAL, thermal or {
            "cpu_temp": 61.5, "cpu_temp_source": "Hardware DTS (Fake)", "is_ambient_only": False,
            "gpu_temp": 55.0, "gpu_temp_source": "GPU Die (Fake)"}),
        FakeSource(hubmod.CPU_FREQ, {"cpu_ghz": 3.21, "cpu_base_mhz": 1300.0}),
        FakeSource(hubmod.GPU, {"gpu": {"load_3d": 12.5, "vram_used_mb": 300.0, "clock_mhz": None, "nvml_temp": None,
                                        "gpu_name": "Fake GPU 9000", "vram_total_mb": 2048, "driver": "1.2.3", "is_nvml": False}}),
        FakeSource(hubmod.BATTERY, {"battery": BatteryData(52500, 46070, 411)}),
        FakeSource(hubmod.DEVICE, {
            "device_specs": {"brand": "ACME", "model": "Fake 1", "serial": "SN-123", "cpu": "Fake CPU", "ram": "8.0 GB",
                             "storage": "Fake SSD (256 GB)", "os": "Windows 11"},
            "pnp_health": {"audio_status": "Terdeteksi Normal", "audio_device": "Fake Audio", "mic_status": "Terdeteksi Normal",
                           "mic_device": "-", "camera_status": "Terdeteksi Normal", "camera_device": "Fake Cam",
                           "has_pnp_errors": False, "pnp_errors": []}}),
    ]
    hub = SensorHub(sources=sources)
    hub.start()
    for name in (hubmod.THERMAL, hubmod.CPU_FREQ, hubmod.GPU, hubmod.BATTERY, hubmod.DEVICE):
        assert hub.wait_for(name, 5), name
    return hub


class _NoWmi:
    """Gagal bila WMI dipanggil dari thread yang sedang menjalankan uji (thread GUI)."""

    def __enter__(self):
        def boom(*a, **k):
            raise AssertionError("wmi.WMI dipanggil dari thread GUI")
        self._p = mock.patch.object(wmi, "WMI", boom)
        self._p.start()
        return self

    def __exit__(self, *exc):
        self._p.stop()


class TestHubInjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.hub = make_hub()

    @classmethod
    def tearDownClass(cls):
        cls.hub.stop()

    def test_thermal_and_endurance_tabs_show_identical_value_and_source(self):
        thermal = main.ThermalCpuStressTab(sensor_hub=self.hub)
        endurance = EnduranceTestTab(sensor_hub=self.hub)
        thermal._on_dynamic_tick()
        endurance._update_telemetry()
        self.assertEqual(thermal.val_temp.text(), endurance.val_cpu_temp.text())
        self.assertEqual(thermal.val_temp.text(), "61.5 °C")
        self.assertIn("Hardware DTS (Fake)", thermal.lbl_sensor_source.text())
        self.assertEqual(endurance.lbl_cpu_temp_source.text(), "Sensor: Hardware DTS (Fake)")
        thermal.monitor_timer.stop()
        endurance.telemetry_timer.stop()

    def test_stale_marker_is_shared_by_both_tabs(self):
        src = FakeSource(hubmod.THERMAL, {"cpu_temp": 70.0, "cpu_temp_source": "Fake", "is_ambient_only": False})
        hub = SensorHub(sources=[src], stale_after=0.3)
        hub.start()
        try:
            hub.wait_for(hubmod.THERMAL, 3)
            src.block.clear()
            import time
            time.sleep(0.8)
            thermal = main.ThermalCpuStressTab(sensor_hub=hub)
            endurance = EnduranceTestTab(sensor_hub=hub)
            thermal._on_dynamic_tick()
            endurance._update_telemetry()
            self.assertIn("data tertunda", thermal.lbl_sensor_source.text())
            self.assertIn("data tertunda", endurance.lbl_cpu_temp_source.text())
            self.assertEqual(thermal.val_temp.text(), endurance.val_cpu_temp.text())  # nilai terakhir tetap tampil
            thermal.monitor_timer.stop()
            endurance.telemetry_timer.stop()
        finally:
            src.block.set()
            hub.stop()

    def test_unavailable_cpu_temp_reads_the_same_on_all_three_tabs(self):
        # Zona ACPI konstan: pembaca mengembalikan None dengan alasan; tidak boleh tampil angka 24.9 atau "N/A".
        hub = make_hub(thermal={
            "cpu_temp": None, "cpu_temp_source": "Sensor suhu ruangan saja (zona ACPI konstan)",
            "is_ambient_only": True, "gpu_temp": None, "gpu_temp_source": None})
        try:
            thermal = main.ThermalCpuStressTab(sensor_hub=hub)
            endurance = EnduranceTestTab(sensor_hub=hub)
            gpu = main.GpuStressTesterTab(sensor_hub=hub)
            thermal._on_dynamic_tick()
            endurance._update_telemetry()
            gpu._on_dynamic_tick()
            for text in (thermal.val_temp.text(), endurance.val_cpu_temp.text(), gpu.val_gpu_temp.text()):
                self.assertEqual(text, "Tidak tersedia")
            for text in (thermal.lbl_sensor_source.text(), endurance.lbl_cpu_temp_source.text(), gpu.sub_gpu_temp.text()):
                self.assertIn("zona ACPI konstan", text)
                self.assertNotIn("24.9", text)
            self.assertNotIn("N/A", thermal.val_temp.text() + gpu.val_gpu_temp.text())
            thermal.monitor_timer.stop()
            endurance.telemetry_timer.stop()
        finally:
            hub.stop()

    def test_thermal_tab_uses_hub_frequency_and_base(self):
        thermal = main.ThermalCpuStressTab(sensor_hub=self.hub)
        thermal._on_dynamic_tick()
        self.assertEqual(thermal.val_freq.text(), "3.21 GHz")
        self.assertIn("Base: 1.30 GHz", thermal.sub_freq_info.text())
        thermal.monitor_timer.stop()

    def test_gpu_tab_reads_adapter_and_metrics_from_hub(self):
        gpu = main.GpuStressTesterTab(sensor_hub=self.hub)
        gpu._on_dynamic_tick()
        self.assertIn("Fake GPU 9000", gpu.sub_header.text())
        self.assertIn("2048 MB VRAM", gpu.sub_header.text())
        self.assertEqual(gpu.canvas.renderer_name, "Fake GPU 9000")
        self.assertEqual(gpu.val_gpu_temp.text(), "55.0 °C")
        gpu.monitor_timer.stop()

    def test_battery_tab_renders_snapshot_without_calling_wmi(self):
        tab = main.BatteryHealthTab(sensor_hub=self.hub)
        with _NoWmi():
            tab.update_battery_data()
        # Nilai sama dengan perhitungan v4.6 untuk 46.070 / 52.500 mWh dan 411 siklus.
        self.assertEqual(tab.battery_health_pct, 87.8)
        self.assertEqual(tab.design_capacity, 52500)
        self.assertEqual(tab.full_charge_capacity, 46070)
        self.assertEqual(tab.wear_level_pct, 12.2)
        self.assertEqual(tab.cycle_count, 411)
        self.assertEqual(tab.val_health.text(), "87.8 %")
        self.assertEqual(tab.val_design_cap.text(), "52,500 mWh")
        self.assertEqual(tab.val_full_cap.text(), "46,070 mWh")
        self.assertEqual(tab.val_cycle.text(), "411 Siklus")
        self.assertEqual(tab.val_wear.text(), "12.2 %")
        self.assertEqual(tab.sub_health.text(), "Kondisi Prima (Good Condition)")
        tab.timer.stop()

    def test_battery_tab_without_battery_shows_na(self):
        hub = SensorHub(sources=[FakeSource(hubmod.BATTERY, {"battery": None})])
        hub.start()
        try:
            hub.wait_for(hubmod.BATTERY, 3)
            tab = main.BatteryHealthTab(sensor_hub=hub)
            with _NoWmi():
                tab.update_battery_data()
            self.assertIsNone(tab.battery_health_pct)
            self.assertEqual(tab.val_health.text(), "N/A")
            tab.timer.stop()
        finally:
            hub.stop()

    def test_report_dialog_takes_device_and_battery_data_from_hub_without_wmi(self):
        with _NoWmi():
            dlg = report_generator.DiagnosticReportExportDialog(sensor_hub=self.hub)
        self.assertEqual(dlg.specs["model"], "Fake 1")
        self.assertEqual(dlg.pnp_info["camera_device"], "Fake Cam")
        battery_item = next(i for i in dlg.test_items if "baterai" in i["component"].lower() or "battery" in i["component"].lower())
        self.assertIn("87.8%", battery_item["description"])
        self.assertIn("411 Siklus", battery_item["description"])

    def test_report_dialog_waits_for_device_data_then_enables_export(self):
        import time
        device = FakeSource(hubmod.DEVICE, {
            "device_specs": {"brand": "ACME", "model": "Fake 2", "serial": "SN-9", "cpu": "CPU", "ram": "8 GB", "storage": "SSD", "os": "Win"},
            "pnp_health": {"audio_status": "Terdeteksi Normal", "audio_device": "-", "mic_status": "Terdeteksi Normal", "mic_device": "-",
                           "camera_status": "Terdeteksi Normal", "camera_device": "-", "has_pnp_errors": False, "pnp_errors": []}})
        device.block.clear()  # pembacaan perangkat belum selesai (9 detik di laptop nyata)
        hub = SensorHub(sources=[device])
        hub.start()
        try:
            dlg = report_generator.DiagnosticReportExportDialog(sensor_hub=hub)
            self.assertFalse(dlg.btn_export.isEnabled(), "ekspor harus ditahan sebelum data perangkat siap")
            self.assertFalse(dlg.lbl_device_wait.isHidden())
            dlg._device_timer.setInterval(30)
            device.block.set()
            end = time.time() + 5
            while not dlg.btn_export.isEnabled() and time.time() < end:
                self.app.processEvents()
                time.sleep(0.02)
            self.assertTrue(dlg.btn_export.isEnabled())
            self.assertTrue(dlg.lbl_device_wait.isHidden())
            self.assertIn("Fake 2", dlg.lbl_unit.text())
            self.assertEqual(dlg.specs["serial"], "SN-9")
        finally:
            device.block.set()
            hub.stop()

    def test_main_window_shares_one_hub_with_all_tabs(self):
        win = main.MainWindow(sensor_hub=self.hub)
        try:
            for tab in (win.tab_battery, win.tab_thermal_stress, win.tab_gpu_stress, win.tab_endurance, win.tab_about_laptop, win.top_sys_bar):
                self.assertIs(tab.hub, self.hub)
        finally:
            win.hub = SensorHub(sources=[])  # closeEvent menghentikan hub; jangan hentikan hub bersama uji ini
            win.close()

    def test_no_module_imports_from_main(self):
        skip = {".venv", ".git", ".agents", "build", "dist", "tools", "openspec", "__pycache__", ".pytest_cache"}
        hits = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in skip]
            for name in filenames:
                if name.endswith(".py") and not name.startswith("test_"):
                    path = os.path.join(dirpath, name)
                    with open(path, encoding="utf-8", errors="ignore") as f:
                        for n, line in enumerate(f, 1):
                            if line.strip().startswith(("from main import", "import main")):
                                hits.append(f"{os.path.relpath(path, ROOT)}:{n}")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
