"""
FixNow Diagnostics - Crash Analyzer Test Suite
Memverifikasi fungsionalitas BugCheckDatabase, MinidumpDecoder biner sintetis,
Event Log reader fallback, dan inisialisasi antarmuka CrashAnalyzerTab (PySide6).
"""

import os
import sys
import tempfile
import unittest

# Pastikan PySide6 berjalan dalam mode headless/offscreen
os.environ["QT_QPA_PLATFORM"] = "offscreen"

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
if TEST_DIR not in sys.path:
    sys.path.insert(0, TEST_DIR)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

import crash_analyzer_feature
from crash_analyzer_feature import (
    BugCheckDatabase,
    MinidumpDecoder,
    CrashSimulator,
    CrashAnalyzerTab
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


if __name__ == "__main__":
    unittest.main()
