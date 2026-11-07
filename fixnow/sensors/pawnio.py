"""Deteksi & pembaca langsung PawnIO, driver bertanda tangan resmi (WHQL/HVCI-safe) untuk suhu die CPU.

1. Deteksi hanya membaca registri (`Services\\PawnIO` & `Uninstall\\PawnIO`, termasuk view 64-bit).
2. Bila PawnIO sudah dipasang oleh pengguna dan aplikasi berjalan sebagai Administrator,
   `PawnIoDirectReader` dapat berkomunikasi langsung dengan `\\\\?\\GLOBALROOT\\Device\\PawnIO`
   menggunakan `DeviceIoControl` (`IOCTL_PIO_LOAD_BINARY = 0xA1B22084`, `IOCTL_PIO_EXECUTE_FN = 0xA1B22104`)
   serta modul bertanda tangan (`IntelMSR.bin` / `AMDFamily17.bin`) yang sudah tertanam di dalam
   `_lhm_lib/LibreHardwareMonitorLib.dll` 0.9.6 di memori tanpa menulis berkas apa pun ke disk.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import functools
import logging
import os
import platform
import struct
import sys
import winreg

from fixnow.core.paths import resource_path

log = logging.getLogger("fixnow.sensors")

PAWNIO_URL = "https://pawnio.eu"

# Layanan driver yang didaftarkan pemasang PawnIO, dan entri "Apps & features"-nya.
_REGISTRY_KEYS = (
    r"SYSTEM\CurrentControlSet\Services\PawnIO",
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO",
)

# Konstanta protokol kernel PawnIO (hasil audit LibreHardwareMonitor.PawnIo.PawnIo 0.9.6)
PAWNIO_DEVICE_PATH = r"\\?\GLOBALROOT\Device\PawnIO"
IOCTL_PIO_LOAD_BINARY = 0xA1B22084
IOCTL_PIO_EXECUTE_FN = 0xA1B22104

# Konstanta MSR Intel DTS & SMN AMD Ryzen (LibreHardwareMonitor.Hardware.Cpu)
IA32_THERM_STATUS_MSR = 0x019C
IA32_TEMPERATURE_TARGET = 0x01A2
IA32_PACKAGE_THERM_STATUS = 0x01B1
F17H_M01H_THM_TCON_CUR_TMP = 0x00059800
F17H_TEMP_OFFSET_FLAG = 0x00080000

# Penanda header resource modul PawnIO bertanda tangan di dalam LibreHardwareMonitorLib.dll 0.9.6
_INTEL_MSR_SIGNATURE = bytes.fromhex("e40f0000000200003da7411a3f35aa3f")
_INTEL_MSR_SIZE = 4068
_AMD_F17_SIGNATURE = bytes.fromhex("5424000000020000a5eb0085ef6e81cb")
_AMD_F17_SIZE = 9300

_GENERIC_READ_WRITE = 0xC0000000
_FILE_SHARE_READ_WRITE = 0x00000003
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x00000080
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


def detect_pawnio(open_key=winreg.OpenKey, hklm=winreg.HKEY_LOCAL_MACHINE) -> bool:
    """True bila salah satu kunci registri PawnIO ada. Kesalahan baca dianggap "tidak terpasang"."""
    for path in _REGISTRY_KEYS:
        try:
            with open_key(hklm, path):
                return True
        except FileNotFoundError:
            if open_key is winreg.OpenKey:
                try:
                    access = winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0x0100)
                    with winreg.OpenKey(hklm, path, 0, access):
                        return True
                except OSError:
                    pass
            continue
        except OSError:
            log.debug("Pembacaan registri PawnIO gagal: %s", path, exc_info=True)
    return False


@functools.lru_cache(maxsize=1)
def is_pawnio_installed() -> bool:
    """Hasil deteksi disimpan selama proses berjalan: pemasangan baru butuh aplikasi dijalankan ulang."""
    return detect_pawnio()


def install_hint(installed: bool) -> str:
    """Kalimat petunjuk untuk suhu die yang tidak tersedia, sesuai status PawnIO."""
    if installed:
        return "PawnIO terdeteksi; jalankan aplikasi sebagai Administrator agar suhu die terbaca."
    return f"Untuk suhu die CPU Intel generasi lama, pasang PawnIO dari {PAWNIO_URL} lalu jalankan sebagai Administrator."


def _locate_lhm_dll() -> str | None:
    """Menemukan lokasi berkas `_lhm_lib/LibreHardwareMonitorLib.dll`."""
    candidates = (
        resource_path(os.path.join("_lhm_lib", "LibreHardwareMonitorLib.dll")),
        os.path.join(
            os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0] else __file__)),
            "_lhm_lib",
            "LibreHardwareMonitorLib.dll",
        ),
        os.path.join(os.getcwd(), "_lhm_lib", "LibreHardwareMonitorLib.dll"),
    )
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


@functools.lru_cache(maxsize=2)
def extract_pawnio_module(kind: str) -> bytes | None:
    """Mengekstrak modul biner PawnIO (`intel_msr` atau `amd_f17`) di memori dari `LibreHardwareMonitorLib.dll`."""
    dll_path = _locate_lhm_dll()
    if not dll_path:
        return None
    sig, size = (
        (_INTEL_MSR_SIGNATURE, _INTEL_MSR_SIZE)
        if kind == "intel_msr"
        else (_AMD_F17_SIGNATURE, _AMD_F17_SIZE)
    )
    try:
        with open(dll_path, "rb") as f:
            data = f.read()
        idx = data.find(sig)
        if idx != -1 and idx + 4 + size <= len(data):
            return data[idx + 4 : idx + 4 + size]
    except Exception:
        log.debug("extract_pawnio_module(%s) gagal", kind, exc_info=True)
    return None


def get_cpu_vendor() -> str:
    """Mengembalikan 'intel', 'amd', atau 'unknown' dari platform dan registri Windows."""
    raw = f"{platform.processor()} {os.environ.get('PROCESSOR_IDENTIFIER', '')}".lower()
    if "intel" in raw or "genuineintel" in raw:
        return "intel"
    if "amd" in raw or "authenticamd" in raw:
        return "amd"
    if sys.platform == "win32":
        try:
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as k:
                val, _ = winreg.QueryValueEx(k, "VendorIdentifier")
                v_str = str(val).lower()
                if "intel" in v_str:
                    return "intel"
                if "amd" in v_str:
                    return "amd"
        except OSError:
            pass
    return "unknown"


class PawnIoDirectReader:
    """Pembaca langsung register suhu silikon CPU (Intel DTS MSR & AMD Ryzen SMN) via driver PawnIO menggunakan ctypes."""

    def __init__(self, kernel32=None, cpu_vendor: str | None = None):
        self._k32 = kernel32 or (ctypes.windll.kernel32 if sys.platform == "win32" else None)
        self._cpu_vendor = cpu_vendor if cpu_vendor is not None else get_cpu_vendor()
        self._intel_handle = None
        self._amd_handle = None
        self._intel_failed = False
        self._amd_failed = False
        self._failed = False

    def _open_and_load(self, module_bytes: bytes | None) -> int | None:
        if not self._k32 or not module_bytes:
            return None
        create_file = self._k32.CreateFileW
        create_file.restype = wintypes.HANDLE
        handle = create_file(
            PAWNIO_DEVICE_PATH,
            _GENERIC_READ_WRITE,
            _FILE_SHARE_READ_WRITE,
            None,
            _OPEN_EXISTING,
            _FILE_ATTRIBUTE_NORMAL,
            None,
        )
        if not handle or handle == _INVALID_HANDLE_VALUE or handle == -1:
            return None

        in_buf = ctypes.create_string_buffer(module_bytes, len(module_bytes))
        returned = wintypes.DWORD(0)
        ok = self._k32.DeviceIoControl(
            wintypes.HANDLE(handle),
            IOCTL_PIO_LOAD_BINARY,
            in_buf,
            len(module_bytes),
            None,
            0,
            ctypes.byref(returned),
            None,
        )
        if not ok:
            self._k32.CloseHandle(wintypes.HANDLE(handle))
            return None
        return handle

    def _execute_u64(self, handle: int, fn_name: str, arg0: int) -> int | None:
        if not self._k32 or not handle:
            return None
        # Protokol PawnIo.Execute: 32-byte ASCII nama fungsi + array int64 input
        name_bytes = fn_name.encode("ascii")[:31].ljust(32, b"\x00")
        payload = name_bytes + struct.pack("<Q", arg0 & 0xFFFFFFFFFFFFFFFF)
        in_buf = ctypes.create_string_buffer(payload, len(payload))
        out_buf = ctypes.create_string_buffer(8)
        returned = wintypes.DWORD(0)
        ok = self._k32.DeviceIoControl(
            wintypes.HANDLE(handle),
            IOCTL_PIO_EXECUTE_FN,
            in_buf,
            len(payload),
            out_buf,
            8,
            ctypes.byref(returned),
            None,
        )
        if not ok or returned.value < 8:
            return None
        return struct.unpack("<Q", out_buf.raw)[0]

    def read_intel_dts(self) -> tuple[float, str] | None:
        """Membaca suhu silikon Intel Core / Package DTS langsung dari MSR 0x1A2, 0x1B1, dan 0x19C."""
        if self._intel_failed:
            return None
        if self._intel_handle is None:
            self._intel_handle = self._open_and_load(extract_pawnio_module("intel_msr"))
            if self._intel_handle is None:
                self._intel_failed = True
                return None

        # 1. Baca TjMax dari IA32_TEMPERATURE_TARGET (0x1A2) bit [23:16]
        tj_max = 100.0
        raw_target = self._execute_u64(self._intel_handle, "ioctl_read_msr", IA32_TEMPERATURE_TARGET)
        if raw_target is not None:
            eax_target = raw_target & 0xFFFFFFFF
            parsed_tj = (eax_target >> 16) & 0xFF
            if 60 <= parsed_tj <= 130:
                tj_max = float(parsed_tj)

        # 2. Prioritas utama: IA32_PACKAGE_THERM_STATUS (0x1B1) atau IA32_THERM_STATUS_MSR (0x19C)
        for msr, label in (
            (IA32_PACKAGE_THERM_STATUS, "Hardware DTS (Intel Package MSR)"),
            (IA32_THERM_STATUS_MSR, "Hardware DTS (Intel Core MSR)"),
        ):
            raw_therm = self._execute_u64(self._intel_handle, "ioctl_read_msr", msr)
            if raw_therm is not None:
                eax = raw_therm & 0xFFFFFFFF
                # Bit 31 (0x80000000) = Reading Valid; Bit [22:16] = Digital Readout (Distance to TjMax)
                if (eax & 0x80000000) != 0:
                    delta = (eax >> 16) & 0x7F
                    temp_c = tj_max - float(delta)
                    if 15.0 <= temp_c <= 125.0:
                        return round(temp_c, 1), label
        return None

    def read_amd_ryzen_smn(self) -> tuple[float, str] | None:
        """Membaca suhu silikon AMD Ryzen (Tctl/Tdie) langsung dari register SMN 0x59800."""
        if self._amd_failed:
            return None
        if self._amd_handle is None:
            self._amd_handle = self._open_and_load(extract_pawnio_module("amd_f17"))
            if self._amd_handle is None:
                self._amd_failed = True
                return None

        raw_smn = self._execute_u64(self._amd_handle, "ioctl_read_smn", F17H_M01H_THM_TCON_CUR_TMP)
        if raw_smn is not None:
            val = raw_smn & 0xFFFFFFFF
            if val not in (0, 0xFFFFFFFF):
                temp_c = ((val >> 21) & 0x7FF) * 0.125
                if (val & F17H_TEMP_OFFSET_FLAG) != 0:
                    temp_c -= 49.0
                if 15.0 <= temp_c <= 125.0:
                    return round(temp_c, 1), "Hardware DTS (AMD Ryzen SMN)"
        return None

    def read_cpu_temperature(self) -> tuple[float, str] | None:
        """Membaca suhu die CPU langsung melalui driver PawnIO sesuai vendor CPU."""
        if self._failed:
            return None

        # Jalur Intel
        if self._cpu_vendor == "intel":
            res = self.read_intel_dts()
            if res is not None:
                return res
            if self._intel_failed:
                self._failed = True
            return None

        # Jalur AMD
        if self._cpu_vendor == "amd":
            res = self.read_amd_ryzen_smn()
            if res is not None:
                return res
            if self._amd_failed:
                self._failed = True
            return None

        # Vendor 'unknown': coba Intel dulu lalu AMD
        if not self._intel_failed:
            res = self.read_intel_dts()
            if res is not None:
                return res

        if not self._amd_failed:
            res = self.read_amd_ryzen_smn()
            if res is not None:
                return res

        if self._intel_failed and self._amd_failed:
            self._failed = True
        return None

    def close(self) -> None:
        if self._k32:
            for h in (self._intel_handle, self._amd_handle):
                if h:
                    try:
                        self._k32.CloseHandle(wintypes.HANDLE(h))
                    except OSError:
                        log.debug("CloseHandle PawnIO gagal", exc_info=True)
        self._intel_handle = None
        self._amd_handle = None
        self._intel_failed = True
        self._amd_failed = True
        self._failed = True

