"""
FixNow Diagnostics - Windows Update Blocker Feature
Modul manajemen dan pemblokir pembaruan otomatis Windows 11 / Windows 10:
- Jeda 35 Hari (standar resmi)
- Mode 1: Jeda s/d 2077 (Smart Pause + Matikan UsoSvc & WaaSMedicSvc)
- Mode 2: Total Lockdown (Matikan 5 Layanan Windows Update)
- Cadangan Kondisi Awal otomatis ke JSON & Pemulihan (Baseline / Nilai Bawaan)
- Kebijakan Blokir Pembaruan Driver Otomatis
- Pembersih Direktori Cache Unduhan SoftwareDistribution
- Pemantauan status layanan secara real-time
"""

import os
import time
import json
import shutil
import logging
import subprocess
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List, Tuple, Callable

try:
    import winreg
except ImportError:
    winreg = None

try:
    import win32api
    import win32security
except ImportError:
    win32api = None
    win32security = None

from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QScrollArea, QMessageBox, QTextEdit, QGridLayout,
    QCheckBox
)

from fixnow.core.elevation import is_admin
from fixnow.core.paths import resource_path
from fixnow.ui.admin_banner import AdminNeededBanner
from fixnow.ui.theme import tq
from fixnow.ui.widgets import set_state
from fixnow.ui.toast import show_toast

log = logging.getLogger("fixnow.winupdate")

# Konstanta Registry
REG_UX_SETTINGS = r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
REG_POLICY_WU = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
REG_POLICY_AU = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
REG_SERVICES_BASE = r"SYSTEM\CurrentControlSet\Services"
REG_CURRENT_VERSION = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"

EXPIRY_INDEFINITE = "2077-12-31T23:59:59Z"
MAX_PAUSE_DAYS_INDEFINITE = 20000
WINDOWS_DEFAULT_MAX_PAUSE_DAYS = 35

TARGET_SERVICES = [
    "wuauserv",
    "UsoSvc",
    "WaaSMedicSvc",
    "BITS",
    "DoSvc",
]

SERVICE_DISPLAY_NAMES = {
    "wuauserv": "Windows Update (wuauserv)",
    "UsoSvc": "Update Orchestrator Service (UsoSvc)",
    "WaaSMedicSvc": "Windows Update Medic Service (WaaSMedicSvc)",
    "BITS": "Background Intelligent Transfer (BITS)",
    "DoSvc": "Delivery Optimization (DoSvc)",
}

TARGET_TASKS = [
    r"\Microsoft\Windows\WindowsUpdate\Scheduled Start",
    r"\Microsoft\Windows\UpdateOrchestrator\Schedule Scan",
    r"\Microsoft\Windows\UpdateOrchestrator\Schedule Scan Static Task",
    r"\Microsoft\Windows\UpdateOrchestrator\UpdateModelTask",
    r"\Microsoft\Windows\UpdateOrchestrator\USO_UxBroker",
    r"\Microsoft\Windows\WaaSMedic\PerformRemediation",
]

UX_PAUSE_VALUES = [
    "FlightSettingsMaxPauseDays",
    "PauseFeatureUpdatesStartTime",
    "PauseFeatureUpdatesEndTime",
    "PauseQualityUpdatesStartTime",
    "PauseQualityUpdatesEndTime",
    "PauseUpdatesStartTime",
    "PauseUpdatesExpiryTime",
]

WU_POLICY_VALUES = [
    "TargetReleaseVersion",
    "TargetReleaseVersionInfo",
    "ProductVersion",
    "SetDisableUXWUAccess",
    "ExcludeWUDriversInQualityUpdate",
]

AU_POLICY_VALUES = ["NoAutoUpdate", "AUOptions"]
SERVICE_VALUES = ["Start", "DelayedAutostart", "FailureActions"]


def get_program_data_dir() -> str:
    program_data = os.environ.get("ProgramData", r"C:\ProgramData")
    target_dir = os.path.join(program_data, "FixNow.id", "Win11UpdateBlocker")
    try:
        os.makedirs(target_dir, exist_ok=True)
    except OSError:
        # Pemanggil yang menulis (ensure_baseline) melaporkan kegagalannya sendiri ke pengguna.
        log.warning("Folder data Windows Update tidak dapat dibuat: %s", target_dir, exc_info=True)
    return target_dir


STANDALONE_TOOL_REL = os.path.join("tools", "Win11UpdateBlocker.exe")


def standalone_tool_path() -> Optional[str]:
    """Path Win11UpdateBlocker.exe dari sumber atau bundle PyInstaller edisi Teknisi; None bila tidak ada."""
    path = resource_path(STANDALONE_TOOL_REL)
    return path if os.path.isfile(path) else None


def get_baseline_json_path() -> str:
    return os.path.join(get_program_data_dir(), "cadangan-kondisi-awal.json")


def get_log_file_path() -> str:
    return os.path.join(get_program_data_dir(), "riwayat.log")


def append_history_log(message: str) -> None:
    path = get_log_file_path()
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {message}\n")
    except OSError:
        log.warning("riwayat.log tidak dapat ditulis: %s", path, exc_info=True)


def get_download_cache_path() -> str:
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    return os.path.join(windir, "SoftwareDistribution", "Download")


def format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    else:
        return f"{size / (1024 * 1024 * 1024):.2f} GB"


