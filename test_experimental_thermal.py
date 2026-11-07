"""
FixNow Diagnostics - Automated Test Suite for Experimental Safe Thermal Engine
Fokus Pengujian: Modul Telemetri Murni User-Mode, Dynamic Variance, Fallback NVML,
dan Verifikasi Zero-Driver / Isolasi Ring-0 (Windows Defender Safe).
"""

import os
import sys
import time
import unittest
from unittest.mock import MagicMock, patch

# Tambahkan direktori project ke sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from experimental_thermal import UserModeThermalEngine, is_beta_thermal_enabled
import main


class TestExperimentalThermalEngine(unittest.TestCase):
    """Pengujian Unit & Integrasi untuk Fitur Uji Coba Safe Thermal Engine"""

    def setUp(self):
        # Bersihkan env dan argv untuk isolasi test
        if "LAPTOPTESTER_BETA_THERMAL" in os.environ:
            del os.environ["LAPTOPTESTER_BETA_THERMAL"]
        if "--beta-thermal" in sys.argv:
            sys.argv.remove("--beta-thermal")

    def tearDown(self):
        if "LAPTOPTESTER_BETA_THERMAL" in os.environ:
            del os.environ["LAPTOPTESTER_BETA_THERMAL"]
        if "--beta-thermal" in sys.argv:
            sys.argv.remove("--beta-thermal")

    def test_01_driverless_isolation(self):
        """Memverifikasi bahwa engine eksperimental 100% bebas dari driver kernel Ring-0 & _lhm_lib."""
        engine = UserModeThermalEngine()
        self.assertTrue(engine.is_beta, "Engine harus ditandai sebagai beta")

        # Cek modul yang dimuat di proses terpisah: di proses pytest, uji lain (thread sensor
        # BackgroundHardwareMonitor) sudah bisa memuat clr_loader sehingga hasilnya bergantung urutan.
        import subprocess
        probe = (
            "import sys; sys.path.insert(0, sys.argv[1]);"
            "from experimental_thermal import UserModeThermalEngine; UserModeThermalEngine();"
            "print(','.join(m for m in sys.modules if any(k in m.lower() for k in "
            "('clr_loader', 'pythonnet', '_lhm_lib', 'winring0'))))"
        )
        out = subprocess.run(
            [sys.executable, "-c", probe, BASE_DIR],
            capture_output=True, text=True, timeout=60, check=True,
        ).stdout.strip()
        loaded_kernel_modules = [m for m in out.split(",") if m]
        self.assertEqual(
            loaded_kernel_modules,
            [],
            f"Tidak boleh ada modul driver kernel Ring-0 yang dimuat: {loaded_kernel_modules}"
        )
        print("  [PASS] Driverless Isolation: 0 kernel drivers (_lhm_lib / WinRing0) loaded.")

    def test_02_cpu_temperature_reading_and_variance(self):
        """Memverifikasi pembacaan suhu CPU via Windows PDH dan algoritma dynamic variance detection."""
        engine = UserModeThermalEngine()
        temp, source = engine.read_temperature()

        # Pada sistem pengujian Windows nyata dengan ACPI Thermal Zone
        if temp is not None:
            self.assertIsInstance(temp, float)
            self.assertGreaterEqual(temp, 10.0, "Suhu CPU tidak boleh di bawah 10°C")
            self.assertLessEqual(temp, 125.0, "Suhu CPU tidak boleh melebihi 125°C")
            self.assertIsInstance(source, str)
            self.assertTrue(
                any(k in source for k in ["Thermal Zone", "Ambient", "Sensor Terbatas"]),
                f"Label sumber tidak terduga: {source}"
            )
            print(f"  [PASS] Live CPU Reading: Temp={temp}°C | Source={source}")
        else:
            self.assertEqual(source, "Sensor Terbatas oleh BIOS OEM")
            print("  [PASS] Safe Fallback CPU Reading: Sensor Terbatas oleh BIOS OEM terdeteksi")

        # Uji Algoritma Dynamic Variance Detection menggunakan simulasi
        sim_engine = UserModeThermalEngine()
        # Masukkan sampel historis: zone A statis (40, 40, 40), zone B dinamis (45, 46.5, 48)
        sim_engine._history = {
            r"\_TZ.STATIC": [40.0, 40.0, 40.0],
            r"\_TZ.DYNAMIC": [45.0, 46.5, 48.0],
        }
        with patch.object(sim_engine, "_pdh_initialized", True), \
             patch.object(sim_engine, "_pdh_query", MagicMock()), \
             patch.object(sim_engine, "_pdh_counter", MagicMock()):
            with patch("experimental_thermal.win32pdh.GetFormattedCounterArray") as mock_array:
                mock_array.return_value = {
                    r"\_TZ.STATIC": 313.15,   # 40°C
                    r"\_TZ.DYNAMIC": 321.15,  # 48°C
                }
                with patch("experimental_thermal.win32pdh.CollectQueryData"):
                    t_val, t_src = sim_engine._read_cpu_pdh()
                    self.assertEqual(t_val, 48.0)
                    self.assertIn("Dynamic", t_src, "Sensor berfluktuasi harus dipilih sebagai Dynamic")
                    print(f"  [PASS] Dynamic Variance Algorithm: Berhasil memprioritaskan {t_src}")

    def test_03_gpu_nvml_safe_handling_and_fallback(self):
        """Memverifikasi pembacaan suhu GPU NVIDIA via NVML dan penanganan fallback jika non-NVIDIA."""
        engine = UserModeThermalEngine()
        gpu_t, gpu_s = engine.read_gpu_temperature()

        # Pada mesin tanpa dGPU NVIDIA atau tanpa NVML, harus mengembalikan (None, None) tanpa crash
        if not engine._nvml_initialized:
            self.assertIsNone(gpu_t)
            self.assertIsNone(gpu_s)
            print("  [PASS] NVML Safe Fallback: Berhasil fallback aman (None, None) pada non-NVIDIA iGPU")
        else:
            self.assertIsInstance(gpu_t, float)
            self.assertIn("NVIDIA", gpu_s)
            print(f"  [PASS] Live NVML GPU Reading: {gpu_t}°C ({gpu_s})")

        # Mock pengujian respons NVML ketika ada GPU aktif
        mock_engine = UserModeThermalEngine()
        mock_engine._nvml_initialized = True
        mock_lib = MagicMock()
        mock_lib.nvmlDeviceGetHandleByIndex.return_value = "handle_0"
        mock_lib.nvmlDeviceGetTemperature.return_value = 65
        mock_engine._nvml_lib = mock_lib

        t, s = mock_engine.read_gpu_temperature()
        self.assertEqual(t, 65.0)
        self.assertIn("NVIDIA NVML", s)
        print("  [PASS] NVML Mock dGPU Verification: 65.0°C terdeteksi dengan sukses")

    def test_04_feature_toggle_cli_and_env(self):
        """Memverifikasi aktivasi sandboxing toggle via --beta-thermal dan LAPTOPTESTER_BETA_THERMAL."""
        # 1. Default (mati)
        self.assertFalse(is_beta_thermal_enabled(), "Default harus False")

        # 2. Variabel Lingkungan
        for active_val in ["1", "true", "yes", "on", "True"]:
            os.environ["LAPTOPTESTER_BETA_THERMAL"] = active_val
            self.assertTrue(is_beta_thermal_enabled(), f"Harus True untuk nilai env '{active_val}'")

        os.environ["LAPTOPTESTER_BETA_THERMAL"] = "0"
        self.assertFalse(is_beta_thermal_enabled(), "Harus False untuk nilai env '0'")
        del os.environ["LAPTOPTESTER_BETA_THERMAL"]

        # 3. Argumen CLI
        sys.argv.append("--beta-thermal")
        self.assertTrue(is_beta_thermal_enabled(), "Harus True saat argumen --beta-thermal ada")
        sys.argv.remove("--beta-thermal")
        self.assertFalse(is_beta_thermal_enabled(), "Harus False setelah argumen dihapus")
        print("  [PASS] Feature Toggle & Sandboxing: CLI & Environment switches verified.")

    def test_05_integration_with_main_robust_thermal_reader(self):
        """Memverifikasi integrasi mulus antara RobustThermalReader dan UserModeThermalEngine."""
        # 1. Mode Default
        reader_default = main.RobustThermalReader()
        self.assertIsNone(reader_default._bg_monitor, "Monitor default awalnya None")

        # 2. Mode Beta aktif
        os.environ["LAPTOPTESTER_BETA_THERMAL"] = "1"
        reader_beta = main.RobustThermalReader()
        self.assertIsInstance(
            reader_beta._bg_monitor,
            UserModeThermalEngine,
            "RobustThermalReader harus otomatis mengaitkan UserModeThermalEngine saat beta aktif"
        )
        c_temp, c_src = reader_beta.read_temperature()
        if c_temp is not None:
            self.assertGreaterEqual(c_temp, 10.0)
            self.assertIn("Beta Driverless", c_src)

        gpu_t, gpu_s = reader_beta.read_gpu_temperature()
        # Jika GPU tidak ada, None; jika ada, label beta
        if gpu_t is not None:
            self.assertIn("Beta", gpu_s)

        del os.environ["LAPTOPTESTER_BETA_THERMAL"]
        print("  [PASS] Main RobustThermalReader Beta Integration Verified.")

    def test_06_thread_lifecycle_and_stop(self):
        """Memverifikasi siklus hidup thread worker non-blocking UserModeThermalEngine."""
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is None:
            app = QApplication(["--platform", "offscreen"])

        engine = UserModeThermalEngine()
        engine.start()
        self.assertTrue(engine.is_active, "Engine harus berstatus aktif setelah start")

        # Berikan waktu 0.2 detik untuk pembaruan latar belakang
        time.sleep(0.2)
        self.assertTrue(engine._running, "Engine harus berjalan")

        # Hentikan worker
        engine.stop()
        self.assertFalse(engine._running, "Engine harus berhenti setelah stop()")
        print("  [PASS] Worker Thread Lifecycle: Non-blocking execution & clean stop verified.")


if __name__ == "__main__":
    print("=" * 65)
    print("FIXNOW DIAGNOSTICS - EXPERIMENTAL SAFE THERMAL ENGINE QA SUITE")
    print("=" * 65)
    suite = unittest.TestLoader().loadTestsFromTestCase(TestExperimentalThermalEngine)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    print("=" * 65)
    if result.wasSuccessful():
        print("SEMUA PENGUJIAN EXPERIMENTAL THERMAL SUKSES (100% PASS)")
    else:
        print("TERDAPAT KEGAGALAN DALAM PENGUJIAN")
        sys.exit(1)
    print("=" * 65)
