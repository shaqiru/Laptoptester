"""Pembaca suhu: tier DTS (LibreHardwareMonitor), PDH, MSAcpi, psutil, WMI. Logika tier dipindah apa adanya dari main.py."""
import ctypes
import logging
import os
import sys
import time
from collections import deque

from PySide6.QtCore import QThread

try:
    import psutil
except ImportError:
    psutil = None

try:
    import wmi
except ImportError:
    wmi = None

try:
    import win32pdh
except ImportError:
    win32pdh = None

from fixnow.core.paths import resource_path
from fixnow.sensors import wmi_pool
from fixnow.sensors.pdh import add_counter

log = logging.getLogger("fixnow.sensors")




# ============================================================================
# HELPER: ROBUST THERMAL SENSING ENGINE (LAPTOP MULTI-ZONE AWARE)
# ============================================================================

def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        log.debug("_is_admin gagal", exc_info=True)
        return False


def _try_msacpi_admin():
    """Mencoba membaca MSAcpi_ThermalZoneTemperature saat berjalan dengan hak Administrator."""
    if not wmi or not _is_admin():
        return None
    try:
        w_wmi = wmi_pool.connection("root\\wmi")
        zones = w_wmi.MSAcpi_ThermalZoneTemperature()
        if zones:
            valid_temps = []
            for z in zones:
                raw_k = getattr(z, "CurrentTemperature", None)
                if raw_k and raw_k > 2732:
                    c_val = (raw_k - 2732) / 10.0
                    if 28.0 <= c_val <= 115.0:
                        valid_temps.append(c_val)
            if valid_temps:
                max_t = max(valid_temps)
                return round(max_t, 1), f"ACPI WMI Admin ({len(valid_temps)} Zone)"
    except Exception:
        log.warning("_try_msacpi_admin gagal", exc_info=True)
    return None


# ============================================================================
# VALIDASI SENSOR: ZONA TERMAL ACPI/PDH TIDAK SELALU SUHU DIE
# ============================================================================
# Beberapa firmware (mis. Intel Gen 6/7) memberi zona dengan nilai tetap 298 K (24.9°C). Nilai itu bukan suhu CPU.

ZONE_WINDOW = 30  # sampel (1 per detik) yang diamati sebelum zona datar dinyatakan konstan
ZONE_MOVE_DELTA = 0.4  # rentang minimum (°C) agar zona dianggap bergerak
AMBIENT_MAX_C = 35.0  # CPU aktif di laptop tidak mungkin di bawah ini
VALID_MIN_C = 10.0
VALID_MAX_C = 125.0
_ZONE_NAME_HINTS = ("TZS0", "CPU", "PKG", "THM0", "TZ00")

ZONE_DIE = "die"
ZONE_AMBIENT = "ambient"
ZONE_PENDING = "menunggu"
ZONE_CONSTANT = "konstan"
ZONE_INVALID = "tidak valid"

# Urutan pilihan bila beberapa zona berbeda kelas: yang terbaik dipakai.
_ZONE_RANK = (ZONE_DIE, ZONE_AMBIENT, ZONE_PENDING, ZONE_CONSTANT)

REASON_PENDING = "Menghubungkan sensor temperatur..."
REASON_CONSTANT = "Sensor suhu ruangan saja (zona ACPI konstan)"
REASON_LIMITED = "Sensor Terbatas"


def _is_valid_celsius(value):
    return value is not None and VALID_MIN_C <= value <= VALID_MAX_C


def _is_moving(samples):
    return len(samples) >= 3 and (max(samples) - min(samples)) > ZONE_MOVE_DELTA


def classify_zone(samples):
    """Kelas sebuah zona dari sampel terakhirnya (terbaru di akhir): die, ambient, menunggu, konstan, atau tidak valid."""
    samples = list(samples)
    if not samples or not _is_valid_celsius(samples[-1]):
        return ZONE_INVALID
    valid = [s for s in samples if _is_valid_celsius(s)]
    if valid[-1] >= AMBIENT_MAX_C:
        return ZONE_DIE
    if _is_moving(valid):
        return ZONE_AMBIENT
    if len(valid) < ZONE_WINDOW:
        return ZONE_PENDING
    return ZONE_CONSTANT


