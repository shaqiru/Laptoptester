import gc
import threading
import time
import unittest

from PySide6.QtWidgets import QApplication

from fixnow.core import gc_guard
from fixnow.sensors.hub import SensorHub

FINALIZED_ON = []


class Cyclic:
    """Objek yang berada dalam siklus sehingga hanya GC siklik yang dapat membebaskannya."""

    def __init__(self):
        self.me = self

    def __del__(self):
        FINALIZED_ON.append(threading.current_thread().name)


class TestGcGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.was_installed = gc_guard.installed()
        gc_guard.uninstall()
        FINALIZED_ON.clear()

    def tearDown(self):
        gc_guard.uninstall()
        gc.enable()
        if self.was_installed:
            gc_guard.install()

    def _pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def test_install_disables_automatic_gc_and_uninstall_restores_it(self):
        self.assertTrue(gc.isenabled())
        self.assertTrue(gc_guard.install(50))
        self.assertFalse(gc.isenabled())
        self.assertTrue(gc_guard.installed())
        gc_guard.uninstall()
        self.assertTrue(gc.isenabled())

    def test_cyclic_garbage_made_by_another_thread_is_finalized_on_the_gui_thread(self):
        gc_guard.install(20)

        def worker():
            for _ in range(2000):
                Cyclic()  # langsung menjadi sampah siklik
            # Thread pekerja terus mengalokasi seperti hub; tanpa guard GC otomatis akan jalan di sini.
            junk = [[i] for i in range(200000)]
            del junk

        t = threading.Thread(target=worker, name="Pekerja")
        t.start()
        t.join()
        self._pump(1.0)  # timer GUI mengumpulkan
        self.assertGreater(len(FINALIZED_ON), 0, "sampah siklik tidak pernah dibebaskan")
        self.assertEqual(set(FINALIZED_ON), {"MainThread"}, f"dibongkar di thread lain: {set(FINALIZED_ON)}")

    def test_sensor_hub_start_installs_the_guard(self):
        hub = SensorHub(sources=[])
        hub.start()
        try:
            self.assertTrue(gc_guard.installed())
            self.assertFalse(gc.isenabled())
        finally:
            hub.stop()


if __name__ == "__main__":
    unittest.main()
