"""Uji otomatis untuk baris parity yang sebelumnya hanya diperiksa probe (tugas 7.1).

Setiap uji memakai data tiruan sehingga tidak bergantung pada hardware laptop uji. Nomor baris merujuk ke
docs/parity-matrix.md; peta lengkap baris ke uji ada di docs/parity-tests.json.
"""
import ctypes
import os
import re
import tempfile
import time
from unittest import mock

import pytest
from PySide6.QtWidgets import QApplication, QFrame, QMessageBox

import about_laptop_feature
import crash_analyzer_feature
import endurance_feature
import main
import report_generator
from fixnow.sensors.hub import SensorSnapshot
from fixnow.ui.qss import build_stylesheet


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)


# ---------------- cpu-frequency-telemetry ----------------
def test_row02_base_clock_falls_back_tier_by_tier_without_crashing():
    class _NoPower:
        def __getattr__(self, _):
            raise OSError("powrprof dinonaktifkan")

    real_windll = ctypes.windll

    class _Windll:
        def __getattr__(self, name):
            return _NoPower() if name == "powrprof" else getattr(real_windll, name)

    with mock.patch.object(main, "win32pdh", None):
        assert main.DynamicCpuFrequencyReader().base_mhz > 200
        with mock.patch.object(ctypes, "windll", _Windll()):
            assert main.DynamicCpuFrequencyReader().base_mhz > 200
            with mock.patch.object(main, "psutil", None), mock.patch.object(main, "wmi", None):
                assert main.DynamicCpuFrequencyReader().base_mhz > 200


# ---------------- crash-analyzer ----------------
def test_row06_disabled_crash_dump_shows_inactive_status_and_enable_button(qtbot):
    real_query = crash_analyzer_feature.winreg.QueryValueEx

    def fake_query(key, name):
        return (0, 4) if name == "CrashDumpEnabled" else real_query(key, name)

    with mock.patch.object(crash_analyzer_feature.winreg, "QueryValueEx", fake_query):
        tab = crash_analyzer_feature.CrashAnalyzerTab()
        qtbot.addWidget(tab)
        tab.show()
        tab.refresh_dump_status()
        pump(0.2)
    assert tab.lbl_pill_val.text() == "NONAKTIF"
    assert "Dinonaktifkan" in tab.lbl_status_desc.text()
    assert tab.btn_enable_dump.isVisible() and tab.btn_enable_dump.isEnabled()
    if getattr(tab, "scan_worker", None) is not None:
        tab.scan_worker.wait(15000)


def test_row08_empty_minidump_folder_reports_no_dump(qtbot):
    with tempfile.TemporaryDirectory() as folder:
        records = crash_analyzer_feature.MinidumpDecoder.scan_minidump_directory(folder)
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    qtbot.addWidget(tab)
    tab.populate_table([])
    assert records == []
    assert "Tidak ditemukan berkas crash dump (.dmp) maupun rekaman BSOD fatal" in tab.txt_summary.toPlainText()
    if getattr(tab, "scan_worker", None) is not None:
        tab.scan_worker.wait(15000)


# ---------------- diagnostic-report-pdf ----------------
def test_row17_overheat_peak_shows_throttling_status_and_advice(qtbot):
    thermal = main.ThermalCpuStressTab()
    qtbot.addWidget(thermal)
    thermal.monitor_timer.stop()
    thermal.peak_temp, thermal.baseline_temp = 91.0, 45.0

    class MainWindowStub:
        tab_thermal_stress = thermal

    dialog = report_generator.DiagnosticReportExportDialog(main_window=MainWindowStub())
    qtbot.addWidget(dialog)
    description = next(item["description"] for item in dialog.test_items if "Suhu" in item["component"])
    for needle in ("Overheat & Penurunan Performa (Throttling)", "Suhu Standar: 45.0", "Suhu Puncak: 91.0", "fan", "pasta termal"):
        assert needle in description, needle


