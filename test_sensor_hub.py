import dataclasses
import logging
import threading
import time
import unittest
from unittest import mock

import wmi
from PySide6.QtWidgets import QApplication

from fixnow.sensors import hub as hubmod
from fixnow.sensors.hub import SensorHub, SensorSnapshot, Source


class FakeSource(Source):
    def __init__(self, name, values, interval=0.05, setup_error=None):
        self.name = name
        self.interval = interval
        self._values = values
        self._setup_error = setup_error
        self.block = threading.Event()  # set = baca normal; clear = macet
        self.block.set()
        self.reads = 0
        self.closed = False

    def setup(self):
        if self._setup_error:
            raise self._setup_error

    def read(self):
        self.block.wait()
        self.reads += 1
        return dict(self._values)

    def close(self):
        self.closed = True


class TestSnapshotBasics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_values_published_and_snapshot_is_immutable(self):
        src = FakeSource(hubmod.THERMAL, {"cpu_temp": 61.5, "cpu_temp_source": "Fake DTS"})
        hub = SensorHub(sources=[src])
        got = []
        hub.snapshot_ready.connect(got.append)
        hub.start()
        try:
            self.assertTrue(hub.wait_for(hubmod.THERMAL, 3))
            snap = hub.snapshot()
            self.assertEqual((snap.cpu_temp, snap.cpu_temp_source), (61.5, "Fake DTS"))
            self.assertIn(hubmod.THERMAL, snap.ready)
            with self.assertRaises(dataclasses.FrozenInstanceError):
                snap.cpu_temp = 1.0
            deadline = time.time() + 2
            while not got and time.time() < deadline:
                self.app.processEvents()
                time.sleep(0.01)
            self.assertTrue(got and isinstance(got[0], SensorSnapshot))
        finally:
            hub.stop()
        self.assertTrue(src.closed)

    def test_snapshot_before_first_read_has_defaults_and_is_not_stale(self):
        hub = SensorHub(sources=[FakeSource(hubmod.THERMAL, {})])
        snap = hub.snapshot()
        self.assertIsNone(snap.cpu_temp)
        self.assertEqual(snap.stale, frozenset())

    def test_setup_failure_disables_only_that_sensor(self):
        bad = FakeSource(hubmod.GPU, {}, setup_error=RuntimeError("tidak ada GPU"))
        good = FakeSource(hubmod.CPU_FREQ, {"cpu_ghz": 3.2, "cpu_base_mhz": 1300.0})
        hub = SensorHub(sources=[bad, good])
        hub.start()
        try:
            self.assertTrue(hub.wait_for(hubmod.CPU_FREQ, 3))
            time.sleep(0.2)
            snap = hub.snapshot()
            self.assertEqual(snap.cpu_ghz, 3.2)
            self.assertNotIn(hubmod.GPU, snap.stale)
            self.assertNotIn(hubmod.GPU, snap.ready)
        finally:
            hub.stop()

    def test_stop_returns_quickly(self):
        hub = SensorHub(sources=[FakeSource(hubmod.THERMAL, {"cpu_temp": 50.0})])
        hub.start()
        hub.wait_for(hubmod.THERMAL, 3)
        t0 = time.perf_counter()
        hub.stop()
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertFalse(hub.running)


class TestStale(unittest.TestCase):
    def test_slow_schedule_sensor_is_not_stale_before_its_own_deadline(self):
        # Sensor 10 s (seperti baterai) dibaca sekali lalu menunggu jadwal berikutnya: bukan "tertunda" setelah 5 s.
        src = FakeSource(hubmod.BATTERY, {"battery": None}, interval=10.0)
        clock = [100.0]
        hub = SensorHub(sources=[src], stale_after=5.0, clock=lambda: clock[0])
        hub.start()
        try:
            self.assertTrue(hub.wait_for(hubmod.BATTERY, 3))
            clock[0] += 6.0
            self.assertFalse(hub.snapshot().is_stale(hubmod.BATTERY))
            clock[0] += 10.0  # lewat jadwal (10 s) + 5 s tanpa pembacaan baru
            self.assertTrue(hub.snapshot().is_stale(hubmod.BATTERY))
        finally:
            hub.stop()

    def test_slow_query_marks_sensor_stale_keeps_last_value_and_logs_once(self):
        src = FakeSource(hubmod.THERMAL, {"cpu_temp": 70.0, "cpu_temp_source": "Fake"})
        hub = SensorHub(sources=[src], stale_after=0.3)
        hub.start()
        try:
            self.assertTrue(hub.wait_for(hubmod.THERMAL, 3))
            self.assertFalse(hub.snapshot().is_stale(hubmod.THERMAL))
            src.block.clear()  # query berikutnya macet
            time.sleep(0.8)
            with self.assertLogs("fixnow.sensors", level="WARNING") as cm:
                snap1 = hub.snapshot()
                snap2 = hub.snapshot()
            self.assertTrue(snap1.is_stale(hubmod.THERMAL) and snap2.is_stale(hubmod.THERMAL))
            self.assertEqual(snap1.cpu_temp, 70.0)  # nilai terakhir tetap tampil
            self.assertEqual(len([r for r in cm.records if "tertunda" in r.getMessage()]), 1)
            src.block.set()  # pulih
            deadline = time.time() + 3
            while hub.snapshot().is_stale(hubmod.THERMAL) and time.time() < deadline:
                time.sleep(0.05)
            self.assertFalse(hub.snapshot().is_stale(hubmod.THERMAL))
        finally:
            src.block.set()
            hub.stop()

    def test_read_exception_is_logged_and_sensor_goes_stale(self):
        class Failing(FakeSource):
            def read(self):
                self.reads += 1
                raise OSError("driver hilang")

        src = Failing(hubmod.GPU, {})
        hub = SensorHub(sources=[src], stale_after=0.3)
        with self.assertLogs("fixnow.sensors", level="WARNING") as cm:
            hub.start()
            time.sleep(0.8)
            snap = hub.snapshot()
            hub.stop()
        self.assertTrue(snap.is_stale(hubmod.GPU))
        self.assertTrue(any("gagal" in r.getMessage() and r.exc_info for r in cm.records))