class ZoneTracker:
    """Menyimpan riwayat per zona dan memilih satu zona yang dipertahankan selama kelasnya tetap yang terbaik."""

    def __init__(self):
        self._history = {}
        self._chosen = None

    def update(self, readings):
        """`readings`: {nama_zona: celsius}. Mengembalikan (zona, kelas, suhu); zona None bila tak satu pun valid."""
        current = {}
        for name, value in readings.items():
            if not _is_valid_celsius(value):
                continue
            self._history.setdefault(name, deque(maxlen=ZONE_WINDOW)).append(value)
            current[name] = value
        if not current:
            self._chosen = None
            return None, ZONE_INVALID, None

        kinds = {name: classify_zone(self._history[name]) for name in current}
        best = next(kind for kind in _ZONE_RANK if kind in kinds.values())
        if self._chosen not in kinds or kinds[self._chosen] != best:
            candidates = [name for name, kind in kinds.items() if kind == best]
            self._chosen = self._prefer(candidates, current)
        return self._chosen, best, current[self._chosen]

    def _prefer(self, candidates, current):
        moving = [n for n in candidates if _is_moving(self._history[n])]
        if moving:
            return moving[0]
        named = [n for n in candidates if any(hint in n.upper() for hint in _ZONE_NAME_HINTS)]
        if named:
            return named[0]
        return max(candidates, key=lambda n: current[n])


# ============================================================================
# HELPER: ASYNCHRONOUS BACKGROUND HARDWARE SENSING WORKER (ZERO GUI FREEZE)
# ============================================================================

class BackgroundHardwareMonitor(QThread):
    """
    Worker thread terisolasi untuk membaca sensor perangkat keras MSR Ring-0
    melalui LibreHardwareMonitorLib secara non-blocking di latar belakang.
    
    Keunggulan arsitektur:
    1. Zero GUI Freeze: Inisialisasi scanner bus hardware berjalan di thread terpisah.
       Tampilan aplikasi muncul seketika (<0.3s) tanpa jeda atau micro-freeze.
    2. Zero DPC Latency Spikes: Mematikan pemindaian Super I/O dan SMBus RAM,
       hanya mengaktifkan IsCpuEnabled dan IsGpuEnabled untuk membaca register MSR silikon.
    3. Update Super Ringan: Begitu terbuka, update periodik hanya memakan waktu 2ms
       di latar belakang dan menyimpan nilai terbaru ke variabel thread-safe.
    """
    def __init__(self):
        super().__init__()
        self.latest_cpu_temp = None
        self.latest_gpu_temp = None
        self.sensor_source = "Hardware DTS (Intel/AMD Core)"
        self.is_active = False
        self._running = True

    def run(self):
        computer = None
        try:
            import clr_loader
            import pythonnet
            if not getattr(pythonnet, "_LOADED", False):
                rt = clr_loader.get_netfx()
                pythonnet.set_runtime(rt)
            import clr

            dll_path = resource_path(os.path.join("_lhm_lib", "LibreHardwareMonitorLib.dll"))
            if not os.path.exists(dll_path):
                dll_path = os.path.join(
                    os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv[0] else __file__)),
                    "_lhm_lib", "LibreHardwareMonitorLib.dll"
                )
            if not os.path.exists(dll_path):
                dll_path = os.path.join(os.getcwd(), "_lhm_lib", "LibreHardwareMonitorLib.dll")

            if not os.path.exists(dll_path):
                return

            clr.AddReference(dll_path)
            from LibreHardwareMonitor.Hardware import Computer

            computer = Computer()
            computer.IsCpuEnabled = True
            computer.IsGpuEnabled = True
            # Mematikan pemindaian Super I/O & SMBus agar tidak mengunci bus motherboard
            computer.IsMotherboardEnabled = False
            computer.IsMemoryEnabled = False
            computer.IsNetworkEnabled = False
            computer.IsStorageEnabled = False
            computer.IsControllerEnabled = False

            computer.Open()
            self.is_active = True

            while self._running:
                cpu_cand = []
                gpu_cand = []

                for hw in computer.Hardware:
                    try:
                        hw.Update()
                        hw_type = str(hw.HardwareType)
                        for sensor in hw.Sensors:
                            s_type = str(sensor.SensorType)
                            val = float(sensor.Value) if sensor.Value is not None else 0.0
                            if s_type == "Temperature" and val > 15.0:
                                if "Cpu" in hw_type:
                                    name = str(sensor.Name)
                                    if "Package" in name or "Core Max" in name:
                                        cpu_cand.insert(0, val)
                                    elif "Core" in name and "Distance" not in name and "Average" not in name:
                                        cpu_cand.append(val)
                                elif "Gpu" in hw_type:
                                    gpu_cand.append(val)
                    except Exception:
                        log.warning("BackgroundHardwareMonitor.run gagal", exc_info=True)

                if cpu_cand:
                    self.latest_cpu_temp = cpu_cand[0]
                    self.sensor_source = "Hardware DTS (Intel/AMD Core)"
                if gpu_cand:
                    self.latest_gpu_temp = max(gpu_cand)

                # Polling setiap 1 detik
                time.sleep(1.0)

        except BaseException as e:
            log.warning("BackgroundHardwareMonitor.run gagal (2)", exc_info=True)
            self.sensor_source = f"Fallback ({type(e).__name__})"
        finally:
            if computer:
                try:
                    computer.Close()
                except BaseException:
                    log.warning("BackgroundHardwareMonitor.run gagal (3)", exc_info=True)

    def stop(self):
        self._running = False
        self.wait(1500)


