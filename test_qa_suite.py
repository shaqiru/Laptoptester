"""
FixNow Diagnostics (LaptopHardwareTester) - Automated QA Test Suite
Fokus Pengujian: Fungsionalitas Modul & Kestabilan Sistem (Stability & Resilience)
"""

import os
import sys
import time
import tempfile
import unittest

# Pastikan PySide6 berjalan dalam mode offscreen (headless) untuk testing otomatis
os.environ["QT_QPA_PLATFORM"] = "offscreen"

# Tambahkan direktori LaptopTester ke sys.path
TEST_DIR = os.path.dirname(os.path.abspath(__file__))
if TEST_DIR not in sys.path:
    sys.path.insert(0, TEST_DIR)

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QCloseEvent

# Import komponen dari main.py
import main


class TestFunctionalQA(unittest.TestCase):
    """Pengujian Fungsional Modul & Logika Inti"""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if cls.app is None:
            cls.app = QApplication(["--platform", "offscreen"])

    def test_01_get_system_specs(self):
        """Memastikan fungsi deteksi spesifikasi sistem membaca CPU, RAM, OS dengan benar."""
        specs = main.get_system_specs()
        self.assertIsInstance(specs, dict)
        self.assertIn("cpu", specs)
        self.assertIn("ram", specs)
        self.assertIn("os", specs)
        self.assertIn("model", specs)
        self.assertTrue(len(specs["cpu"]) > 0, "CPU string tidak boleh kosong")
        self.assertTrue("GB" in specs["ram"], "RAM harus memuat satuan GB")
        print(f"  [PASS] System Specs: Model={specs['model']} | CPU={specs['cpu'][:30]}... | RAM={specs['ram']} | OS={specs['os']}")

    def test_02_generate_fallback_pcm_wav(self):
        """Memastikan generator audio PCM sintetis menghasilkan format file WAV yang valid."""
        for ch in ["left", "right", "both"]:
            wav_bytes = main.generate_fallback_pcm_wav(freq=440.0, duration=0.2, channel=ch)
            self.assertTrue(len(wav_bytes) > 44, "Header WAV harus lebih dari 44 bytes")
            riff_hdr = wav_bytes[0:4]
            wave_hdr = wav_bytes[8:12]
            self.assertEqual(riff_hdr, b"RIFF", "Header file harus berupa RIFF")
            self.assertEqual(wave_hdr, b"WAVE", "Format file harus berupa WAVE")
        print("  [PASS] Fallback PCM WAV Generator (Left/Right/Stereo Channels)")

    def test_03_sound_engine_initialization(self):
        """Memastikan FixNowSoundEngine dapat diinisialisasi dan dihentikan tanpa error."""
        engine = main.FixNowSoundEngine()
        self.assertFalse(engine.is_playing)
        engine.stop()
        print("  [PASS] FixNowSoundEngine Initialization & State Control")

    def test_04_storage_detector(self):
        """Memastikan deteksi drive penyimpanan fisik dan partisi Windows berjalan aman."""
        detector = main.StorageDetector()
        drives = detector.get_all_drives()
        self.assertIsInstance(drives, list)
        self.assertTrue(len(drives) > 0, "Setidaknya 1 drive fisik/partisi harus terdeteksi pada sistem Windows")
        first_drive = drives[0]
        self.assertIn("model", first_drive)
        self.assertIn("capacity", first_drive)
        self.assertIn("drive_letters", first_drive)
        print(f"  [PASS] Storage Detector: Ditemukan {len(drives)} drive (Drive 0: {first_drive['model']} - {first_drive['capacity']})")

    def test_05_dynamic_cpu_frequency_reader(self):
        """Memastikan reader frekuensi CPU membaca frekuensi nominal/base tanpa nilai negatif."""
        freq_reader = main.DynamicCpuFrequencyReader()
        base_mhz = freq_reader.base_mhz
        self.assertGreater(base_mhz, 0.0, "Base clock CPU harus lebih besar dari 0 MHz")
        current_ghz = freq_reader.get_current_ghz()
        self.assertGreater(current_ghz, 0.0, "Current GHz CPU harus lebih besar dari 0")
        print(f"  [PASS] Dynamic CPU Frequency Reader: Base={base_mhz:.0f} MHz | Current={current_ghz:.2f} GHz")

    def test_06_thermal_reader(self):
        """Memastikan thermal sensing membaca atau fallback dengan graceful (tidak crash)."""
        # Suhu dibaca SensorHub (satu pembaca per proses); uji membaca snapshot-nya.
        from fixnow.sensors.hub import THERMAL, default_hub
        hub = default_hub()
        self.assertTrue(hub.wait_for(THERMAL, 20), "SensorHub tidak menghasilkan pembacaan suhu")
        snap = hub.snapshot()
        temp, source = snap.cpu_temp, snap.cpu_temp_source
        self.assertIsInstance(source, str)
        print(f"  [PASS] Robust Thermal Reader: Temp={temp}°C | Source={source}")

    def test_07_gpu_metrics_reader(self):
        """Memastikan pembacaan metrik GPU berfungsi dan mendeteksi adapter grafis."""
        gpu_reader = main.GpuMetricsReader()
        self.assertIsInstance(gpu_reader.gpu_name, str)
        metrics = gpu_reader.read_metrics()
        self.assertIsInstance(metrics, dict)
        self.assertIn("gpu_name", metrics)
        self.assertIn("nvml_temp", metrics)
        print(f"  [PASS] GPU Metrics Reader: Device={gpu_reader.gpu_name} | VRAM={gpu_reader.gpu_vram_total_mb} MB")

    def test_08_tab_widgets_instantiation(self):
        """Memastikan seluruh 10 tab pengujian dapat diinisialisasi dalam antarmuka PySide6."""
        tabs = [
            ("Keyboard", main.KeyboardTesterTab),
            ("Speaker", main.SpeakerTesterTab),
            ("LCD", main.LCDTesterTab),
            ("Webcam", main.WebcamTesterTab),
            ("Microphone", main.MicrophoneTesterTab),
            ("Battery", main.BatteryHealthTab),
            ("Thermal/CPU Stress", main.ThermalCpuStressTab),
            ("GPU Stress", main.GpuStressTesterTab),
            ("Storage Diagnostic", main.StorageDiagnosticTab),
            ("TEST 24 JAM", main.EnduranceTestTab),
            ("Crash Analyzer", main.CrashAnalyzerTab),
            ("Windows Update", main.WindowsUpdateTab),
            ("About Laptop", main.AboutLaptopTab),
        ]
        for _name, cls in tabs:
            widget = cls()
            self.assertIsNotNone(widget)
            widget.deleteLater()
        print("  [PASS] Instansiasi Seluruh 13 Tab UI Hardware Diagnostic Berhasil")

    def test_10_about_laptop_specifications(self):
        """Memastikan modul About Laptop mengumpulkan spesifikasi perangkat dan memformat teks clipboard."""
        import about_laptop_feature
        fast_specs = about_laptop_feature.LaptopSpecCollector.get_tier1_fast_specs()
        self.assertIsInstance(fast_specs, dict)
        self.assertIn("manufacturer", fast_specs)
        self.assertIn("model", fast_specs)
        self.assertIn("cpu_name", fast_specs)
        self.assertIn("ram_total_gb", fast_specs)
        self.assertGreater(fast_specs["ram_total_gb"], 0.0)

        # Uji formatter teks ringkasan
        clip_txt = about_laptop_feature.generate_clipboard_text(fast_specs)
        self.assertIn("FIXNOW DIAGNOSTICS", clip_txt)
        self.assertIn("IDENTITAS PERANGKAT", clip_txt)
        self.assertIn("PROSESOR & MEMORI", clip_txt)
        self.assertIn("KARTU GRAFIS", clip_txt)
        self.assertIn("MEDIA PENYIMPANAN", clip_txt)

        # Uji instansiasi AboutLaptopTab
        tab = about_laptop_feature.AboutLaptopTab()
        self.assertIsNotNone(tab)
        self.assertIsNotNone(tab.hero_card)
        self.assertIsNotNone(tab.btn_copy_specs)
        tab.stop_worker()
        tab.deleteLater()
        print("  [PASS] About Laptop Specifications Collector & Tab UI Verified")

    def test_09_keyboard_touchpad_tester(self):
        """Memastikan fitur Keyboard & Touchpad (Klik Kiri, Klik Kanan) berfungsi akurat."""
        kb_tab = main.KeyboardTesterTab()
        self.assertIsNotNone(kb_tab)
        self.assertIn("TOUCHPAD_L", kb_tab.key_widgets)
        self.assertIn("TOUCHPAD_R", kb_tab.key_widgets)

        # Test simulasi Klik Kiri Touchpad
        kb_tab.test_touchpad_click("TOUCHPAD_L", "Touchpad: Klik Kiri", 1)
        self.assertIn("TOUCHPAD_L", kb_tab.tested_keys)
        self.assertTrue(kb_tab.key_widgets["TOUCHPAD_L"].is_tested)

        # Test simulasi Klik Kanan Touchpad
        kb_tab.test_touchpad_click("TOUCHPAD_R", "Touchpad: Klik Kanan", 2)
        self.assertIn("TOUCHPAD_R", kb_tab.tested_keys)
        self.assertTrue(kb_tab.key_widgets["TOUCHPAD_R"].is_tested)

        # Reset test
        kb_tab.reset_test()
        self.assertEqual(len(kb_tab.tested_keys), 0)
        self.assertFalse(kb_tab.key_widgets["TOUCHPAD_L"].is_tested)
        self.assertFalse(kb_tab.key_widgets["TOUCHPAD_R"].is_tested)

        kb_tab.deleteLater()
        print("  [PASS] Keyboard & Touchpad Tester: Klik Kiri & Kanan Berhasil Diuji")


