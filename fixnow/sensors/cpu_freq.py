"""Frekuensi CPU dinamis ala Task Manager. Dipindah apa adanya dari main.py."""
import logging
import os
import time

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

from fixnow.sensors import wmi_pool
from fixnow.sensors.pdh import add_counter

log = logging.getLogger("fixnow.sensors")




# ============================================================================
# HELPER: DYNAMIC CPU CLOCK FREQUENCY ENGINE (TASK MANAGER ALGORITHM)
# ============================================================================
class DynamicCpuFrequencyReader:
    """
    Membaca clock speed prosesor aktual secara dinamis (termasuk Turbo Boost/SpeedStep)
    persis seperti Windows Task Manager menggunakan:
    Formula: Current_GHz = (Nominal_Base_MHz * %_Processor_Performance) / 100 / 1000
    1. Melalui Windows Performance Data Helper (PDH) Counter (real-time sub-millisecond)
    2. Fallback WMI Win32_PerfFormattedData_Counters_ProcessorInformation
    3. Fallback psutil.cpu_freq()
    """
    def __init__(self):
        self.base_mhz = 2000.0
        base_clock_resolved = False

        # Tier 1 (Utama): Windows PDH Counter Processor Frequency (~1ms)
        if win32pdh:
            try:
                q_freq = win32pdh.OpenQuery()
                c_freq = add_counter(
                    q_freq,
                    r"\Processor Information(_Total)\Processor Frequency"
                )
                win32pdh.CollectQueryData(q_freq)
                status, val = win32pdh.GetFormattedCounterValue(c_freq, win32pdh.PDH_FMT_DOUBLE)
                if val and float(val) > 200.0:
                    self.base_mhz = float(val)
                    base_clock_resolved = True
                win32pdh.CloseQuery(q_freq)
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal", exc_info=True)

        # Tier 2: Windows Power Management API CallNtPowerInformation (<0.05ms)
        if not base_clock_resolved:
            try:
                import ctypes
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
                    11,  # ProcessorInformation
                    None, 0,
                    ctypes.byref(ppi_array), ctypes.sizeof(ppi_array)
                )
                if status == 0 and ppi_array[0].MaxMhz > 200:
                    max_nominal = max(p.MaxMhz for p in ppi_array if p.MaxMhz > 200)
                    self.base_mhz = float(max_nominal)
                    base_clock_resolved = True
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal (2)", exc_info=True)

        # Tier 3: psutil / WMI Win32_Processor.MaxClockSpeed
        if not base_clock_resolved:
            if psutil:
                try:
                    f = psutil.cpu_freq()
                    if f and f.max and f.max > 200:
                        self.base_mhz = float(f.max)
                        base_clock_resolved = True
                    elif f and f.current and f.current > 200:
                        self.base_mhz = float(f.current)
                        base_clock_resolved = True
                except Exception:
                    log.warning("DynamicCpuFrequencyReader.__init__ gagal (3)", exc_info=True)

            if not base_clock_resolved and wmi:
                try:
                    c = wmi_pool.connection()
                    for proc in c.Win32_Processor():
                        max_speed = getattr(proc, 'MaxClockSpeed', None)
                        if max_speed and float(max_speed) > 200:
                            self.base_mhz = float(max_speed)
                            base_clock_resolved = True
                            break
                except Exception:
                    log.warning("DynamicCpuFrequencyReader.__init__ gagal (4)", exc_info=True)

        # Tier 4 (Fallback Terakhir): Registry ~MHz
        if not base_clock_resolved:
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
                    mhz, _ = winreg.QueryValueEx(key, '~MHz')
                    if mhz and float(mhz) > 200:
                        self.base_mhz = float(mhz)
                        base_clock_resolved = True
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal (5)", exc_info=True)

        self.pdh_query = None
        self.pdh_counter = None
        self._last_val_ghz = None
        self._last_collect_time = 0.0
        if win32pdh:
            try:
                self.pdh_query = win32pdh.OpenQuery()
                # Counter standard Windows Task Manager
                self.pdh_counter = add_counter(
                    self.pdh_query,
                    r"\Processor Information(_Total)\% Processor Performance"
                )
                win32pdh.CollectQueryData(self.pdh_query)
                self._last_collect_time = time.time()
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal (6)", exc_info=True)
                if self.pdh_query:
                    try:
                        win32pdh.CloseQuery(self.pdh_query)
                    except Exception:
                        log.warning("DynamicCpuFrequencyReader.__init__ gagal (7)", exc_info=True)
                self.pdh_query = None
                self.pdh_counter = None

    def get_current_ghz(self):
        # 1. PDH counter (Ultra fast, Task Manager precision)
        if self.pdh_query and self.pdh_counter and win32pdh:
            try:
                now = time.time()
                # Cegah noise/pembagian selisih waktu 0 ms jika dipanggil terlalu cepat
                if self._last_val_ghz is not None and (now - self._last_collect_time) < 0.1:
                    return self._last_val_ghz

                # Pada pemanggilan pertama setelah inisialisasi, pastikan ada interval sampling minimal 50ms
                if self._last_val_ghz is None and (now - self._last_collect_time) < 0.05:
                    time.sleep(0.05 - (now - self._last_collect_time))

                win32pdh.CollectQueryData(self.pdh_query)
                self._last_collect_time = time.time()
                status, pct = win32pdh.GetFormattedCounterValue(self.pdh_counter, win32pdh.PDH_FMT_DOUBLE)
                if pct and pct > 0:
                    effective_mhz = (self.base_mhz * pct) / 100.0
                    ghz = effective_mhz / 1000.0
                    # Sanity check: Frekuensi CPU normal di rentang 0.3 GHz s/d 6.5 GHz
                    if 0.3 <= ghz <= 6.5:
                        self._last_val_ghz = ghz
                        return ghz
            except Exception:
                log.warning("DynamicCpuFrequencyReader.get_current_ghz gagal", exc_info=True)

        # 2. Fallback WMI PerfFormattedData
        if wmi:
            try:
                c = wmi_pool.connection()
                for pi in c.Win32_PerfFormattedData_Counters_ProcessorInformation(Name='_Total'):
                    pct = getattr(pi, 'PercentProcessorPerformance', None)
                    if pct and int(pct) > 0:
                        ghz = ((self.base_mhz * int(pct)) / 100.0) / 1000.0
                        if 0.3 <= ghz <= 6.5:
                            self._last_val_ghz = ghz
                            return ghz
            except Exception:
                log.warning("DynamicCpuFrequencyReader.get_current_ghz gagal (2)", exc_info=True)

        # 3. Fallback psutil
        if psutil:
            try:
                f = psutil.cpu_freq()
                if f and f.current and f.current > 200:
                    ghz = f.current / 1000.0
                    self._last_val_ghz = ghz
                    return ghz
            except Exception:
                log.warning("DynamicCpuFrequencyReader.get_current_ghz gagal (3)", exc_info=True)

        return self.base_mhz / 1000.0

    def close(self):
        if self.pdh_query and win32pdh:
            try:
                win32pdh.CloseQuery(self.pdh_query)
            except Exception:
                log.warning("DynamicCpuFrequencyReader.close gagal", exc_info=True)
            self.pdh_query = None
            self.pdh_counter = None

    def __del__(self):
        self.close()
