"""Putusan throttling berdasarkan frekuensi aktual yang valid, bukan fluktuasi Ops/s (spec cpu-frequency-telemetry)."""
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication

import main
from fixnow.sensors.hub import SensorSnapshot


def snap(ghz, temp=60.0, stale=()):
    return SensorSnapshot(cpu_temp=temp, cpu_temp_source="Fake", is_ambient_only=False, cpu_ghz=ghz, cpu_base_mhz=1300.0,
                          ready=frozenset({"thermal", "cpu_freq"}), stale=frozenset(stale))


class TestThrottleVerdict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def run_stress(self, freqs, ops_per_sec, stale_at=()):
        """Jalankan tick stress dengan urutan frekuensi dan Ops/s tiruan; kembalikan teks banner terakhir."""
        tab = main.ThermalCpuStressTab()
        tab.monitor_timer.stop()
        tab.is_stress_running = True
        tab.total_duration = 600
        tab.workers = [{"ops": 0}]
        total = 0
        verdicts = []
        for i, (ghz, ops) in enumerate(zip(freqs, ops_per_sec, strict=True)):
            total += ops
            tab.workers[0]["ops"] = total
            stale = ("cpu_freq",) if i in stale_at else ()
            with mock.patch.object(tab.hub, "snapshot", return_value=snap(ghz, stale=stale)):
                tab._on_dynamic_tick()
            verdicts.append(tab.lbl_verdict_banner.text())
        tab.is_stress_running = False
        return verdicts, tab

    def test_ops_drop_with_steady_frequency_is_not_throttling(self):
        # Kasus laptop uji di v4.6: Ops/s turun 65% tetapi frekuensi tetap 4,4 GHz.
        verdicts, tab = self.run_stress([4.4] * 8, [1000, 1000, 1000, 350, 350, 350, 350, 350])
        self.assertFalse(any("Throttling" in v for v in verdicts), verdicts)
        self.assertIn("Stabil", verdicts[-1])
        self.assertEqual(tab.baseline_freq, 4.4)

    def test_frequency_drop_is_detected_as_throttling(self):
        verdicts, tab = self.run_stress([4.4, 4.4, 4.4, 3.0, 3.0, 3.0, 3.0, 3.0], [1000] * 8)
        self.assertIn("Throttling", verdicts[-1])
        self.assertIn("31.8%", verdicts[-1])  # (4.4-3.0)/4.4

    def test_single_transient_dip_is_ignored(self):
        # Pembacaan sesaat 0,52 GHz (terlihat di v4.6) tidak boleh dihitung sebagai throttling.
        verdicts, _ = self.run_stress([4.4, 4.4, 4.4, 0.52, 4.4, 4.4, 4.4], [1000] * 7)
        self.assertFalse(any("Throttling" in v for v in verdicts), verdicts)

    def test_stale_frequency_samples_are_not_used(self):
        verdicts, tab = self.run_stress([4.4, 4.4, 4.4, 1.0, 1.0, 1.0, 1.0], [1000] * 7, stale_at={3, 4, 5, 6})
        self.assertFalse(any("Throttling" in v for v in verdicts), verdicts)
        self.assertEqual(tab.baseline_freq, 4.4)

    def test_baseline_resets_between_runs(self):
        tab = main.ThermalCpuStressTab()
        tab.monitor_timer.stop()
        tab.baseline_freq = 9.9
        tab._freq_samples.append(9.9)
        tab.start_stress_test()
        try:
            self.assertIsNone(tab.baseline_freq)
            self.assertEqual(len(tab._freq_samples), 0)
        finally:
            tab.stop_stress_test()


if __name__ == "__main__":
    unittest.main()
