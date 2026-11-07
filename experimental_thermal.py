"""
FixNow Diagnostics - Experimental Safe Thermal Engine (Driverless User-Mode Beta)
================================================================================
Modul telemetri temperatur prosesor dan grafis murni berbasis User-Mode Windows.
Zero-Alert: 100% bebas dari driver kernel Ring-0 (_lhm_lib / WinRing0.sys).
Aman terhadap proteksi Microsoft Defender, HVCI, dan Memory Integrity Windows 10/11.
"""

import os
import sys
import time
import ctypes
from typing import Tuple, Optional, Dict, List
import logging
from fixnow.sensors.pdh import add_counter

log = logging.getLogger("fixnow.thermal_beta")

# PySide6 imports for background worker integration
try:
    from PySide6.QtCore import QThread
except ImportError:
    # Minimal dummy QThread jika dijalankan standalone tanpa PySide6
    class QThread:
        def __init__(self):
            pass
        def start(self):
            self.run()
        def wait(self, timeout=1000):
            pass

# Windows PDH library
try:
    import win32pdh
    HAS_WIN32PDH = True
except ImportError:
    win32pdh = None
    HAS_WIN32PDH = False


class UserModeThermalEngine(QThread):
    """
    Mesin telemetri temperatur CPU & GPU murni User-Mode.
    - CPU: Windows Performance Counters (PDH) + Dynamic Variance Detection.
    - GPU: NVIDIA Management Library (NVML via pynvml / nvml.dll ctypes).
    - Status: 100% Driverless, Zero Ring-0 kernel access.
    """

    def __init__(self):
        super().__init__()
        self.latest_cpu_temp: Optional[float] = None
        self.latest_gpu_temp: Optional[float] = None
        self.sensor_source: str = "Inisialisasi User-Mode..."
        self.is_active: bool = False
        self.is_beta: bool = True
        self._running: bool = True

        # Internal state untuk Dynamic Variance Detection
        self._history: Dict[str, List[float]] = {}
        self._active_zone: Optional[str] = None
        self._is_ambient_only: bool = False

        # PDH Handles
        self._pdh_query = None
        self._pdh_counter = None
        self._pdh_initialized = False

        # NVML Handle
        self._nvml_initialized = False
        self._nvml_lib = None
        self._nvml_handle = None

        self._init_pdh()
        self._init_nvml()
        # Initial reading so data is immediately available upon instantiation
        self.read_temperature()
        self.read_gpu_temperature()

    def _init_pdh(self) -> bool:
        """Inisialisasi Windows PDH query untuk Thermal Zone Information."""
        if not HAS_WIN32PDH:
            return False
        try:
            self._pdh_query = win32pdh.OpenQuery()
            # Mencoba counter wildcard untuk semua thermal zones
            self._pdh_counter = add_counter(
                self._pdh_query, r'\Thermal Zone Information(*)\Temperature'
            )
            win32pdh.CollectQueryData(self._pdh_query)
            self._pdh_initialized = True
            return True
        except Exception:
            log.warning("UserModeThermalEngine._init_pdh gagal", exc_info=True)
            self._pdh_query = None
            self._pdh_counter = None
            self._pdh_initialized = False
            return False

    def _init_nvml(self) -> bool:
        """Inisialisasi antarmuka resmi NVIDIA Management Library (NVML)."""
        # 1. Coba lewat pynvml jika terinstal
        try:
            import pynvml
            pynvml.nvmlInit()
            device_count = pynvml.nvmlDeviceGetCount()
            if device_count > 0:
                self._nvml_lib = pynvml
                self._nvml_initialized = True
                return True
        except Exception:
            log.warning("UserModeThermalEngine._init_nvml gagal", exc_info=True)

        # 2. Coba lewat ctypes langsung memuat nvml.dll bawaan driver NVIDIA
        possible_dll_paths = [
            "nvml.dll",
            os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"),
            r"C:\Program Files\NVIDIA Corporation\NVSMI\nvml.dll",
        ]
        for path in possible_dll_paths:
            try:
                lib = ctypes.CDLL(path)
                # Panggil nvmlInit_v2 atau nvmlInit
                ret = -1
                if hasattr(lib, "nvmlInit_v2"):
                    ret = lib.nvmlInit_v2()
                elif hasattr(lib, "nvmlInit"):
                    ret = lib.nvmlInit()
                if ret == 0:
                    self._nvml_lib = lib
                    self._nvml_initialized = True
                    return True
            except Exception:
                log.warning("UserModeThermalEngine._init_nvml gagal (2)", exc_info=True)
                continue

        self._nvml_initialized = False
        return False

    def _read_cpu_pdh(self) -> Tuple[Optional[float], str]:
        """Membaca suhu CPU via Windows PDH dan menerapkan Dynamic Variance Detection."""
        if not self._pdh_initialized or not self._pdh_query or not self._pdh_counter:
            if not self._init_pdh():
                return None, "Sensor Terbatas oleh BIOS OEM"

        try:
            win32pdh.CollectQueryData(self._pdh_query)
            raw_dict = win32pdh.GetFormattedCounterArray(
                self._pdh_counter, win32pdh.PDH_FMT_DOUBLE
            )
            c_dict: Dict[str, float] = {}
            for k, v in raw_dict.items():
                if v and v > 200:
                    # ACPI Temperature: Kelvin atau tenths-of-Kelvin
                    c_val = (v / 10.0 - 273.15) if v > 2000 else (v - 273.15)
                    if 10.0 <= c_val <= 125.0:
                        c_dict[k] = round(c_val, 1)

            if not c_dict:
                return None, "Sensor Terbatas oleh BIOS OEM"

            # Perbarui histori variansi sensor (maksimum 10 sampel terakhir)
            for k, v in c_dict.items():
                if k not in self._history:
                    self._history[k] = []
                self._history[k].append(v)
                if len(self._history[k]) > 10:
                    self._history[k].pop(0)

            # Algoritma Dynamic Variance Detection:
            # Cari sensor yang memiliki fluktuasi/variansi > 0.4°C selama minimal 3 sampel
            moving_zones = [
                k for k, h in self._history.items()
                if len(h) >= 3 and (max(h) - min(h)) > 0.4 and k in c_dict
            ]
            cpu_candidates = [
                k for k in c_dict
                if any(sub in k.upper() for sub in ['TZS0', 'CPU', 'PKG', 'THM0', 'TZ00'])
            ]

            if moving_zones:
                chosen = moving_zones[0]
                label_prefix = "Thermal Zone (Dynamic)"
            elif cpu_candidates:
                chosen = cpu_candidates[0]
                label_prefix = "Thermal Zone"
            else:
                chosen = max(c_dict, key=c_dict.get)
                label_prefix = "Thermal Zone"

            self._active_zone = chosen
            temp_c = c_dict[chosen]
            short_name = chosen.replace(r'\_TZ.', '').replace('\\', '')

            # Validasi Ambient: CPU aktif pada laptop modern mustahil < 35°C di bawah beban
            max_all = max(c_dict.values())
            if max_all < 35.0:
                self._is_ambient_only = True
                return temp_c, f"Ambient Chassis ({short_name})"
            else:
                self._is_ambient_only = False
                return temp_c, f"{label_prefix} ({short_name})"

        except Exception:
            log.warning("UserModeThermalEngine._read_cpu_pdh gagal", exc_info=True)
            return None, "Sensor Terbatas oleh BIOS OEM"

    def _read_gpu_nvml(self) -> Optional[float]:
        """Membaca suhu GPU NVIDIA diskret via NVML tanpa driver pihak ketiga."""
        if not self._nvml_initialized or not self._nvml_lib:
            return None

        # Jika pynvml terinstal
        try:
            if not isinstance(self._nvml_lib, ctypes.CDLL) and hasattr(self._nvml_lib, "nvmlDeviceGetHandleByIndex"):
                handle = self._nvml_lib.nvmlDeviceGetHandleByIndex(0)
                # NVML_TEMPERATURE_GPU = 0
                temp = self._nvml_lib.nvmlDeviceGetTemperature(handle, 0)
                if 10.0 <= float(temp) <= 125.0:
                    return float(temp)
        except Exception:
            log.warning("UserModeThermalEngine._read_gpu_nvml gagal", exc_info=True)

        # Jika ctypes CDLL langsung
        try:
            device = ctypes.c_void_p()
            if hasattr(self._nvml_lib, "nvmlDeviceGetHandleByIndex_v2"):
                ret = self._nvml_lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(device))
            elif hasattr(self._nvml_lib, "nvmlDeviceGetHandleByIndex"):
                ret = self._nvml_lib.nvmlDeviceGetHandleByIndex(0, ctypes.byref(device))
            else:
                ret = -1

            if ret == 0 and device.value:
                temp = ctypes.c_uint()
                # NVML_TEMPERATURE_GPU = 0
                ret_t = self._nvml_lib.nvmlDeviceGetTemperature(device, 0, ctypes.byref(temp))
                if ret_t == 0 and 10 <= temp.value <= 125:
                    return float(temp.value)
        except Exception:
            log.warning("UserModeThermalEngine._read_gpu_nvml gagal (2)", exc_info=True)

        return None

    def read_temperature(self) -> Tuple[Optional[float], str]:
        """Metode publik sinkron untuk membaca suhu CPU (kompatibel dengan RobustThermalReader)."""
        temp, src = self._read_cpu_pdh()
        if temp is not None:
            self.latest_cpu_temp = temp
            self.sensor_source = f"{src} [Beta Driverless]"
            return temp, self.sensor_source
        return None, "Sensor Terbatas oleh BIOS OEM"

    def read_gpu_temperature(self) -> Tuple[Optional[float], Optional[str]]:
        """Metode publik sinkron untuk membaca suhu GPU."""
        gpu_temp = self._read_gpu_nvml()
        if gpu_temp is not None:
            self.latest_gpu_temp = gpu_temp
            return gpu_temp, "NVIDIA NVML (User-Mode Beta)"
        return None, None

    def start(self, *args, **kwargs):
        self.is_active = True
        self._running = True
        try:
            super().start(*args, **kwargs)
        except Exception:
            log.warning("UserModeThermalEngine.start gagal", exc_info=True)

    def run(self):
        """Worker thread loop untuk background monitoring non-blocking (0ms GUI impact)."""
        self.is_active = True
        while self._running:
            try:
                # 1. Update CPU Temperature
                cpu_t, src = self._read_cpu_pdh()
                if cpu_t is not None:
                    self.latest_cpu_temp = cpu_t
                    self.sensor_source = f"{src} [Beta Driverless]"
                else:
                    self.sensor_source = "Sensor Terbatas oleh BIOS OEM"

                # 2. Update GPU Temperature
                gpu_t = self._read_gpu_nvml()
                self.latest_gpu_temp = gpu_t

            except Exception:
                log.warning("UserModeThermalEngine.run gagal", exc_info=True)

            # Polling periodik 1 detik
            for _ in range(10):
                if not self._running:
                    break
                time.sleep(0.1)

    def stop(self):
        """Menghentikan thread pemantau dengan aman."""
        self._running = False
        try:
            if hasattr(self, "wait"):
                self.wait(1500)
        except Exception:
            log.warning("UserModeThermalEngine.stop gagal", exc_info=True)
        # Bersihkan NVML jika ada
        if self._nvml_initialized and self._nvml_lib:
            try:
                if hasattr(self._nvml_lib, "nvmlShutdown"):
                    self._nvml_lib.nvmlShutdown()
            except Exception:
                log.warning("UserModeThermalEngine.stop gagal (2)", exc_info=True)


