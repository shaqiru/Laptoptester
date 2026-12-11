import time
import unittest

from PySide6.QtWidgets import QApplication

import main
from fixnow.sensors.hub import SensorHub


class TestShutdownRaces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def test_close_right_after_construction_does_not_start_a_drive_scan(self):
        # Tab Storage menjadwalkan pemindaian 80 ms setelah dibuat. Menutup sebelum itu tidak boleh
        # meninggalkan QThread yang berjalan (PySide6 membatalkan proses saat keluar bila ada).
        win = main.MainWindow(sensor_hub=SensorHub(sources=[]))
        win.close()
        self._pump(0.4)  # jadwal 80 ms lewat
        self.assertTrue(win.tab_storage._shutting_down)
        self.assertIsNone(getattr(win.tab_storage, "scan_worker", None), "pemindaian drive dimulai setelah jendela ditutup")
        win.deleteLater()

    def test_shutdown_waits_for_a_running_drive_scan(self):
        tab = main.StorageDiagnosticTab()
        tab.refresh_drives()
        self.assertTrue(tab.scan_worker.isRunning() or tab.scan_worker.isFinished())
        started = time.monotonic()
        tab.shutdown()
        self.assertFalse(tab.scan_worker.isRunning())
        # Pemindaian PowerShell bisa makan 8 detik; shutdown membatalkannya. Peluncuran pertama skrip ini di sebuah
        # proses bisa tertahan sekitar 2 detik di CreateProcess (pemindaian baris perintah oleh antivirus, tidak
        # dapat dibatalkan), jadi batasnya sama dengan batas tunggu shutdown sendiri: 3 detik.
        self.assertLess(time.monotonic() - started, 3.0)
        tab.deleteLater()

    def test_close_stops_network_test_port_monitoring_and_driver_rescan_quickly(self):
        from fixnow.core.netprobe import Cancelled

        def slow_scan(cancel):
            from fixnow.core.devices import ScanCancelled
            if cancel.wait(10):
                raise ScanCancelled()
            return []

        def slow_test(cancel, progress):
            if cancel.wait(10):
                raise Cancelled()

        win = main.MainWindow(sensor_hub=SensorHub(sources=[]))
        win.tab_driver._scanner = slow_scan
        win.tab_driver.rescan()
        win.tab_network._test_runner = slow_test
        win.tab_network.start_test()
        win.switch_tab(main.TAB_PORTS)
        win.tab_ports.start_session()
        self.assertTrue(win.tab_ports.monitor.active and win.tab_network.is_testing and win.tab_driver.is_scanning)
        started = time.monotonic()
        win.close()
        self.assertLess(time.monotonic() - started, 3.0)
        self.assertFalse(win.tab_ports.monitor.active or win.tab_ports.timer.isActive())
        self.assertFalse(win.tab_network.test_worker.isRunning())
        self.assertFalse(win.tab_driver.scan_worker.isRunning())
        win.deleteLater()

    def test_leaving_the_tab_stops_network_test_and_port_monitoring(self):
        from fixnow.core.netprobe import Cancelled

        def slow_test(cancel, progress):
            if cancel.wait(10):
                raise Cancelled()

        win = main.MainWindow(sensor_hub=SensorHub(sources=[]))
        win.switch_tab(main.TAB_NETWORK)
        win.tab_network._test_runner = slow_test
        win.tab_network.start_test()
        win.switch_tab(main.TAB_PORTS)
        self.assertFalse(win.tab_network.is_testing)
        win.tab_ports.start_session()
        win.switch_tab(0)
        self.assertFalse(win.tab_ports.monitor.active or win.tab_ports.running)
        win.close()
        win.deleteLater()


class TestCancellableSubprocess(unittest.TestCase):
    SLEEP_CMD = ["powershell", "-NoProfile", "-Command", "Start-Sleep -Seconds 30; 'selesai'"]

    def test_cancel_kills_the_process_quickly(self):
        import threading

        cancel = threading.Event()
        threading.Timer(0.3, cancel.set).start()
        started = time.monotonic()
        with self.assertRaises(main.ScanCancelled):
            main._run_cancellable(self.SLEEP_CMD, timeout=30, cancel=cancel)
        self.assertLess(time.monotonic() - started, 3.0)

    def test_timeout_still_raises_and_kills(self):
        import subprocess

        started = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            main._run_cancellable(self.SLEEP_CMD, timeout=0.5)
        self.assertLess(time.monotonic() - started, 3.0)

    def test_output_is_returned(self):
        out = main._run_cancellable(["powershell", "-NoProfile", "-Command", "'halo'"], timeout=20)
        self.assertEqual(out.strip(), "halo")

    def test_cancelled_drive_scan_returns_empty_without_wmi_fallback(self):
        import threading
        from unittest import mock

        cancel = threading.Event()
        cancel.set()
        with mock.patch.object(main.StorageDetector, "_fallback_wmi") as fallback:
            self.assertEqual(main.StorageDetector.get_all_drives(cancel=cancel), [])
        fallback.assert_not_called()


if __name__ == "__main__":
    unittest.main()