# ============================================================================
# HAK ISTIMEWA & PENGELOLA REGISTRY NATIVE
# ============================================================================
class PrivilegeManager:
    @staticmethod
    def enable_privilege(privilege_name: str) -> bool:
        if not win32security or not win32api:
            return False
        try:
            h_token = win32security.OpenProcessToken(
                win32api.GetCurrentProcess(),
                win32security.TOKEN_ADJUST_PRIVILEGES | win32security.TOKEN_QUERY
            )
            luid = win32security.LookupPrivilegeValue(None, privilege_name)
            win32security.AdjustTokenPrivileges(
                h_token, False, [(luid, win32security.SE_PRIVILEGE_ENABLED)]
            )
            return True
        except (OSError, RuntimeError) as e:
            log.debug(f"enable_privilege {privilege_name} error: {e}")
            return False

    @staticmethod
    def read_security_sddl(sub_key_path: str) -> Optional[str]:
        if not win32security:
            return None
        try:
            sections = win32security.OWNER_SECURITY_INFORMATION | win32security.DACL_SECURITY_INFORMATION
            sd = win32security.GetNamedSecurityInfo(
                rf"MACHINE\{sub_key_path}",
                win32security.SE_REGISTRY_KEY,
                sections
            )
            return win32security.ConvertSecurityDescriptorToStringSecurityDescriptor(
                sd,
                win32security.SDDL_REVISION_1,
                sections
            )
        except (OSError, RuntimeError) as e:
            log.debug(f"read_security_sddl error: {e}")
            return None

    @staticmethod
    def restore_security_sddl(sub_key_path: str, sddl: str) -> bool:
        if not win32security:
            return False
        PrivilegeManager.enable_privilege(win32security.SE_TAKE_OWNERSHIP_NAME)
        PrivilegeManager.enable_privilege(win32security.SE_RESTORE_NAME)
        try:
            sections = win32security.OWNER_SECURITY_INFORMATION | win32security.DACL_SECURITY_INFORMATION
            sd = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
                sddl,
                win32security.SDDL_REVISION_1
            )
            owner = sd.GetSecurityDescriptorOwner()
            dacl = sd.GetSecurityDescriptorDacl()
            win32security.SetNamedSecurityInfo(
                rf"MACHINE\{sub_key_path}",
                win32security.SE_REGISTRY_KEY,
                sections,
                owner,
                None,
                dacl,
                None
            )
            return True
        except (OSError, RuntimeError) as e:
            log.warning(f"restore_security_sddl failed: {e}")
            return False

    # Kunci registri yang ACL aslinya gagal dipulihkan selama sesi ini. Dibaca UpdateActionWorker
    # agar kegagalan tampil ke pengguna, bukan hanya tercatat di log.
    acl_restore_failures: List[str] = []

    @classmethod
    def _report_acl_restore_failure(cls, sub_key_path: str, log_fn: Optional[Callable[[str], None]]) -> None:
        msg = (
            f"PERINGATAN: ACL asli kunci HKLM\\{sub_key_path} gagal dipulihkan. "
            "Kunci kini hanya dimiliki Administrators; pulihkan dari cadangan kondisi awal "
            "(nilai WaaSMedicSvcSddl) sebelum menyerahkan laptop."
        )
        log.error(msg)
        append_history_log(msg)
        if sub_key_path not in cls.acl_restore_failures:
            cls.acl_restore_failures.append(sub_key_path)
        if log_fn:
            log_fn(msg)

    @classmethod
    def edit_protected_key(
        cls,
        sub_key_path: str,
        edit_fn: Callable[[Any], None],
        log_fn: Optional[Callable[[str], None]] = None,
    ) -> bool:
        """Mengambil alih kepemilikan kunci sementara, mengubahnya, lalu mengembalikan ACL aslinya.

        Mengembalikan False bila penulisan gagal atau ACL asli tidak bisa dipulihkan.
        """
        if not win32security:
            # Fallback direct edit
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_key_path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                    edit_fn(k)
                return True
            except OSError:
                return False

        cls.enable_privilege(win32security.SE_TAKE_OWNERSHIP_NAME)
        cls.enable_privilege(win32security.SE_RESTORE_NAME)
        cls.enable_privilege(win32security.SE_BACKUP_NAME)

        original_sddl = cls.read_security_sddl(sub_key_path)
        if not original_sddl:
            # Tanpa salinan ACL asli, perubahan kepemilikan tidak bisa dikembalikan: jangan sentuh ACL.
            msg = f"ACL asli HKLM\\{sub_key_path} tidak terbaca; kunci terproteksi tidak diubah."
            log.warning(msg)
            if log_fn:
                log_fn(msg)
            return False
        admin_sid = win32security.CreateWellKnownSid(win32security.WinBuiltinAdministratorsSid)

        # Ditandai sebelum perubahan apa pun, karena pemilik atau DACL bisa berubah sebagian.
        security_changed = True
        write_ok = False
        try:
            # Take ownership
            try:
                win32security.SetNamedSecurityInfo(
                    rf"MACHINE\{sub_key_path}",
                    win32security.SE_REGISTRY_KEY,
                    win32security.OWNER_SECURITY_INFORMATION,
                    admin_sid,
                    None,
                    None,
                    None
                )
            except (OSError, RuntimeError) as e:
                log.debug(f"SetNamedSecurityInfo owner error: {e}")

            # Add Admin Full Control
            try:
                dacl = win32security.ACL()
                dacl.AddAccessAllowedAce(win32security.ACL_REVISION, winreg.KEY_ALL_ACCESS, admin_sid)
                win32security.SetNamedSecurityInfo(
                    rf"MACHINE\{sub_key_path}",
                    win32security.SE_REGISTRY_KEY,
                    win32security.DACL_SECURITY_INFORMATION,
                    None,
                    None,
                    dacl,
                    None
                )
            except (OSError, RuntimeError) as e:
                log.debug(f"SetNamedSecurityInfo dacl error: {e}")

            # Lakukan penulisan
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_key_path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                edit_fn(k)
            write_ok = True
        except (OSError, RuntimeError) as e:
            log.warning(f"edit_protected_key error on {sub_key_path}: {e}")
        finally:
            restore_ok = not security_changed or cls.restore_security_sddl(sub_key_path, original_sddl)
            if not restore_ok:
                cls._report_acl_restore_failure(sub_key_path, log_fn)
        return write_ok and restore_ok