class RobustThermalReader:
    """
    Membaca temperatur prosesor & sistem laptop secara instan (< 1ms), akurat, dan non-blocking.
    1. Tier 1: Background Hardware DTS Engine (Ring-0 Intel/AMD Core MSR) jika tersedia.
    2. Tier 2: Native Windows PDH (High performance, < 0.1ms).
    3. Tier 3: Administrator MSAcpi fallback.
    4. Tier 4: psutil / WMI CIMV2 fallback.
    """
    def __init__(self, bg_monitor=None):
        self._bg_monitor = bg_monitor
        self._pdh_query = None
        self._pdh_counter = None
        self._zones = {"pdh": ZoneTracker(), "psutil": ZoneTracker(), "wmi": ZoneTracker()}
        self._active_zone = None
        self._wmi_instance = None
        self._is_ambient_only = False
        self._init_pdh()
        try:
            from experimental_thermal import is_beta_thermal_enabled, UserModeThermalEngine
            if is_beta_thermal_enabled() and self._bg_monitor is None:
                self._bg_monitor = UserModeThermalEngine()
        except Exception:
            log.warning("RobustThermalReader.__init__ gagal", exc_info=True)

    def set_bg_monitor(self, bg_monitor):
        self._bg_monitor = bg_monitor

    def _init_pdh(self):
        if not win32pdh:
            return
        try:
            self._pdh_query = win32pdh.OpenQuery()
            self._pdh_counter = add_counter(
                self._pdh_query, r'\Thermal Zone Information(*)\Temperature'
            )
            win32pdh.CollectQueryData(self._pdh_query)
        except Exception:
            log.warning("RobustThermalReader._init_pdh gagal", exc_info=True)
            self._pdh_query = None
            self._pdh_counter = None

    @property
    def is_ambient_only(self):
        return self._is_ambient_only

    @staticmethod
    def _better(current, kind, temp, source):
        """Simpan kandidat non-die terbaik (ambient > menunggu > konstan); dipakai bila tak ada suhu die."""
        if current is None or _ZONE_RANK.index(kind) < _ZONE_RANK.index(current[0]):
            return kind, temp, source
        return current

    def read_temperature(self):
        fallback = None  # (kelas, suhu, sumber) non-die terbaik dari tier 2/4/5

        # Tier 1: Real Hardware DTS from isolated background worker (instant variable read: 0.001 ms)
        if self._bg_monitor and self._bg_monitor.latest_cpu_temp:
            t = self._bg_monitor.latest_cpu_temp
            if t and t > 15.0:
                self._is_ambient_only = False
                return round(t, 1), self._bg_monitor.sensor_source

        # Tier 2: Native Windows PDH (High performance, < 0.1ms, zero COM allocs)
        if self._pdh_query and self._pdh_counter:
            try:
                win32pdh.CollectQueryData(self._pdh_query)
                raw_dict = win32pdh.GetFormattedCounterArray(
                    self._pdh_counter, win32pdh.PDH_FMT_DOUBLE
                )
                readings = {
                    k: round(v - 273.15, 1) for k, v in raw_dict.items() if v and v > 200
                }
                zone, kind, temp_c = self._zones["pdh"].update(readings)
                if zone is not None:
                    self._active_zone = zone
                    short_name = zone.replace(r'\_TZ.', '').replace('\\', '')
                    if kind == ZONE_DIE:
                        self._is_ambient_only = False
                        return temp_c, f"Thermal Zone ({short_name})"
                    fallback = self._better(fallback, kind, temp_c, f"Ambient Chassis ({short_name})")
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal", exc_info=True)

        # Tier 3: Administrator MSAcpi fallback
        if _is_admin():
            msacpi = _try_msacpi_admin()
            if msacpi:
                self._is_ambient_only = False
                return msacpi

        # Tier 4: psutil fallback
        if psutil and hasattr(psutil, "sensors_temperatures"):
            try:
                temps_dict = psutil.sensors_temperatures()
                if temps_dict:
                    readings = {
                        f"{group}:{entry.label or i}": entry.current
                        for group, entries in temps_dict.items()
                        for i, entry in enumerate(entries)
                    }
                    _, kind, val = self._zones["psutil"].update(readings)
                    if kind == ZONE_DIE:
                        self._is_ambient_only = False
                        return round(val, 1), "psutil.sensors"
                    if val is not None:
                        fallback = self._better(fallback, kind, round(val, 1), "psutil.sensors")
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (2)", exc_info=True)

        # Tier 5: WMI Safe Single-Instance Fallback
        if wmi:
            try:
                if self._wmi_instance is None:
                    self._wmi_instance = wmi_pool.connection()
                readings = {}
                for i, tz in enumerate(self._wmi_instance.Win32_PerfFormattedData_Counters_ThermalZoneInformation()):
                    k = getattr(tz, "Temperature", None)
                    if k and k > 200:
                        readings[str(getattr(tz, "Name", None) or i)] = round(k - 273.15, 1)
                _, kind, val = self._zones["wmi"].update(readings)
                if kind == ZONE_DIE:
                    self._is_ambient_only = False
                    return val, "WMI ThermalZone"
                if val is not None:
                    fallback = self._better(fallback, kind, val, "WMI ThermalZone")
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (3)", exc_info=True)

        if fallback is not None:
            kind, temp, source = fallback
            if kind == ZONE_AMBIENT:
                self._is_ambient_only = True
                return temp, source
            # Menunggu atau konstan: bukan suhu CPU, jadi tidak ada angka yang ditampilkan.
            self._is_ambient_only = kind == ZONE_CONSTANT
            return None, REASON_PENDING if kind == ZONE_PENDING else REASON_CONSTANT

        self._is_ambient_only = False
        return None, REASON_LIMITED

    def read_gpu_temperature(self):
        """Membaca suhu GPU die dari background hardware monitor."""
        if self._bg_monitor and self._bg_monitor.latest_gpu_temp:
            t = self._bg_monitor.latest_gpu_temp
            if t and t > 15.0:
                if getattr(self._bg_monitor, "is_beta", False):
                    return round(t, 1), "NVIDIA NVML (User-Mode Beta)"
                return round(t, 1), "GPU Die Sensor (Hardware)"
        return None, None
