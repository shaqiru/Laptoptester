"""Pembaca suhu: tier DTS (LibreHardwareMonitor), PDH, MSAcpi, psutil, WMI. Logika tier dipindah apa adanya dari main.py."""
import ctypes
import logging
import os
import sys
import time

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
        self._history = {}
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

    def read_temperature(self):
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
                c_dict = {}
                for k, v in raw_dict.items():
                    if v and v > 200:
                        c_val = v - 273.15
                        if 10.0 <= c_val <= 125.0:
                            c_dict[k] = round(c_val, 1)

                if c_dict:
                    # Update sensor variance history (last 10 samples)
                    for k, v in c_dict.items():
                        if k not in self._history:
                            self._history[k] = []
                        self._history[k].append(v)
                        if len(self._history[k]) > 10:
                            self._history[k].pop(0)

                    # Dynamic sensor selection:
                    # Prefer sensors with variance (>0.4°C over last samples)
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
                    elif cpu_candidates:
                        chosen = cpu_candidates[0]
                    else:
                        chosen = max(c_dict, key=c_dict.get)

                    self._active_zone = chosen
                    temp_c = c_dict[chosen]
                    short_name = chosen.replace(r'\_TZ.', '').replace('\\', '')

                    # Ambient detection: Laptop CPU yang berjalan aktif tidak mungkin < 35°C
                    max_all = max(c_dict.values())
                    if max_all < 35.0:
                        self._is_ambient_only = True
                        return temp_c, f"Ambient Chassis ({short_name})"
                    else:
                        self._is_ambient_only = False
                        return temp_c, f"Thermal Zone ({short_name})"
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
                    all_c = []
                    for name, entries in temps_dict.items():
                        for entry in entries:
                            if 10.0 <= entry.current <= 125.0:
                                all_c.append(entry.current)
                    if all_c:
                        val = round(max(all_c), 1)
                        self._is_ambient_only = val < 35.0
                        return val, "psutil.sensors"
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (2)", exc_info=True)

        # Tier 5: WMI Safe Single-Instance Fallback
        if wmi:
            try:
                if self._wmi_instance is None:
                    self._wmi_instance = wmi_pool.connection()
                temps = []
                for tz in self._wmi_instance.Win32_PerfFormattedData_Counters_ThermalZoneInformation():
                    k = getattr(tz, "Temperature", None)
                    if k and k > 200:
                        c_val = k - 273.15
                        if 10.0 <= c_val <= 125.0:
                            temps.append(c_val)
                if temps:
                    val = round(temps[0], 1)
                    self._is_ambient_only = val < 35.0
                    return val, "WMI ThermalZone"
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (3)", exc_info=True)

        return None, "Sensor Terbatas"

    def read_gpu_temperature(self):
        """Membaca suhu GPU die dari background hardware monitor."""
        if self._bg_monitor and self._bg_monitor.latest_gpu_temp:
            t = self._bg_monitor.latest_gpu_temp
            if t and t > 15.0:
                if getattr(self._bg_monitor, "is_beta", False):
                    return round(t, 1), "NVIDIA NVML (User-Mode Beta)"
                return round(t, 1), "GPU Die Sensor (Hardware)"
        return None, None