# ---------------- endurance-testing ----------------
def _endurance_tab(qtbot):
    tab = endurance_feature.EnduranceTestTab()
    fd, path = tempfile.mkstemp(prefix="parity_endurance_", suffix=".json")
    os.close(fd)
    os.remove(path)
    tab.session_mgr = endurance_feature.SessionCheckpointManager()
    tab.session_mgr.filepath = path
    qtbot.addWidget(tab)
    return tab


def test_row23_manual_stop_asks_for_confirmation_and_respects_no(qtbot):
    tab = _endurance_tab(qtbot)
    tab.start_test()
    with mock.patch.object(endurance_feature.QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
        tab.toggle_action()
        assert question.called and tab.is_running
    with mock.patch.object(endurance_feature.QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        tab.toggle_action()
    assert not tab.is_running
    assert "Inactive" in tab.lbl_wakelock_status.text()
    tab.session_mgr.clear_checkpoint()


def test_row25_countdown_runs_in_real_time(qtbot):
    tab = _endurance_tab(qtbot)
    tab.start_test()
    before = tab.lbl_countdown.text()
    pump(2.3)
    after = tab.lbl_countdown.text()
    tab.stop_test(manual=True)
    tab.session_mgr.clear_checkpoint()
    assert before == "24:00:00" or before.startswith("23:59")
    assert after in ("23:59:58", "23:59:57", "23:59:56")
    assert "Progress" in tab.pbar.format()


def test_row26_completed_run_reports_passed_and_releases_wake_lock(qtbot):
    tab = _endurance_tab(qtbot)
    tab.target_seconds = 2
    with mock.patch.object(endurance_feature.QMessageBox, "information") as info:
        tab.start_test()
        pump(3.5)
        assert info.called
    checkpoint = tab.session_mgr.read_checkpoint() or {}
    assert tab.lbl_overall_status.text() == "PASSED (24 JAM SUKSES)"
    assert checkpoint.get("status") == "COMPLETED_PASSED"
    assert "Inactive" in tab.lbl_wakelock_status.text()
    tab.session_mgr.clear_checkpoint()


# ---------------- fluent-light-ui ----------------
def test_row34_brand_colors_and_white_cards(qtbot):
    qss = build_stylesheet().upper()
    for color in ("#0169E9", "#FFFFFF", "#25D366", "#000000", "#F4F4F4"):
        assert color in qss
    app = QApplication.instance()
    previous = app.styleSheet()
    app.setStyleSheet(build_stylesheet())
    try:
        tab = main.ThermalCpuStressTab()
        qtbot.addWidget(tab)
        tab.monitor_timer.stop()
        tab.resize(1000, 600)
        tab.show()
        pump(0.2)
        cards = [f for f in tab.findChildren(QFrame) if f.property("class") == "Card" and f.isVisible() and f.width() > 40]
        assert cards
        for card in cards:
            image = card.grab().toImage()
            assert image.pixelColor(4, image.height() // 2).name().upper() == "#FFFFFF"
    finally:
        app.setStyleSheet(previous)


def test_row35_card_rule_has_light_border_8px_radius_and_no_shadow(qtbot):
    rule = re.search(r"QFrame\.Card\s*\{([^}]*)\}", build_stylesheet())
    body = rule.group(1)
    assert "1px solid #E2E8F0" in body and "border-radius: 8px" in body
    window = main.MainWindow()
    qtbot.addWidget(window)
    from PySide6.QtWidgets import QGraphicsDropShadowEffect
    assert not window.findChildren(QGraphicsDropShadowEffect)


def test_row36_active_nav_pill_is_white_with_blue_left_border():
    rule = re.search(r"QPushButton\.NavBtn:checked\s*\{([^}]*)\}", build_stylesheet())
    body = " ".join(rule.group(1).split()).upper()
    assert "#FFFFFF" in body and "#0169E9" in body and "BORDER-LEFT: 3PX SOLID" in body


def test_row39_nav_header_and_card_titles_are_enterprise_labels(qtbot):
    window = main.MainWindow()
    qtbot.addWidget(window)
    labels = [label.text() for label in window.findChildren(main.QLabel)]
    assert "HARDWARE SUITE • ENTERPRISE" in labels
    assert "Thermal Monitor & CPU Stress Diagnostic" in labels
    assert not any("beta" in button.text().lower() for button in window.nav_buttons)
    texts = [button.text().strip().replace("&&", "&") for button in window.nav_buttons]
    assert "Suhu & Thermal (CPU)" in texts


def test_row40_standby_modules_show_short_badge_without_instructions(qtbot):
    thermal = main.ThermalCpuStressTab()
    gpu = main.GpuStressTesterTab()
    for tab in (thermal, gpu):
        qtbot.addWidget(tab)
    thermal._on_dynamic_tick()
    assert thermal.lbl_verdict_banner.text() == "● Siap Diuji"
    assert gpu.lbl_verdict_banner.text() == "● Siap Diuji"
    assert thermal.lbl_status_badge.text() == "Status: Standby"
    thermal.monitor_timer.stop()
    gpu.monitor_timer.stop()


def test_row41_temperature_above_95_stops_stress_and_shows_emergency_banner(qtbot):
    # Setelah 1.2 (cpu-gpu-benchmark): 95°C membuka jendela 4 detik; plateau di atas 95°C menghentikan uji.
    thermal = main.ThermalCpuStressTab()
    qtbot.addWidget(thermal)
    thermal.start_stress_test()
    fake = SensorSnapshot(cpu_temp=96.0, cpu_temp_source="CPU Package (tiruan)", is_ambient_only=False, cpu_ghz=3.0,
                          ready=frozenset({"thermal"}))
    clock = iter(range(100, 200))
    with mock.patch.object(main, "_guard_clock", lambda: float(next(clock))),             mock.patch.object(thermal.hub, "snapshot", return_value=fake):
        for _ in range(4):
            thermal._on_dynamic_tick()
            assert thermal.is_stress_running
        thermal._on_dynamic_tick()
    assert not thermal.is_stress_running
    banner = thermal.lbl_verdict_banner
    assert banner.text().startswith("⚠️ PROTEKSI DARURAT")
    assert banner.property("state") == "danger" and banner.property("emphasis") == "strong"
    thermal.monitor_timer.stop()


def test_row42_report_card_has_one_title_and_one_button(qtbot):
    with mock.patch.object(about_laptop_feature.AboutLaptopTab, "load_specs_hybrid", lambda self: None):
        tab = about_laptop_feature.AboutLaptopTab()
    qtbot.addWidget(tab)
    texts = [label.text() for label in tab.report_action_card.findChildren(main.QLabel) if re.search(r"\w", label.text())]
    buttons = [button.text() for button in tab.report_action_card.findChildren(main.QPushButton)]
    assert texts == ["Laporan Laptop Resmi FixNow (PDF A4)"]
    assert len(buttons) == 1


# ---------------- laptop-hardware-specifications ----------------
def test_row51_about_tab_fast_path_is_instant_and_does_not_block_gui(qtbot):
    start = time.perf_counter()
    about_laptop_feature.LaptopSpecCollector.get_tier1_fast_specs()
    assert time.perf_counter() - start < 0.1
    cached = about_laptop_feature.LaptopSpecCollector.get_tier1_fast_specs()
    previous = about_laptop_feature._GLOBAL_SPECS_CACHE
    about_laptop_feature._GLOBAL_SPECS_CACHE = dict(cached)
    try:
        start = time.perf_counter()
        tab = about_laptop_feature.AboutLaptopTab()
        elapsed = time.perf_counter() - start
        qtbot.addWidget(tab)
    finally:
        about_laptop_feature._GLOBAL_SPECS_CACHE = previous
    assert elapsed < 1.0


# ---------------- storage-diagnostics ----------------
def _drive(**overrides):
    base = {
        "device_id": "0", "model": "Fake NVMe 512GB", "drive_type": "NVMe SSD", "bus_type": "NVMe", "size_bytes": 512 * 1024 ** 3,
        "capacity": "477 GB", "serial": "SN-0001", "firmware": "1.0", "drive_letters": ["C:"], "health_raw": "healthy",
        "temperature": 40, "wear_percent": 3, "percentage_used": 3, "available_spare": 100, "power_on_hours": 100, "power_cycles": 10,
        "reallocated_sectors": 0, "pending_sectors": 0, "uncorrectable_sectors": 0, "tbw": "1 TB", "reads_tb": "1 TB",
        "host_reads_gb": 1024, "host_writes_gb": 1024, "standard": "NVM Express 1.4", "features": "S.M.A.R.T.",
        "interface": "NVM Express", "transfer_mode": "PCIe", "rotation_rate": "---- (SSD)", "unsafe_shutdowns": 0,
    }
    base.update(overrides)
    base.update(main.StorageDetector.evaluate_storage_health(base))
    return base


@pytest.fixture
def storage_tab(qtbot):
    with mock.patch.object(main.StorageDiagnosticTab, "refresh_drives", lambda self: None):
        tab = main.StorageDiagnosticTab()
    qtbot.addWidget(tab)
    tab.chk_audio_alert.setChecked(False)
    yield tab
    tab.shutdown()


def test_row56_clean_drive_verdict_is_good():
    result = main.StorageDetector.evaluate_storage_health(
        {"health_raw": "healthy", "wear_percent": 3, "reallocated_sectors": 0, "pending_sectors": 0, "uncorrectable_sectors": 0})
    assert result["verdict"] == "GOOD" and result["health_pct"] == 97


def test_row57_bad_sectors_make_verdict_critical_and_badge_bad(storage_tab):
    drive = _drive(reallocated_sectors=4, pending_sectors=1)
    assert drive["verdict"] == "CRITICAL"
    storage_tab._on_drives_loaded([drive])
    assert storage_tab.lbl_health_val.text() == "Bad"
    assert storage_tab.frame_health.property("state") == "danger"


def test_row58_critical_drive_shows_banner_and_plays_alarm(storage_tab):
    storage_tab.show()
    storage_tab.chk_audio_alert.setChecked(True)
    drive = _drive(reallocated_sectors=4, pending_sectors=1)
    with mock.patch.object(main.winsound, "MessageBeep") as beep:
        storage_tab._on_drives_loaded([drive])
        pump(0.2)
    assert storage_tab.banner_critical.isVisible()
    assert beep.call_count == 1 and beep.call_args[0][0] == main.winsound.MB_ICONHAND


def test_row53_drive_selection_is_faster_than_one_second(storage_tab):
    storage_tab._on_drives_loaded([_drive()])
    start = time.perf_counter()
    storage_tab.on_drive_selected(0)
    assert time.perf_counter() - start < 1.0


def test_row61_recommendation_for_bad_sectors_mentions_backup_and_replacement():
    result = main.StorageDetector.evaluate_storage_health(
        {"health_raw": "healthy", "wear_percent": 3, "reallocated_sectors": 4, "pending_sectors": 1, "uncorrectable_sectors": 0})
    assert "BACKUP DATA" in result["recommendation"] and "penggantian unit" in result["recommendation"]


def test_row55_nvme_shows_percentage_used_and_available_spare(storage_tab):
    storage_tab._on_drives_loaded([_drive(percentage_used=4, available_spare=100)])
    assert storage_tab.val_pct_used.text() == "4 %"
    assert storage_tab.val_available_spare.text() == "100 %"
    labels = " ".join(label.text() for label in storage_tab.findChildren(main.QLabel))
    assert "Percentage Used" in labels and "Available Spare" in labels
    assert storage_tab.val_total_writes.text() != "--" and storage_tab.val_media_errors.text() == "0"
    storage_tab._on_drives_loaded([_drive(percentage_used=None, available_spare=None)])
    assert storage_tab.val_pct_used.text() == "--" and storage_tab.val_available_spare.text() == "--"
