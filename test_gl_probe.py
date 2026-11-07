import logging
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication

import main
from fixnow.core import gl_probe
from fixnow.core.gl_probe import GlProbeResult, evaluate
from fixnow.sensors import hub as hubmod
from fixnow.sensors.hub import SensorHub
from test_sensor_hub import FakeSource


def fake_hub():
    hub = SensorHub(sources=[
        FakeSource(hubmod.THERMAL, {"cpu_temp": 50.0, "cpu_temp_source": "Fake"}),
        FakeSource(hubmod.GPU, {"gpu": {"gpu_name": "Fake GPU", "vram_total_mb": 1024, "driver": "1.0", "load_3d": 5.0,
                                        "vram_used_mb": 100.0, "clock_mhz": None, "nvml_temp": None, "is_nvml": False}})])
    hub.start()
    hub.wait_for(hubmod.GPU, 3)
    return hub


class TestEvaluate(unittest.TestCase):
    def test_modern_driver_is_ok(self):
        r = evaluate("4.6.0 NVIDIA 551.23", "NVIDIA GeForce RTX 3060/PCIe/SSE2")
        self.assertTrue(r.ok)
        self.assertEqual(r.user_message(), "")

    def test_basic_display_adapter_is_rejected_with_driver_advice(self):
        r = evaluate("1.1.0", "GDI Generic")
        self.assertFalse(r.ok)
        self.assertIn("driver grafis belum terpasang", r.reason)
        self.assertIn("perbarui driver grafis", r.user_message().lower())

    def test_microsoft_basic_render_driver_is_rejected(self):
        self.assertFalse(evaluate("4.5.0", "Microsoft Basic Render Driver").ok)

    def test_opengl_below_2_is_rejected(self):
        r = evaluate("1.4.0 Build 8.14.10", "Intel(R) 945G")
        self.assertFalse(r.ok)
        self.assertIn("di bawah minimum 2.0", r.reason)

    def test_unreadable_version_is_rejected(self):
        self.assertFalse(evaluate("", "x").ok)


class TestProbeNeverRaises(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_probe_on_unsupported_platform_returns_failure_not_exception(self):
        gl_probe.reset_cache()
        r = gl_probe.probe_opengl(use_cache=False)  # platform offscreen di uji: tidak ada OpenGL
        self.assertIsInstance(r, GlProbeResult)
        self.assertFalse(r.ok)
        self.assertTrue(r.reason)

    def test_probe_exception_is_caught_and_logged(self):
        with mock.patch.object(gl_probe, "_read_strings", side_effect=OSError("driver rusak")):
            with self.assertLogs("fixnow.core", level="WARNING"):
                r = gl_probe.probe_opengl(use_cache=False)
        self.assertFalse(r.ok)
        self.assertIn("OSError", r.reason)


class TestGpuTabWithoutOpenGL(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.hub = fake_hub()

    @classmethod
    def tearDownClass(cls):
        cls.hub.stop()

    def test_start_button_disabled_with_explanation_and_no_crash(self):
        bad = GlProbeResult(False, "hanya renderer bawaan Windows (GDI Generic), driver grafis belum terpasang", "1.1.0", "GDI Generic")
        tab = main.GpuStressTesterTab(sensor_hub=self.hub, gl_probe=lambda: bad)
        self.assertIsInstance(tab.canvas, main.UnavailableGpuCanvas)
        self.assertFalse(tab.btn_toggle.isEnabled())
        self.assertFalse(tab.btn_fullscreen.isEnabled())
        self.assertIn("driver grafis belum terpasang", tab.canvas.text())
        self.assertIn("Perbarui driver", tab.canvas.text().replace("perbarui", "Perbarui"))
        tab.start_stress_test()  # dipanggil paksa: tidak boleh menjalankan uji
        self.assertFalse(tab.is_stress_running)
        tab._on_dynamic_tick()  # telemetri GPU tetap berjalan
        self.assertIn("Fake GPU", tab.sub_header.text())
        tab.monitor_timer.stop()

    def test_start_is_enabled_when_opengl_is_adequate(self):
        ok = GlProbeResult(True, "", "4.6", "Fake")
        tab = main.GpuStressTesterTab(sensor_hub=self.hub, gl_probe=lambda: ok)
        self.assertIsInstance(tab.canvas, main.GpuStressCanvas)
        self.assertTrue(tab.btn_toggle.isEnabled())
        tab.monitor_timer.stop()


class TestRuntimeContextFailure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.hub = fake_hub()

    @classmethod
    def tearDownClass(cls):
        cls.hub.stop()

    def test_render_failure_stops_the_test_shows_message_logs_and_keeps_app_alive(self):
        ok = GlProbeResult(True, "", "4.6", "Fake")
        tab = main.GpuStressTesterTab(sensor_hub=self.hub, gl_probe=lambda: ok)
        tab.start_stress_test()
        self.assertTrue(tab.is_stress_running)
        with self.assertLogs("fixnow", level="ERROR") as cm:
            tab.canvas.render_failed.emit("RuntimeError: konteks hilang")
        self.assertFalse(tab.is_stress_running)
        self.assertIn("Rendering 3D gagal", tab.lbl_verdict_banner.text())
        self.assertFalse(tab.btn_toggle.isEnabled())
        self.assertTrue(any("GPU Stress dihentikan" in r.getMessage() for r in cm.records))
        tab.start_stress_test()  # tidak dapat dimulai lagi
        self.assertFalse(tab.is_stress_running)
        self.app.processEvents()
        tab.monitor_timer.stop()

    def test_exception_inside_paint_is_reported_once_instead_of_raised(self):
        canvas = main.GpuStressCanvas()
        got = []
        canvas.render_failed.connect(got.append)
        with mock.patch.object(main._gl, "glClear", side_effect=OSError("access violation driver")):
            with self.assertLogs("fixnow", level="ERROR"):
                canvas.paintGL()
                canvas.paintGL()  # sudah gagal: tidak dicoba lagi
        self.assertEqual(len(got), 1)
        self.assertIn("OSError", got[0])


if __name__ == "__main__":
    logging.basicConfig()
    unittest.main()


class TestTier(unittest.TestCase):
    def test_tier_by_version(self):
        self.assertEqual(evaluate("4.6.0 NVIDIA 551.23", "NVIDIA GeForce").tier, "full")
        self.assertEqual(evaluate("3.0 Mesa", "Intel").tier, "full")
        self.assertEqual(evaluate("2.1 Intel", "Intel HD").tier, "light")
        self.assertEqual(evaluate("2.0", "Intel").tier, "light")

    def test_unusable_is_none(self):
        self.assertEqual(evaluate("1.1.0", "GDI Generic").tier, "none")
        self.assertEqual(evaluate("1.4.0 Build 8.14.10", "Intel(R) 945G").tier, "none")
        self.assertEqual(evaluate("", "x").tier, "none")
        self.assertEqual(evaluate("4.5.0", "Microsoft Basic Render Driver").tier, "none")
        self.assertEqual(GlProbeResult(False, "probe gagal").tier, "none")
