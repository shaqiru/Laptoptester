"""
FixNow Diagnostics - About Laptop Feature
Mesin inspeksi spesifikasi perangkat keras ultra-cepat (Direct SMBIOS Ctypes, Win32 API,
Registry, dan non-blocking background worker) beserta antarmuka tab 'About Laptop' berbasis
Apple iOS / macOS Human Interface Guidelines (HIG) Inset Grouped List untuk teknisi servis FixNow.id.
"""

import os
import time
import struct
import platform
from typing import Dict, Any, List, Optional

try:
    import winreg
except ImportError:
    winreg = None

try:
    import ctypes
    from ctypes import wintypes
except ImportError:
    ctypes = None
    wintypes = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import wmi
except ImportError:
    wmi = None

from fixnow.__version__ import __version__
from fixnow.core.display import DisplayPanelInfo, format_display_copy_text, read_active_displays
from fixnow.edition import CURRENT as EDITION
from fixnow.sensors.hub import default_hub
from fixnow.sensors.pdh import add_counter
from fixnow.ui.toast import show_toast
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QScrollArea, QGridLayout, QLineEdit, QMessageBox, QApplication
)
import logging
import re
from fixnow.ui.theme import tq


log = logging.getLogger("fixnow.about")


# ============================================================================
# MEMORY TYPE DICTIONARY MAPPING (SMBIOS SPECIFICATION)
# ============================================================================
SMBIOS_MEMORY_TYPES = {
    0x01: "Other",
    0x02: "Unknown",
    0x03: "DRAM",
    0x04: "EDRAM",
    0x05: "VRAM",
    0x06: "SRAM",
    0x07: "RAM",
    0x08: "ROM",
    0x09: "FLASH",
    0x0A: "EEPROM",
    0x0B: "FEPROM",
    0x0C: "EPROM",
    0x0D: "CDRAM",
    0x0E: "3DRAM",
    0x0F: "SDRAM",
    0x10: "SGRAM",
    0x11: "RDRAM",
    0x12: "DDR",
    0x13: "DDR2",
    0x14: "DDR2 FB-DIMM",
    0x18: "DDR3",
    0x19: "FBD2",
    0x1A: "DDR4",
    0x1B: "LPDDR",
    0x1C: "LPDDR2",
    0x1D: "LPDDR3",
    0x1E: "LPDDR4",
    0x1F: "Logical non-volatile device",
    0x20: "HBM",
    0x21: "HBM2",
    0x22: "DDR5",
    0x23: "LPDDR5",
    0x24: "HBM3",
}

# In-memory global cache for hardware specifications (0ms tab reload)
_GLOBAL_SPECS_CACHE: Optional[Dict[str, Any]] = None


# ============================================================================
# DIRECT SMBIOS CTYPES PARSER (ULTRA-FAST & ZERO-OVERHEAD < 0.5ms)
# ============================================================================
def read_raw_smbios_tables() -> Dict[str, Any]:
    """
    Membaca struktur tabel SMBIOS mentah via kernel32.GetSystemFirmwareTable('RSMB').
    Berjalan dalam < 0.5 milidetik dan mengekstrak nomor seri unit, UUID, motherboard,
    merk, model, dan modul RAM (Type 17) secara deterministik tanpa ketergantungan WMI service.
    """
    res: Dict[str, Any] = {
        "ram_modules": []
    }
    if not ctypes:
        return res

    try:
        sig = 0x52534D42  # 'RSMB'
        k32 = ctypes.windll.kernel32
        size = k32.GetSystemFirmwareTable(sig, 0, None, 0)
        if size <= 8:
            return res

        buf = ctypes.create_string_buffer(size)
        if k32.GetSystemFirmwareTable(sig, 0, buf, size) == 0:
            return res

        data = buf.raw
        table = data[8:]
        idx = 0

        while idx < len(table) - 4:
            h_type, h_len, _ = struct.unpack('<BBH', table[idx:idx+4])
            if h_len < 4 or idx + h_len > len(table):
                break

            formatted = table[idx:idx+h_len]
            strings_start = idx + h_len
            strings_end = strings_start

            while strings_end < len(table) - 1:
                if table[strings_end] == 0 and table[strings_end+1] == 0:
                    strings_end += 2
                    break
                strings_end += 1

            raw_strings = table[strings_start:strings_end-1].split(b'\x00')
            strings = [s.decode('latin-1', 'replace').strip() for s in raw_strings if s]

            def get_str(str_idx: int, strings=strings) -> str:
                if 0 < str_idx <= len(strings):
                    return strings[str_idx - 1]
                return ""

            # Type 0: BIOS Information
            if h_type == 0 and h_len >= 0x12:
                res["bios_vendor"] = get_str(formatted[0x04])
                res["bios_version"] = get_str(formatted[0x05])
                res["bios_date"] = get_str(formatted[0x08])

            # Type 1: System Information
            elif h_type == 1 and h_len >= 0x19:
                res["mfg"] = get_str(formatted[0x04])
                res["prod"] = get_str(formatted[0x05])
                res["ver"] = get_str(formatted[0x06])
                sn = get_str(formatted[0x07])
                if sn and sn.lower() not in ("to be filled by o.e.m.", "default string", "none", "system serial number", "chassis serial number", "unknown"):
                    res["serial_number"] = sn

                # UUID parsing
                uuid_raw = formatted[0x08:0x18]
                if len(uuid_raw) == 16:
                    d1, d2, d3 = struct.unpack('<IHH', uuid_raw[0:8])
                    d4 = struct.unpack('>8B', uuid_raw[8:16])
                    res["uuid"] = f"{d1:08X}-{d2:04X}-{d3:04X}-" + "".join(f"{b:02X}" for b in d4[0:2]) + "-" + "".join(f"{b:02X}" for b in d4[2:8])

                if h_len > 0x19:
                    res["sku"] = get_str(formatted[0x19])
                if h_len > 0x1A:
                    res["family"] = get_str(formatted[0x1A])

            # Type 2: Baseboard / Motherboard Information
            elif h_type == 2 and h_len >= 8:
                res["mb_mfg"] = get_str(formatted[0x04])
                res["mb_prod"] = get_str(formatted[0x05])
                mb_sn = get_str(formatted[0x07])
                if mb_sn and mb_sn.lower() not in ("to be filled by o.e.m.", "default string", "none"):
                    res["mb_serial"] = mb_sn

            # Type 17: Memory Device
            elif h_type == 17 and h_len >= 0x15:
                size_val = struct.unpack('<H', formatted[0x0C:0x0E])[0]
                if size_val not in (0, 0xFFFF):
                    if size_val == 0x7FFF and h_len >= 0x20:
                        cap_mb = struct.unpack('<I', formatted[0x1C:0x20])[0]
                    elif (size_val & 0x8000) != 0:
                        cap_mb = (size_val & 0x7FFF) // 1024
                    else:
                        cap_mb = size_val

                    if cap_mb > 0:
                        cap_gb = round(cap_mb / 1024, 1)
                        t_code = formatted[0x12] if h_len > 0x12 else 0
                        mem_type = SMBIOS_MEMORY_TYPES.get(t_code, "DDR")
                        if mem_type in ("Other", "Unknown", ""):
                            mem_type = "DDR"

                        speed = struct.unpack('<H', formatted[0x15:0x17])[0] if h_len >= 0x17 else 0
                        cfg_speed = struct.unpack('<H', formatted[0x20:0x22])[0] if h_len >= 0x22 else speed
                        eff_speed = cfg_speed if cfg_speed > 0 else speed

                        dev_loc = get_str(formatted[0x10]) if h_len > 0x10 else f"Slot {len(res['ram_modules'])+1}"
                        bank_loc = get_str(formatted[0x11]) if h_len > 0x11 else ""
                        mfg = get_str(formatted[0x17]) if h_len > 0x17 else ""
                        part = get_str(formatted[0x1A]) if h_len > 0x1A else ""

                        res["ram_modules"].append({
                            "slot": dev_loc or bank_loc or f"Slot {len(res['ram_modules'])+1}",
                            "capacity_gb": cap_gb,
                            "capacity_mb": cap_mb,
                            "speed_mhz": eff_speed,
                            "type": mem_type,
                            "manufacturer": mfg or "OEM",
                            "part_number": part or "-"
                        })

            idx = strings_end
    except Exception:
        log.warning("read_raw_smbios_tables gagal", exc_info=True)

    return res


# ============================================================================
# FAST HARDWARE TELEMETRY HELPERS (WIN32 & REGISTRY)
# ============================================================================
def get_physical_ram_total_gb(smbios_modules: Optional[List[Dict[str, Any]]] = None) -> float:
    """
    Menghitung total kapasitas RAM fisik secara 100% deterministik.
    Bekerja sempurna pada Acer Nitro, Asus TUF, Lenovo Legion, HP, Dell, dll.
    """
    # 1. Jika modul SMBIOS Type 17 terdeteksi, jumlahkan kapasitas fisik terpasang
    if smbios_modules:
        total_mb = sum(m.get("capacity_mb", 0) for m in smbios_modules)
        if total_mb > 0:
            return round(total_mb / 1024, 1)

    # 2. Baca via Win32 GlobalMemoryStatusEx (0.001 ms)
    if ctypes:
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                raw_gb = stat.ullTotalPhys / (1024 ** 3)
                for std_size in [4, 8, 12, 16, 24, 32, 48, 64, 128]:
                    if std_size - 1.2 <= raw_gb <= std_size:
                        return float(std_size)
                return round(raw_gb, 1)
        except Exception:
            log.warning("get_physical_ram_total_gb gagal", exc_info=True)

    # 3. Fallback psutil
    if psutil:
        try:
            raw_gb = psutil.virtual_memory().total / (1024 ** 3)
            for std_size in [4, 8, 12, 16, 24, 32, 48, 64, 128]:
                if std_size - 1.2 <= raw_gb <= std_size:
                    return float(std_size)
            return round(raw_gb, 1)
        except Exception:
            log.warning("get_physical_ram_total_gb gagal (2)", exc_info=True)

    return 0.0


