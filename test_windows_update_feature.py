"""
Unit test suite untuk modul Windows Update Blocker (windows_update_feature.py).
Menguji UpdateBlockerEngine, struktur cadangan JSON baseline, serta widget antarmuka PySide6.
"""

import os
import json
import pytest
from unittest import mock
from PySide6.QtWidgets import QMessageBox

from windows_update_feature import (
    UpdateBlockerEngine, WindowsUpdateTab, TARGET_SERVICES, TARGET_TASKS,
    SERVICE_DISPLAY_NAMES, format_bytes
)


class TestUpdateBlockerEngine:
    def test_constants_and_target_services(self):
        assert len(TARGET_SERVICES) == 5
        assert "wuauserv" in TARGET_SERVICES
        assert "UsoSvc" in TARGET_SERVICES
        assert "WaaSMedicSvc" in TARGET_SERVICES
        assert "BITS" in TARGET_SERVICES
        assert "DoSvc" in TARGET_SERVICES

        for svc in TARGET_SERVICES:
            assert svc in SERVICE_DISPLAY_NAMES

    def test_target_tasks_defined(self):
        assert len(TARGET_TASKS) >= 5
        assert any("WindowsUpdate" in t for t in TARGET_TASKS)
        assert any("UpdateOrchestrator" in t for t in TARGET_TASKS)
        assert any("WaaSMedic" in t for t in TARGET_TASKS)

    def test_format_bytes(self):
        assert format_bytes(500) == "500 B"
        assert "KB" in format_bytes(2048)
        assert "MB" in format_bytes(10 * 1024 * 1024)
        assert "GB" in format_bytes(2 * 1024 * 1024 * 1024)

    def test_service_status_structure(self):
        st = UpdateBlockerEngine.get_service_status("wuauserv")
        assert isinstance(st, dict)
        assert "name" in st
        assert "display_name" in st
        assert "start_type" in st
        assert "is_running" in st
        assert "status_text" in st
        assert "is_disabled" in st

    def test_full_snapshot_structure(self):
        snap = UpdateBlockerEngine.get_full_snapshot()
        assert isinstance(snap, dict)
        assert "state_slug" in snap
        assert "state_title" in snap
        assert "state_color" in snap
        assert "services" in snap
        assert len(snap["services"]) == 5
        assert "is_paused" in snap
        assert "exclude_drivers" in snap
        assert "cache_size_display" in snap

    def test_ensure_baseline_writes_json(self, tmp_path):
        fake_json = str(tmp_path / "baseline.json")
        with mock.patch("windows_update_feature.get_baseline_json_path", return_value=fake_json):
            logs = []
            ok = UpdateBlockerEngine.ensure_baseline(log_fn=logs.append)
            assert ok is True
            assert os.path.exists(fake_json)
            with open(fake_json, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert "WindowsVersion" in data
            assert "WindowsBuild" in data
            assert "CreatedAtUtc" in data
            assert "Values" in data
            assert "Services" in data
            assert "Keys" in data


class TestWindowsUpdateTabUI:
    @pytest.fixture
    def tab(self, qtbot):
        tab_widget = WindowsUpdateTab()
        qtbot.addWidget(tab_widget)
        return tab_widget

    def test_tab_initialization_elements(self, tab):
        assert tab.lbl_main_title.text() == "Windows 11 Update Blocker"
        assert tab.badge_status.text() != ""
        assert tab.btn_refresh.text().strip() == "Segarkan"
        assert tab.btn_pause_35.text() != ""
        assert tab.btn_mode_1.text() != ""
        assert tab.btn_mode_2.text() != ""
        assert tab.btn_restore.text() != ""
        assert tab.btn_clear_cache.text() != ""
        assert tab.btn_toggle_driver.text() != ""
        assert tab.btn_open_standalone.text() != ""

    def test_primary_and_secondary_button_classes(self, tab):
        # Action card
        assert tab.btn_mode_1.property("class") == "PrimaryBtn"
        assert tab.btn_pause_35.property("class") == "SecondaryBtn"
        assert tab.btn_mode_2.property("class") == "SecondaryBtn"

        # Util card
        assert tab.btn_restore.property("class") == "SecondaryBtn"
        assert tab.btn_clear_cache.property("class") == "SecondaryBtn"
        assert tab.btn_toggle_driver.property("class") == "SecondaryBtn"
        assert tab.btn_open_standalone.property("class") == "SecondaryBtn"

    def test_refresh_status_updates_labels(self, tab):
        tab.refresh_status()
        assert tab.badge_status.text() != ""
        for svc in TARGET_SERVICES:
            w = tab.service_widgets[svc]
            assert w["type"].text() != ""
            assert w["status"].text() != ""

    def test_append_log(self, tab):
        tab.append_log("Pesan pengujian integrasi")
        assert "Pesan pengujian integrasi" in tab.txt_log.toPlainText()

    def test_pause_35_cancel_dialog(self, tab):
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            with mock.patch.object(tab, "_execute_async_action") as mock_exec:
                tab.on_pause_35_clicked()
                mock_exec.assert_not_called()

    def test_pause_35_confirm_dialog(self, tab):
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            with mock.patch.object(tab, "_execute_async_action") as mock_exec:
                tab.on_pause_35_clicked()
                mock_exec.assert_called_once_with("pause_35")

    def test_mode_1_confirm_dialog(self, tab):
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            with mock.patch.object(tab, "_execute_async_action") as mock_exec:
                tab.on_mode_1_clicked()
                mock_exec.assert_called_once_with("mode_1_2077", exclude_drivers=True)

    def test_mode_2_confirm_dialog(self, tab):
        with mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes):
            with mock.patch.object(tab, "_execute_async_action") as mock_exec:
                tab.on_mode_2_clicked()
                mock_exec.assert_called_once_with("mode_2_lockdown", exclude_drivers=True)

    def test_clear_cache_confirm_dialog(self, tab):
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            with mock.patch.object(tab, "_execute_async_action") as mock_exec:
                tab.on_clear_cache_clicked()
                mock_exec.assert_called_once_with("clear_cache")

    def test_toggle_driver_clicked(self, tab):
        with mock.patch.object(tab, "_execute_async_action") as mock_exec:
            tab.on_toggle_driver_clicked()
            mock_exec.assert_called_once()
