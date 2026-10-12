"""Identitas perangkat di PDF dan isi heartbeat endurance (spec diagnostic-report-pdf dan endurance-testing)."""
import unittest

from PySide6.QtWidgets import QApplication

import endurance_feature
import report_generator as rg
from fixnow.sensors import hub as hubmod
from fixnow.sensors.hub import SensorHub
from test_sensor_hub import FakeSource


class TestIdentityFormatting(unittest.TestCase):
    def test_model_combines_series_and_product_code(self):
        self.assertEqual(rg.format_model("IdeaPad Flex 5 14IAU7", "82R7"), "IdeaPad Flex 5 14IAU7 (82R7)")

    def test_model_skips_oem_placeholders(self):
        self.assertEqual(rg.format_model("To be filled by O.E.M.", "ROG STRIX B550"), "ROG STRIX B550")
        self.assertEqual(rg.format_model("Default String", "Default String"), "-")
        self.assertEqual(rg.format_model("None", "", fallback="Laptop"), "Laptop")

    def test_model_does_not_repeat_when_name_inside_version(self):
        self.assertEqual(rg.format_model("ThinkPad T14 82R7", "82R7"), "ThinkPad T14 82R7")

    def test_cpu_name_is_cleaned(self):
        self.assertEqual(rg.clean_cpu_name("12th Gen Intel(R) Core(TM) i5-1235U"), "12th Gen Intel Core i5-1235U")

    def test_real_machine_identity_is_informative(self):
        specs = rg.collect_system_specs()
        self.assertNotIn("Family", specs["cpu"], specs["cpu"])
        self.assertNotIn("(R)", specs["cpu"])
        self.assertGreater(len(specs["model"]), 3)


class TestHeartbeatContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_checkpoint_has_remaining_duration_and_gpu_temperature(self):
        hub = SensorHub(sources=[
            FakeSource(hubmod.THERMAL, {"cpu_temp": 61.5, "cpu_temp_source": "Fake", "gpu_temp": 55.25, "gpu_temp_source": "GPU Fake"}),
            FakeSource(hubmod.GPU, {"gpu": {"nvml_temp": None}})])
        hub.start()
        try:
            hub.wait_for(hubmod.THERMAL, 3)
            tab = endurance_feature.EnduranceTestTab(sensor_hub=hub)
            tab.session_mgr.filepath += ".test"
            tab.target_seconds = 600
            tab.elapsed_seconds = 125
            tab.val_cpu_temp.setText("61.5 °C")
            tab._save_heartbeat()
            data = tab.session_mgr.read_checkpoint()
            tab.session_mgr.clear_checkpoint()
        finally:
            hub.stop()
        self.assertEqual(data["status"], "RUNNING")
        self.assertEqual(data["remaining_seconds"], 475)
        self.assertEqual(data["elapsed_seconds"], 125)
        self.assertEqual(data["last_cpu_temp"], "61.5")
        self.assertEqual(data["last_gpu_temp"], "55.2")  # 55.25 dibulatkan satu desimal
        self.assertIn("last_heartbeat_timestamp", data)

    def test_gpu_temperature_falls_back_to_placeholder_when_unavailable(self):
        hub = SensorHub(sources=[FakeSource(hubmod.THERMAL, {"cpu_temp": 50.0, "cpu_temp_source": "Fake"})])
        hub.start()
        try:
            hub.wait_for(hubmod.THERMAL, 3)
            tab = endurance_feature.EnduranceTestTab(sensor_hub=hub)
            self.assertEqual(tab._checkpoint_data("RUNNING")["last_gpu_temp"], "--")
        finally:
            hub.stop()


if __name__ == "__main__":
    unittest.main()