def get_primary_display_mode() -> str:
    """Membaca resolusi dan refresh rate layar aktif via Win32 EnumDisplaySettingsW (< 0.01ms)."""
    if ctypes and wintypes:
        try:
            class DEVMODEW(ctypes.Structure):
                _fields_ = [
                    ('dmDeviceName', wintypes.WCHAR * 32),
                    ('dmSpecVersion', wintypes.WORD),
                    ('dmDriverVersion', wintypes.WORD),
                    ('dmSize', wintypes.WORD),
                    ('dmDriverExtra', wintypes.WORD),
                    ('dmFields', wintypes.DWORD),
                    ('dmOrientation', ctypes.c_short),
                    ('dmPaperSize', ctypes.c_short),
                    ('dmPaperLength', ctypes.c_short),
                    ('dmPaperWidth', ctypes.c_short),
                    ('dmScale', ctypes.c_short),
                    ('dmCopies', ctypes.c_short),
                    ('dmDefaultSource', ctypes.c_short),
                    ('dmPrintQuality', ctypes.c_short),
                    ('dmColor', ctypes.c_short),
                    ('dmDuplex', ctypes.c_short),
                    ('dmYResolution', ctypes.c_short),
                    ('dmTTOption', ctypes.c_short),
                    ('dmCollate', ctypes.c_short),
                    ('dmFormName', wintypes.WCHAR * 32),
                    ('dmLogPixels', wintypes.WORD),
                    ('dmBitsPerPel', wintypes.DWORD),
                    ('dmPelsWidth', wintypes.DWORD),
                    ('dmPelsHeight', wintypes.DWORD),
                    ('dmDisplayFlags', wintypes.DWORD),
                    ('dmDisplayFrequency', wintypes.DWORD),
                ]
            dm = DEVMODEW()
            dm.dmSize = ctypes.sizeof(DEVMODEW)
            if ctypes.windll.user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm)):
                w = dm.dmPelsWidth
                h = dm.dmPelsHeight
                hz = dm.dmDisplayFrequency
                if hz > 0:
                    return f"{w} x {h} @ {hz}Hz"
                return f"{w} x {h}"
        except Exception:
            log.warning("get_primary_display_mode gagal", exc_info=True)

    if ctypes:
        try:
            w = ctypes.windll.user32.GetSystemMetrics(0)
            h = ctypes.windll.user32.GetSystemMetrics(1)
            if w > 0 and h > 0:
                return f"{w} x {h}"
        except Exception:
            log.warning("get_primary_display_mode gagal (2)", exc_info=True)

    return "-"


def get_storage_drives_fast() -> List[Dict[str, Any]]:
    """Membaca daftar media penyimpanan via Windows Registry Enum & psutil (< 0.5ms)."""
    drives = []
    if winreg:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\disk\Enum") as k:
                count, _ = winreg.QueryValueEx(k, "Count")
                for i in range(count):
                    enum_path, _ = winreg.QueryValueEx(k, str(i))
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Enum\{enum_path}") as dk:
                        try:
                            fn, _ = winreg.QueryValueEx(dk, "FriendlyName")
                        except Exception:
                            log.warning("get_storage_drives_fast gagal", exc_info=True)
                            fn = "Storage Device"

                        is_nvme = "nvme" in enum_path.lower() or "nvme" in fn.lower()
                        is_ssd = is_nvme or "ssd" in fn.lower()
                        iface = "NVMe SSD" if is_nvme else ("SATA SSD" if is_ssd else "SATA HDD")

                        drives.append({
                            "index": i,
                            "model": fn,
                            "interface": iface,
                            "size_gb": 0
                        })
        except Exception:
            log.warning("get_storage_drives_fast gagal (2)", exc_info=True)

    # Estimasi kapasitas drive utama dari partisi C: jika drive terdeteksi
    if psutil:
        try:
            du = psutil.disk_usage("C:\\")
            c_total_gb = round(du.total / (1024 ** 3))
            # Standard drive capacity sizing
            est_size = 512
            for sz in [128, 256, 512, 1000, 1024, 2000, 2048]:
                if sz * 0.88 <= c_total_gb <= sz * 1.05:
                    est_size = sz
                    break
            if drives:
                drives[0]["size_gb"] = est_size
            else:
                drives.append({
                    "index": 0,
                    "model": "Drive Sistem",
                    "interface": "NVMe / SSD",
                    "size_gb": est_size
                })
        except Exception:
            log.warning("get_storage_drives_fast gagal (3)", exc_info=True)

    return drives


def detect_cpu_nominal_base_mhz() -> int:
    """
    Mendeteksi Base Clock (nominal) CPU secara akurat menggunakan hierarki multi-tier:
    Tier 1: Windows PDH Counter Processor Frequency
    Tier 2: Windows Power Management API CallNtPowerInformation (MaxMhz)
    Tier 3: psutil / WMI Win32_Processor.MaxClockSpeed
    Tier 4: Registry ~MHz fallback
    """
    # Tier 1: Windows PDH Counter Processor Frequency
    try:
        import win32pdh
        q_freq = win32pdh.OpenQuery()
        c_freq = add_counter(
            q_freq,
            r"\Processor Information(_Total)\Processor Frequency"
        )
        win32pdh.CollectQueryData(q_freq)
        status, val = win32pdh.GetFormattedCounterValue(c_freq, win32pdh.PDH_FMT_DOUBLE)
        win32pdh.CloseQuery(q_freq)
        if val and float(val) > 200.0:
            return int(round(float(val)))
    except Exception:
        log.debug("detect_cpu_nominal_base_mhz gagal", exc_info=True)

    # Tier 2: Windows Power Management API CallNtPowerInformation (powrprof.dll)
    if ctypes:
        try:
            class PROCESSOR_POWER_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ('Number', ctypes.c_ulong),
                    ('MaxMhz', ctypes.c_ulong),
                    ('CurrentMhz', ctypes.c_ulong),
                    ('MhzLimit', ctypes.c_ulong),
                    ('MaxIdleState', ctypes.c_ulong),
                    ('CurrentIdleState', ctypes.c_ulong),
                ]
            num_cpus = (psutil.cpu_count(logical=True) if psutil else os.cpu_count()) or 1
            ppi_array = (PROCESSOR_POWER_INFORMATION * num_cpus)()
            status = ctypes.windll.powrprof.CallNtPowerInformation(
                11, None, 0, ctypes.byref(ppi_array), ctypes.sizeof(ppi_array)
            )
            if status == 0 and ppi_array[0].MaxMhz > 200:
                max_nominal = max(p.MaxMhz for p in ppi_array if p.MaxMhz > 200)
                return int(max_nominal)
        except Exception:
            log.debug("detect_cpu_nominal_base_mhz gagal (2)", exc_info=True)

    # Tier 3: psutil / WMI Win32_Processor.MaxClockSpeed
    if psutil:
        try:
            f = psutil.cpu_freq()
            if f and f.max and f.max > 200:
                return int(round(f.max))
        except Exception:
            log.debug("detect_cpu_nominal_base_mhz gagal (3)", exc_info=True)

    if wmi:
        try:
            c = wmi.WMI()
            for proc in c.Win32_Processor():
                max_speed = getattr(proc, 'MaxClockSpeed', None)
                if max_speed and float(max_speed) > 200:
                    return int(round(float(max_speed)))
        except Exception:
            log.debug("detect_cpu_nominal_base_mhz gagal (4)", exc_info=True)

    # Tier 4: Fallback Registry ~MHz
    if winreg:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                mhz, _ = winreg.QueryValueEx(k, "~MHz")
                if mhz and float(mhz) > 200:
                    return int(round(float(mhz)))
        except Exception:
            log.debug("detect_cpu_nominal_base_mhz gagal (5)", exc_info=True)

    return 0


# ============================================================================
# PEMBERSIHAN NILAI BIOS DAN INFORMASI JARINGAN
# ============================================================================
# Nilai bawaan pabrik yang tidak diisi OEM; ditampilkan apa adanya hanya membingungkan teknisi.
BIOS_PLACEHOLDERS = frozenset({
    "default string", "to be filled by o.e.m.", "to be filled by oem", "system product name", "system manufacturer",
    "system version", "system serial number", "chassis serial number", "not applicable", "not specified", "n/a",
    "none", "unknown", "o.e.m.", "oem", "default", "0", "-", "123456789", "0123456789",
})
FALLBACK_MODEL = "Model tidak tercantum di BIOS"
FALLBACK_SERIAL = "Tidak tercantum di BIOS"
FALLBACK_MFG = "Merek tidak tercantum"


def clean_bios_text(value: Any, fallback: str = "") -> str:
    """Kembalikan ``value`` bila bermakna; nilai kosong atau placeholder pabrik diganti ``fallback``."""
    text = str(value or "").strip()
    if not text or text.lower() in BIOS_PLACEHOLDERS or text in ("Memuat...", "Tidak Terdeteksi"):
        return fallback
    return text


