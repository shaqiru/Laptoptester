"""
FixNow Diagnostics - Crash Analyzer Test Suite
Memverifikasi fungsionalitas BugCheckDatabase, MinidumpDecoder biner sintetis,
Event Log reader fallback, dan inisialisasi antarmuka CrashAnalyzerTab (PySide6).
"""

import os
import sys
import json
import tempfile
import unittest
from unittest import mock

# Pastikan PySide6 berjalan dalam mode headless/offscreen
os.environ["QT_QPA_PLATFORM"] = "offscreen"

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
if TEST_DIR not in sys.path:
    sys.path.insert(0, TEST_DIR)

from PySide6.QtWidgets import QApplication, QMessageBox

import crash_analyzer_feature
from crash_analyzer_feature import (
    BugCheckDatabase,
    MinidumpDecoder,
    CrashSimulator,
    CrashAnalyzerTab,
    CrashScanWorker
)


class TestCrashAnalyzerSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if cls.app is None:
            cls.app = QApplication(["--platform", "offscreen"])

    def test_01_bugcheck_database_lookup_and_normalization(self):
        """Memastikan BugCheckDatabase mengenali kode umum dan normalisasi berbagai format input."""
        # 1. WHEA_UNCORRECTABLE_ERROR (0x124)
        whea = BugCheckDatabase.get_bugcheck_info(0x00000124)
        self.assertEqual(whea["name"], "WHEA_UNCORRECTABLE_ERROR")
        self.assertEqual(whea["hardware_suspect"], "Sangat Tinggi")
        self.assertIn("Hardware", whea["category"])

        # 2. String format hex & decimal
        whea_str = BugCheckDatabase.get_bugcheck_info("0x124")
        self.assertEqual(whea_str["name"], "WHEA_UNCORRECTABLE_ERROR")

        whea_dec = BugCheckDatabase.get_bugcheck_info("292")
        self.assertEqual(whea_dec["name"], "WHEA_UNCORRECTABLE_ERROR")

        # 3. VIDEO_TDR_FAILURE (0x116)
        tdr = BugCheckDatabase.get_bugcheck_info(0x116)
        self.assertEqual(tdr["name"], "VIDEO_TDR_FAILURE")
        self.assertEqual(tdr["hardware_suspect"], "Sangat Tinggi")

        # 4. Unknown bugcheck fallback
        unknown = BugCheckDatabase.get_bugcheck_info(0xDEADBEEF)
        self.assertTrue(unknown["name"].startswith("UNKNOWN_BUGCHECK_"))
        self.assertEqual(unknown["code_hex"], "0xDEADBEEF")
        self.assertTrue(len(unknown["recommendations"]) > 0)
        print("  [PASS] BugCheckDatabase: Normalization & code mapping verified")

    def test_02_driver_lookup_and_crash_correlation(self):
        """Memverifikasi mapping driver pihak ketiga dan korelasi rekomendasi teknisi."""
        # Driver NVIDIA
        nv_driver = BugCheckDatabase.lookup_driver("nvlddmkm.sys")
        self.assertIsNotNone(nv_driver)
        self.assertIn("NVIDIA", nv_driver["vendor"])
        self.assertIn("GPU", nv_driver["category"])

        # Driver Wi-Fi Realtek
        rt_driver = BugCheckDatabase.lookup_driver(r"C:\Windows\System32\drivers\rtwlanu.sys")
        self.assertIsNotNone(rt_driver)
        self.assertEqual(rt_driver["filename"], "rtwlanu.sys")
        self.assertIn("Realtek", rt_driver["vendor"])

        # Analisis crash korelasi: 0x116 dengan nvlddmkm.sys
        res = BugCheckDatabase.analyze_crash(0x116, "nvlddmkm.sys", [0xFFFF80000001, 0x0])
        self.assertEqual(res["bugcheck_code"], "0x00000116")
        self.assertEqual(res["bugcheck_name"], "VIDEO_TDR_FAILURE")
        self.assertEqual(res["faulting_driver"], "nvlddmkm.sys")
        self.assertIn("NVIDIA", res["category"])
        self.assertTrue(len(res["recommendations"]) > 0)
        self.assertTrue(len(res["parameters"]) >= 2)
        print("  [PASS] Driver Lookup & Crash Correlation Analysis Verified")

    def test_03_synthetic_minidump_generator_and_binary_parser(self):
        """Memverifikasi pembuatan minidump sintetis MDMP dan parser biner MinidumpDecoder."""
        with tempfile.TemporaryDirectory() as tmpdir:
            dmp_path = os.path.join(tmpdir, "test_synthetic.dmp")
            created_path = CrashSimulator.create_synthetic_minidump(
                output_path=dmp_path,
                bugcheck_code=0x00000116,
                faulting_driver="nvlddmkm.sys",
                timestamp=1700000000
            )
            self.assertTrue(os.path.exists(created_path))
            self.assertGreater(os.path.getsize(created_path), 128)

            # Parse biner menggunakan MinidumpDecoder
            parsed = MinidumpDecoder.parse_dmp_file(created_path)
            self.assertEqual(parsed["status"], "OK")
            self.assertIn("MDMP", parsed["dump_format"])
            self.assertEqual(parsed["bugcheck_code_int"], 0x116)
            self.assertEqual(parsed["bugcheck_code"], "0x00000116")
            self.assertEqual(parsed["bugcheck_name"], "VIDEO_TDR_FAILURE")
            self.assertEqual(parsed["faulting_driver"], "nvlddmkm.sys")
            self.assertIn("parameters", parsed)
            self.assertTrue(len(parsed["parameters"]) > 0)

            # Test scanning direktori
            scanned = MinidumpDecoder.scan_minidump_directory(tmpdir)
            self.assertEqual(len(scanned), 1)
            self.assertEqual(scanned[0]["filename"], "test_synthetic.dmp")
            self.assertEqual(scanned[0]["bugcheck_name"], "VIDEO_TDR_FAILURE")
            print("  [PASS] Synthetic Minidump Generator & Binary Parser (MDMP) Verified")

    def test_04_crash_control_status_and_event_log_fallback(self):
        """Memverifikasi pembacaan status CrashControl registry dan pembacaan Event Log fallback."""
        status = MinidumpDecoder.get_crash_control_status()
        self.assertIsInstance(status, dict)
        self.assertIn("dump_enabled", status)
        self.assertIn("minidump_dir", status)
        self.assertIn("is_ready", status)

        # Uji pembacaan event log (graceful: tidak boleh melempar unhandled exception)
        events = MinidumpDecoder.read_event_log_crashes(max_events=3)
        self.assertIsInstance(events, list)
        print(f"  [PASS] Crash Control Status & Event Log Fallback (Found {len(events)} events)")

    def test_05_crash_simulator_dry_run(self):
        """Memastikan CrashSimulator dry_run berjalan aman tanpa memicu crash kernel sesungguhnya."""
        res = CrashSimulator.trigger_instant_bsod(dry_run=True)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["method"], "dry_run")
        print("  [PASS] CrashSimulator: Dry-run trigger verified safely")

    def test_06_crash_analyzer_ui_tab_initialization(self):
        """Memverifikasi inisialisasi antarmuka CrashAnalyzerTab, status banner, tabel, dan detail viewer."""
        tab = CrashAnalyzerTab()
        self.assertIsNotNone(tab.lbl_main_title)
        self.assertIsNotNone(tab.btn_scan)
        self.assertIsNotNone(tab.btn_enable_dump)
        self.assertIsNotNone(tab.btn_simulate_crash)
        self.assertIsNotNone(tab.table_crashes)
        self.assertIsNotNone(tab.txt_summary)

        # Uji populasi tabel dengan mock record
        mock_record = {
            "timestamp": "2026-10-06 09:00:00",
            "record_type": "Minidump File (.dmp)",
            "bugcheck_code": "0x00000124",
            "bugcheck_code_int": 0x124,
            "bugcheck_name": "WHEA_UNCORRECTABLE_ERROR",
            "faulting_driver": "stornvme.sys",
            "analysis": BugCheckDatabase.analyze_crash(0x124, "stornvme.sys")
        }
        tab.populate_table([mock_record])
        self.assertEqual(tab.table_crashes.rowCount(), 1)
        self.assertEqual(tab.lbl_records_count.text(), "1 insiden terdeteksi")

        # Seleksi baris dan verifikasi detail text
        tab.table_crashes.selectRow(0)
        self.assertIn("WHEA_UNCORRECTABLE_ERROR", tab.lbl_selected_code.text())
        detail_html = tab.txt_summary.toHtml()
        self.assertIn("Windows Hardware Error Architecture", detail_html)
        self.assertIn("stornvme.sys", detail_html)

        tab.deleteLater()
        print("  [PASS] CrashAnalyzerTab UI: Initialization, table population & detail view verified")

    # -------------------------------------------------------------
    # Windows Memory Diagnostic (mdsched.exe) integration
    # -------------------------------------------------------------
    @staticmethod
    def _memory_diag_event(message, event_id=1201, level=4, timestamp="2026-11-01 08:30:00"):
        return {
            "TimeCreated": timestamp,
            "Id": event_id,
            "ProviderName": "Microsoft-Windows-MemoryDiagnostics-Results",
            "Level": level,
            "LevelDisplayName": "Information" if level == 4 else "Error",
            "Message": message,
        }

    def test_07_memory_diagnostics_event_log_reader(self):
        """Memverifikasi pembacaan & klasifikasi hasil MemoryDiagnostics-Results dari mock Get-WinEvent."""
        # 1. Hasil lolos (Event ID 1201 & 1101)
        passed = [self._memory_diag_event("Windows Memory Diagnostic results: no errors were detected.")]
        fake = mock.Mock(stdout=json.dumps(passed), returncode=0)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake) as run_mock:
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "passed")
        self.assertEqual(res["event_id"], 1201)
        self.assertEqual(res["timestamp"], "2026-11-01 08:30:00")
        self.assertIn("LOLOS", res["summary"])
        if sys.platform == "win32":
            self.assertEqual(
                run_mock.call_args.kwargs.get("creationflags"),
                crash_analyzer_feature.subprocess.CREATE_NO_WINDOW,
            )

        passed_1101 = [self._memory_diag_event(
            "The Windows Memory Diagnostic tested the computer's memory and detected no errors",
            event_id=1101,
            level=4,
        )]
        fake = mock.Mock(stdout=json.dumps(passed_1101), returncode=0)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "passed")
        self.assertEqual(res["event_id"], 1101)

        # 2. Hasil mendeteksi kerusakan hardware (pesan error atau Event ID 1102 / 1202)
        # Teks dipakai hanya untuk event ID yang tidak dikenal; ID 1101/1201 selalu berarti lolos.
        failed = [self._memory_diag_event("Windows Memory Diagnostic detected hardware problems.", event_id=1301)]
        fake = mock.Mock(stdout=json.dumps(failed), returncode=0)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "error_detected")
        self.assertIn("PERINGATAN", res["summary"])

        for err_id in (1102, 1202):
            detail_err = [self._memory_diag_event("Detail kerusakan memori", event_id=err_id, level=2)]
            fake = mock.Mock(stdout=json.dumps(detail_err), returncode=0)
            with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
                res = MinidumpDecoder.read_memory_diagnostics_results()
            self.assertEqual(res["status"], "error_detected")
            self.assertEqual(res["event_id"], err_id)

        # 3. Event data biner (2001) dilewati jika ada event hasil (1201/1202) di bawahnya
        with_raw = [
            self._memory_diag_event("Windows Memory Diagnostic results", event_id=2001, level=4),
            self._memory_diag_event("The Windows Memory Diagnostic detected hardware errors.", event_id=1202, level=2),
        ]
        fake = mock.Mock(stdout=json.dumps(with_raw), returncode=0)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "error_detected")
        self.assertEqual(res["event_id"], 1202)

        # 4. Pengujian dibatalkan (Event ID 1103) -> unavailable dengan keterangan dibatalkan
        canceled = [self._memory_diag_event("The Windows Memory Diagnostic was canceled", event_id=1103, level=4)]
        fake = mock.Mock(stdout=json.dumps(canceled), returncode=0)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "unavailable")
        self.assertIn("dibatalkan", res["summary"])

        # 5. Belum pernah dijalankan (output kosong)
        fake = mock.Mock(stdout="", returncode=0)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "not_run")
        self.assertIsNone(res["event_id"])

        # 6. Pembacaan gagal (PowerShell non-zero / exception) -> unavailable, tidak melempar exception
        fake = mock.Mock(stdout="", returncode=1)
        with mock.patch.object(crash_analyzer_feature.subprocess, "run", return_value=fake):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "unavailable")

        with mock.patch.object(crash_analyzer_feature.subprocess, "run", side_effect=OSError("PowerShell tidak tersedia")):
            res = MinidumpDecoder.read_memory_diagnostics_results()
        self.assertEqual(res["status"], "unavailable")
        self.assertIn("tidak dapat dibaca", res["summary"])

        print("  [PASS] MemoryDiagnostics-Results Event Log reader & classification verified")

    def test_08_bugcheck_ram_related_flag_and_mdsched_advice(self):
        """Memverifikasi penanda ram_related dan saran mdsched.exe pada BugCheck terkait memori."""
        memory_mgmt = BugCheckDatabase.analyze_crash(0x0000001A)
        self.assertTrue(memory_mgmt["ram_related"])
        self.assertTrue(any("mdsched" in rec.lower() for rec in memory_mgmt["recommendations"]))

        page_fault = BugCheckDatabase.analyze_crash("0x50")
        self.assertTrue(page_fault["ram_related"])
        self.assertTrue(any("Windows Memory Diagnostic" in rec for rec in page_fault["recommendations"]))

        # BugCheck non-memori (GPU) tidak boleh ditandai RAM
        gpu = BugCheckDatabase.analyze_crash(0x00000116, "nvlddmkm.sys")
        self.assertFalse(gpu["ram_related"])
        self.assertFalse(any("mdsched" in rec.lower() for rec in gpu["recommendations"]))

        print("  [PASS] BugCheck ram_related flag & mdsched.exe recommendation context verified")

    def test_09_crash_scan_worker_emits_memory_diagnostics(self):
        """Memverifikasi CrashScanWorker membawa hasil MemoryDiagnostics-Results melalui sinyalnya."""
        memory_diag = {
            "status": "passed",
            "timestamp": "2026-11-01 08:30:00",
            "event_id": 1201,
            "summary": "Windows Memory Diagnostic terakhir LOLOS (tidak ada error).",
            "raw_message": "no errors were detected",
        }
        captured = []
        worker = CrashScanWorker()
        worker.finished_signal.connect(lambda records, status, diag: captured.append((records, status, diag)))

        with mock.patch.object(MinidumpDecoder, "get_all_crashes", return_value=[{"timestamp": "2026-11-01 08:00:00"}]), \
             mock.patch.object(MinidumpDecoder, "get_crash_control_status", return_value={"is_ready": True}), \
             mock.patch.object(MinidumpDecoder, "read_memory_diagnostics_results", return_value=memory_diag):
            worker.run()

        self.assertEqual(len(captured), 1)
        records, status, diag = captured[0]
        self.assertEqual(len(records), 1)
        self.assertTrue(status["is_ready"])
        self.assertEqual(diag["status"], "passed")
        worker.deleteLater()
        print("  [PASS] CrashScanWorker emits Memory Diagnostics status asynchronously")

    def test_10_memory_diag_ui_status_and_ram_context(self):
        """Memverifikasi label status uji RAM, tombol mdsched.exe, dan konteks RAM di panel detail."""
        tab = CrashAnalyzerTab()
        self.assertIsNotNone(tab.lbl_memory_diag)
        self.assertIsNotNone(tab.btn_run_memory_diag)
        self.assertIn("Uji RAM (mdsched.exe)", tab.btn_run_memory_diag.text())

        memory_diag = {
            "status": "error_detected",
            "timestamp": "2026-11-01 08:30:00",
            "event_id": 1201,
            "summary": "PERINGATAN: Windows Memory Diagnostic mendeteksi kerusakan hardware memori.",
            "raw_message": "detected hardware problems",
        }
        tab.update_memory_diag_display(memory_diag)
        self.assertIn("Terdeteksi Error", tab.lbl_memory_diag.text())
        self.assertIn("kerusakan hardware memori", tab.lbl_memory_diag.text())

        # Insiden RAM: panel detail wajib menampilkan konteks hasil MemoryDiagnostics-Results
        ram_record = {
            "timestamp": "2026-11-01 09:00:00",
            "record_type": "Minidump File (.dmp)",
            "bugcheck_code": "0x0000001A",
            "bugcheck_code_int": 0x1A,
            "bugcheck_name": "MEMORY_MANAGEMENT",
            "faulting_driver": "ntoskrnl.exe",
            "analysis": BugCheckDatabase.analyze_crash(0x1A, "ntoskrnl.exe"),
        }
        tab.populate_table([ram_record])
        tab.table_crashes.selectRow(0)
        detail_plain = tab.txt_summary.toPlainText()
        self.assertIn("Konteks Uji RAM Fisik", detail_plain)
        self.assertIn("Windows Memory Diagnostic", detail_plain)

        # Insiden non-RAM: tidak menampilkan konteks uji RAM
        gpu_record = {
            "timestamp": "2026-11-01 09:05:00",
            "record_type": "Minidump File (.dmp)",
            "bugcheck_code": "0x00000116",
            "bugcheck_code_int": 0x116,
            "bugcheck_name": "VIDEO_TDR_FAILURE",
            "faulting_driver": "nvlddmkm.sys",
            "analysis": BugCheckDatabase.analyze_crash(0x116, "nvlddmkm.sys"),
        }
        tab.populate_table([gpu_record])
        tab.table_crashes.selectRow(0)
        self.assertNotIn("Konteks Uji RAM Fisik", tab.txt_summary.toPlainText())

        tab.deleteLater()
        print("  [PASS] Memory Diagnostic status label, RAM button & contextual detail panel verified")

    def test_11_mdsched_confirmation_and_launch_guard(self):
        """Memverifikasi dialog konfirmasi, pembatalan, dan peluncuran subprocess.Popen mdsched.exe."""
        tab = CrashAnalyzerTab()
        # Jalur Administrator: mdsched.exe diluncurkan langsung lewat Popen.
        admin_patch = mock.patch.object(crash_analyzer_feature, "is_admin", return_value=True)
        admin_patch.start()
        self.addCleanup(admin_patch.stop)

        # 1. Konfirmasi disetujui -> subprocess.Popen dipanggil sekali
        with mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes), \
             mock.patch.object(crash_analyzer_feature.subprocess, "Popen") as popen:
            tab.on_run_memory_diag_clicked()
        popen.assert_called_once()

        # 2. Konfirmasi dibatalkan -> tidak ada eksekusi
        with mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.No), \
             mock.patch.object(crash_analyzer_feature.subprocess, "Popen") as popen:
            tab.on_run_memory_diag_clicked()
        popen.assert_not_called()

        # 3. Peluncuran gagal (mis. UAC ditolak) -> peringatan kritis, aplikasi tidak crash
        with mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes), \
             mock.patch.object(crash_analyzer_feature.subprocess, "Popen", side_effect=OSError("akses ditolak")), \
             mock.patch.object(QMessageBox, "critical") as critical:
            tab.on_run_memory_diag_clicked()
        critical.assert_called_once()
        self.assertEqual(critical.call_args.args[1], "Uji RAM Gagal Diluncurkan")

        tab.deleteLater()
        print("  [PASS] mdsched.exe confirmation, cancel & subprocess launch guard verified")

    def test_12_mdsched_non_admin_requests_uac(self):
        """Tanpa Administrator, mdsched.exe (requireAdministrator) wajib diluncurkan lewat UAC, bukan Popen."""
        with mock.patch.object(crash_analyzer_feature, "is_admin", return_value=False), \
             mock.patch.object(crash_analyzer_feature.sys, "platform", "win32"), \
             mock.patch.object(crash_analyzer_feature.subprocess, "Popen") as popen, \
             mock.patch.object(crash_analyzer_feature, "run_elevated", return_value=42) as elevated:
            result = MinidumpDecoder.launch_memory_diagnostic()
        popen.assert_not_called()
        elevated.assert_called_once()
        self.assertTrue(elevated.call_args.args[0].lower().endswith("mdsched.exe"))
        self.assertEqual(result["status"], "launched")

        # UAC ditolak -> dibatalkan, tanpa dialog error kritis
        tab = CrashAnalyzerTab()
        with mock.patch.object(crash_analyzer_feature, "is_admin", return_value=False), \
             mock.patch.object(crash_analyzer_feature, "run_elevated", return_value=5), \
             mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes), \
             mock.patch.object(QMessageBox, "critical") as critical:
            self.assertEqual(MinidumpDecoder.launch_memory_diagnostic()["status"], "cancelled")
            tab.on_run_memory_diag_clicked()
        critical.assert_not_called()

        # Kode ShellExecute lain (mis. 2 = file tidak ditemukan) -> error
        with mock.patch.object(crash_analyzer_feature, "is_admin", return_value=False), \
             mock.patch.object(crash_analyzer_feature, "run_elevated", return_value=2):
            self.assertEqual(MinidumpDecoder.launch_memory_diagnostic()["status"], "error")
        tab.deleteLater()

    def test_13_memory_diag_event_id_overrides_text_and_level(self):
        """Event ID resmi menang atas teks terlokalisasi dan Level 0 (LogAlways)."""
        classify = MinidumpDecoder.classify_memory_diagnostics_result
        self.assertEqual(classify({"Id": 1201, "Level": 0, "Message": "x"})["status"], "passed")
        self.assertEqual(classify({
            "Id": 1201, "Level": 4,
            "Message": "Windows Memory Diagnostic tidak mendeteksi kesalahan apa pun",
        })["status"], "passed")
        self.assertEqual(classify({
            "Id": 1202, "Level": 2,
            "Message": "The Windows Memory Diagnostic tested the computer's memory and detected hardware errors.",
        })["status"], "error_detected")
        # Event tak dikenal: teks dan Level tetap dipakai sebagai cadangan
        self.assertEqual(classify({"Id": 9999, "Level": 2, "Message": ""})["status"], "error_detected")
        self.assertEqual(classify({"Id": 9999, "Level": 0, "Message": ""})["status"], "unavailable")
        self.assertEqual(classify({"Id": 9999, "Level": 4, "Message": "no errors"})["status"], "passed")


if __name__ == "__main__":
    unittest.main()