def is_beta_thermal_enabled() -> bool:
    """
    Memeriksa apakah flag uji coba beta safe thermal aktif melalui:
    1. Argumen baris perintah: --beta-thermal
    2. Variabel lingkungan: LAPTOPTESTER_BETA_THERMAL=1
    """
    if "--beta-thermal" in sys.argv:
        return True
    env_val = os.environ.get("LAPTOPTESTER_BETA_THERMAL", "").strip().lower()
    if env_val in ("1", "true", "yes", "on"):
        return True
    return False


if __name__ == "__main__":
    print("=" * 65)
    print("FixNow Diagnostics - Experimental Safe Thermal Engine Tester")
    print("100% User-Mode | Zero Kernel Driver | Microsoft Defender Safe")
    print("=" * 65)

    engine = UserModeThermalEngine()
    print(f"[*] Engine Initialized. Beta Status: {engine.is_beta}")
    print(f"[*] Windows PDH Initialized: {engine._pdh_initialized}")
    print(f"[*] NVIDIA NVML Initialized: {engine._nvml_initialized}")
    print("-" * 65)

    print("[*] Melakukan pembacaan CPU Temperature & Dynamic Variance...")
    for i in range(5):
        temp, source = engine.read_temperature()
        gpu_t, gpu_s = engine.read_gpu_temperature()
        print(f"    [Sample {i+1}] CPU: {temp}°C ({source}) | GPU: {gpu_t}°C ({gpu_s})")
        time.sleep(0.5)

    print("-" * 65)
    print("[*] Verifikasi ketiadaan driver Ring-0 / _lhm_lib...")
    loaded_sys_drivers = [k for k in sys.modules.keys() if "clr" in k or "pythonnet" in k or "_lhm" in k]
    if loaded_sys_drivers:
        print(f"[-] PERINGATAN: Modul terdeteksi: {loaded_sys_drivers}")
    else:
        print("[+] SUKSES: 0 driver Ring-0 / clr / pythonnet / _lhm_lib dimuat.")
    print("=" * 65)