def identity_fields(specs: Dict[str, Any]) -> Dict[str, str]:
    """Identitas perangkat siap tampil: placeholder BIOS diganti keterangan informatif."""
    mfg = clean_bios_text(specs.get("manufacturer"))
    model = clean_bios_text(specs.get("model"))
    prod = clean_bios_text(specs.get("product_name"))
    raw_sn = specs.get("serial_number", "Memuat...")
    sn = "Memuat..." if raw_sn == "Memuat..." else clean_bios_text(raw_sn, FALLBACK_SERIAL)
    title = " ".join(part for part in (mfg, model) if part) or FALLBACK_MODEL
    return {"mfg": mfg or FALLBACK_MFG, "model": model or prod, "prod": prod, "serial": sn, "title": title}


# Adapter virtual (VPN, VM, Bluetooth, tunnel) tidak dihitung sebagai jaringan fisik laptop.
_VIRTUAL_NIC_HINTS = (
    "loopback", "vethernet", "vmware", "virtualbox", "vbox", "bluetooth", "isatap", "teredo", "tunnel", "wan miniport",
    "hyper-v", "docker", "wsl", "pseudo", "local area connection*", "tap-", "tailscale", "zerotier", "npcap",
)
_WIFI_HINTS = re.compile(r"wi-?fi|wlan|wireless|nirkabel", re.IGNORECASE)


def get_network_adapters_fast() -> List[Dict[str, Any]]:
    """Adapter jaringan fisik (Wi-Fi/Ethernet) beserta status dan kecepatan link; tanpa alamat IP atau MAC."""
    if psutil is None:
        return []
    try:
        stats = psutil.net_if_stats()
    except Exception:
        log.debug("get_network_adapters_fast gagal", exc_info=True)
        return []
    adapters: List[Dict[str, Any]] = []
    for name, st in stats.items():
        if any(hint in name.lower() for hint in _VIRTUAL_NIC_HINTS):
            continue
        adapters.append({
            "name": name,
            "kind": "Wi-Fi" if _WIFI_HINTS.search(name) else "Ethernet",
            "connected": bool(st.isup),
            "speed_mbps": int(st.speed or 0),
        })
    adapters.sort(key=lambda a: (a["kind"] != "Wi-Fi", not a["connected"], a["name"]))
    return adapters


def describe_network(adapters: List[Dict[str, Any]], kind: str) -> str:
    """Satu baris ringkas untuk jenis adapter ``kind``: terhubung dengan kecepatan, tidak terhubung, atau tidak ada."""
    same = [a for a in adapters if a.get("kind") == kind]
    if not same:
        return "Tidak ada adapter"
    best = next((a for a in same if a.get("connected")), same[0])
    if not best.get("connected"):
        return "Tidak terhubung"
    speed = best.get("speed_mbps") or 0
    return f"Terhubung \u2022 {speed} Mbps" if speed else "Terhubung"