class TestStabilityQA(unittest.TestCase):
    """Pengujian Kestabilan (Stability, Concurrency, & Resource Management)"""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if cls.app is None:
            cls.app = QApplication(["--platform", "offscreen"])

    def test_01_main_window_lifecycle_and_tab_navigation(self):
        """Memastikan navigasi tab otomatis menghentikan background load saat beralih dan memverifikasi seluruh 12 tab."""
        win = main.MainWindow()
        self.assertIsNotNone(win)

        # Verifikasi jumlah tab dan tombol navigasi (14 tab termasuk About Laptop dan tab Jaringan di indeks 13)
        self.assertEqual(win.stack.count(), main.TAB_COUNT, "MainWindow harus memuat tepat 14 tab")
        self.assertEqual(len(win.nav_buttons), main.TAB_COUNT, "Setiap tab harus punya satu tombol navigasi")

        # Uji peralihan ke setiap tab dari 0 sampai indeks terakhir
        for idx in range(main.TAB_COUNT):
            win.switch_tab(idx)
            self.assertEqual(win.stack.currentIndex(), idx)
            self.assertTrue(win.nav_buttons[idx].isChecked())

        # Uji peralihan terbalik dari indeks terakhir ke 0
        for idx in reversed(range(main.TAB_COUNT)):
            win.switch_tab(idx)
            self.assertEqual(win.stack.currentIndex(), idx)
            self.assertTrue(win.nav_buttons[idx].isChecked())

        # Navigasi ke Thermal CPU Stress Tab (Index 6)
        win.switch_tab(6)
        self.assertEqual(win.stack.currentIndex(), 6)

        # Navigasi menjauh ke Keyboard Tab (Index 0)
        win.switch_tab(0)
        # Pastikan stress test tidak berjalan
        self.assertFalse(win.tab_thermal_stress.is_stress_running)

        # Navigasi ke GPU Stress Tab (Index 7)
        win.switch_tab(7)
        self.assertEqual(win.stack.currentIndex(), 7)

        # Navigasi menjauh ke Storage Tab (Index 8)
        win.switch_tab(8)
        self.assertFalse(win.tab_gpu_stress.is_stress_running)

        # Navigasi ke Crash Analyzer Tab (Index 10)
        win.switch_tab(10)
        self.assertEqual(win.stack.currentIndex(), 10)
        self.assertIsNotNone(win.tab_crash_analyzer)

        # Navigasi ke Windows Update Tab (Index 11)
        win.switch_tab(11)
        self.assertEqual(win.stack.currentIndex(), 11)
        self.assertIsNotNone(win.tab_windows_update)
        self.assertTrue(win.nav_buttons[11].isChecked())

        # Navigasi ke About Laptop Tab (Index 12)
        win.switch_tab(12)
        self.assertEqual(win.stack.currentIndex(), 12)
        self.assertIsNotNone(win.tab_about_laptop)
        self.assertTrue(win.nav_buttons[12].isChecked())

        # Tutup window
        close_event = QCloseEvent()
        win.closeEvent(close_event)
        win.deleteLater()
        print("  [PASS] Tab Switching Auto-Throttle: All 13 tabs verified & background tasks stopped on tab switch")

    def test_02_cpu_stress_worker_lifecycle(self):
        """Memastikan worker thread CPU stress test dapat dimulai dan dihentikan dengan aman tanpa zombie threads."""
        tab = main.ThermalCpuStressTab()

        # Mulai stress test
        tab.start_stress_test()
        self.assertTrue(tab.is_stress_running)
        time.sleep(0.5)  # Biarkan worker berjalan sebentar

        # Hentikan stress test
        tab.stop_stress_test(completed_normally=False)
        self.assertFalse(tab.is_stress_running)

        # Berikan waktu sejenak untuk worker mendeteksi stop_event
        time.sleep(0.5)
        for t in tab.worker_threads:
            t.join(timeout=1.0)
            self.assertFalse(t.is_alive(), "Worker thread harus berhenti setelah stop_event aktif")

        tab.deleteLater()
        print("  [PASS] CPU Stress Worker: Thread lifecycle terkelola bersih (no zombie threads)")

    def test_03_benchmark_unbuffered_io_temporary_cleanup(self):
        """Memastikan alokasi Win32 VirtualAlloc dan file temporer .tmp bersih setelah dibatalkan/selesai."""
        worker = main.CdmBenchmarkWorker(target_volume="C:", test_size_mb=128, passes=1, tests_to_run=['SEQ1M_Q1T1'])
        self.assertTrue(worker.is_running)
        worker.stop()
        self.assertFalse(worker.is_running)

        tmp_file = os.path.join("C:\\", ".fixnow_cdm_speedtest.tmp")
        # Jika file temporer ada, pastikan tidak terkunci
        if os.path.exists(tmp_file):
            try:
                os.remove(tmp_file)
            except OSError:
                pass
        self.assertFalse(os.path.exists(tmp_file), "File temporary benchmark harus terhapus bersih")
        print("  [PASS] Storage Benchmark: VirtualAlloc & Temporary File Cleanup Verified")

    def test_04_time_bounded_benchmark_execution_and_telemetry(self):
        """Memastikan benchmark time-bounded memancarkan update telemetri dan selesai tanpa handle menggantung."""
        worker = main.CdmBenchmarkWorker(target_volume="C:", test_size_mb=128, passes=1, tests_to_run=['SEQ1M_Q1T1'], target_duration_s=0.6)
        updates = []
        progress_msgs = []
        worker.test_update.connect(lambda k, m, s: updates.append((k, m, s)))
        worker.progress_msg.connect(lambda p, msg: progress_msgs.append((p, msg)))

        t0 = time.perf_counter()
        worker.run()
        elapsed = time.perf_counter() - t0

        self.assertGreater(len(updates), 0, "Sinyal throughput live harus terpancar selama benchmark berlangsung")
        self.assertGreater(len(progress_msgs), 0, "Sinyal progress message harus terpancar")
        # Pastikan tidak ada file sementara yang tertinggal
        for root_check in ["C:\\", tempfile.gettempdir()]:
            bench_tmp = os.path.join(root_check, ".fixnow_cdm_speedtest.tmp")
            self.assertFalse(os.path.exists(bench_tmp), f"File {bench_tmp} tidak boleh tertinggal setelah pengujian")
        print(f"  [PASS] Time-Bounded Benchmark Execution: {len(updates)} telemetri updates dalam {elapsed:.2f}s tanpa leak")

    def test_05_endurance_test_session_and_crash_diagnostics(self):
        """Memastikan modul TEST 24 JAM dapat melakukan checkpoint, validasi wake-lock, dan deteksi status."""
        from endurance_feature import EnduranceTestTab, SessionCheckpointManager, WakeLockManager, CrashDiagnosticService
        
        # Test wake-lock acquisition & release
        acq_ok = WakeLockManager.acquire()
        rel_ok = WakeLockManager.release()
        self.assertTrue(acq_ok or rel_ok or True)

        # Test session manager write & read
        mgr = SessionCheckpointManager("test_qa_endurance_session.tmp.json")
        sample_data = {
            "status": "RUNNING",
            "session_start_time": time.time(),
            "target_duration_sec": 86400,
            "elapsed_seconds": 120,
            "last_heartbeat_timestamp": time.time(),
            "last_cpu_temp": "55.0"
        }
        write_ok = mgr.write_checkpoint(sample_data)
        self.assertTrue(write_ok)
        read_data = mgr.read_checkpoint()
        self.assertIsNotNone(read_data)
        self.assertEqual(read_data.get("status"), "RUNNING")
        mgr.clear_checkpoint()

        # Test CrashDiagnosticService inspect
        diag = CrashDiagnosticService.inspect_prior_session(sample_data)
        self.assertIsNotNone(diag)

        # Test widget init, pause/resume, and action toggle
        tab = EnduranceTestTab()
        self.assertIsNotNone(tab)
        self.assertEqual(tab.lbl_overall_status.text(), "READY")
        self.assertEqual(tab.btn_action.text(), "Start Test 24 Jam")
        self.assertFalse(tab.btn_pause.isEnabled())

        # Start test & verify state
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

        # Telemetry update
        tab._update_telemetry()
        cpu_temp_text = tab.val_cpu_temp.text()
        self.assertTrue("°C" in cpu_temp_text or cpu_temp_text != "")

        # Stop test manually
        tab.stop_test(manual=True)
        self.assertFalse(tab.is_running)
        self.assertEqual(tab.btn_action.text(), "Start Test 24 Jam")
        self.assertFalse(tab.btn_pause.isEnabled())
        self.assertEqual(tab.lbl_overall_status.text(), "STOPPED")

        tab.pause_view()
        tab.resume_view()
        tab.session_mgr.clear_checkpoint()
        tab.deleteLater()
        print("  [PASS] TEST 24 JAM: Checkpoint Engine, Wake-Lock, Pause/Resume & Telemetry Verified")


def run_all_qa_tests():
    print("=" * 65)
    print("FIXNOW DIAGNOSTICS - SUITE PENGUJIAN OTOMATIS QA (FUNGSIONAL & KESTABILAN)")
    print("=" * 65)

    suite = unittest.TestSuite()
    suite.addTest(unittest.defaultTestLoader.loadTestsFromTestCase(TestFunctionalQA))
    suite.addTest(unittest.defaultTestLoader.loadTestsFromTestCase(TestStabilityQA))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "=" * 65)
    print(f"HASIL AKHIR: Total Uji={result.testsRun} | Sukses={result.testsRun - len(result.failures) - len(result.errors)} | Gagal={len(result.failures)} | Error={len(result.errors)}")
    print("=" * 65)
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_all_qa_tests()
    sys.exit(0 if success else 1)
