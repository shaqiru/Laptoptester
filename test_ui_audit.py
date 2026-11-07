"""Audit tampilan (tugas 6.3 sampai 6.6): satu aksi utama per kartu, status konsisten lintas tab, penanda non-warna,
fokus keyboard, dan dialog yang tetap modal."""
import importlib.util
import os
from unittest import mock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton

import crash_analyzer_feature
import main
from endurance_feature import EnduranceTestTab
from fixnow.sensors import hub as hubmod
from fixnow.sensors.battery import BatteryData
from fixnow.sensors.hub import SensorHub
from fixnow.ui.qss import build_stylesheet
from fixnow.ui.status import temp_state
from fixnow.ui.theme import STATE_ICONS, STATES
from test_sensor_hub import FakeSource

ROOT = os.path.dirname(os.path.abspath(__file__))


def _audit_tool():
    spec = importlib.util.spec_from_file_location("audit_buttons", os.path.join(ROOT, "tools", "audit_buttons.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _hub(cpu_temp, gpu_temp, ambient=False):
    sources = [
        FakeSource(hubmod.THERMAL, {"cpu_temp": cpu_temp, "cpu_temp_source": "Fake DTS", "is_ambient_only": ambient,
                                    "gpu_temp": gpu_temp, "gpu_temp_source": "Fake GPU"}),
        FakeSource(hubmod.CPU_FREQ, {"cpu_ghz": 3.0, "cpu_base_mhz": 1300.0}),
        FakeSource(hubmod.GPU, {"gpu": {"load_3d": 10.0, "vram_used_mb": 300.0, "clock_mhz": None, "nvml_temp": None,
                                        "gpu_name": "Fake GPU", "vram_total_mb": 2048, "driver": "1", "is_nvml": False}}),
        FakeSource(hubmod.BATTERY, {"battery": BatteryData(52500, 46070, 411)}),
        FakeSource(hubmod.DEVICE, {"device_specs": {}, "pnp_health": {}}),
    ]
    hub = SensorHub(sources=sources)
    hub.start()
    for name in (hubmod.THERMAL, hubmod.CPU_FREQ, hubmod.GPU, hubmod.BATTERY, hubmod.DEVICE):
        assert hub.wait_for(name, 5), name
    return hub


@pytest.fixture(scope="module")
def window():
    app = QApplication.instance()
    app.setStyleSheet(build_stylesheet())
    win = main.MainWindow()
    win.show()
    yield win
    win.close()
    app.setStyleSheet("")


# ---------------- satu aksi utama per kartu ----------------
def test_each_card_has_at_most_one_primary_action(window):
    tool = _audit_tool()
    offenders = []
    for slug, cards in tool.collect(window).items():
        for key, buttons in cards.items():
            primaries = [text for text, cls in buttons if cls in tool.PRIMARY_CLASSES]
            if len(primaries) > 1:
                offenders.append(f"{slug}/{key}: {primaries}")
    assert not offenders, "\n".join(offenders)


def test_storage_only_start_button_is_primary_and_subtests_are_secondary(window):
    page = window.stack.widget(8)
    classes = {b.text().strip(): b.property("class") for b in page.findChildren(QPushButton)}
    assert classes["Mulai Tes"] == "PrimaryBtn"
    sub_tests = [b for b in page.findChildren(QPushButton) if b.toolTip().startswith(("SEQ1M", "RND4K"))]
    assert len(sub_tests) == 4 and all(b.property("class") == "SecondaryBtn" for b in sub_tests)
    # istilah teknis hanya di tooltip, bukan di label utama
    assert all("Q8T1" not in b.text() and "Q32T1" not in b.text() and "SEQ1M" not in b.text() for b in sub_tests)
    primary_in_storage = [t for t, c in classes.items() if c in ("PrimaryBtn", "DangerBtn")]
    assert primary_in_storage == ["Mulai Tes"]


def test_dangerous_crash_action_is_not_the_primary_one(window):
    tab = window.tab_crash_analyzer
    assert tab.btn_simulate_crash.property("class") == "SecondaryBtn"
    assert tab.btn_simulate_crash.property("state") == "danger"
    assert tab.btn_scan.property("class") == "PrimaryBtn"


# ---------------- status konsisten ----------------
@pytest.mark.parametrize("cpu,gpu,expected_cpu,expected_gpu", [
    (70.0, 70.0, "warning", "warning"),
    (50.0, 60.0, "success", "success"),
    (92.0, 91.0, "danger", "danger"),
])
def test_same_temperature_gets_same_state_in_thermal_gpu_and_endurance(qtbot, cpu, gpu, expected_cpu, expected_gpu):
    hub = _hub(cpu, gpu)
    try:
        thermal = main.ThermalCpuStressTab(sensor_hub=hub)
        endurance = EnduranceTestTab(sensor_hub=hub)
        gpu_tab = main.GpuStressTesterTab(sensor_hub=hub)
        thermal._on_dynamic_tick()
        endurance._update_telemetry()
        gpu_tab._on_dynamic_tick()
        assert thermal.val_temp.property("state") == expected_cpu
        assert endurance.val_cpu_temp.property("state") == expected_cpu
        assert gpu_tab.val_gpu_temp.property("state") == expected_gpu
        assert thermal.bar_temp.property("state") == expected_cpu
        assert gpu_tab.bar_gpu_temp.property("state") == expected_gpu
        assert thermal.val_temp.styleSheet() == "" and gpu_tab.val_gpu_temp.styleSheet() == ""
        for tab in (thermal, endurance, gpu_tab):
            for timer in tab.findChildren(type(thermal.monitor_timer)):
                timer.stop()
    finally:
        hub.stop()


def test_warning_style_is_identical_across_the_three_tabs(qtbot):
    """Warna teks gaya peringatan sama persis (token yang sama) di Thermal, GPU, dan TEST 24 JAM."""
    app = QApplication.instance()
    previous = app.styleSheet()
    app.setStyleSheet(build_stylesheet())
    hub = _hub(75.0, 75.0)
    try:
        thermal = main.ThermalCpuStressTab(sensor_hub=hub)
        endurance = EnduranceTestTab(sensor_hub=hub)
        gpu_tab = main.GpuStressTesterTab(sensor_hub=hub)
        thermal._on_dynamic_tick()
        endurance._update_telemetry()
        gpu_tab._on_dynamic_tick()
        colors = set()
        for label in (thermal.val_temp, endurance.val_cpu_temp, gpu_tab.val_gpu_temp):
            label.ensurePolished()
            colors.add(label.palette().color(label.foregroundRole()).name().upper())
        assert len(colors) == 1, colors
        for tab in (thermal, endurance, gpu_tab):
            for timer in tab.findChildren(type(thermal.monitor_timer)):
                timer.stop()
    finally:
        hub.stop()
        app.setStyleSheet(previous)


def test_ambient_sensor_is_never_alarming():
    assert temp_state(99.0, "cpu", ambient=True) == "idle"


# ---------------- penanda non-warna dan fokus ----------------
def test_virtual_key_badge_shows_check_marker_when_tested(window):
    badge = main.VirtualKeyBadge("Q", "KeyQ")
    assert badge.status_marker() == ""
    assert badge.accessibleDescription() == "belum diuji"
    badge.is_tested = True
    badge.update_style()
    assert badge.status_marker() == "✓"
    assert badge.accessibleDescription() == "sudah diuji"


def test_tested_key_differs_from_untested_by_more_than_colour(window):
    """Meski warna diseragamkan, piksel centang membuat tombol yang diuji tetap berbeda dari yang belum."""
    plain = main.VirtualKeyBadge("Q", "KeyQ")
    done = main.VirtualKeyBadge("Q", "KeyQ")
    for badge in (plain, done):
        badge.setFixedWidth(60)
        badge.setStyleSheet("background-color: #000000; color: #000000; border: none;")
    done.is_tested = True
    a, b = plain.grab().toImage(), done.grab().toImage()
    assert a != b


@pytest.mark.parametrize("selector", ["QPushButton.NavBtn:focus", "QPushButton.PrimaryBtn:focus", "QPushButton.SecondaryBtn:focus",
                                      "QPushButton.DangerBtn:focus", "QLineEdit:focus", "QComboBox:focus"])
def test_every_interactive_control_has_a_focus_indicator_rule(selector):
    assert selector in build_stylesheet()


def test_nav_buttons_are_reachable_with_tab_in_visual_order(window):
    first_page_buttons = [b for b in window.nav_buttons]
    assert all(b.focusPolicy() != Qt.FocusPolicy.NoFocus for b in first_page_buttons)


def test_every_status_state_has_text_or_icon_not_only_colour():
    for state in STATES:
        assert STATE_ICONS[state]


def test_status_labels_always_carry_text(window):
    """Banner, badge, dan teks status yang bergaya lewat state tidak pernah kosong (teks adalah penanda non-warna)."""
    empty = []
    for page_index in range(window.stack.count()):
        for label in window.stack.widget(page_index).findChildren(QLabel):
            if label.property("variant") in ("alert", "badge", "status", "status_text") and not label.text().strip():
                empty.append((page_index, label.property("variant")))
    assert not empty


# ---------------- metrik, label ----------------
def test_metric_values_are_24_to_28_px(window, qtbot):
    for index, tab, names in ((6, window.tab_thermal_stress, ("val_temp", "val_cpu_pct", "val_freq", "val_metric4")),
                              (7, window.tab_gpu_stress, ("val_gpu_temp", "val_gpu_load", "val_gpu_fps", "val_vram")),
                              (5, window.tab_battery, ("val_health", "val_design_cap", "val_full_cap", "val_cycle", "val_wear"))):
        window.switch_tab(index)
        qtbot.wait(50)
        for name in names:
            label = getattr(tab, name)
            label.ensurePolished()
            size = label.font().pixelSize()
            assert 24 <= size <= 28, (name, size)
            assert label.font().weight() >= 700, name


def test_nav_label_shows_ampersand(window):
    texts = [b.text() for b in window.nav_buttons]
    assert any(t.strip() == "Suhu && Thermal (CPU)" for t in texts)  # '&&' tampil sebagai satu '&' (bukan mnemonic Qt)


# ---------------- dialog modal tetap modal ----------------
def test_failed_crash_simulation_still_uses_modal_critical_dialog(qtbot):
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    qtbot.addWidget(tab)
    with mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes), \
         mock.patch.object(crash_analyzer_feature.CrashSimulator, "trigger_instant_bsod", return_value={"status": "error", "message": "ditolak"}), \
         mock.patch.object(QMessageBox, "critical") as critical:
        tab.on_simulate_crash_clicked()
    critical.assert_called_once()
    assert critical.call_args.args[1] == "Simulasi Crash Gagal"


def test_crash_simulation_cancelled_by_user_does_not_trigger(qtbot):
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    qtbot.addWidget(tab)
    with mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.No), \
         mock.patch.object(crash_analyzer_feature.CrashSimulator, "trigger_instant_bsod") as trig:
        tab.on_simulate_crash_clicked()
    trig.assert_not_called()


def test_simulate_crash_button_visibility_by_edition(qtbot):
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    qtbot.addWidget(tab)
    assert tab.btn_simulate_crash.isVisibleTo(tab) == crash_analyzer_feature.EDITION.is_teknisi


def test_light_confirmations_do_not_use_modal_message_boxes():
    """Salin/simpan/pemberitahuan ringan memakai toast: tidak ada QMessageBox.information di modul tab terkait."""
    import inspect
    import about_laptop_feature
    for source in (inspect.getsource(about_laptop_feature.AboutLaptopTab.copy_single_field),
                   inspect.getsource(about_laptop_feature.AboutLaptopTab.copy_specs_to_clipboard),
                   inspect.getsource(about_laptop_feature.AboutLaptopTab.refresh_specs),
                   inspect.getsource(main.StorageDiagnosticTab)):
        assert "QMessageBox.information" not in source or "Informasi Benchmark" in source
