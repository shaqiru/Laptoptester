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


class TestSafetyGuards:
    """Pengaman: cadangan wajib, pemulihan ACL dilaporkan, tool mandiri via resource_path, gating edisi."""

    def test_actions_abort_when_baseline_cannot_be_saved(self):
        import windows_update_feature as wuf
        logs = []
        with mock.patch.object(wuf.UpdateBlockerEngine, "ensure_baseline", return_value=False), \
             mock.patch.object(wuf.UpdateBlockerEngine, "set_registry_val") as set_val, \
             mock.patch.object(wuf.UpdateBlockerEngine, "set_service_start") as set_svc:
            assert wuf.UpdateBlockerEngine.apply_limited_pause(log_fn=logs.append) is False
            assert wuf.UpdateBlockerEngine.apply_smart_pause_2077(log_fn=logs.append) is False
            assert wuf.UpdateBlockerEngine.apply_total_lockdown(log_fn=logs.append) is False
            assert wuf.UpdateBlockerEngine.set_driver_block(True, log_fn=logs.append) is False
        set_val.assert_not_called()
        set_svc.assert_not_called()
        assert any("dibatalkan" in m for m in logs)

    def test_protected_key_untouched_without_original_sddl(self):
        import windows_update_feature as wuf
        if wuf.win32security is None:
            pytest.skip("pywin32 tidak tersedia")
        with mock.patch.object(wuf.PrivilegeManager, "read_security_sddl", return_value=None), \
             mock.patch.object(wuf.win32security, "SetNamedSecurityInfo") as set_sec:
            assert wuf.PrivilegeManager.edit_protected_key(r"SYSTEM\X", lambda k: None) is False
        set_sec.assert_not_called()

    def test_acl_restore_failure_is_reported(self, tmp_path):
        import windows_update_feature as wuf
        if wuf.win32security is None:
            pytest.skip("pywin32 tidak tersedia")
        logs = []
        wuf.PrivilegeManager.acl_restore_failures.clear()
        fake_key = mock.MagicMock()
        fake_key.__enter__.return_value = fake_key
        try:
            with mock.patch.object(wuf.PrivilegeManager, "read_security_sddl", return_value="O:SYD:(A;;KA;;;SY)"), \
                 mock.patch.object(wuf.PrivilegeManager, "restore_security_sddl", return_value=False), \
                 mock.patch.object(wuf.win32security, "SetNamedSecurityInfo"), \
                 mock.patch.object(wuf.winreg, "OpenKey", return_value=fake_key), \
                 mock.patch.object(wuf, "get_log_file_path", return_value=str(tmp_path / "riwayat.log")):
                ok = wuf.PrivilegeManager.edit_protected_key(r"SYSTEM\X", lambda k: None, logs.append)
            assert ok is False
            assert r"SYSTEM\X" in wuf.PrivilegeManager.acl_restore_failures
            assert any("gagal dipulihkan" in m for m in logs)
        finally:
            wuf.PrivilegeManager.acl_restore_failures.clear()

    def test_worker_marks_action_failed_on_acl_restore_failure(self):
        import windows_update_feature as wuf
        wuf.PrivilegeManager.acl_restore_failures.clear()
        results = []

        def fake_pause(days=35, log_fn=None):
            wuf.PrivilegeManager.acl_restore_failures.append(r"SYSTEM\X")
            return True

        try:
            with mock.patch.object(wuf.UpdateBlockerEngine, "apply_limited_pause", side_effect=fake_pause):
                worker = wuf.UpdateActionWorker("pause_35")
                worker.finished_signal.connect(lambda ok, msg: results.append((ok, msg)))
                worker.run()
            assert results and results[0][0] is False
            assert r"SYSTEM\X" in results[0][1]
        finally:
            wuf.PrivilegeManager.acl_restore_failures.clear()

    def test_standalone_tool_resolved_via_resource_path(self, tmp_path):
        import windows_update_feature as wuf
        with mock.patch.object(wuf, "resource_path", return_value=str(tmp_path / "tidak-ada.exe")):
            assert wuf.standalone_tool_path() is None
        exe = tmp_path / "Win11UpdateBlocker.exe"
        exe.write_bytes(b"MZ")
        with mock.patch.object(wuf, "resource_path", return_value=str(exe)):
            assert wuf.standalone_tool_path() == str(exe)
        src = open(wuf.__file__, encoding="utf-8").read()
        assert "H:\\AI" not in src and r"H:\AI" not in src

    def test_spec_bundles_tool_only_for_teknisi(self):
        spec = open(os.path.join(os.path.dirname(__file__), "FixNowDiagnostics.spec"), encoding="utf-8").read()
        assert 'Win11UpdateBlocker.exe"), "tools")] if EDITION == "teknisi"' in spec


def test_windows_update_nav_hidden_in_publik(qtbot):
    import main
    from fixnow import edition
    publik = edition._DEFINITIONS[edition.PUBLIK]
    with mock.patch.object(main, "EDITION", publik):
        win = main.MainWindow()
        qtbot.addWidget(win)
        assert win.tab_windows_update is None
        assert win.nav_buttons[11].isHidden()
        assert win.stack.count() == main.TAB_COUNT
        win.close()
