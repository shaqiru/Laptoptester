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
        tab.shutdown()
        self.assertFalse(tab.scan_worker.isRunning())
        tab.deleteLater()


if __name__ == "__main__":
    unittest.main()