# ============================================================================
# ENGINE OPERASI WINDOWS UPDATE (UPDATE BLOCKER ENGINE)
# ============================================================================
class UpdateBlockerEngine:
    @staticmethod
    def read_registry_val(sub_key: str, val_name: str, default: Any = None) -> Any:
        if not winreg:
            return default
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                val, _ = winreg.QueryValueEx(k, val_name)
                return val
        except OSError:
            return default

    @staticmethod
    def key_exists(sub_key: str) -> bool:
        if not winreg:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY):
                return True
        except OSError:
            return False

    @staticmethod
    def set_registry_val(sub_key: str, val_name: str, val_type: int, value: Any) -> bool:
        if not winreg:
            return False
        try:
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, sub_key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                winreg.SetValueEx(k, val_name, 0, val_type, value)
            return True
        except OSError as e:
            log.warning(f"set_registry_val failed ({sub_key}\\{val_name}): {e}")
            return False

    @staticmethod
    def delete_registry_val(sub_key: str, val_name: str) -> bool:
        if not winreg:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                winreg.DeleteValue(k, val_name)
            return True
        except OSError:
            return False

    @staticmethod
    def delete_key_if_empty(sub_key: str) -> None:
        if not winreg:
            return
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                subkeys_count, values_count, _ = winreg.QueryInfoKey(k)
                if subkeys_count == 0 and values_count == 0:
                    winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, sub_key)
        except OSError:
            pass

    @classmethod
    def get_windows_version_display(cls) -> str:
        ver = cls.read_registry_val(REG_CURRENT_VERSION, "DisplayVersion", "")
        if not ver:
            ver = cls.read_registry_val(REG_CURRENT_VERSION, "ReleaseId", "")
        return str(ver)

    @classmethod
    def get_windows_build_string(cls) -> str:
        build = cls.read_registry_val(REG_CURRENT_VERSION, "CurrentBuild", "")
        ubr = cls.read_registry_val(REG_CURRENT_VERSION, "UBR", "")
        if ubr:
            return f"{build}.{ubr}"
        return str(build)

    @staticmethod
    def run_cmd(cmd: List[str], timeout: int = 10) -> Tuple[int, str]:
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            return res.returncode, (res.stdout or "") + (res.stderr or "")
        except (OSError, subprocess.SubprocessError) as e:
            return -1, str(e)

    @classmethod
    def get_service_status(cls, service_name: str) -> Dict[str, Any]:
        """Memeriksa status layanan via sc.exe dan registry."""
        display = SERVICE_DISPLAY_NAMES.get(service_name, service_name)
        svc_key = rf"{REG_SERVICES_BASE}\{service_name}"

        start_val = cls.read_registry_val(svc_key, "Start", None)
        start_map = {2: "Otomatis", 3: "Manual", 4: "Dinonaktifkan"}
        start_type = start_map.get(start_val, f"Tipe {start_val}" if start_val is not None else "Tidak Terdaftar")

        # Query state via sc query
        code, out = cls.run_cmd(["sc.exe", "query", service_name], timeout=4)
        is_running = "STATE" in out and "RUNNING" in out

        return {
            "name": service_name,
            "display_name": display,
            "start_raw": start_val,
            "start_type": start_type,
            "is_running": is_running,
            "status_text": "Aktif / Berjalan" if is_running else "Berhenti",
            "is_disabled": start_val == 4
        }

    @classmethod
    def stop_service_safely(cls, service_name: str, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        if log_fn:
            log_fn(f"Menghentikan layanan {service_name}...")
        cls.run_cmd(["net.exe", "stop", service_name, "/y"], timeout=8)
        time.sleep(0.5)
        st = cls.get_service_status(service_name)
        return not st["is_running"]

    @classmethod
    def set_service_start(cls, service_name: str, start_val: int, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        svc_key = rf"{REG_SERVICES_BASE}\{service_name}"
        if log_fn:
            mode_lbl = "Dinonaktifkan" if start_val == 4 else "Manual" if start_val == 3 else "Otomatis"
            log_fn(f"Menyetel startup layanan {service_name} ke {mode_lbl}...")

        # Untuk WaaSMedicSvc, sering kali kunci registry diproteksi TrustedInstaller
        if service_name.lower() == "waasmedicsvc":
            ok = PrivilegeManager.edit_protected_key(
                svc_key,
                lambda k: winreg.SetValueEx(k, "Start", 0, winreg.REG_DWORD, start_val),
                log_fn,
            )
            if ok:
                return True

        # Standard set via registry
        ok = cls.set_registry_val(svc_key, "Start", winreg.REG_DWORD, start_val)
        if not ok:
            # Fallback sc config
            sc_val = "disabled" if start_val == 4 else "demand" if start_val == 3 else "auto"
            code, _ = cls.run_cmd(["sc.exe", "config", service_name, f"start={sc_val}"])
            return code == 0
        return True

    @classmethod
    def set_tasks_enabled(cls, enable: bool, log_fn: Optional[Callable[[str], None]] = None) -> None:
        action_flag = "/Enable" if enable else "/Disable"
        action_lbl = "Mengaktifkan" if enable else "Menonaktifkan"
        if log_fn:
            log_fn(f"{action_lbl} Scheduled Tasks pembaruan otomatis...")

        for task in TARGET_TASKS:
            cls.run_cmd(["schtasks.exe", "/Change", "/TN", task, action_flag], timeout=5)

    @classmethod
    def calculate_cache_size(cls) -> int:
        folder = get_download_cache_path()
        if not os.path.exists(folder):
            return 0
        total = 0
        try:
            for root, _, files in os.walk(folder):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        total += os.path.getsize(fp)
                    except OSError:
                        pass
        except OSError:
            pass
        return total

    @classmethod
    def get_full_snapshot(cls) -> Dict[str, Any]:
        """Mengambil data telemetri komprehensif Windows Update saat ini."""
        services = [cls.get_service_status(s) for s in TARGET_SERVICES]
        all_disabled = all(s["is_disabled"] for s in services)
        any_running = any(s["is_running"] for s in services)

        expiry = cls.read_registry_val(REG_UX_SETTINGS, "PauseUpdatesExpiryTime", "")

        is_paused = False
        is_indefinite = False
        expiry_display = "-"
        if expiry:
            try:
                # Clean ISO 8601
                clean_exp = expiry.replace("Z", "+00:00")
                dt = datetime.fromisoformat(clean_exp)
                now = datetime.now(timezone.utc)
                if dt > now:
                    is_paused = True
                    is_indefinite = dt.year >= 2070
                    expiry_display = dt.astimezone().strftime("%d-%m-%Y %H:%M")
                else:
                    expiry_display = f"Kedaluwarsa ({dt.astimezone().strftime('%d-%m-%Y')})"
            except (ValueError, OSError):
                expiry_display = str(expiry)

        no_auto_update = cls.read_registry_val(REG_POLICY_AU, "NoAutoUpdate", 0) == 1
        au_options = cls.read_registry_val(REG_POLICY_AU, "AUOptions", 0)
        lock_ux = cls.read_registry_val(REG_POLICY_WU, "SetDisableUXWUAccess", 0) == 1
        exclude_drivers = cls.read_registry_val(REG_POLICY_WU, "ExcludeWUDriversInQualityUpdate", 0) == 1

        # Tentukan status ringkasan
        if all_disabled and lock_ux:
            state_slug = "TOTAL_LOCKDOWN"
            state_title = "DIBLOKIR TOTAL (MODE 2)"
            state_color = "danger"
            state_desc = "Semua 5 layanan dimatikan dan akses pengaturan Windows Update dikunci."
        elif is_indefinite or (all_disabled and not lock_ux) or (no_auto_update and au_options == 2):
            state_slug = "MODE_1_2077"
            state_title = "JEDA HINGGA 2077 (MODE 1)"
            state_color = "warning"
            state_desc = "Pembaruan otomatis dijeda jangka panjang. UsoSvc & WaaSMedic dinonaktifkan."
        elif is_paused:
            state_slug = "JEDA_SEMENTARA"
            state_title = "JEDA AKTIF (35 HARI)"
            state_color = "warning"
            state_desc = f"Windows Update dijeda sementara sampai {expiry_display}."
        else:
            state_slug = "NORMAL"
            state_title = "NORMAL / AKTIF"
            state_color = "success"
            state_desc = "Windows Update berjalan normal sesuai konfigurasi standar."

        cache_bytes = cls.calculate_cache_size()

        return {
            "state_slug": state_slug,
            "state_title": state_title,
            "state_color": state_color,
            "state_desc": state_desc,
            "services": services,
            "all_disabled": all_disabled,
            "any_running": any_running,
            "is_paused": is_paused,
            "is_indefinite": is_indefinite,
            "expiry_display": expiry_display,
            "no_auto_update": no_auto_update,
            "au_options": au_options,
            "lock_ux": lock_ux,
            "exclude_drivers": exclude_drivers,
            "cache_size_bytes": cache_bytes,
            "cache_size_display": format_bytes(cache_bytes),
            "baseline_exists": os.path.exists(get_baseline_json_path())
        }

    # ------------------------------------------------------------------------
    # CADANGAN & RESTORE (BASELINE JSON)
    # ------------------------------------------------------------------------
    @classmethod
    def _require_baseline(cls, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Tanpa cadangan kondisi awal, perubahan tidak bisa dipulihkan: batalkan tindakan."""
        if cls.ensure_baseline(log_fn):
            return True
        msg = (
            f"Tindakan dibatalkan: cadangan kondisi awal tidak dapat disimpan di {get_program_data_dir()}. "
            "Tidak ada pengaturan yang diubah."
        )
        log.error(msg)
        if log_fn:
            log_fn(msg)
        return False

    @classmethod
    def ensure_baseline(cls, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Membuat cadangan kondisi awal ke berkas JSON jika belum ada."""
        json_path = get_baseline_json_path()
        if os.path.exists(json_path):
            return True

        if log_fn:
            log_fn("Membuat cadangan kondisi awal ke berkas JSON...")

        backup_data: Dict[str, Any] = {
            "WindowsVersion": cls.get_windows_version_display(),
            "WindowsBuild": cls.get_windows_build_string(),
            "CreatedAtUtc": datetime.now(timezone.utc).isoformat(),
            "CreatedLocalDisplay": datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
            "Values": [],
            "Keys": [],
            "Services": [],
            "Tasks": [],
            "WaaSMedicSvcSddl": PrivilegeManager.read_security_sddl(rf"{REG_SERVICES_BASE}\WaaSMedicSvc")
        }

        # Backup keys & values
        for key_path, val_names in [
            (REG_UX_SETTINGS, UX_PAUSE_VALUES),
            (REG_POLICY_WU, WU_POLICY_VALUES),
            (REG_POLICY_AU, AU_POLICY_VALUES),
        ]:
            key_existed = cls.key_exists(key_path)
            backup_data["Keys"].append({"KeyPath": key_path, "Existed": key_existed})
            for val_name in val_names:
                exists = False
                val = None
                kind = None
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                        val, r_type = winreg.QueryValueEx(k, val_name)
                        exists = True
                        kind = r_type
                except OSError:
                    pass
                backup_data["Values"].append({
                    "KeyPath": key_path,
                    "ValueName": val_name,
                    "Exists": exists,
                    "Kind": str(kind) if kind is not None else None,
                    "DWordValue": val if kind == winreg.REG_DWORD else None,
                    "StringValue": val if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) else None,
                })

        # Backup services
        for svc in TARGET_SERVICES:
            svc_key = rf"{REG_SERVICES_BASE}\{svc}"
            start_val = cls.read_registry_val(svc_key, "Start", None)
            delay_val = cls.read_registry_val(svc_key, "DelayedAutostart", None)
            backup_data["Services"].append({
                "Name": svc,
                "Installed": start_val is not None,
                "Start": start_val,
                "DelayedAutostart": delay_val
            })

        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(backup_data, f, indent=2)
            if log_fn:
                log_fn(f"Cadangan kondisi awal berhasil disimpan di: {json_path}")
            append_history_log(f"Cadangan baseline kondisi awal dibuat: {json_path}")
            return True
        except (OSError, TypeError, ValueError) as e:
            if log_fn:
                log_fn(f"Gagal menulis berkas cadangan JSON: {e}")
            return False

    # ------------------------------------------------------------------------
    # TINDAKAN OPERASIONAL
    # ------------------------------------------------------------------------
    @classmethod
    def apply_limited_pause(cls, days: int = 35, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Menjeda pembaruan selama rentang hari tertentu."""
        if not cls._require_baseline(log_fn):
            return False
        if log_fn:
            log_fn(f"Menulis jeda {days} hari ke HKLM\\{REG_UX_SETTINGS}...")

        now_utc = datetime.now(timezone.utc)
        until_utc = now_utc + timedelta(days=days)
        start_str = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_str = until_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

        ok = True
        for name in [
            "PauseFeatureUpdatesStartTime",
            "PauseFeatureUpdatesEndTime",
            "PauseQualityUpdatesStartTime",
            "PauseQualityUpdatesEndTime",
            "PauseUpdatesStartTime",
            "PauseUpdatesExpiryTime",
        ]:
            val_to_write = end_str if "End" in name or "Expiry" in name else start_str
            ok = cls.set_registry_val(REG_UX_SETTINGS, name, winreg.REG_SZ, val_to_write) and ok

        if log_fn:
            until_local = until_utc.astimezone().strftime("%d-%m-%Y %H:%M")
            log_fn(f"Windows Update dijeda sampai: {until_local} (UTC). Layanan dan task tidak diubah.")
        append_history_log(f"Jeda {days} hari diaktifkan sampai {end_str}")
        return ok

    @classmethod
    def apply_smart_pause_2077(cls, exclude_drivers: bool = True, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Mode 1: Menjeda s/d 2077, matikan UsoSvc dan WaaSMedicSvc, set wuauserv/BITS/DoSvc manual."""
        if not cls._require_baseline(log_fn):
            return False
        if log_fn:
            log_fn("Menerapkan Mode 1: Jeda s/d 2077 dan nonaktifkan UsoSvc & WaaSMedicSvc...")

        now_utc = datetime.now(timezone.utc)
        start_str = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_str = EXPIRY_INDEFINITE

        cls.set_registry_val(REG_UX_SETTINGS, "FlightSettingsMaxPauseDays", winreg.REG_DWORD, MAX_PAUSE_DAYS_INDEFINITE)
        for name in [
            "PauseFeatureUpdatesStartTime", "PauseFeatureUpdatesEndTime",
            "PauseQualityUpdatesStartTime", "PauseQualityUpdatesEndTime",
            "PauseUpdatesStartTime", "PauseUpdatesExpiryTime",
        ]:
            val = end_str if "End" in name or "Expiry" in name else start_str
            cls.set_registry_val(REG_UX_SETTINGS, name, winreg.REG_SZ, val)

        # Kebijakan Group Policy
        win_ver = cls.get_windows_version_display()
        if win_ver:
            cls.set_registry_val(REG_POLICY_WU, "TargetReleaseVersion", winreg.REG_DWORD, 1)
            cls.set_registry_val(REG_POLICY_WU, "TargetReleaseVersionInfo", winreg.REG_SZ, win_ver)
            cls.set_registry_val(REG_POLICY_WU, "ProductVersion", winreg.REG_SZ, "Windows 11")

        if exclude_drivers:
            cls.set_registry_val(REG_POLICY_WU, "ExcludeWUDriversInQualityUpdate", winreg.REG_DWORD, 1)

        cls.set_registry_val(REG_POLICY_AU, "NoAutoUpdate", winreg.REG_DWORD, 1)
        cls.set_registry_val(REG_POLICY_AU, "AUOptions", winreg.REG_DWORD, 2)

        # Matikan UsoSvc & WaaSMedicSvc
        cls.set_service_start("WaaSMedicSvc", 4, log_fn)
        cls.stop_service_safely("WaaSMedicSvc", log_fn)
        cls.set_service_start("UsoSvc", 4, log_fn)
        cls.stop_service_safely("UsoSvc", log_fn)

        # Set manual untuk wuauserv, BITS, DoSvc
        cls.set_service_start("wuauserv", 3, log_fn)
        cls.set_service_start("BITS", 3, log_fn)
        cls.set_service_start("DoSvc", 3, log_fn)

        cls.set_tasks_enabled(False, log_fn)

        if log_fn:
            log_fn("Mode 1 berhasil diterapkan. Perubahan startup berlaku penuh setelah sistem di-restart.")
        append_history_log("Mode 1 (Jeda s/d 2077) berhasil diterapkan.")
        return True

    @classmethod
    def apply_total_lockdown(cls, exclude_drivers: bool = True, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Mode 2: Total Lockdown. Matikan ke-5 layanan dan kunci akses antarmuka Windows Update."""
        if not cls._require_baseline(log_fn):
            return False
        if log_fn:
            log_fn("Menerapkan Mode 2: Total Lockdown (5 Layanan Dinonaktifkan + UI Dikunci)...")

        # Terapkan basis Mode 1
        cls.apply_smart_pause_2077(exclude_drivers, log_fn)

        # Kunci UI Windows Update
        cls.set_registry_val(REG_POLICY_WU, "SetDisableUXWUAccess", winreg.REG_DWORD, 1)

        # Matikan seluruh 5 layanan
        for svc in TARGET_SERVICES:
            cls.set_service_start(svc, 4, log_fn)
            cls.stop_service_safely(svc, log_fn)

        cls.set_tasks_enabled(False, log_fn)

        if log_fn:
            log_fn("Mode 2 (Total Lockdown) berhasil diterapkan! Seluruh layanan Windows Update dinonaktifkan.")
        append_history_log("Mode 2 (Total Lockdown) berhasil diterapkan.")
        return True

    @classmethod
    def set_driver_block(cls, block: bool, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Mengatur kebijakan ExcludeWUDriversInQualityUpdate."""
        if not cls._require_baseline(log_fn):
            return False
        action_str = "Mengaktifkan" if block else "Menonaktifkan"
        if log_fn:
            log_fn(f"{action_str} pemblokiran pembaruan driver otomatis...")

        if block:
            ok = cls.set_registry_val(REG_POLICY_WU, "ExcludeWUDriversInQualityUpdate", winreg.REG_DWORD, 1)
        else:
            ok = cls.delete_registry_val(REG_POLICY_WU, "ExcludeWUDriversInQualityUpdate")

        if log_fn:
            log_fn("Kebijakan pembaruan driver otomatis berhasil diperbarui.")
        append_history_log(f"Blokir driver otomatis: {'Aktif' if block else 'Nonaktif'}")
        return ok

    @classmethod
    def clear_cache(cls, log_fn: Optional[Callable[[str], None]] = None) -> int:
        """Menghentikan wuauserv & BITS lalu membersihkan direktori SoftwareDistribution\\Download."""
        folder = get_download_cache_path()
        if log_fn:
            log_fn(f"Membersihkan cache di {folder}...")

        cls.stop_service_safely("wuauserv", log_fn)
        cls.stop_service_safely("BITS", log_fn)

        deleted_count = 0
        if os.path.exists(folder):
            for item in os.listdir(folder):
                full_path = os.path.join(folder, item)
                try:
                    if os.path.isdir(full_path):
                        shutil.rmtree(full_path, ignore_errors=True)
                    else:
                        os.remove(full_path)
                    deleted_count += 1
                except OSError as e:
                    if log_fn:
                        log_fn(f"Lewati {item}: {e}")

        if log_fn:
            log_fn(f"Pembersihan cache selesai. {deleted_count} berkas/folder dihapus.")
        append_history_log(f"Cache Windows Update dibersihkan: {deleted_count} entri dihapus.")
        return deleted_count

    @classmethod
    def restore_original_state(cls, use_baseline: bool = True, log_fn: Optional[Callable[[str], None]] = None) -> bool:
        """Mengembalikan konfigurasi Windows Update ke cadangan awal atau nilai bawaan."""
        json_path = get_baseline_json_path()

        if use_baseline and os.path.exists(json_path):
            if log_fn:
                log_fn(f"Memulihkan dari cadangan berkas: {json_path}...")
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    backup = json.load(f)

                # Pulihkan nilai registry
                for item in backup.get("Values", []):
                    key_path = item.get("KeyPath")
                    val_name = item.get("ValueName")
                    exists = item.get("Exists", False)
                    if exists:
                        kind_str = item.get("Kind")
                        if kind_str == str(winreg.REG_DWORD):
                            cls.set_registry_val(key_path, val_name, winreg.REG_DWORD, item.get("DWordValue", 0))
                        elif kind_str in (str(winreg.REG_SZ), str(winreg.REG_EXPAND_SZ)):
                            cls.set_registry_val(key_path, val_name, winreg.REG_SZ, item.get("StringValue", ""))
                    else:
                        cls.delete_registry_val(key_path, val_name)

                # Pulihkan status layanan
                for svc_info in backup.get("Services", []):
                    name = svc_info.get("Name")
                    start_val = svc_info.get("Start")
                    if name and start_val is not None:
                        cls.set_service_start(name, start_val, log_fn)

                # Pulihkan SDDL WaaSMedicSvc jika ada
                sddl = backup.get("WaaSMedicSvcSddl")
                if sddl:
                    medic_key = rf"{REG_SERVICES_BASE}\WaaSMedicSvc"
                    if PrivilegeManager.restore_security_sddl(medic_key, sddl):
                        if medic_key in PrivilegeManager.acl_restore_failures:
                            PrivilegeManager.acl_restore_failures.remove(medic_key)
                    else:
                        PrivilegeManager._report_acl_restore_failure(medic_key, log_fn)

                cls.set_tasks_enabled(True, log_fn)

                if log_fn:
                    log_fn("Konfigurasi berhasil dipulihkan dari cadangan kondisi awal.")
                append_history_log("Konfigurasi dipulihkan dari cadangan baseline JSON.")
                return True
            except (OSError, json.JSONDecodeError, KeyError, ValueError) as e:
                if log_fn:
                    log_fn(f"Gagal membaca cadangan: {e}. Mengalihkan ke nilai bawaan standar...")

        # Fallback nilai bawaan standar Windows 11
        if log_fn:
            log_fn("Menerapkan nilai bawaan standar Windows 11...")

        # Hapus tanggal jeda
        for name in UX_PAUSE_VALUES:
            cls.delete_registry_val(REG_UX_SETTINGS, name)

        # Hapus kebijakan WU & AU
        for name in WU_POLICY_VALUES:
            cls.delete_registry_val(REG_POLICY_WU, name)
        for name in AU_POLICY_VALUES:
            cls.delete_registry_val(REG_POLICY_AU, name)

        cls.delete_key_if_empty(REG_POLICY_AU)
        cls.delete_key_if_empty(REG_POLICY_WU)

        # Startup bawaan: wuauserv/BITS/WaaSMedic=3 (Manual), UsoSvc/DoSvc=2 (Automatic)
        cls.set_service_start("wuauserv", 3, log_fn)
        cls.set_service_start("BITS", 3, log_fn)
        cls.set_service_start("WaaSMedicSvc", 3, log_fn)
        cls.set_service_start("UsoSvc", 2, log_fn)
        cls.set_service_start("DoSvc", 2, log_fn)

        cls.set_tasks_enabled(True, log_fn)

        if log_fn:
            log_fn("Nilai bawaan Windows 11 berhasil dipulihkan.")
        append_history_log("Konfigurasi dipulihkan ke nilai bawaan standar Windows 11.")
        return True


# ============================================================================
# WORKER THREAD ASINKRON
# ============================================================================
class UpdateActionWorker(QThread):
    log_signal = Signal(str)
    finished_signal = Signal(bool, str)

    def __init__(self, action_name: str, **kwargs):
        super().__init__()
        self.action_name = action_name
        self.kwargs = kwargs

    def run(self):
        try:
            def log_cb(msg: str):
                self.log_signal.emit(msg)

            ok = False
            summary = ""

            if self.action_name == "pause_35":
                ok = UpdateBlockerEngine.apply_limited_pause(days=35, log_fn=log_cb)
                summary = "Pembaruan berhasil dijeda selama 35 hari."
            elif self.action_name == "mode_1_2077":
                exclude_drivers = self.kwargs.get("exclude_drivers", True)
                ok = UpdateBlockerEngine.apply_smart_pause_2077(exclude_drivers=exclude_drivers, log_fn=log_cb)
                summary = "Mode 1 (Jeda s/d 2077) berhasil diterapkan."
            elif self.action_name == "mode_2_lockdown":
                exclude_drivers = self.kwargs.get("exclude_drivers", True)
                ok = UpdateBlockerEngine.apply_total_lockdown(exclude_drivers=exclude_drivers, log_fn=log_cb)
                summary = "Mode 2 (Total Lockdown) berhasil diterapkan."
            elif self.action_name == "toggle_driver":
                block = self.kwargs.get("block", True)
                ok = UpdateBlockerEngine.set_driver_block(block=block, log_fn=log_cb)
                summary = f"Blokir driver otomatis {'diaktifkan' if block else 'dinonaktifkan'}."
            elif self.action_name == "clear_cache":
                cnt = UpdateBlockerEngine.clear_cache(log_fn=log_cb)
                ok = True
                summary = f"Cache Windows Update dibersihkan ({cnt} item dihapus)."
            elif self.action_name == "restore":
                use_baseline = self.kwargs.get("use_baseline", True)
                ok = UpdateBlockerEngine.restore_original_state(use_baseline=use_baseline, log_fn=log_cb)
                summary = "Konfigurasi Windows Update berhasil dipulihkan."
            else:
                summary = f"Tindakan tidak dikenal: {self.action_name}"

            if PrivilegeManager.acl_restore_failures:
                ok = False
                summary = (
                    f"{summary}\nNamun ACL asli kunci registri berikut gagal dipulihkan: "
                    f"{', '.join(PrivilegeManager.acl_restore_failures)}. "
                    "Jalankan 'Pulihkan Kondisi Awal' atau periksa riwayat.log."
                )

            self.finished_signal.emit(ok, summary)
        except (OSError, RuntimeError, ValueError) as e:
            log.exception("UpdateActionWorker run error")
            self.log_signal.emit(f"Terjadi kesalahan: {e}")
            self.finished_signal.emit(False, str(e))


# ============================================================================
# ANTARMUKA PENGGUNA TAB (PYSIDE6)
# ============================================================================
class WindowsUpdateTab(QWidget):
    """
    Antarmuka Diagnostik & Pengendali Windows Update dengan Desain Fluent Dark:
    - Banner Admin status jika running non-elevated
    - Kartu Header Ringkasan Status Windows Update & Tombol Segarkan
    - Kartu Tabel Status 5 Layanan Windows Update (Real-time)
    - Kartu Opsi Mode Pemblokiran (Jeda 35 Hari, Mode 1 2077, Mode 2 Lockdown)
    - Kartu Utilitas & Pemulihan (Pulihkan Kondisi Awal, Bersihkan Cache, Buka Tool Mandiri)
    - Kartu Konsol Log Aktivitas Realtime
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.worker: Optional[UpdateActionWorker] = None
        self.init_ui()
        self.refresh_status()

    def init_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(12)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(14)

        # -------------------------------------------------------------
        # 0. BANNER ADMINISTRATOR JIKA NON-ELEVATED
        # -------------------------------------------------------------
        self.admin_banner = AdminNeededBanner(
            "Mengubah layanan Windows Update dan kebijakan registry memerlukan hak Administrator. "
            "Jalankan FixNow sebagai Administrator untuk menerapkan perubahan."
        )
        self.admin_banner.setVisible(not is_admin())
        layout.addWidget(self.admin_banner)

        # -------------------------------------------------------------
        # 1. KARTU HEADER & STATUS RINGKASAN
        # -------------------------------------------------------------
        header_card = QFrame()
        header_card.setProperty("class", "Card")
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(16, 14, 16, 14)
        header_layout.setSpacing(16)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.lbl_main_title = QLabel("Windows 11 Update Blocker")
        self.lbl_main_title.setStyleSheet(tq("font-size: 16px; font-weight: 800; color: $text_primary;"))
        self.lbl_sub_title = QLabel(
            "Kelola jeda pembaruan, matikan layanan latar belakang, blokir driver otomatis, "
            "dan bersihkan berkas cache dengan pencadangan kondisi awal aman."
        )
        self.lbl_sub_title.setStyleSheet(tq("font-size: 12px; color: $text_muted;"))
        title_col.addWidget(self.lbl_main_title)
        title_col.addWidget(self.lbl_sub_title)
        header_layout.addLayout(title_col, 1)

        # Badge Status Besar
        self.badge_status = QLabel("MEMERIKSA...")
        self.badge_status.setProperty("variant", "badge")
        self.badge_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge_status.setMinimumWidth(160)
        self.badge_status.setFixedHeight(38)
        self.badge_status.setStyleSheet(tq("""
            QLabel {
                font-size: 12px;
                font-weight: 800;
                padding: 6px 14px;
                border-radius: 6px;
                border: 1px solid $border;
                background-color: $surface;
                color: $text_primary;
            }
        """))
        header_layout.addWidget(self.badge_status)

        # Tombol Segarkan Status (Aksi sekunder pada header)
        self.btn_refresh = QPushButton(" Segarkan")
        self.btn_refresh.setProperty("class", "SecondaryBtn")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.refresh_status)
        header_layout.addWidget(self.btn_refresh)

        layout.addWidget(header_card)

        # -------------------------------------------------------------
        # 2. KARTU STATUS METRIK & 5 LAYANAN
        # -------------------------------------------------------------
        metrics_card = QFrame()
        metrics_card.setProperty("class", "Card")
        metrics_layout = QVBoxLayout(metrics_card)
        metrics_layout.setContentsMargins(16, 14, 16, 14)
        metrics_layout.setSpacing(12)

        lbl_sec_services = QLabel("Status 5 Layanan Windows Update (Real-time)")
        lbl_sec_services.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $text_primary;"))
        metrics_layout.addWidget(lbl_sec_services)

        # Grid 5 Layanan
        self.grid_services = QGridLayout()
        self.grid_services.setSpacing(8)
        self.service_widgets = {}

        col_headers = ["Nama Layanan", "Startup Registry", "Status Berjalan"]
        for c, h in enumerate(col_headers):
            lbl_h = QLabel(h)
            lbl_h.setStyleSheet(tq("font-size: 11px; font-weight: 700; color: $text_muted;"))
            self.grid_services.addWidget(lbl_h, 0, c)

        for row, svc in enumerate(TARGET_SERVICES, start=1):
            name_lbl = QLabel(SERVICE_DISPLAY_NAMES.get(svc, svc))
            name_lbl.setStyleSheet(tq("font-size: 12px; font-weight: 600; color: $text_primary;"))

            type_lbl = QLabel("-")
            type_lbl.setStyleSheet(tq("font-size: 12px; color: $text_secondary;"))

            status_lbl = QLabel("-")
            status_lbl.setProperty("variant", "status")
            status_lbl.setStyleSheet(tq("font-size: 12px; font-weight: 700;"))

            self.grid_services.addWidget(name_lbl, row, 0)
            self.grid_services.addWidget(type_lbl, row, 1)
            self.grid_services.addWidget(status_lbl, row, 2)

            self.service_widgets[svc] = {
                "name": name_lbl,
                "type": type_lbl,
                "status": status_lbl,
            }

        metrics_layout.addLayout(self.grid_services)

        # Ringkasan Info (Jeda, Driver, Cache)
        info_row = QHBoxLayout()
        info_row.setSpacing(20)

        self.lbl_info_pause = QLabel("Batas Jeda: -")
        self.lbl_info_pause.setStyleSheet(tq("font-size: 11px; color: $text_secondary;"))
        self.lbl_info_driver = QLabel("Blokir Driver: -")
        self.lbl_info_driver.setStyleSheet(tq("font-size: 11px; color: $text_secondary;"))
        self.lbl_info_cache = QLabel("Ukuran Cache Unduhan: -")
        self.lbl_info_cache.setStyleSheet(tq("font-size: 11px; color: $text_secondary;"))

        info_row.addWidget(self.lbl_info_pause)
        info_row.addWidget(self.lbl_info_driver)
        info_row.addWidget(self.lbl_info_cache)
        info_row.addStretch()

        metrics_layout.addLayout(info_row)
        layout.addWidget(metrics_card)

        # -------------------------------------------------------------
        # 3. KARTU MODE PEMBLOKIRAN (ACTION CARD)
        # -------------------------------------------------------------
        action_card = QFrame()
        action_card.setProperty("class", "Card")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(16, 14, 16, 14)
        action_layout.setSpacing(12)

        lbl_sec_action = QLabel("Pilih Mode Blokir / Jeda Pembaruan")
        lbl_sec_action.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $text_primary;"))
        action_layout.addWidget(lbl_sec_action)

        lbl_action_desc = QLabel(
            "Pilih tingkat pemblokiran yang sesuai dengan kebutuhan pengujian atau penggunaan harian."
        )
        lbl_action_desc.setStyleSheet(tq("font-size: 11px; color: $text_muted;"))
        action_layout.addWidget(lbl_action_desc)

        # Baris Opsi Checkbox
        self.chk_exclude_drivers = QCheckBox("Sertakan Blokir Pembaruan Driver Otomatis (ExcludeWUDrivers)")
        self.chk_exclude_drivers.setChecked(True)
        self.chk_exclude_drivers.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_exclude_drivers.setStyleSheet(tq("color: $text_primary; font-size: 12px;"))
        action_layout.addWidget(self.chk_exclude_drivers)

        # Baris Tombol Mode
        # Sesuai aturan UI: Maksimal 1 tombol Primary/Danger per kartu!
        # Tombol Mode 1 dijadikan PrimaryBtn, lainnya SecondaryBtn.
        btn_mode_row = QHBoxLayout()
        btn_mode_row.setSpacing(12)

        self.btn_pause_35 = QPushButton("⏱️ Jeda 35 Hari (Disarankan)")
        self.btn_pause_35.setProperty("class", "SecondaryBtn")
        self.btn_pause_35.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pause_35.setToolTip("Menulis rentang waktu jeda 35 hari. Layanan & task tidak diubah.")
        self.btn_pause_35.clicked.connect(self.on_pause_35_clicked)
        btn_mode_row.addWidget(self.btn_pause_35)

        self.btn_mode_1 = QPushButton("🔒 Mode 1: Jeda s/d 2077")
        self.btn_mode_1.setProperty("class", "PrimaryBtn")
        self.btn_mode_1.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode_1.setToolTip("Jeda hingga 2077, matikan UsoSvc & WaaSMedicSvc, set lainnya ke Manual.")
        self.btn_mode_1.clicked.connect(self.on_mode_1_clicked)
        btn_mode_row.addWidget(self.btn_mode_1)

        self.btn_mode_2 = QPushButton("🛑 Mode 2: Total Lockdown")
        self.btn_mode_2.setProperty("class", "SecondaryBtn")
        self.btn_mode_2.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode_2.setToolTip("Matikan seluruh 5 layanan dan kunci halaman Windows Update.")
        self.btn_mode_2.clicked.connect(self.on_mode_2_clicked)
        btn_mode_row.addWidget(self.btn_mode_2)

        action_layout.addLayout(btn_mode_row)
        layout.addWidget(action_card)

        # -------------------------------------------------------------
        # 4. KARTU UTILITAS & PEMULIHAN
        # -------------------------------------------------------------
        util_card = QFrame()
        util_card.setProperty("class", "Card")
        util_layout = QVBoxLayout(util_card)
        util_layout.setContentsMargins(16, 14, 16, 14)
        util_layout.setSpacing(12)

        lbl_sec_util = QLabel("Utilitas & Pemulihan Kondisi Awal")
        lbl_sec_util.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $text_primary;"))
        util_layout.addWidget(lbl_sec_util)

        util_btn_row = QHBoxLayout()
        util_btn_row.setSpacing(12)

        self.btn_restore = QPushButton("🔄 Pulihkan Kondisi Awal")
        self.btn_restore.setProperty("class", "SecondaryBtn")
        self.btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore.setToolTip("Mengembalikan nilai registry dan layanan dari cadangan JSON atau nilai bawaan.")
        self.btn_restore.clicked.connect(self.on_restore_clicked)
        util_btn_row.addWidget(self.btn_restore)

        self.btn_clear_cache = QPushButton("🧹 Bersihkan Cache Unduhan")
        self.btn_clear_cache.setProperty("class", "SecondaryBtn")
        self.btn_clear_cache.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_cache.setToolTip("Hentikan wuauserv & BITS sementara dan bersihkan SoftwareDistribution\\Download.")
        self.btn_clear_cache.clicked.connect(self.on_clear_cache_clicked)
        util_btn_row.addWidget(self.btn_clear_cache)

        self.btn_toggle_driver = QPushButton("🛡️ Toggle Blokir Driver")
        self.btn_toggle_driver.setProperty("class", "SecondaryBtn")
        self.btn_toggle_driver.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_driver.clicked.connect(self.on_toggle_driver_clicked)
        util_btn_row.addWidget(self.btn_toggle_driver)

        # Tombol Buka Standalone Executable jika ada
        self.btn_open_standalone = QPushButton("🚀 Buka Tool Mandiri (.exe)")
        self.btn_open_standalone.setProperty("class", "SecondaryBtn")
        self.btn_open_standalone.setCursor(Qt.CursorShape.PointingHandCursor)
        if standalone_tool_path():
            self.btn_open_standalone.setToolTip("Meluncurkan aplikasi Win11UpdateBlocker.exe mandiri di jendela terpisah.")
        else:
            self.btn_open_standalone.setEnabled(False)
            self.btn_open_standalone.setToolTip("Win11UpdateBlocker.exe tidak ikut dalam paket ini.")
        self.btn_open_standalone.clicked.connect(self.open_standalone_tool)
        util_btn_row.addWidget(self.btn_open_standalone)

        util_layout.addLayout(util_btn_row)
        layout.addWidget(util_card)

        # -------------------------------------------------------------
        # 5. KARTU RIWAYAT & LOG OPERASI
        # -------------------------------------------------------------
        log_card = QFrame()
        log_card.setProperty("class", "Card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(16, 14, 16, 14)
        log_layout.setSpacing(8)

        log_header_row = QHBoxLayout()
        lbl_sec_log = QLabel("Riwayat & Log Operasi")
        lbl_sec_log.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $text_primary;"))
        log_header_row.addWidget(lbl_sec_log)
        log_header_row.addStretch()

        self.btn_clear_log = QPushButton("Bersihkan Log")
        self.btn_clear_log.setProperty("class", "SecondaryBtn")
        self.btn_clear_log.setFixedHeight(26)
        self.btn_clear_log.clicked.connect(lambda: self.txt_log.clear())
        log_header_row.addWidget(self.btn_clear_log)

        log_layout.addLayout(log_header_row)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMinimumHeight(140)
        self.txt_log.setMaximumHeight(200)
        self.txt_log.setStyleSheet(tq("""
            QTextEdit {
                background-color: $bg_root;
                color: $text_secondary;
                border: 1px solid $border;
                border-radius: 6px;
                font-family: Consolas, monospace;
                font-size: 11px;
                padding: 6px;
            }
        """))
        log_layout.addWidget(self.txt_log)

        layout.addWidget(log_card)

        scroll.setWidget(content_widget)
        root_layout.addWidget(scroll)

    # ------------------------------------------------------------------------
    # PEMBARUAN TAMPILAN STATUS
    # ------------------------------------------------------------------------
    def refresh_status(self) -> None:
        """Memperbarui status seluruh layanan dan status jeda ke tampilan."""
        status = UpdateBlockerEngine.get_full_snapshot()

        # Update badge
        self.badge_status.setText(status["state_title"])
        set_state(self.badge_status, status["state_color"])

        # Update status 5 layanan
        for svc_data in status["services"]:
            name = svc_data["name"]
            widgets = self.service_widgets.get(name)
            if widgets:
                widgets["type"].setText(svc_data["start_type"])
                widgets["status"].setText(svc_data["status_text"])
                st_color = "danger" if svc_data["is_disabled"] else "success" if svc_data["is_running"] else "idle"
                set_state(widgets["status"], st_color)

        # Update info footer
        pause_txt = f"Batas Jeda: {status['expiry_display']}" if status["is_paused"] else "Batas Jeda: Tidak Aktif"
        self.lbl_info_pause.setText(pause_txt)

        driver_txt = "Blokir Driver: AKTIF" if status["exclude_drivers"] else "Blokir Driver: Nonaktif"
        self.lbl_info_driver.setText(driver_txt)

        self.lbl_info_cache.setText(f"Ukuran Cache Unduhan: {status['cache_size_display']}")

        # Update toggle button text
        toggle_txt = "🛡️ Izinkan Pembaruan Driver" if status["exclude_drivers"] else "🛡️ Blokir Pembaruan Driver"
        self.btn_toggle_driver.setText(toggle_txt)

    def append_log(self, text: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.txt_log.append(f"[{ts}] {text}")
        self.txt_log.ensureCursorVisible()

    # ------------------------------------------------------------------------
    # EVENT HANDLERS
    # ------------------------------------------------------------------------
    def _execute_async_action(self, action_name: str, **kwargs) -> None:
        if self.worker and self.worker.isRunning():
            show_toast(self, "Operasi sebelumnya masih berjalan...", "warning")
            return

        self._set_ui_enabled(False)
        self.append_log(f"Memulai operasi: {action_name}...")

        self.worker = UpdateActionWorker(action_name, **kwargs)
        self.worker.log_signal.connect(self.append_log)
        self.worker.finished_signal.connect(self._on_action_finished)
        self.worker.start()

    def _set_ui_enabled(self, enabled: bool) -> None:
        self.btn_pause_35.setEnabled(enabled)
        self.btn_mode_1.setEnabled(enabled)
        self.btn_mode_2.setEnabled(enabled)
        self.btn_restore.setEnabled(enabled)
        self.btn_clear_cache.setEnabled(enabled)
        self.btn_toggle_driver.setEnabled(enabled)
        self.btn_refresh.setEnabled(enabled)

    def _on_action_finished(self, success: bool, message: str) -> None:
        self._set_ui_enabled(True)
        self.refresh_status()
        self.append_log(f"Operasi selesai: {message}")
        if success:
            show_toast(self, message, "success")
        elif PrivilegeManager.acl_restore_failures:
            # Toast hilang sendiri; kerusakan ACL registri layanan harus dilihat dan diakui teknisi.
            QMessageBox.warning(self, "ACL Registri Belum Pulih", message)
        else:
            show_toast(self, f"Gagal: {message}", "danger")

    def on_pause_35_clicked(self) -> None:
        reply = QMessageBox.question(
            self,
            "Konfirmasi Jeda 35 Hari",
            "Apakah Anda yakin ingin menjeda pembaruan Windows selama 35 hari?\n\n"
            "Layanan dan background task tidak akan diubah, dan sistem akan otomatis melanjutkan "
            "pembaruan setelah periode berakhir.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._execute_async_action("pause_35")

    def on_mode_1_clicked(self) -> None:
        exclude_drivers = self.chk_exclude_drivers.isChecked()
        reply = QMessageBox.question(
            self,
            "Konfirmasi Mode 1 (Jeda s/d 2077)",
            "Mode 1 akan mengatur batas jeda hingga tahun 2077, mengunci target rilis Windows, "
            "dan menonaktifkan layanan UsoSvc serta WaaSMedicSvc.\n\n"
            f"Blokir Pembaruan Driver: {'Ya' if exclude_drivers else 'Tidak'}\n\n"
            "Lanjutkan penerapan Mode 1?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._execute_async_action("mode_1_2077", exclude_drivers=exclude_drivers)

    def on_mode_2_clicked(self) -> None:
        exclude_drivers = self.chk_exclude_drivers.isChecked()
        reply = QMessageBox.warning(
            self,
            "Peringatan: Total Lockdown (Mode 2)",
            "PERINGATAN TINGKAT TINGGI:\n\n"
            "Mode 2 akan mematikan dan menonaktifkan KELIMA layanan Windows Update (wuauserv, UsoSvc, "
            "WaaSMedicSvc, BITS, DoSvc) serta mengunci antarmuka Windows Update.\n\n"
            "Catatan: Microsoft Store dan pengunduhan aplikasi bawaan tidak dapat berfungsi "
            "selama wuauserv & BITS dimatikan.\n\n"
            "Apakah Anda benar-benar yakin ingin menerapkan Total Lockdown?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._execute_async_action("mode_2_lockdown", exclude_drivers=exclude_drivers)

    def on_restore_clicked(self) -> None:
        has_baseline = os.path.exists(get_baseline_json_path())
        msg = (
            "Pilih metode pemulihan konfigurasi Windows Update:\n\n"
            "• Klik 'Yes' untuk memulihkan dari cadangan kondisi awal (JSON)\n"
            "• Klik 'No' untuk memulihkan ke nilai bawaan standar Windows 11\n"
            "• Klik 'Cancel' untuk membatalkan"
        ) if has_baseline else (
            "Berkas cadangan kondisi awal tidak ditemukan.\n\n"
            "Apakah Anda ingin memulihkan konfigurasi ke nilai bawaan standar Windows 11?"
        )

        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel if has_baseline else QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
        reply = QMessageBox.question(self, "Konfirmasi Pemulihan", msg, buttons, QMessageBox.StandardButton.Cancel)

        if reply == QMessageBox.StandardButton.Yes:
            self._execute_async_action("restore", use_baseline=has_baseline)
        elif has_baseline and reply == QMessageBox.StandardButton.No:
            self._execute_async_action("restore", use_baseline=False)

    def on_clear_cache_clicked(self) -> None:
        reply = QMessageBox.question(
            self,
            "Konfirmasi Pembersihan Cache",
            "Apakah Anda ingin membersihkan seluruh berkas unduhan tertunda di "
            "C:\\Windows\\SoftwareDistribution\\Download?\n\n"
            "Layanan Windows Update & BITS akan dihentikan sementara.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._execute_async_action("clear_cache")

    def on_toggle_driver_clicked(self) -> None:
        st = UpdateBlockerEngine.get_full_snapshot()
        new_block = not st["exclude_drivers"]
        self._execute_async_action("toggle_driver", block=new_block)

    def open_standalone_tool(self) -> None:
        """Meluncurkan aplikasi Win11UpdateBlocker.exe mandiri jika tersedia."""
        target_exe = standalone_tool_path()

        if target_exe:
            try:
                subprocess.Popen([target_exe], shell=False)
                show_toast(self, "Meluncurkan Win11UpdateBlocker.exe...", "success")
            except (OSError, subprocess.SubprocessError) as e:
                show_toast(self, f"Gagal membuka aplikasi: {e}", "danger")
        else:
            show_toast(self, "Berkas Win11UpdateBlocker.exe tidak ditemukan.", "warning")
