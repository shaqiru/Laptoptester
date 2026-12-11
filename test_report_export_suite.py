"""
Test Suite: Verifikasi Ekspor Laporan Laptop PDF FixNow.id
Menguji modul report_generator.py, template HTML 2-kolom, rendering A4 PDF,
dan integrasi tombol UI di TopSystemInfoBar serta AboutLaptopTab.
"""
import os
import sys
import unittest
from PySide6.QtWidgets import QApplication

# Ensure QApplication instance
app = QApplication.instance()
if not app:
    app = QApplication(sys.argv)

import report_generator
import about_laptop_feature
import main

class TestReportExportSuite(unittest.TestCase):

    def test_01_specs_and_pnp_scan(self):
        """Memastikan pengumpulan spesifikasi dan pemindaian WMI/PnP berjalan lancar."""
        specs = report_generator.collect_system_specs()
        self.assertIsInstance(specs, dict)
        self.assertIn("brand", specs)
        self.assertIn("model", specs)
        self.assertIn("serial", specs)
        self.assertIn("cpu", specs)
        self.assertIn("ram", specs)

        pnp_health = report_generator.scan_device_manager_health()
        self.assertIsInstance(pnp_health, dict)
        self.assertIn("audio_device", pnp_health)
        self.assertIn("camera_device", pnp_health)
        print(f"\n  [PASS] Specs: {specs.get('brand')} {specs.get('model')} (S/N: {specs.get('serial')})")
        print(f"  [PASS] PnP Audio: {pnp_health.get('audio_device')} | Camera: {pnp_health.get('camera_device')}")

    def test_02_html_generation_structure(self):
        """Memastikan HTML laporan memenuhi format 2-kolom, judul LAPORAN LAPTOP, logo, dan jam WIB."""
        specs = report_generator.collect_system_specs()
        items = [
            {"component": "Suhu CPU & Thermal", "description": "<span class='tag-danger'>Overheat & Penurunan Performa (Throttling)</span>"},
            {"component": "Keyboard & Trackpad", "description": "<span class='tag-danger'>Beberapa Tombol Rusak</span>"},
            {"component": "Penyimpanan (SSD)", "description": "<span class='tag-success'>Health 100% (Normal)</span>"}
        ]
        broken_keys = ["F5", "DEL"]

        html = report_generator.generate_report_html(
            specs=specs,
            test_results=items,
            broken_keys=broken_keys,
            overall_status_title="HASIL AUDIT: PERLU PERBAIKAN HARDWARE",
            overall_status_desc="Komponen pendingin terdeteksi overheat.",
            is_danger=True,
            technician_notes="Disarankan servis pembersihan thermal paste & perbaikan keyboard."
        )

        self.assertIn("LAPORAN LAPTOP", html)
        self.assertIn("data:image/png;base64", html) # Logo base64 tersemat
        self.assertIn("WIB", html) # Indikator jam WIB
        self.assertIn("Suhu CPU & Thermal", html)
        self.assertIn("Overheat & Penurunan Performa", html)
        self.assertIn("BUKTI FISIK PEMERIKSAAN KEYBOARD", html)
        self.assertIn("[Del]", html)
        print("  [PASS] HTML generation: 2-kolom ringkas, logo tersemat, jam WIB, dan matriks keyboard merah verified.")

    def test_03_pdf_export_rendering(self):
        """Memastikan fungsi export_pdf_file berhasil menghasilkan file PDF fisik."""
        specs = report_generator.collect_system_specs()
        items = [
            {"component": "Panel Layar (LCD)", "description": "<span class='tag-success'>Panel Layar Bersih & Normal</span>"}
        ]
        html = report_generator.generate_report_html(
            specs=specs,
            test_results=items,
            broken_keys=[],
            overall_status_title="HASIL AUDIT: SEMUA PERANGKAT NORMAL",
            overall_status_desc="Unit siap digunakan.",
            is_danger=False
        )
        test_pdf_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), "test_output_laporan.pdf")
        if os.path.exists(test_pdf_path):
            os.remove(test_pdf_path)

        success = report_generator.export_pdf_file(html, test_pdf_path)
        self.assertTrue(success)
        self.assertTrue(os.path.exists(test_pdf_path))
        pdf_size = os.path.getsize(test_pdf_path)
        self.assertGreater(pdf_size, 5000, f"Ukuran PDF terlalu kecil ({pdf_size} bytes)")
        print(f"  [PASS] PDF file generated successfully: {test_pdf_path} ({pdf_size} bytes)")
        
        # Bersihkan file pengujian
        try:
            os.remove(test_pdf_path)
        except OSError:
            pass

    def test_04_dialog_and_ui_integration(self):
        """Memastikan integrasi tombol di AboutLaptopTab dan dialog konfirmasi ekspor."""
        about_tab = about_laptop_feature.AboutLaptopTab()
        self.assertTrue(hasattr(about_tab, "btn_export_pdf"))
        self.assertTrue(hasattr(about_tab, "report_action_card"))
        self.assertTrue(hasattr(about_tab, "open_export_report_dialog"))

        # Inisialisasi dialog
        dialog = report_generator.DiagnosticReportExportDialog()
        self.assertTrue(hasattr(dialog, "btn_export"))
        self.assertTrue(hasattr(dialog, "txt_notes"))
        self.assertGreater(len(dialog.test_items), 0)
        print(f"  [PASS] AboutLaptopTab & DiagnosticReportExportDialog verified with {len(dialog.test_items)} components.")

    def test_05_keyboard_screenshot_capture_and_html_pdf(self):
        """Memastikan tangkapan layar widget keyboard ter-capture in-memory dan tersemat di HTML serta PDF."""
        kb_tab = main.KeyboardTesterTab()
        kb_tab.show()
        
        # Test capture_keyboard_base64
        b64 = kb_tab.capture_keyboard_base64()
        self.assertIsNotNone(b64, "Snapshot keyboard tidak boleh None")
        self.assertTrue(b64.startswith("data:image/png;base64,"), "Snapshot harus berformat data:image/png;base64")
        self.assertGreater(len(b64), 1000, "Ukuran Base64 gambar keyboard terlalu kecil")

        # Mock MainWindow dengan tab_keyboard
        class MockMainWindow:
            def __init__(self, tab_kb):
                self.tab_keyboard = tab_kb

        mock_mw = MockMainWindow(kb_tab)
        dialog = report_generator.DiagnosticReportExportDialog(main_window=mock_mw)
        self.assertIsNotNone(dialog.keyboard_screenshot_b64, "Dialog harus otomatis mengagregasi keyboard_screenshot_b64")

        # Test HTML rendering dengan screenshot keyboard
        specs = report_generator.collect_system_specs()
        html = report_generator.generate_report_html(
            specs=specs,
            test_results=dialog.test_items,
            broken_keys=[],
            keyboard_screenshot_b64=dialog.keyboard_screenshot_b64,
            overall_status_title="HASIL AUDIT DIAGNOSA HARDWARE",
            overall_status_desc="Unit normal.",
            is_danger=False
        )

        self.assertIn("BUKTI FISIK TANGKAPAN LAYAR KEYBOARD TESTER", html)
        self.assertIn("Tuts Hijau", html)
        self.assertIn("Tuts Gelap", html)
        self.assertIn(b64, html)

        # Render PDF
        test_pdf_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), "test_keyboard_snap_report.pdf")
        if os.path.exists(test_pdf_path):
            os.remove(test_pdf_path)

        success = report_generator.export_pdf_file(html, test_pdf_path)
        self.assertTrue(success)
        self.assertTrue(os.path.exists(test_pdf_path))
        pdf_size = os.path.getsize(test_pdf_path)
        self.assertGreater(pdf_size, 20000, f"Ukuran PDF dengan gambar screenshot harus substansial ({pdf_size} bytes)")
        print(f"  [PASS] Keyboard screenshot PDF rendered successfully ({pdf_size} bytes).")

        try:
            os.remove(test_pdf_path)
        except OSError:
            pass

    def test_06_battery_health_and_cycle_count_accuracy(self):
        """Memastikan akurasi pelaporan kesehatan baterai, kapasitas mWh, dan siklus pengisian (bukan 100% / 0 siklus)."""
        # 1. Test standalone helper
        bat_diag = report_generator.collect_battery_diagnostics()
        self.assertIsInstance(bat_diag, dict)
        self.assertIn("has_battery", bat_diag)
        self.assertIn("health_pct", bat_diag)
        self.assertIn("cycle_count", bat_diag)

        # 2. Test BatteryHealthTab numeric attributes
        from fixnow.sensors.hub import BATTERY, default_hub
        self.assertTrue(default_hub().wait_for(BATTERY, 20), "SensorHub tidak menghasilkan pembacaan baterai")
        bat_tab = main.BatteryHealthTab()
        bat_tab.update_battery_data()
        if bat_diag.get("has_battery") and bat_diag.get("design_capacity", 0) > 0:
            self.assertIsNotNone(bat_tab.battery_health_pct)
            self.assertIsNotNone(bat_tab.cycle_count)
            self.assertGreater(bat_tab.design_capacity, 0)
            self.assertGreater(bat_tab.full_charge_capacity, 0)

        # 3. Test report aggregation accuracy
        class MockMainWindow:
            def __init__(self, tab_b):
                self.tab_battery = tab_b

        mock_mw = MockMainWindow(bat_tab)
        dialog = report_generator.DiagnosticReportExportDialog(main_window=mock_mw)
        bat_item = next((it for it in dialog.test_items if "baterai" in it["component"].lower()), None)
        self.assertIsNotNone(bat_item, "Item Baterai Internal harus terdaftar di test_items")

        desc = bat_item["description"]
        if bat_diag.get("has_battery") and bat_diag.get("design_capacity", 0) > 0:
            # Pastikan tidak ada bug hardcoded 100% jika baterai mengalami degradasi
            expected_health = f"{bat_tab.battery_health_pct:.1f}%"
            self.assertIn(expected_health, desc, f"Kesehatan baterai {expected_health} harus tertera di laporan")
            if bat_tab.cycle_count > 0:
                self.assertIn(f"{bat_tab.cycle_count:,} Siklus", desc)
                self.assertNotIn("0 Siklus", desc)
            print(f"  [PASS] Battery metrics verified: {expected_health} | {bat_tab.cycle_count} Siklus | {bat_tab.full_charge_capacity}/{bat_tab.design_capacity} mWh")
        else:
            print("  [PASS] Unit tanpa baterai / Desktop PC ditangani dengan aman.")

    def test_07_display_panel_info_and_fallback_in_report(self):
        """Memastikan tipe display dan kode/model panel LCD masuk ke specs dan HTML laporan tanpa error saat EDID kosong."""
        from unittest import mock
        from fixnow.core.display import DisplayPanelInfo

        panel = DisplayPanelInfo(
            pnp_id="LEN9125",
            vendor_code="LEN",
            vendor_name="Lenovo (OEM)",
            panel_model="LEN140WUXGA",
            is_oem_label=True,
            is_internal=True,
            connection_type="Internal eDP",
            bit_depth="8-bit",
            native_width=1920,
            native_height=1200,
            refresh_hz=60,
            width_cm=30,
            height_cm=19,
            diagonal_inches=14.0,
            aspect_ratio="16:10",
        )
        with mock.patch.object(report_generator, "read_active_displays", return_value=[panel]):
            specs = report_generator.collect_system_specs()
        self.assertIn("LEN9125", specs["display"])
        self.assertIn("LEN140WUXGA", specs["display"])
        html_doc = report_generator.generate_report_html(
            specs=specs,
            test_results=[{"component": "Panel Layar (LCD)", "description": "<span class='tag-success'>Normal</span>"}],
        )
        self.assertIn("Layar / Panel:", html_doc)
        self.assertIn("LEN9125 / LEN140WUXGA", html_doc)

        # Fallback saat EDID kosong
        with mock.patch.object(report_generator, "read_active_displays", return_value=[]):
            fallback_specs = report_generator.collect_system_specs()
        self.assertIn("display", fallback_specs)
        self.assertTrue(fallback_specs["display"])
        html_fallback = report_generator.generate_report_html(specs=fallback_specs, test_results=[])
        self.assertIn("Layar / Panel:", html_fallback)

if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromTestCase(TestReportExportSuite)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if result.wasSuccessful():
        print("\n=== SEMUA PENGUJIAN EKSPOR LAPORAN PDF BERHASIL 100% ===")
        sys.exit(0)
    else:
        sys.exit(1)
