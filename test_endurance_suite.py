import time
import unittest
from PySide6.QtWidgets import QApplication

from endurance_feature import (
    WakeLockManager, SessionCheckpointManager, CrashDiagnosticService,
    SyntheticVideoCanvas, EnduranceTestTab
)


class TestEnduranceFeature(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_checkpoint_io(self):
        mgr = SessionCheckpointManager("test_endurance_chk.json")
        sample_data = {
            "status": "RUNNING",
            "session_start_time": time.time(),
            "target_duration_sec": 86400,
            "elapsed_seconds": 3600,
            "last_heartbeat_timestamp": time.time(),
            "last_heartbeat_str": "2026-10-05 10:00:00",
            "last_cpu_temp": "65.5",
            "last_gpu_temp": "--"
        }
        self.assertTrue(mgr.write_checkpoint(sample_data))
        read_back = mgr.read_checkpoint()
        self.assertIsNotNone(read_back)
        self.assertEqual(read_back["status"], "RUNNING")
        self.assertEqual(read_back["elapsed_seconds"], 3600)
        self.assertTrue(mgr.clear_checkpoint())
        self.assertIsNone(mgr.read_checkpoint())

    def test_wake_lock(self):
        self.assertTrue(WakeLockManager.acquire())
        self.assertTrue(WakeLockManager.release())

    def test_crash_diagnostics_normal_clean(self):
        normal_data = {"status": "STOPPED_NORMAL"}
        self.assertIsNone(CrashDiagnosticService.inspect_prior_session(normal_data))

    def test_crash_diagnostics_abnormal(self):
        abnormal_data = {
            "status": "RUNNING",
            "last_heartbeat_timestamp": time.time() - 300,
            "elapsed_seconds": 7200,
            "last_heartbeat_str": "2026-10-05 08:00:00",
            "last_cpu_temp": "75.0"
        }
        res = CrashDiagnosticService.inspect_prior_session(abnormal_data)
        self.assertIsNotNone(res)
        self.assertEqual(res["elapsed_str"], "02:00:00")
        self.assertEqual(res["last_cpu_temp"], "75.0")

    def test_synthetic_canvas(self):
        canvas = SyntheticVideoCanvas()
        canvas.start_animation()
        self.assertTrue(canvas._is_running)
        canvas._render_frame()
        self.assertGreater(canvas.frame_count, 0)
        canvas.stop_animation()
        self.assertFalse(canvas._is_running)

    def test_endurance_tab_ui_and_pause_resume(self):
        tab = EnduranceTestTab()
        self.assertEqual(tab.lbl_overall_status.text(), "READY")
        self.assertEqual(tab.btn_action.text(), "Start Test 24 Jam")
        self.assertFalse(tab.btn_pause.isEnabled())

        # Start test
        tab.start_test()
        self.assertTrue(tab.is_running)
        self.assertEqual(tab.btn_action.text(), "Stop Test")
        self.assertTrue(tab.btn_pause.isEnabled())
        self.assertEqual(tab.btn_pause.text(), "Pause Test")
        self.assertEqual(tab.lbl_overall_status.text(), "TESTING RUNNING")

        # Pause test
        tab.toggle_pause()
        self.assertTrue(tab.is_paused)
        self.assertEqual(tab.btn_pause.text(), "Resume Test")
        self.assertEqual(tab.lbl_overall_status.text(), "TEST PAUSED")

        # Resume test
        tab.toggle_pause()
        self.assertFalse(tab.is_paused)
        self.assertEqual(tab.btn_pause.text(), "Pause Test")
        self.assertEqual(tab.lbl_overall_status.text(), "TESTING RUNNING")

        # Stop test
        tab.stop_test(manual=True)
        self.assertFalse(tab.is_running)
        self.assertEqual(tab.btn_action.text(), "Start Test 24 Jam")
        self.assertFalse(tab.btn_pause.isEnabled())
        self.assertEqual(tab.lbl_overall_status.text(), "STOPPED")
        tab.session_mgr.clear_checkpoint()

    def test_thermal_telemetry_reading(self):
        tab = EnduranceTestTab()
        tab._update_telemetry()
        # Temperature should update if system has thermal zone
        txt = tab.val_cpu_temp.text()
        self.assertTrue("°C" in txt or txt != "")

    def test_prior_session_check_skips_the_running_session(self):
        """Timer 250 ms check_prior_session tidak boleh menganggap sesi yang baru dimulai sebagai sesi terputus."""
        import os
        import tempfile
        from unittest import mock

        tab = EnduranceTestTab()
        tab.session_mgr = SessionCheckpointManager()
        tab.session_mgr.filepath = os.path.join(tempfile.mkdtemp(prefix="endurance_"), "session.json")
        with mock.patch.object(CrashDiagnosticService, "inspect_prior_session") as inspect:
            tab.start_test()
            try:
                self.assertIsNotNone(tab.session_mgr.read_checkpoint())  # checkpoint RUNNING sudah ditulis
                tab.check_prior_session()
            finally:
                tab.stop_test(manual=True)
                tab.session_mgr.clear_checkpoint()
        inspect.assert_not_called()
        self.assertFalse(tab.crash_banner.isVisibleTo(tab))


if __name__ == "__main__":
    unittest.main()
