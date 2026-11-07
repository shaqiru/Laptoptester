"""Mode tanpa Administrator: availability().needs_admin, banner, dan tombol jalankan ulang."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication

import crash_analyzer_feature as caf
import main
from fixnow.core import elevation
from fixnow.sensors import hub as hubmod
from fixnow.sensors.hub import SensorHub
from fixnow.ui.admin_banner import BADGE_TEXT, BUTTON_TEXT, CANCELLED_TEXT, AdminNeededBanner
from test_sensor_hub import FakeSource


def hub_with(**thermal):
    values = {"cpu_temp": 30.0, "cpu_temp_source": "Ambient Chassis (TZ00)", "is_ambient_only": True}
    values.update(thermal)
    hub = SensorHub(sources=[FakeSource(hubmod.THERMAL, values), FakeSource(hubmod.GPU, {"gpu": {"gpu_name": "G"}})])
    hub.start()
    hub.wait_for(hubmod.THERMAL, 3)
    hub.wait_for(hubmod.GPU, 3)
    return hub


class TestRelaunchHelper(unittest.TestCase):
    def test_uac_accepted_returns_true_and_uses_runas(self):
        with mock.patch.object(elevation.ctypes, "windll") as w:
            w.shell32.ShellExecuteW.return_value = 42
            self.assertTrue(elevation.relaunch_as_admin())
            args = w.shell32.ShellExecuteW.call_args[0]
        self.assertEqual(args[1], "runas")

    def test_uac_denied_returns_false(self):
        with mock.patch.object(elevation.ctypes, "windll") as w:
            w.shell32.ShellExecuteW.return_value = 5  # SE_ERR_ACCESSDENIED
            self.assertFalse(elevation.relaunch_as_admin())


class TestBanner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_banner_shows_badge_and_button_and_quits_after_successful_launch(self):
        quit_calls = []
        b = AdminNeededBanner("teks", launcher=lambda: True, quit_app=lambda: quit_calls.append(1))
        self.assertEqual(b.badge.text(), BADGE_TEXT)
        self.assertEqual(b.btn.text(), BUTTON_TEXT)
        b.btn.click()
        self.assertEqual(quit_calls, [1])

    def test_banner_stays_running_when_uac_is_cancelled(self):
        quit_calls = []
        b = AdminNeededBanner("teks", launcher=lambda: False, quit_app=lambda: quit_calls.append(1))
        b.show()
        b.btn.click()
        self.assertEqual(quit_calls, [])
        self.assertEqual(b.lbl_status.text(), CANCELLED_TEXT)
        self.assertFalse(b.lbl_status.isHidden())


class TestAvailability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_thermal_needs_admin_only_when_ambient_only_and_not_admin(self):
        hub = hub_with()
        try:
            tab = main.ThermalCpuStressTab(sensor_hub=hub)
            with mock.patch.object(main, "is_admin", return_value=False):
                a = tab.availability()
                self.assertTrue(a.ok and a.needs_admin)
                tab.show()
                tab._on_dynamic_tick()
                self.assertFalse(tab.ambient_warning.isHidden())
            with mock.patch.object(main, "is_admin", return_value=True):
                self.assertFalse(tab.availability().needs_admin)
                tab._on_dynamic_tick()
                self.assertTrue(tab.ambient_warning.isHidden())
            tab.monitor_timer.stop()
        finally:
            hub.stop()

    def test_thermal_banner_points_to_pawnio_only_when_it_is_missing(self):
        for installed, expect_link in ((False, True), (True, False)):
            hub = hub_with()
            try:
                with mock.patch.object(main.pawnio, "is_pawnio_installed", return_value=installed):
                    tab = main.ThermalCpuStressTab(sensor_hub=hub)
                text = tab.ambient_warning.lbl_text.text()
                self.assertIn("Administrator", text)
                self.assertEqual("https://pawnio.eu" in text, expect_link)
                self.assertEqual("href=" in text, expect_link)
                tab.monitor_timer.stop()
            finally:
                hub.stop()

    def test_thermal_does_not_need_admin_with_accurate_sensor(self):
        hub = hub_with(cpu_temp=62.0, cpu_temp_source="Hardware DTS", is_ambient_only=False)
        try:
            tab = main.ThermalCpuStressTab(sensor_hub=hub)
            with mock.patch.object(main, "is_admin", return_value=False):
                self.assertFalse(tab.availability().needs_admin)
            tab.monitor_timer.stop()
        finally:
            hub.stop()

    def test_gpu_unavailable_opengl_reports_not_ok(self):
        from fixnow.core.gl_probe import GlProbeResult

        hub = hub_with()
        try:
            tab = main.GpuStressTesterTab(sensor_hub=hub, gl_probe=lambda: GlProbeResult(False, "tanpa driver"))
            a = tab.availability()
            self.assertFalse(a.ok)
            self.assertEqual(a.reason, "tanpa driver")
            tab.monitor_timer.stop()
        finally:
            hub.stop()

    def test_storage_with_unknown_smart_needs_admin_without_admin(self):
        tab = main.StorageDiagnosticTab()
        tab.shutdown()
        tab.drives = [{"verdict": "UNKNOWN"}]
        with mock.patch.object(main, "is_admin", return_value=False):
            self.assertTrue(tab.availability().needs_admin)
        with mock.patch.object(main, "is_admin", return_value=True):
            self.assertFalse(tab.availability().needs_admin)
        tab.drives = [{"verdict": "GOOD"}]
        with mock.patch.object(main, "is_admin", return_value=False):
            self.assertFalse(tab.availability().needs_admin)
        tab.deleteLater()


class TestCrashAnalyzerNonAdmin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_denied_dump_is_labelled_instead_of_silent_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.dmp")
            open(path, "wb").write(b"MDMP" + b"\x00" * 200)
            real_open = open

            def deny(file, mode="r", *a, **k):
                if str(file) == path and "b" in mode and "w" not in mode:
                    raise PermissionError(13, "Permission denied")
                return real_open(file, mode, *a, **k)

            with mock.patch("builtins.open", deny):
                rec = caf.MinidumpDecoder.parse_dmp_file(path)
                denied = caf.minidump_access_denied(d)
        self.assertEqual(rec["bugcheck_name"], caf.ACCESS_DENIED_TEXT)
        self.assertTrue(rec["needs_admin"])
        self.assertTrue(denied)

    def test_banner_and_availability_follow_access_denied_status(self):
        tab = caf.CrashAnalyzerTab()
        denied = dict(caf.MinidumpDecoder.get_crash_control_status(), access_denied=True)
        with mock.patch.object(caf.MinidumpDecoder, "get_crash_control_status", return_value=denied):
            with mock.patch.object(caf, "is_admin", return_value=False):
                tab.refresh_dump_status()
                self.assertFalse(tab.admin_banner.isHidden())
                self.assertTrue(tab.availability().needs_admin)
            with mock.patch.object(caf, "is_admin", return_value=True):
                tab.refresh_dump_status()
                self.assertTrue(tab.admin_banner.isHidden())
                self.assertFalse(tab.availability().needs_admin)

    def test_readable_directory_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "ok.dmp"), "wb").write(b"MDMP" + b"\x00" * 100)
            self.assertFalse(caf.minidump_access_denied(d))
        self.assertFalse(caf.minidump_access_denied(r"C:\folder\tidak\ada"))


if __name__ == "__main__":
    unittest.main()