class TestNoComOnGuiThread(unittest.TestCase):
    def test_all_wmi_connections_are_made_on_the_hub_thread_and_reused(self):
        real = wmi.WMI
        calls = []

        def spy(*args, **kwargs):
            calls.append(threading.current_thread().name)
            return real(*args, **kwargs)

        with mock.patch.object(wmi, "WMI", spy):
            hub = SensorHub(sources=hubmod.default_sources(use_bg_monitor=False))
            hub.start()
            try:
                for name in (hubmod.THERMAL, hubmod.CPU_FREQ, hubmod.GPU, hubmod.BATTERY):
                    self.assertTrue(hub.wait_for(name, 20), name)
                after_first = len(calls)
                time.sleep(2.5)  # beberapa siklus lagi
            finally:
                hub.stop()
        self.assertTrue(calls, "tidak ada koneksi WMI sama sekali; uji tidak bermakna")
        self.assertTrue(all(c.startswith("SensorHub") for c in calls), f"WMI dipanggil dari thread lain: {set(calls)}")
        self.assertLessEqual(len(calls) - after_first, 1, "koneksi WMI dibuat ulang tiap siklus")


class TestSlowSourceIsolation(unittest.TestCase):
    def test_slow_own_thread_source_does_not_stall_fast_sensors(self):
        slow = FakeSource(hubmod.DEVICE, {"device_specs": {"brand": "X"}}, interval=300.0)
        slow.own_thread = True
        slow.block.clear()  # sumber lambat macet (seperti enumerasi PnP 9 detik)
        fast = FakeSource(hubmod.THERMAL, {"cpu_temp": 50.0}, interval=0.05)
        hub = SensorHub(sources=[slow, fast], stale_after=0.5)
        hub.start()
        try:
            time.sleep(1.2)
            snap = hub.snapshot()
            self.assertGreater(fast.reads, 5, "sensor cepat ikut tertahan oleh sumber lambat")
            self.assertFalse(snap.is_stale(hubmod.THERMAL))
            self.assertNotIn(hubmod.DEVICE, snap.ready)
        finally:
            slow.block.set()
            hub.stop()
        self.assertFalse(hub.running)


    def test_stop_does_not_wait_for_a_stuck_slow_source(self):
        # Pembacaan PnP 9 detik masih berjalan saat aplikasi ditutup: penutupan tidak boleh menunggunya.
        slow = FakeSource(hubmod.DEVICE, {"device_specs": {"brand": "X"}}, interval=300.0)
        slow.own_thread = True
        slow.block.clear()
        fast = FakeSource(hubmod.THERMAL, {"cpu_temp": 50.0}, interval=0.05)
        hub = SensorHub(sources=[slow, fast])
        hub.start()
        try:
            hub.wait_for(hubmod.THERMAL, 3)
            t0 = time.perf_counter()
            hub.stop()
            self.assertLess(time.perf_counter() - t0, 1.5, "stop() menunggu sumber lambat yang macet")
        finally:
            slow.block.set()


class TestSnapshotFields(unittest.TestCase):
    def test_unknown_field_from_source_is_dropped_with_error(self):
        src = FakeSource(hubmod.THERMAL, {"cpu_temp": 40.0, "bukan_field": 1})
        hub = SensorHub(sources=[src])
        with self.assertLogs("fixnow.sensors", level="ERROR"):
            hub.start()
            hub.wait_for(hubmod.THERMAL, 3)
            hub.stop()
        self.assertEqual(hub.snapshot().cpu_temp, 40.0)


if __name__ == "__main__":
    logging.basicConfig()
    unittest.main()