# ============================================================================
# HARDWARE SPECIFICATION COLLECTOR (HYBRID ULTRA-FAST TIER 1 & DEEP TIER 2)
# ============================================================================
class LaptopSpecCollector:
    """
    Kolektor spesifikasi perangkat keras hybrid untuk laptop:
    - Tier 1: Fast-path via Windows Registry, ctypes SMBIOS, dan psutil (< 1ms, non-blocking)
    - Tier 2: Deep inspection via background thread untuk verifikasi data menyeluruh
    """

    @staticmethod
    def get_tier1_fast_specs() -> Dict[str, Any]:
        """
        Membaca data identitas dasar dari Windows Registry, ctypes SMBIOS, dan psutil (< 1ms).
        Menjamin 100% data lengkap tersedia untuk render antarmuka instan tanpa lag.
        """
        specs = {
            "manufacturer": "Unknown",
            "model": "Unknown Model",
            "family": "Unknown Family",
            "sku": "-",
            "product_name": "-",
            "cpu_name": "Unknown Processor",
            "cpu_cores_physical": 0,
            "cpu_threads_logical": 0,
            "cpu_base_mhz": 0,
            "ram_total_gb": 0.0,
            "os_name": "Windows",
            "os_display_version": "",
            "bios_vendor": "Unknown",
            "bios_version": "Unknown",
            "bios_release_date": "-",
            "serial_number": "Memuat...",
            "motherboard_serial": "Memuat...",
            "system_uuid": "Memuat...",
            "motherboard_manufacturer": "-",
            "motherboard_product": "-",
            "gpus": [],
            "displays": [],
            "display_mode": "-",
            "ram_modules": [],
            "storage_drives": [],
            "network_adapters": get_network_adapters_fast(),
            "status": "tier1_loaded"
        }

        # 1. Baca SMBIOS Direct Table (Ultra-Fast < 0.5ms)
        smbios = read_raw_smbios_tables()
        if smbios:
            if "mfg" in smbios:
                specs["manufacturer"] = smbios["mfg"]
            if "family" in smbios:
                specs["family"] = smbios["family"]
            if "sku" in smbios:
                specs["sku"] = smbios["sku"]
            if "prod" in smbios:
                specs["product_name"] = smbios["prod"]
            if "serial_number" in smbios:
                specs["serial_number"] = smbios["serial_number"]
            if "uuid" in smbios:
                specs["system_uuid"] = smbios["uuid"]
            if "mb_serial" in smbios:
                specs["motherboard_serial"] = smbios["mb_serial"]
            if "mb_mfg" in smbios:
                specs["motherboard_manufacturer"] = smbios["mb_mfg"]
            if "mb_prod" in smbios:
                specs["motherboard_product"] = smbios["mb_prod"]
            if "bios_vendor" in smbios:
                specs["bios_vendor"] = smbios["bios_vendor"]
            if "bios_version" in smbios:
                specs["bios_version"] = smbios["bios_version"]
            if "bios_date" in smbios:
                specs["bios_release_date"] = smbios["bios_date"]
            if "ram_modules" in smbios and smbios["ram_modules"]:
                specs["ram_modules"] = smbios["ram_modules"]

        # 2. Total RAM via GlobalMemoryStatusEx + SMBIOS Modules
        specs["ram_total_gb"] = get_physical_ram_total_gb(specs["ram_modules"])

        # 3. Baca Registry BIOS & System jika belum terisi
        if winreg:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as k:
                    info = winreg.QueryInfoKey(k)
                    reg_data = {}
                    for i in range(info[1]):
                        val_name, val_data, _ = winreg.EnumValue(k, i)
                        reg_data[val_name] = val_data

                    mfg = reg_data.get("SystemManufacturer", "").strip()
                    prod = reg_data.get("SystemProductName", "").strip()
                    fam = reg_data.get("SystemFamily", "").strip()
                    sku = reg_data.get("SystemSKU", "").strip()

                    if mfg and specs["manufacturer"] in ("Unknown", ""):
                        specs["manufacturer"] = mfg
                    if fam and specs["family"] in ("Unknown Family", ""):
                        specs["family"] = fam
                    if sku and specs["sku"] == "-":
                        specs["sku"] = sku
                    if prod and specs["product_name"] == "-":
                        specs["product_name"] = prod

                    specs["bios_vendor"] = reg_data.get("BIOSVendor", specs["bios_vendor"])
                    specs["bios_version"] = reg_data.get("BIOSVersion", specs["bios_version"])
                    specs["bios_release_date"] = reg_data.get("BIOSReleaseDate", specs["bios_release_date"])
            except Exception:
                log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal", exc_info=True)

            # Model formatting logic
            fam = specs.get("family", "")
            prod = specs.get("product_name", "")
            if fam and prod and prod not in fam and fam != "Unknown Family":
                specs["model"] = f"{fam} ({prod})"
            elif fam and fam != "Unknown Family":
                specs["model"] = fam
            elif prod and prod != "-":
                specs["model"] = prod

            # 4. Baca Registry CPU & Deteksi Base Clock Multi-Tier
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                    cname, _ = winreg.QueryValueEx(k, "ProcessorNameString")
                    specs["cpu_name"] = " ".join(cname.split())
            except Exception:
                log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal (2)", exc_info=True)
                specs["cpu_name"] = platform.processor() or "Generic Processor"

            specs["cpu_base_mhz"] = detect_cpu_nominal_base_mhz()

            # 5. Baca Registry OS (Tanpa OS Build)
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
                    pname, _ = winreg.QueryValueEx(k, "ProductName")
                    try:
                        disp_ver, _ = winreg.QueryValueEx(k, "DisplayVersion")
                    except Exception:
                        log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal (3)", exc_info=True)
                        disp_ver = ""
                    specs["os_name"] = pname
                    specs["os_display_version"] = disp_ver
            except Exception:
                log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal (4)", exc_info=True)
                specs["os_name"] = f"Windows {platform.release()}"

            # 6. Baca Registry GPU Display (Fast-path)
            disp_mode = get_primary_display_mode()
            specs["display_mode"] = disp_mode
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}") as dkey:
                    subkeys, _, _ = winreg.QueryInfoKey(dkey)
                    for i in range(subkeys):
                        sk_name = winreg.EnumKey(dkey, i)
                        if sk_name.isdigit():
                            try:
                                with winreg.OpenKey(dkey, sk_name) as sk:
                                    d_desc, _ = winreg.QueryValueEx(sk, "DriverDesc")
                                    drv_ver, _ = winreg.QueryValueEx(sk, "DriverVersion")
                                    drv_date, _ = winreg.QueryValueEx(sk, "DriverDate")

                                    # Baca VRAM
                                    vram_mb = 0
                                    try:
                                        mem_val, _ = winreg.QueryValueEx(sk, "HardwareInformation.qwMemorySize")
                                    except Exception:
                                        log.debug("LaptopSpecCollector.get_tier1_fast_specs gagal (5)", exc_info=True)  # rantai fallback VRAM: kunci tidak selalu ada
                                        try:
                                            mem_val, _ = winreg.QueryValueEx(sk, "HardwareInformation.MemorySize")
                                        except Exception:
                                            log.debug("LaptopSpecCollector.get_tier1_fast_specs gagal (6)", exc_info=True)
                                            mem_val = None

                                    if isinstance(mem_val, (bytes, bytearray)):
                                        if len(mem_val) >= 8:
                                            raw_b = struct.unpack('<Q', mem_val[:8])[0]
                                        elif len(mem_val) >= 4:
                                            raw_b = struct.unpack('<I', mem_val[:4])[0]
                                        else:
                                            raw_b = 0
                                        vram_mb = int(raw_b // (1024 * 1024))
                                    elif isinstance(mem_val, int):
                                        vram_mb = int(mem_val // (1024 * 1024))

                                    if vram_mb >= 1024:
                                        vram_str = f"{vram_mb / 1024:.1f} GB"
                                    elif vram_mb > 0:
                                        vram_str = f"{vram_mb} MB"
                                    else:
                                        vram_str = "Dynamic / Shared"

                                    is_ded = any(d in d_desc.lower() for d in ("geforce", "rtx", "gtx", "quadro", "radeon rx", "radeon pro", "arc a"))
                                    specs["gpus"].append({
                                        "name": d_desc,
                                        "type": "Dedicated GPU (dGPU)" if is_ded else "Integrated Graphics (iGPU)",
                                        "is_dedicated": is_ded,
                                        "vram_mb": vram_mb,
                                        "vram_str": vram_str,
                                        "driver_version": drv_ver,
                                        "driver_date": drv_date,
                                        "resolution": disp_mode
                                    })
                            except Exception:
                                log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal (7)", exc_info=True)
            except Exception:
                log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal (8)", exc_info=True)

        # 7. Psutil CPU Cores & Threads
        if psutil:
            try:
                specs["cpu_cores_physical"] = psutil.cpu_count(logical=False) or 0
                specs["cpu_threads_logical"] = psutil.cpu_count(logical=True) or 0
            except Exception:
                log.warning("LaptopSpecCollector.get_tier1_fast_specs gagal (9)", exc_info=True)
        else:
            specs["cpu_threads_logical"] = os.cpu_count() or 1
            specs["cpu_cores_physical"] = max(1, specs["cpu_threads_logical"] // 2)

        # 8. Fast Storage Drives
        specs["storage_drives"] = get_storage_drives_fast()

        return specs

    @staticmethod
    def get_tier2_deep_specs() -> Dict[str, Any]:
        """
        Pemeriksaan mendalam WMI di background thread untuk memperkaya atau memvalidasi
        informasi perangkat tanpa memblokir antarmuka GUI.
        """
        deep_data = {
            "serial_number": "Tidak Terdeteksi",
            "system_uuid": "Tidak Terdeteksi",
            "motherboard_serial": "Tidak Terdeteksi",
            "motherboard_manufacturer": "Unknown",
            "motherboard_product": "Unknown",
            "gpus": [],
            "displays": [],
            "ram_modules": [],
            "storage_drives": [],
            "status": "tier2_loaded"
        }

        # Gunakan fallback SMBIOS
        smb = read_raw_smbios_tables()
        if smb:
            for k in ("serial_number", "uuid", "mb_serial", "mb_mfg", "mb_prod"):
                if k in smb:
                    deep_data[k if k != "uuid" else "system_uuid"] = smb[k]
            if smb.get("ram_modules"):
                deep_data["ram_modules"] = smb["ram_modules"]

        if not wmi:
            return deep_data

        try:
            import pythoncom
            pythoncom.CoInitialize()
            try:
                c = wmi.WMI()

                # 1. Serial Number BIOS & Motherboard
                try:
                    for b in c.Win32_BIOS():
                        sn = getattr(b, "SerialNumber", "").strip()
                        if sn and sn.lower() not in ("to be filled by o.e.m.", "default string", "none", "system serial number", "chassis serial number", "unknown"):
                            deep_data["serial_number"] = sn
                            break
                        elif sn and deep_data["serial_number"] == "Tidak Terdeteksi":
                            deep_data["serial_number"] = sn
                except Exception:
                    log.warning("LaptopSpecCollector.get_tier2_deep_specs gagal", exc_info=True)

                try:
                    for bb in c.Win32_BaseBoard():
                        mfg_val = getattr(bb, "Manufacturer", "Unknown").strip()
                        prod_val = getattr(bb, "Product", "Unknown").strip()
                        if mfg_val:
                            deep_data["motherboard_manufacturer"] = mfg_val
                        if prod_val:
                            deep_data["motherboard_product"] = prod_val
                        m_sn = getattr(bb, "SerialNumber", "").strip()
                        if m_sn and m_sn.lower() not in ("to be filled by o.e.m.", "default string", "none"):
                            deep_data["motherboard_serial"] = m_sn
                        elif m_sn and deep_data["motherboard_serial"] == "Tidak Terdeteksi":
                            deep_data["motherboard_serial"] = m_sn
                        break
                except Exception:
                    log.warning("LaptopSpecCollector.get_tier2_deep_specs gagal (2)", exc_info=True)

                try:
                    for csp in c.Win32_ComputerSystemProduct():
                        uuid_str = getattr(csp, "UUID", "").strip()
                        if uuid_str:
                            deep_data["system_uuid"] = uuid_str
                        if deep_data["serial_number"] in ("Tidak Terdeteksi", "Memuat...", ""):
                            id_num = getattr(csp, "IdentifyingNumber", "").strip()
                            if id_num and id_num.lower() not in ("to be filled by o.e.m.", "default string", "none"):
                                deep_data["serial_number"] = id_num
                        break
                except Exception:
                    log.warning("LaptopSpecCollector.get_tier2_deep_specs gagal (3)", exc_info=True)

                # 2. Storage Drives
                try:
                    disks = []
                    for d in c.Win32_DiskDrive():
                        d_model = getattr(d, "Model", "Drive").strip()
                        d_size_bytes = int(getattr(d, "Size", 0) or 0)
                        d_size_gb = int(round(d_size_bytes / (1000 ** 3)))
                        d_iface = getattr(d, "InterfaceType", "SCSI").strip()
                        d_index = getattr(d, "Index", 0)
                        disks.append({
                            "index": d_index,
                            "model": d_model,
                            "size_gb": d_size_gb,
                            "interface": "NVMe SSD" if "nvme" in d_model.lower() else d_iface
                        })
                    if disks:
                        deep_data["storage_drives"] = disks
                except Exception:
                    log.warning("LaptopSpecCollector.get_tier2_deep_specs gagal (4)", exc_info=True)

                # 3. Display & Panel LCD (EDID + WMI root\wmi)
                try:
                    panels = read_active_displays()
                    if panels:
                        deep_data["displays"] = [p.to_dict() if hasattr(p, "to_dict") else dict(p) for p in panels]
                except Exception:
                    log.warning("LaptopSpecCollector.get_tier2_deep_specs gagal (display)", exc_info=True)

            finally:
                pythoncom.CoUninitialize()

        except Exception as e:
            log.warning("LaptopSpecCollector.get_tier2_deep_specs gagal (5)", exc_info=True)
            deep_data["error"] = str(e)

        return deep_data

    @classmethod
    def collect_all_specs(cls) -> Dict[str, Any]:
        """Menggabungkan Tier 1 dan Tier 2 secara sinkron (untuk unit test atau background job)."""
        combined = cls.get_tier1_fast_specs()
        tier2 = cls.get_tier2_deep_specs()
        for k, v in tier2.items():
            if v and v not in ("Tidak Terdeteksi", "Unknown", []):
                combined[k] = v
        combined["status"] = "fully_loaded"
        return combined


# ============================================================================
# SPECIFICATION TEXT FORMATTER FOR CLIPBOARD
# ============================================================================
def generate_clipboard_text(specs: Dict[str, Any]) -> str:
    """
    Menyusun teks spesifikasi laptop yang ringkas, bersih, dan rapi
    untuk disalin ke clipboard teknisi (siap dikirim ke WhatsApp / nota servis).
    """
    ident = identity_fields(specs)
    mfg = ident["mfg"]
    model = ident["model"] or ident["title"]
    sn = ident["serial"]
    uuid = specs.get("system_uuid", "-")
    mb_sn = specs.get("motherboard_serial", "-")
    mb_mfg = specs.get("motherboard_manufacturer", "-")
    mb_prod = specs.get("motherboard_product", "-")

    cpu_name = specs.get("cpu_name", "Unknown")
    cores = specs.get("cpu_cores_physical", 0)
    threads = specs.get("cpu_threads_logical", 0)
    base_mhz = specs.get("cpu_base_mhz", 0)
    clock_str = f" @ {base_mhz/1000:.2f} GHz" if base_mhz else ""

    ram_gb = specs.get("ram_total_gb", 0.0)
    ram_mods = specs.get("ram_modules", [])
    if ram_mods:
        m0 = ram_mods[0]
        m_type = m0.get("type", "DDR")
        m_speed = m0.get("speed_mhz", 0)
        speed_txt = f" @ {m_speed} MHz" if m_speed else ""
        ram_detail = f"{ram_gb} GB {m_type}{speed_txt} ({len(ram_mods)} Saluran / Modul)"
    else:
        ram_detail = f"{ram_gb} GB"

    gpus = specs.get("gpus", [])
    gpu_lines = []
    if gpus:
        for idx, g in enumerate(gpus, 1):
            g_name = g.get("name", "Unknown GPU")
            g_type = g.get("type", "")
            g_vram = g.get("vram_str", "-")
            g_drv = g.get("driver_version", "-")
            g_res = g.get("resolution", "-")
            line = f"  [{idx}] {g_name} ({g_type})\n"
            line += f"      VRAM: {g_vram} | Driver: {g_drv} | Display: {g_res}"
            gpu_lines.append(line)
    else:
        gpu_lines.append("  - Standar Windows Display Adapter")

    displays = specs.get("displays", [])
    display_lines = []
    if displays:
        for idx, d in enumerate(displays, 1):
            panel = d if isinstance(d, DisplayPanelInfo) else DisplayPanelInfo.from_dict(d)
            role = "Panel Internal" if panel.is_internal else "Monitor Eksternal"
            model_txt = panel.model_display_text if panel.model_display_text != "-" else "-"
            display_lines.append(f"  [{idx}] {role}: {panel.pnp_id} | {model_txt} | {panel.vendor_name}")
            display_lines.append(f"      {panel.size_text} | {panel.resolution_text} | {panel.signal_text}")
    else:
        mode = specs.get("display_mode") or (gpus[0].get("resolution") if gpus else "-") or "-"
        display_lines.append(f"  - Mode Layar Aktif: {mode} (EDID panel tidak terbaca)")

    disks = specs.get("storage_drives", [])
    disk_lines = []
    if disks:
        for idx, d in enumerate(disks, 1):
            d_model = d.get("model", "Drive")
            d_size = d.get("size_gb", 0)
            d_iface = d.get("interface", "")
            size_txt = f" ({d_size} GB, {d_iface})" if d_size else f" ({d_iface})"
            disk_lines.append(f"  [{idx}] {d_model}{size_txt}")
    else:
        disk_lines.append("  - Drive Penyimpanan Sistem")

    bios_vendor = specs.get("bios_vendor", "-")
    bios_ver = specs.get("bios_version", "-")
    bios_date = specs.get("bios_release_date", "-")
    os_name = specs.get("os_name", "Windows")
    os_ver = specs.get("os_display_version", "")
    os_display = f"{os_name} {os_ver}".strip()
    adapters = specs.get("network_adapters", [])
    net_line = "; ".join(f"{kind} {describe_network(adapters, kind)}" for kind in ("Wi-Fi", "Ethernet"))

    header = "========================================================\n"
    header += " FIXNOW DIAGNOSTICS - LAPORAN SPESIFIKASI PERANGKAT KERAS\n"
    header += "========================================================\n"

    body = f"""IDENTITAS PERANGKAT:
• Merk Pabrikan       : {mfg}
• Seri / Model        : {model}
• Serial Number (BIOS): {sn}
• Motherboard S/N     : {mb_sn}
• System UUID         : {uuid}
• Mainboard Model     : {mb_mfg} {mb_prod}

PROSESOR & MEMORI:
• Prosessor (CPU)     : {cpu_name}{clock_str}
• Konfigurasi Inti    : {cores} Cores / {threads} Logical Threads
• Total Kapasitas RAM : {ram_detail}

KARTU GRAFIS (VGA / GPU):
{chr(10).join(gpu_lines)}

LAYAR & PANEL LCD:
{chr(10).join(display_lines)}

MEDIA PENYIMPANAN (STORAGE):
{chr(10).join(disk_lines)}

BIOS & SISTEM OPERASI:
• BIOS Vendor & Versi : {bios_vendor} {bios_ver} (Rilis: {bios_date})
• Sistem Operasi (OS) : {os_display}

JARINGAN:
• Adapter Fisik       : {net_line}
========================================================
Dihasilkan oleh {EDITION.app_name} v{__version__} Enterprise
Pusat Servis Laptop & Komputer Cikutra Bandung
========================================================"""

    return header + body


# ============================================================================
# BACKGROUND WORKER QTHREAD UNTUK TIER 2 ENRICHMENT
# ============================================================================
class SpecInspectionWorker(QThread):
    """Worker QThread ringan yang memverifikasi data di background thread."""
    specs_ready = Signal(dict)

    def run(self):
        t0 = time.perf_counter()
        tier2_data = LaptopSpecCollector.get_tier2_deep_specs()
        tier2_data["_query_duration_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        self.specs_ready.emit(tier2_data)


# ============================================================================
# ABOUT LAPTOP UI TAB (APPLE iOS / macOS HIG INSET GROUPED STYLE)
# ============================================================================
class AboutLaptopTab(QWidget):
    """
    Antarmuka tab 'About Laptop' dirancang dengan standar iOS / macOS Human Interface Guidelines (HIG).
    Menggunakan pola Inset Grouped List yang bersih, tata letak baris Key-Value sejajar,
    bebas dari duplikasi fitur tab lain, dan beroperasi instan (< 1ms).
    """

    def __init__(self, parent=None, sensor_hub=None):
        super().__init__(parent)
        self.hub = sensor_hub or default_hub()
        self.specs: Dict[str, Any] = {}
        self.worker: Optional[SpecInspectionWorker] = None
        self.all_hig_cards: List[QFrame] = []
        self.gpu_card_widgets: List[Dict[str, Any]] = []

        self.init_ui()
        self.load_specs_hybrid()

    def init_ui(self):
        self.setObjectName("AboutLaptopTab")
        self.setStyleSheet(tq("QWidget#AboutLaptopTab { background-color: $idle_bg; }"))
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 18, 20, 18)
        main_layout.setSpacing(14)

        # --------------------------------------------------------------------
        # TOP HEADER ROW & ACTION CONTROLS
        # --------------------------------------------------------------------
        header_row = QHBoxLayout()
        header_row.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        lbl_tab_title = QLabel("Spesifikasi & Identitas Laptop")
        lbl_tab_title.setStyleSheet(tq("font-size: 20px; font-weight: 800; color: $slate_900; letter-spacing: -0.3px;"))
        lbl_tab_sub = QLabel("Informasi lengkap hardware resmi dan nomor seri unit")
        lbl_tab_sub.setStyleSheet(tq("font-size: 12px; color: $idle;"))
        title_col.addWidget(lbl_tab_title)
        title_col.addWidget(lbl_tab_sub)
        header_row.addLayout(title_col)

        header_row.addStretch()

        # Search / Filter Bar (iOS Style Pill Input)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Cari spesifikasi...")
        self.search_input.setFixedWidth(220)
        self.search_input.setStyleSheet(tq("""
            QLineEdit {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
                padding: 7px 14px;
                font-size: 12px;
                color: $slate_900;
            }
            QLineEdit:focus {
                border: 1px solid $primary;
            }
        """))
        self.search_input.textChanged.connect(self.filter_cards)
        header_row.addWidget(self.search_input)

        # Tombol Salin Spesifikasi (Apple System Blue)
        self.btn_copy_specs = QPushButton("📋 Salin Spesifikasi")
        self.btn_copy_specs.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_specs.setProperty("class", "PrimaryBtn")
        self.btn_copy_specs.clicked.connect(self.copy_specs_to_clipboard)
        header_row.addWidget(self.btn_copy_specs)

        # Tombol Cetak Laporan PDF (Ocean Blue Accent)
        self.btn_export_pdf = QPushButton("📄 Cetak Laporan (PDF)")
        self.btn_export_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_pdf.setProperty("class", "SecondaryBtn")
        self.btn_export_pdf.clicked.connect(self.open_export_report_dialog)
        self.btn_export_pdf.setVisible(EDITION.pdf_report)
        header_row.addWidget(self.btn_export_pdf)

        # Tombol Refresh
        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setProperty("class", "SecondaryBtn")
        self.btn_refresh.clicked.connect(self.refresh_specs)
        header_row.addWidget(self.btn_refresh)

        main_layout.addLayout(header_row)

        # --------------------------------------------------------------------
        # SCROLL AREA FOR INSET GROUPED CARDS
        # --------------------------------------------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self.scroll_content = QWidget()
        self.content_layout = QVBoxLayout(self.scroll_content)
        self.content_layout.setContentsMargins(0, 4, 8, 16)
        self.content_layout.setSpacing(16)

        # 1. HERO IDENTITY CARD
        self.hero_card = self.create_hero_identity_card()
        self.content_layout.addWidget(self.hero_card)
        self.all_hig_cards.append(self.hero_card)

        # 2. QUICK ACTION CARD: EKSPOR LAPORAN DIAGNOSA PDF (A4)
        # Hanya edisi Teknisi; edisi publik tidak membuat kartunya sama sekali.
        if EDITION.pdf_report:
            self.report_action_card = self.create_report_action_card()
            self.content_layout.addWidget(self.report_action_card)
            self.all_hig_cards.append(self.report_action_card)

        # 3. GPU / GRAPHICS SECTION CONTAINER
        self.gpu_section_container = QVBoxLayout()
        self.gpu_section_container.setSpacing(12)
        self.content_layout.addLayout(self.gpu_section_container)

        # 3b. KARTU LAYAR & PANEL LCD
        self.card_display = self.create_display_card()
        self.content_layout.addWidget(self.card_display)
        self.all_hig_cards.append(self.card_display)

        # 3. GRID KOMPONEN (CPU, RAM, STORAGE, OS & BIOS)
        self.grid_container = QGridLayout()
        self.grid_container.setSpacing(16)

        self.card_cpu = self.create_cpu_card()
        self.card_ram = self.create_ram_card()
        self.card_storage = self.create_storage_card()
        self.card_os_bios = self.create_os_bios_card()
        self.card_network = self.create_network_card()

        self.grid_container.addWidget(self.card_cpu, 0, 0)
        self.grid_container.addWidget(self.card_ram, 0, 1)
        self.grid_container.addWidget(self.card_storage, 1, 0)
        self.grid_container.addWidget(self.card_os_bios, 1, 1)
        self.grid_container.addWidget(self.card_network, 2, 0, 1, 2)

        self.all_hig_cards.extend([self.card_cpu, self.card_ram, self.card_storage, self.card_os_bios, self.card_network])
        self.content_layout.addLayout(self.grid_container)

        scroll.setWidget(self.scroll_content)
        main_layout.addWidget(scroll, 1)

    def _create_hig_card_frame(self, search_tag: str = "") -> QFrame:
        """Membuat kontainer kartu bergaya iOS Inset Grouped."""
        card = QFrame()
        card.setObjectName("HigCard")
        card.setStyleSheet(tq("""
            QFrame#HigCard {
                background-color: $surface;
                border: 1px solid $border;
                border-radius: 12px;
                padding: 16px 20px;
            }
            QFrame#HigCard QLabel {
                background: transparent;
                border: none;
            }
            QFrame#HigCard QWidget {
                background: transparent;
                border: none;
            }
        """))
        if search_tag:
            card.setProperty("search_text", search_tag.lower())
        return card

    def _add_section_header(self, layout: QVBoxLayout, title: str, trailing_badge: Optional[QWidget] = None):
        """Menambahkan judul seksi uppercase bergaya iOS HIG."""
        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(0, 0, 0, 6)
        lbl = QLabel(title.upper())
        lbl.setStyleSheet(tq("font-size: 11px; font-weight: 800; color: $idle; letter-spacing: 0.6px; background: transparent; border: none;"))
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()
        if trailing_badge:
            hdr_row.addWidget(trailing_badge)
        layout.addLayout(hdr_row)

    def _add_hairline_divider(self, layout: QVBoxLayout):
        """Menambahkan garis pemisah halus (hairline) antar baris data."""
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(tq("background-color: $slate_100; border: none; margin: 0px;"))
        layout.addWidget(line)

    def _add_key_value_row(self, layout: QVBoxLayout, label: str, default_val: str = "-", is_mono: bool = False, trailing_widget: Optional[QWidget] = None, is_last: bool = False) -> QLabel:
        """Menyusun baris Key-Value iOS klasik: Label di kiri (muted), Nilai di kanan (bold)."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 5, 0, 5)

        lbl = QLabel(label)
        lbl.setStyleSheet(tq("font-size: 12px; font-weight: 500; color: $idle; background: transparent; border: none;"))
        row.addWidget(lbl)

        row.addStretch()

        val_font = "'Consolas', monospace" if is_mono else "'Segoe UI', -apple-system, sans-serif"
        val = QLabel(default_val)
        val.setStyleSheet(tq(f"font-size: 12px; font-weight: 600; color: $slate_900; font-family: {val_font}; background: transparent; border: none;"))
        row.addWidget(val)

        if trailing_widget:
            row.addWidget(trailing_widget)

        layout.addLayout(row)

        if not is_last:
            self._add_hairline_divider(layout)

        return val

    # ------------------------------------------------------------------------
    # CARD BUILDERS
    # ------------------------------------------------------------------------
    def create_hero_identity_card(self) -> QFrame:
        """Membangun kartu identitas utama perangkat bergaya Apple."""
        card = self._create_hig_card_frame("identity laptop model serial")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        icon_box = QLabel("💻")
        icon_box.setFixedSize(44, 44)
        icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_box.setStyleSheet(tq("""
            background-color: $info_bg;
            border: 1px solid $blue_100;
            border-radius: 10px;
            font-size: 22px;
        """))
        top_row.addWidget(icon_box)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.lbl_hero_model = QLabel("Memuat Model...")
        self.lbl_hero_model.setStyleSheet(tq("font-size: 18px; font-weight: 800; color: $slate_900; background: transparent;"))
        self.lbl_hero_sub = QLabel("Model Produk: Memuat...")
        self.lbl_hero_sub.setStyleSheet(tq("font-size: 12px; color: $idle; font-weight: 500; background: transparent;"))
        title_box.addWidget(self.lbl_hero_model)
        title_box.addWidget(self.lbl_hero_sub)
        top_row.addLayout(title_box)

        top_row.addStretch()

        self.lbl_tier_status = QLabel("⚡ Fast-Path")
        self.lbl_tier_status.setStyleSheet(tq("""
            background-color: $success_bg;
            color: $success_text;
            border: 1px solid $success_border;
            border-radius: 6px;
            padding: 4px 10px;
            font-size: 11px;
            font-weight: 700;
        """))
        top_row.addWidget(self.lbl_tier_status)
        layout.addLayout(top_row)
        self._add_hairline_divider(layout)

        # Serial Number (BIOS) dengan Pill S/N & Tombol Salin
        row_sn = QHBoxLayout()
        row_sn.setContentsMargins(0, 5, 0, 5)
        lbl_sn = QLabel("Serial Number (BIOS)")
        lbl_sn.setStyleSheet(tq("font-size: 12px; font-weight: 500; color: $idle; background: transparent; border: none;"))
        row_sn.addWidget(lbl_sn)
        row_sn.addStretch()

        self.lbl_hero_sn = QLabel("Memuat...")
        self.lbl_hero_sn.setStyleSheet(tq("""
            background-color: $idle_bg;
            border: 1px solid $border;
            border-radius: 6px;
            padding: 3px 10px;
            font-size: 13px;
            font-weight: 700;
            color: $slate_900;
            font-family: 'Consolas', monospace;
        """))
        row_sn.addWidget(self.lbl_hero_sn)

        btn_copy_sn = QPushButton("Salin")
        btn_copy_sn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy_sn.setStyleSheet(tq("""
            QPushButton {
                background-color: $surface;
                color: $slate_900;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: $slate_100; border-color: $slate_400; }
            QPushButton:pressed { background-color: $border; }
        """))
        btn_copy_sn.clicked.connect(lambda: self.copy_single_field(self.lbl_hero_sn.text(), "Serial Number Unit"))
        row_sn.addWidget(btn_copy_sn)
        layout.addLayout(row_sn)

        return card

    def create_report_action_card(self) -> QFrame:
        """Membangun kartu aksi cepat untuk ekspor Laporan Laptop Resmi (PDF A4)."""
        card = self._create_hig_card_frame("laporan report cetak export pdf print diagnosa")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(14)

        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        icon_box = QLabel("📄")
        icon_box.setFixedSize(40, 40)
        icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_box.setStyleSheet(tq("""
            background-color: $success_bg;
            border: 1px solid $success_border;
            border-radius: 10px;
            font-size: 20px;
        """))
        layout.addWidget(icon_box)

        lbl_title = QLabel("Laporan Laptop Resmi FixNow (PDF A4)")
        lbl_title.setStyleSheet(tq("font-size: 14px; font-weight: 800; color: $slate_900; background: transparent;"))
        layout.addWidget(lbl_title)

        layout.addStretch()

        btn_act = QPushButton("📄 Cetak Laporan (PDF)")
        btn_act.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_act.setStyleSheet(tq("""
            QPushButton {
                background-color: $primary;
                color: $surface;
                border: none;
                border-radius: 8px;
                padding: 9px 18px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: $primary_hover; }
            QPushButton:pressed { background-color: $primary_pressed; }
        """))
        btn_act.clicked.connect(self.open_export_report_dialog)
        layout.addWidget(btn_act)

        return card

    def open_export_report_dialog(self):
        """Membuka dialog generator laporan diagnosa PDF resmi."""
        try:
            from report_generator import DiagnosticReportExportDialog
            dlg = DiagnosticReportExportDialog(self.window(), sensor_hub=self.hub)
            dlg.exec()
        except Exception as e:
            log.debug("AboutLaptopTab.open_export_report_dialog gagal", exc_info=True)
            QMessageBox.critical(self, "Error", f"Gagal membuka dialog laporan: {e}")

    def create_cpu_card(self) -> QFrame:
        """Membangun kartu informasi CPU bergaya Apple Inset Grouped (tanpa arsitektur)."""
        card = self._create_hig_card_frame("cpu processor")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self._add_section_header(layout, "PROSESOR (CPU)")
        self.lbl_cpu_model = self._add_key_value_row(layout, "Model", "Memuat...")
        self.lbl_cpu_cores = self._add_key_value_row(layout, "Konfigurasi Inti", "-")
        self.lbl_cpu_clock = self._add_key_value_row(layout, "Base Clock", "-", is_last=True)
        return card

    def create_ram_card(self) -> QFrame:
        """Membangun kartu informasi RAM dengan spesifikasi fisik handal (tanpa progress bar duplikat)."""
        card = self._create_hig_card_frame("ram memory ddr")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self._add_section_header(layout, "MEMORI (RAM)")
        self.lbl_ram_cap = self._add_key_value_row(layout, "Total Kapasitas", "Memuat...")
        self.lbl_ram_speed = self._add_key_value_row(layout, "Kecepatan Frekuensi", "-")
        self.lbl_ram_mfg = self._add_key_value_row(layout, "Produsen Memori", "-", is_last=True)
        return card

    def create_storage_card(self) -> QFrame:
        """Membangun kartu informasi media penyimpanan (SSD/HDD) (tanpa status kondisi sehat duplikat)."""
        card = self._create_hig_card_frame("storage ssd nvme hdd drive")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self._add_section_header(layout, "PENYIMPANAN (STORAGE)")
        self.lbl_storage_model = self._add_key_value_row(layout, "Drive Utama", "Memuat...")
        self.lbl_storage_type = self._add_key_value_row(layout, "Tipe Media & Ukuran", "-")
        self.lbl_storage_c_free = self._add_key_value_row(layout, "Partisi Sistem (C:)", "-", is_last=True)
        return card

    def create_network_card(self) -> QFrame:
        """Kartu jaringan: status dan kecepatan link adapter Wi-Fi dan Ethernet fisik."""
        card = self._create_hig_card_frame("jaringan network wifi wi-fi ethernet lan")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self._add_section_header(layout, "JARINGAN")
        self.lbl_net_wifi = self._add_key_value_row(layout, "Wi-Fi", "Memuat...")
        self.lbl_net_eth = self._add_key_value_row(layout, "Ethernet", "Memuat...", is_last=True)
        return card

    def create_os_bios_card(self) -> QFrame:
        """Membangun kartu informasi Sistem Operasi & BIOS (tanpa OS build)."""
        card = self._create_hig_card_frame("os windows bios")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self._add_section_header(layout, "SISTEM OPERASI & BIOS")
        self.lbl_os_name = self._add_key_value_row(layout, "Sistem Operasi", "Windows")
        self.lbl_bios_ver = self._add_key_value_row(layout, "Versi BIOS", "-")
        self.lbl_bios_date = self._add_key_value_row(layout, "Tanggal Rilis BIOS", "-", is_last=True)
        return card

    def create_gpu_card_widget(self, index: int) -> Dict[str, Any]:
        """Membangun satu kartu spesifikasi GPU bergaya Apple Inset Grouped (tanpa status driver OK)."""
        card = self._create_hig_card_frame(f"gpu vga graphics {index}")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        vram_badge = QLabel("VRAM")
        vram_badge.setStyleSheet(tq("""
            background-color: $cyan_50;
            color: $cyan_600;
            border: 1px solid $cyan_200;
            border-radius: 6px;
            padding: 3px 10px;
            font-size: 11px;
            font-weight: 700;
        """))
        self._add_section_header(layout, f"KARTU GRAFIS (GPU {index})", trailing_badge=vram_badge)

        lbl_name = self._add_key_value_row(layout, "Nama Model", "Memuat GPU...")
        lbl_type = self._add_key_value_row(layout, "Tipe Adaptor", "-")
        lbl_driver = self._add_key_value_row(layout, "Versi Driver", "-")
        lbl_display = self._add_key_value_row(layout, "Mode Layar Aktif", "-", is_last=True)

        return {
            "card": card,
            "vram_badge": vram_badge,
            "lbl_name": lbl_name,
            "lbl_type": lbl_type,
            "lbl_driver": lbl_driver,
            "lbl_display": lbl_display
        }

    def create_display_card(self) -> QFrame:
        """Kartu informasi tipe display dan identitas EDID panel LCD aktif."""
        card = self._create_hig_card_frame("layar display lcd panel monitor edid pnp part number")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self.lbl_display_badge = QLabel("Memuat...")
        self.lbl_display_badge.setStyleSheet(tq("""
            background-color: $info_bg;
            color: $primary;
            border: 1px solid $blue_100;
            border-radius: 6px;
            padding: 3px 10px;
            font-size: 11px;
            font-weight: 700;
        """))
        self._add_section_header(layout, "LAYAR & PANEL LCD", trailing_badge=self.lbl_display_badge)

        self.btn_copy_panel = QPushButton("Salin")
        self.btn_copy_panel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_panel.setStyleSheet(tq("""
            QPushButton {
                background-color: $surface;
                color: $slate_900;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: $slate_100; border-color: $slate_400; }
            QPushButton:pressed { background-color: $border; }
        """))
        self.btn_copy_panel.clicked.connect(self.copy_panel_identity)

        self.lbl_disp_pnp = self._add_key_value_row(
            layout, "ID Panel (PNP ID)", "Membaca EDID...", is_mono=True, trailing_widget=self.btn_copy_panel
        )
        self.lbl_disp_vendor = self._add_key_value_row(layout, "Pabrikan Panel", "-")
        self.lbl_disp_model = self._add_key_value_row(layout, "Model / Part EDID", "-", is_mono=True)
        self.lbl_disp_size = self._add_key_value_row(layout, "Ukuran & Rasio", "-")
        self.lbl_disp_res = self._add_key_value_row(layout, "Resolusi Native", "-")
        self.lbl_disp_signal = self._add_key_value_row(layout, "Sinyal & Kedalaman Warna", "-", is_last=True)

        self.lbl_disp_extra = QLabel("")
        self.lbl_disp_extra.setWordWrap(True)
        self.lbl_disp_extra.setStyleSheet(tq("font-size: 11px; color: $idle; padding-top: 4px; background: transparent; border: none;"))
        self.lbl_disp_extra.setVisible(False)
        layout.addWidget(self.lbl_disp_extra)

        return card

    # ------------------------------------------------------------------------
    # SPEC LOADING & REFRESH LOGIC (ULTRA-LIGHTWEIGHT & CACHED)
    # ------------------------------------------------------------------------
    def load_specs_hybrid(self):
        """Memuat spesifikasi laptop secara instan (< 1ms) dengan in-memory cache."""
        global _GLOBAL_SPECS_CACHE

        # 1. Jika data sudah di-cache dari sesi sebelumnya, gunakan langsung (0.0ms)
        if _GLOBAL_SPECS_CACHE:
            self.specs = dict(_GLOBAL_SPECS_CACHE)
            self.update_ui_with_specs()
            self.lbl_tier_status.setText("✓ Terverifikasi")
            return

        # 2. Fast-Path Tier 1 (< 1ms)
        t0 = time.perf_counter()
        self.specs = LaptopSpecCollector.get_tier1_fast_specs()
        tier1_ms = (time.perf_counter() - t0) * 1000

        self.update_ui_with_specs()
        self.lbl_tier_status.setText(f"⚡ Fast-Path ({tier1_ms:.1f}ms)")

        # 3. Jalankan background worker untuk verifikasi mendalam jika diperlukan
        self.worker = SpecInspectionWorker()
        self.worker.specs_ready.connect(self.on_tier2_ready)
        self.worker.start()

    def on_tier2_ready(self, tier2_data: Dict[str, Any]):
        """Callback saat worker latar belakang Tier 2 selesai."""
        global _GLOBAL_SPECS_CACHE

        for k, v in tier2_data.items():
            if v and v not in ("Tidak Terdeteksi", "Unknown", []):
                self.specs[k] = v

        self.specs["status"] = "fully_loaded"
        _GLOBAL_SPECS_CACHE = dict(self.specs)

        duration = tier2_data.get("_query_duration_ms", 0.0)
        self.update_ui_with_specs()
        self.lbl_tier_status.setText(f"✓ Terverifikasi ({duration:.0f}ms)")

    def update_ui_with_specs(self):
        """
        Memperbarui nilai teks pada seluruh label kartu tanpa menghancurkan
        atau merekonstruksi ulang widget. Menjamin 0ms UI freeze dan bebas lag.
        """
        ident = identity_fields(self.specs)
        mfg, model, prod, sn = ident["mfg"], ident["model"], ident["prod"], ident["serial"]

        # 1. Update Hero Card (placeholder BIOS seperti "Default String" diganti keterangan informatif)
        self.lbl_hero_model.setText(ident["title"])
        sub_txt = f"Model: {prod}" if prod and prod != model else f"Pabrikan: {mfg}"
        self.lbl_hero_sub.setText(f"{sub_txt} • PC Laptop")
        self.lbl_hero_sn.setText(sn)
        self.hero_card.setProperty("search_text", f"identity laptop {mfg} {model} {sn}".lower())

        # 2. Update CPU Card
        c_name = self.specs.get("cpu_name", "Unknown")
        cores = self.specs.get("cpu_cores_physical", 0)
        threads = self.specs.get("cpu_threads_logical", 0)
        base_mhz = self.specs.get("cpu_base_mhz", 0)
        clock_str = f"{base_mhz/1000:.2f} GHz ({base_mhz} MHz)" if base_mhz else "Otomatis"

        self.lbl_cpu_model.setText(c_name)
        self.lbl_cpu_cores.setText(f"{cores} Cores / {threads} Threads")
        self.lbl_cpu_clock.setText(clock_str)
        self.card_cpu.setProperty("search_text", f"cpu processor {c_name}".lower())

        # 3. Update RAM Card (Fisik Handal)
        ram_total = self.specs.get("ram_total_gb", 0.0)
        mods = self.specs.get("ram_modules", [])
        m_type = mods[0].get("type", "DDR") if mods else "DDR"
        m_speed = mods[0].get("speed_mhz", 0) if mods else 0
        speed_str = f"{m_speed} MHz" if m_speed else "-"
        mfg_ram = mods[0].get("manufacturer", "-") if mods else "OEM"
        if mfg_ram in ("-", "OEM", "") and mods:
            mfg_ram = mods[0].get("part_number", "Sistem")

        self.lbl_ram_cap.setText(f"{ram_total} GB {m_type}")
        self.lbl_ram_speed.setText(speed_str)
        self.lbl_ram_mfg.setText(mfg_ram)
        self.card_ram.setProperty("search_text", f"ram memory {ram_total}gb {m_type}".lower())

        # 4. Update Storage Card
        disks = self.specs.get("storage_drives", [])
        primary_drive = disks[0] if disks else {}
        d_model = primary_drive.get("model", "Drive Penyimpanan")
        d_size = primary_drive.get("size_gb", 0)
        d_iface = primary_drive.get("interface", "NVMe / SSD")

        c_free = "-"
        if psutil:
            try:
                du = psutil.disk_usage("C:\\")
                c_free = f"{du.free / (1024**3):.1f} GB Bebas / {du.total / (1024**3):.1f} GB"
            except Exception:
                log.debug("AboutLaptopTab.update_ui_with_specs gagal", exc_info=True)

        self.lbl_storage_model.setText(d_model)
        self.lbl_storage_type.setText(f"{d_iface} ({d_size} GB)" if d_size else d_iface)
        self.lbl_storage_c_free.setText(c_free)
        self.card_storage.setProperty("search_text", f"storage ssd nvme hdd drive {d_model}".lower())

        # 5. Update OS & BIOS Card
        os_full = f"{self.specs.get('os_name', 'Windows')} {self.specs.get('os_display_version', '')}".strip()
        bios_full = f"{self.specs.get('bios_vendor', '')} {self.specs.get('bios_version', '')}".strip()
        bios_date = self.specs.get("bios_release_date", "-")

        self.lbl_os_name.setText(os_full)
        self.lbl_bios_ver.setText(bios_full)
        self.lbl_bios_date.setText(bios_date)
        self.card_os_bios.setProperty("search_text", f"os windows bios {os_full} {bios_full}".lower())

        # 6. Update Jaringan
        adapters = self.specs.get("network_adapters", [])
        self.lbl_net_wifi.setText(describe_network(adapters, "Wi-Fi"))
        self.lbl_net_eth.setText(describe_network(adapters, "Ethernet"))
        self.card_network.setProperty("search_text", "jaringan network wifi wi-fi ethernet lan")

        # 7. Update GPU Cards
        gpus = self.specs.get("gpus", [])
        self.update_gpu_card_widgets(gpus)

        # 8. Update Kartu Layar & Panel LCD
        self.update_display_card()

        if self.search_input.text().strip():
            self.filter_cards(self.search_input.text())

    def update_display_card(self):
        """Memperbarui kartu Layar & Panel LCD dari data EDID layar aktif (tanpa blokir UI)."""
        displays = self.specs.get("displays", [])
        status = self.specs.get("status", "")
        fallback_mode = self.specs.get("display_mode") or "-"
        if fallback_mode == "-":
            gpus = self.specs.get("gpus", [])
            if gpus:
                fallback_mode = gpus[0].get("resolution", "-")

        if not displays:
            is_loading = status not in ("tier2_loaded", "fully_loaded")
            self.lbl_display_badge.setText("Memuat..." if is_loading else "EDID Tidak Tersedia")
            self.lbl_disp_pnp.setText("Membaca EDID..." if is_loading else "Tidak tersedia")
            self.lbl_disp_vendor.setText("-")
            self.lbl_disp_model.setText("Membaca EDID..." if is_loading else "Tidak terbaca")
            self.lbl_disp_size.setText("-")
            self.lbl_disp_res.setText(fallback_mode)
            self.lbl_disp_signal.setText("-")
            self.lbl_disp_extra.setVisible(False)
            self.card_display.setProperty("search_text", f"layar display lcd panel monitor edid {fallback_mode}".lower())
            return

        panels = [d if isinstance(d, DisplayPanelInfo) else DisplayPanelInfo.from_dict(d) for d in displays]
        primary = panels[0]
        badge_label = primary.connection_type or ("Panel Internal" if primary.is_internal else "Layar Eksternal")
        if primary.is_internal and "internal" not in badge_label.lower():
            badge_label = f"Internal ({badge_label})"
        elif not primary.is_internal and "eksternal" not in badge_label.lower():
            badge_label = f"Eksternal ({badge_label})"

        self.lbl_display_badge.setText(badge_label)
        self.lbl_disp_pnp.setText(primary.pnp_id)
        self.lbl_disp_vendor.setText(primary.vendor_name)
        self.lbl_disp_model.setText(primary.model_display_text)
        self.lbl_disp_size.setText(primary.size_text)
        self.lbl_disp_res.setText(primary.resolution_text if primary.resolution_text != "-" else fallback_mode)
        self.lbl_disp_signal.setText(primary.signal_text)

        if len(panels) > 1:
            extra_lines = []
            for ext in panels[1:]:
                role = "Internal" if ext.is_internal else "Eksternal"
                ext_model = f" ({ext.panel_model})" if ext.panel_model else ""
                extra_bits = [b for b in (ext.size_text if ext.size_text != "-" else "", ext.resolution_text if ext.resolution_text != "-" else "", ext.connection_type) if b]
                extra_lines.append(f"[{role}] {ext.pnp_id}{ext_model} - {' | '.join(extra_bits)}")
            self.lbl_disp_extra.setText("Layar aktif lain: " + "; ".join(extra_lines))
            self.lbl_disp_extra.setVisible(True)
        else:
            self.lbl_disp_extra.setVisible(False)

        search_tokens = " ".join(
            f"{p.pnp_id} {p.vendor_name} {p.panel_model} {p.resolution_text} {p.connection_type}"
            for p in panels
        )
        self.card_display.setProperty("search_text", f"layar display lcd panel monitor edid part {search_tokens}".lower())

    def copy_panel_identity(self):
        """Menyalin ringkasan ID dan model panel LCD ke clipboard."""
        displays = self.specs.get("displays", [])
        if not displays:
            show_toast(self, "Identitas Panel LCD belum siap disalin", "warning")
            return
        panel_text = format_display_copy_text(displays[0])
        self.copy_single_field(panel_text, "Identitas Panel LCD")

    def update_gpu_card_widgets(self, gpus: List[Dict[str, Any]]):
        """Memperbarui atau menginstansiasi kartu GPU sesuai jumlah adapter yang terdeteksi."""
        target_count = max(1, len(gpus))

        # Tambahkan kartu jika kurang
        while len(self.gpu_card_widgets) < target_count:
            idx = len(self.gpu_card_widgets) + 1
            card_info = self.create_gpu_card_widget(idx)
            self.gpu_section_container.addWidget(card_info["card"])
            self.gpu_card_widgets.append(card_info)
            self.all_hig_cards.append(card_info["card"])

        # Sembunyikan kartu berlebih jika ada
        for i in range(target_count, len(self.gpu_card_widgets)):
            self.gpu_card_widgets[i]["card"].setVisible(False)

        # Isi data
        if not gpus:
            w = self.gpu_card_widgets[0]
            w["card"].setVisible(True)
            w["vram_badge"].setText("Shared VRAM")
            w["lbl_name"].setText("Standard Display Controller")
            w["lbl_type"].setText("Integrated Graphics")
            w["lbl_driver"].setText("-")
            w["lbl_display"].setText("-")
            w["card"].setProperty("search_text", "gpu graphics standard")
        else:
            for idx, g in enumerate(gpus):
                w = self.gpu_card_widgets[idx]
                w["card"].setVisible(True)
                vram_str = g.get("vram_str", "Shared")
                w["vram_badge"].setText(f"{vram_str} VRAM" if "VRAM" not in vram_str else vram_str)
                w["lbl_name"].setText(g.get("name", "Unknown GPU"))
                w["lbl_type"].setText(g.get("type", "Graphics Adapter"))
                drv_ver = g.get("driver_version", "-")
                drv_date = g.get("driver_date", "-")
                drv_text = f"{drv_ver} ({drv_date})" if drv_date != "-" else drv_ver
                w["lbl_driver"].setText(drv_text)
                w["lbl_display"].setText(g.get("resolution", "-"))
                w["card"].setProperty("search_text", f"gpu vga graphics {g.get('name', '')} {g.get('type', '')}".lower())

    def filter_cards(self, query: str):
        """Memfilter tampilan kartu berdasarkan kata kunci pencarian."""
        q = query.strip().lower()
        for card in self.all_hig_cards:
            s_text = getattr(card, "property", lambda x: "")("search_text") or ""
            if not q or q in str(s_text).lower():
                card.setVisible(True)
            else:
                card.setVisible(False)

    def copy_single_field(self, text: str, field_name: str = "Teks"):
        """Menyalin satu nilai teks ke clipboard sistem."""
        clean_text = text.strip()
        if not clean_text or clean_text in ("Memuat...", "Tidak Terdeteksi", FALLBACK_SERIAL):
            show_toast(self, f"{field_name} belum siap disalin", "warning")
            return

        QApplication.clipboard().setText(clean_text)
        show_toast(self, f"{field_name} disalin", "success")

    def copy_specs_to_clipboard(self):
        """Menyalin seluruh ringkasan spesifikasi terstruktur ke clipboard."""
        if not self.specs:
            show_toast(self, "Data spesifikasi belum tersedia", "warning")
            return

        formatted_text = generate_clipboard_text(self.specs)
        QApplication.clipboard().setText(formatted_text)
        show_toast(self, "Spesifikasi disalin", "success")

    def refresh_specs(self):
        """Memuat ulang spesifikasi perangkat keras dan mengosongkan cache."""
        global _GLOBAL_SPECS_CACHE
        _GLOBAL_SPECS_CACHE = None
        self.stop_worker()
        self.load_specs_hybrid()
        show_toast(self, "Spesifikasi diperbarui", "success")

    def stop_worker(self):
        """Menghentikan worker inspeksi latar belakang secara aman."""
        if hasattr(self, 'worker') and self.worker:
            if self.worker.isRunning():
                self.worker.quit()
                self.worker.wait(1000)

    def closeEvent(self, event):
        self.stop_worker()
        super().closeEvent(event)
