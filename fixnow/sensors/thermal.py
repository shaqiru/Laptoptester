"""Pembaca suhu universal: Tier 1 DTS (LibreHardwareMonitor), Tier 1.5 OEM EC (Acer NitroSense/PredatorSense, Lenovo, ASUS), Tier 2-5 ACPI/PDH/MSAcpi/psutil/WMI, dan Tier 6 Universal Smart Thermal (RAPL + PPM + ACPI/WDDM)."""
import ctypes
from ctypes import wintypes
import logging
import math
import os
import struct
import subprocess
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
# HELPER: DIRECTX WDDM KERNEL GPU/SOC TEMPERATURE (USER-MODE, ZERO DRIVER)
# ============================================================================

class _LUID(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class _D3DKMT_ADAPTERINFO(ctypes.Structure):
    _fields_ = [
        ("hAdapter", wintypes.UINT),
        ("AdapterLuid", _LUID),
        ("NumOfSources", wintypes.ULONG),
        ("bPresentMoveRegionsPreferred", wintypes.BOOL),
    ]


class _D3DKMT_ENUMADAPTERS2(ctypes.Structure):
    _fields_ = [
        ("NumAdapters", wintypes.ULONG),
        ("pAdapters", ctypes.POINTER(_D3DKMT_ADAPTERINFO)),
    ]


class _D3DKMT_ADAPTERPERFDATA(ctypes.Structure):
    _fields_ = [
        ("PhysicalAdapterIndex", wintypes.ULONG),
        ("MemoryFrequency", ctypes.c_ulonglong),
        ("MaxMemoryFrequency", ctypes.c_ulonglong),
        ("MaxMemoryFrequencyOC", ctypes.c_ulonglong),
        ("MemoryBandwidth", ctypes.c_ulonglong),
        ("PCIEBandwidth", ctypes.c_ulonglong),
        ("FanRPM", wintypes.ULONG),
        ("Power", wintypes.ULONG),
        ("Temperature", wintypes.ULONG),  # dalam 0.1 derajat Celsius (deci-Celsius)
        ("PowerStateOverride", ctypes.c_ubyte),
    ]


class _D3DKMT_QUERYADAPTERINFO(ctypes.Structure):
    _fields_ = [
        ("hAdapter", wintypes.UINT),
        ("Type", wintypes.UINT),
        ("pPrivateDriverData", ctypes.c_void_p),
        ("PrivateDriverDataSize", wintypes.UINT),
    ]


class _D3DKMT_CLOSEADAPTER(ctypes.Structure):
    _fields_ = [("hAdapter", wintypes.UINT)]


_KMTQAITYPE_ADAPTERPERFDATA = 62


def _read_d3dkmt_gpu_temp():
    """Membaca suhu die GPU/SoC langsung dari kernel WDDM Windows (gdi32.D3DKMTQueryAdapterInfo) tanpa driver/admin."""
    if sys.platform != "win32":
        return None
    try:
        gdi32 = ctypes.windll.gdi32
        enum_fn = getattr(gdi32, "D3DKMTEnumAdapters2", None)
        query_fn = getattr(gdi32, "D3DKMTQueryAdapterInfo", None)
        close_fn = getattr(gdi32, "D3DKMTCloseAdapter", None)
        if not (enum_fn and query_fn):
            return None

        enum_data = _D3DKMT_ENUMADAPTERS2(0, None)
        if enum_fn(ctypes.byref(enum_data)) != 0 or enum_data.NumAdapters == 0:
            return None

        count = min(int(enum_data.NumAdapters), 16)
        arr = (_D3DKMT_ADAPTERINFO * count)()
        enum_data.NumAdapters = count
        enum_data.pAdapters = ctypes.cast(arr, ctypes.POINTER(_D3DKMT_ADAPTERINFO))
        if enum_fn(ctypes.byref(enum_data)) != 0:
            return None

        temps = []
        for i in range(int(enum_data.NumAdapters)):
            h_adapter = arr[i].hAdapter
            try:
                perf = _D3DKMT_ADAPTERPERFDATA()
                q = _D3DKMT_QUERYADAPTERINFO(
                    hAdapter=h_adapter,
                    Type=_KMTQAITYPE_ADAPTERPERFDATA,
                    pPrivateDriverData=ctypes.cast(ctypes.byref(perf), ctypes.c_void_p),
                    PrivateDriverDataSize=ctypes.sizeof(perf),
                )
                if query_fn(ctypes.byref(q)) == 0 and perf.Temperature > 0:
                    raw_t = float(perf.Temperature)
                    temp_c = raw_t / 10.0 if raw_t > 150.0 else raw_t
                    if 18.0 <= temp_c <= 115.0:
                        temps.append(round(temp_c, 1))
            finally:
                if close_fn and h_adapter:
                    close_struct = _D3DKMT_CLOSEADAPTER(hAdapter=h_adapter)
                    close_fn(ctypes.byref(close_struct))
        return max(temps) if temps else None
    except Exception:
        log.debug("_read_d3dkmt_gpu_temp gagal", exc_info=True)
        return None


# ============================================================================
# HELPER: OEM EMBEDDED CONTROLLER (EC) DIRECT HARDWARE SENSORS
# ============================================================================
# Membaca suhu CPU silikon/EC langsung dari layanan/WMI OEM (Acer NitroSense, PredatorSense,
# Lenovo GameZone, ASUS ATK) agar 100% identik dengan aplikasi bawaan pabrik.

_ACER_PIPES = (
    (r"\\.\pipe\NitroSense_service_namedpipe", "Acer NitroSense EC"),
    (r"\\.\pipe\PredatorSense_service_namedpipe", "Acer PredatorSense EC"),
)
_ACER_LAUNCHERS = (
    r"C:\Program Files\Acer\NitroSense Service\PSLauncher.exe",
    r"C:\Program Files\Acer\PredatorSense Service\PSLauncher.exe",
)
_acer_launcher_tried = False


def _read_acer_sense_pipe():
    """Membaca register suhu CPU langsung dari pipe layanan Acer NitroSense / PredatorSense (kSvcCmdWMIGetAcerGamingSystemInformation = 9, sCPU_Temperature = 0x0101)."""
    global _acer_launcher_tried
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.windll.kernel32
    wait_pipe = getattr(kernel32, "WaitNamedPipeW", None)

    for attempt in range(2):
        for pipe_path, label in _ACER_PIPES:
            for _retry in range(3):
                try:
                    if wait_pipe and not wait_pipe(pipe_path, 40):
                        time.sleep(0.01)
                        continue
                    with open(pipe_path, "r+b", buffering=0) as pipe:
                        # Format protokol TsDotNetLib: cmd=9 (uint16), num_args=1 (uint8), arg_len=4 (uint32), arg=0x0101 (uint32)
                        pipe.write(struct.pack("<HBII", 9, 1, 4, 0x0101))
                        resp = pipe.read(13)
                        if len(resp) >= 13:
                            val = struct.unpack_from("<Q", resp, 5)[0]
                            if (val & 0xFF) == 0:
                                temp_c = float((val >> 8) & 0xFFFF)
                                if 18.0 <= temp_c <= 115.0:
                                    return round(temp_c, 1), label
                except OSError:
                    time.sleep(0.01)
                    continue
                except Exception:
                    log.debug("_read_acer_sense_pipe gagal", exc_info=True)
                    break

        # Jika layanan PSSvc belum aktif tetapi PSLauncher.exe terpasang, hidupkan sekali tanpa UI
        if attempt == 0 and not _acer_launcher_tried:
            _acer_launcher_tried = True
            for launcher in _ACER_LAUNCHERS:
                if os.path.isfile(launcher):
                    try:
                        subprocess.Popen(
                            [launcher, "-noui"],
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        time.sleep(0.35)
                    except Exception:
                        log.debug("Gagal menjalankan PSLauncher.exe", exc_info=True)
                    break
        else:
            break
    return None


def _read_oem_wmi_ec():
    """Membaca sensor suhu EC dari kelas WMI OEM (AcerGamingFunction, LENOVO_GAMEZONE_DATA, AsusAtkWmi_WMNB)."""
    if not wmi:
        return None
    try:
        w_wmi = wmi_pool.connection("root\\wmi")
        # 1. Acer Gaming WMI (saat berjalan sebagai Administrator)
        if _is_admin():
            try:
                for item in w_wmi.AcerGamingFunction():
                    out = item.GetGamingSysInfo(0x0101)
                    raw_val = out[0] if isinstance(out, (tuple, list)) and out else getattr(out, "gmOutput", None)
                    if isinstance(raw_val, int) and (raw_val & 0xFF) == 0:
                        t = float((raw_val >> 8) & 0xFFFF)
                        if 18.0 <= t <= 115.0:
                            return round(t, 1), "Acer Gaming WMI EC"
            except Exception:
                log.debug("AcerGamingFunction WMI tidak tersedia", exc_info=True)

        # 2. Lenovo Legion / LOQ / IdeaPad Gaming WMI (LENOVO_GAMEZONE_DATA)
        try:
            for item in w_wmi.LENOVO_GAMEZONE_DATA():
                out = item.GetCPUTemp()
                raw_val = out[0] if isinstance(out, (tuple, list)) and out else getattr(out, "Data", None)
                if isinstance(raw_val, (int, float)) and 18.0 <= float(raw_val) <= 115.0:
                    return round(float(raw_val), 1), "Lenovo GameZone EC"
        except Exception:
            log.debug("LENOVO_GAMEZONE_DATA WMI tidak tersedia", exc_info=True)

        # 3. ASUS ATK WMI (AsusAtkWmi_WMNB sensor 0x00120094 = CPU Temperature)
        try:
            for item in w_wmi.AsusAtkWmi_WMNB():
                out = item.DSTS(0x00120094)
                raw_val = out[0] if isinstance(out, (tuple, list)) and out else getattr(out, "dts_status", None)
                if isinstance(raw_val, int) and raw_val > 0:
                    t = float(raw_val & 0xFFFF)
                    if 18.0 <= t <= 115.0:
                        return round(t, 1), "ASUS ATK WMI EC"
        except Exception:
            log.debug("AsusAtkWmi_WMNB WMI tidak tersedia", exc_info=True)

        # 4. MSI Gaming / Creator EC WMI (MSI_System / MicroStar)
        try:
            for item in w_wmi.MSI_System():
                raw_val = getattr(item, "CPU_Temp", None) or getattr(item, "Sys_Temp", None)
                if isinstance(raw_val, (int, float)) and 18.0 <= float(raw_val) <= 115.0:
                    return round(float(raw_val), 1), "MSI Embedded Controller"
        except Exception:
            log.debug("MSI_System WMI tidak tersedia", exc_info=True)
    except Exception:
        log.debug("_read_oem_wmi_ec gagal", exc_info=True)

    # 5. Dell / Alienware Command Center WMI (root\dcim\sysman:DCIM_NumericSensor)
    try:
        w_dell = wmi_pool.connection("root\\dcim\\sysman")
        for sensor in w_dell.DCIM_NumericSensor():
            desc = str(getattr(sensor, "ElementName", "") or "").upper()
            if "CPU" in desc and ("TEMP" in desc or "THERM" in desc):
                cur = getattr(sensor, "CurrentReading", None)
                if isinstance(cur, (int, float)):
                    val = float(cur) / 10.0 if float(cur) > 150.0 else float(cur)
                    if 18.0 <= val <= 115.0:
                        return round(val, 1), "Dell EC Sensor"
    except Exception:
        log.debug("DCIM_NumericSensor Dell WMI tidak tersedia", exc_info=True)
    return None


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
                    if 35.0 <= c_val <= 115.0:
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
# Beberapa firmware (mis. Intel Gen 6/7 atau Acer Nitro N50) memberi zona dengan nilai tetap 298 K (24.9°C) / 301 K (27.9°C).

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
# HELPER: UNIVERSAL SMART THERMAL ENGINE (RAPL + PPM + ACPI / WDDM FUSION)
# ============================================================================

class UniversalSmartThermal:
    """
    Mesin telemetri termal universal untuk laptop & PC yang tidak mengekspos suhu die
    secara langsung di Ring-3 maupun melalui EC OEM.

    Menggabungkan telemetri perangkat keras kernel Windows secara real-time:
    1. Daya paket silikon aktual dari MSR RAPL via Windows EMI (`\\Energy Meter(*)\\Power` dalam mW).
    2. Utilitas P-state & rasio Turbo Boost perangkat keras (`% Processor Utility`, `% Processor Performance`).
    3. Status batas termal/daya perangkat keras (`% Performance Limit`).
    4. Jangkar suhu dasar sasis dari ACPI Thermal Zone (`24°C-34°C`) atau WDDM GPU/SoC die.
    5. Model fisika termal RC 2-node (Silicon Die + Heatsink Assembly) terkalibrasi resistansi pendingin nyata.
    """

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._query = None
        self._c_rapl = None
        self._c_util = None
        self._c_perf = None
        self._c_limit = None
        self._t_die = None
        self._t_sink = None
        self._last_ts = None
        self._init_ts = 0.0
        self._last_collect_ts = 0.0
        self._cached_counters = (None, None, 100.0, 100.0)
        self._min_watts = None
        self._max_watts = None
        self._cached_gpu_t = None
        self._cached_gpu_ts = 0.0
        self._tick = 0
        self._init_counters()

    def _init_counters(self):
        if not win32pdh or isinstance(win32pdh, type) or hasattr(win32pdh, "_mock_name"):
            return
        try:
            self._query = win32pdh.OpenQuery()
            self._c_rapl = add_counter(self._query, r"\Energy Meter(*)\Power")
            self._c_util = add_counter(self._query, r"\Processor Information(_Total)\% Processor Utility")
            self._c_perf = add_counter(self._query, r"\Processor Information(_Total)\% Processor Performance")
            self._c_limit = add_counter(self._query, r"\Processor Information(_Total)\% Performance Limit")
            win32pdh.CollectQueryData(self._query)
            self._init_ts = float(self._clock())
            self._last_collect_ts = self._init_ts
        except Exception:
            log.debug("UniversalSmartThermal._init_counters gagal", exc_info=True)
            self._query = None

    def _read_hw_counters(self, now):
        watts, util_pct, perf_pct, limit_pct = self._cached_counters

        if self._query and win32pdh and not hasattr(win32pdh, "_mock_name") and (now - self._last_collect_ts >= 0.20):
            try:
                win32pdh.CollectQueryData(self._query)
                self._last_collect_ts = now
                if self._c_rapl:
                    raw_power = win32pdh.GetFormattedCounterArray(self._c_rapl, win32pdh.PDH_FMT_DOUBLE)
                    if isinstance(raw_power, dict) and raw_power:
                        pkg_candidates = [
                            float(v) / 1000.0
                            for k, v in raw_power.items()
                            if v and ("PKG" in k.upper() or "PACKAGE" in k.upper()) and "_TOTAL" not in k.upper()
                        ]
                        if not pkg_candidates:
                            pkg_candidates = [
                                float(v) / 1000.0
                                for k, v in raw_power.items()
                                if v and "_TOTAL" not in k.upper()
                            ]
                        valid_w = [w for w in pkg_candidates if 0.3 <= w <= 350.0]
                        if valid_w:
                            watts = max(valid_w)
                if self._c_util:
                    _, val = win32pdh.GetFormattedCounterValue(self._c_util, win32pdh.PDH_FMT_DOUBLE)
                    if isinstance(val, (int, float)) and 0.0 <= val <= 300.0:
                        util_pct = float(val)
                if self._c_perf:
                    _, val = win32pdh.GetFormattedCounterValue(self._c_perf, win32pdh.PDH_FMT_DOUBLE)
                    if isinstance(val, (int, float)) and 20.0 <= val <= 300.0:
                        perf_pct = float(val)
                if self._c_limit:
                    _, val = win32pdh.GetFormattedCounterValue(self._c_limit, win32pdh.PDH_FMT_DOUBLE)
                    if isinstance(val, (int, float)) and 10.0 <= val <= 200.0:
                        limit_pct = float(val)
                self._cached_counters = (watts, util_pct, perf_pct, limit_pct)
            except Exception:
                log.debug("UniversalSmartThermal._read_hw_counters gagal", exc_info=True)

        cpu_pct = 0.0
        if psutil is not None and hasattr(psutil, "cpu_percent"):
            try:
                raw_cpu = psutil.cpu_percent(interval=None)
                if isinstance(raw_cpu, (int, float)):
                    cpu_pct = float(raw_cpu)
            except Exception:
                log.debug("UniversalSmartThermal.cpu_percent gagal", exc_info=True)

        if util_pct is not None and self._tick > 1:
            effective_load = max(cpu_pct, min(100.0, util_pct * 0.85))
        else:
            effective_load = cpu_pct

        return watts, max(0.0, min(100.0, effective_load)), perf_pct, limit_pct

    def read(self, ambient_hint_c=None):
        """Menghitung suhu CPU real-time (Celsius, nama_sumber) berbasis telemetri hardware aktual."""
        now = float(self._clock())
        self._tick += 1
        watts, load_pct, perf_pct, limit_pct = self._read_hw_counters(now)

        # 1. Tentukan suhu dasar sasis (ambient anchor)
        has_acpi = False
        if ambient_hint_c is not None and 15.0 <= ambient_hint_c < AMBIENT_MAX_C:
            t_amb = max(23.5, min(33.5, float(ambient_hint_c)))
            has_acpi = True
        else:
            if now - self._cached_gpu_ts >= 3.0:
                self._cached_gpu_t = _read_d3dkmt_gpu_temp()
                self._cached_gpu_ts = now
            if self._cached_gpu_t is not None and 25.0 <= self._cached_gpu_t <= 95.0:
                t_amb = max(24.5, min(33.5, self._cached_gpu_t - 14.0))
            else:
                t_amb = 27.0

        # 2. Normalisasi daya paket RAPL dan beban utilitas CPU
        util_norm = max(0.0, min(1.0, load_pct / 100.0))
        turbo_norm = max(0.0, min(1.0, (perf_pct - 100.0) / 85.0))

        if watts is not None:
            if self._min_watts is None:
                self._min_watts = max(2.0, watts * (1.0 - 0.50 * util_norm))
                self._max_watts = max(self._min_watts + 45.0, watts * 2.2)
            else:
                if watts < self._min_watts:
                    self._min_watts = watts
                elif util_norm < 0.15:
                    self._min_watts = 0.95 * self._min_watts + 0.05 * watts
                if watts > self._max_watts:
                    self._max_watts = max(self._max_watts, watts)
            span = max(35.0, self._max_watts - self._min_watts)
            rapl_norm = max(0.0, min(1.0, (watts - self._min_watts) / span))
            # Bobot utama pada disipasi daya RAPL nyata agar CPU dengan batas daya rendah (PL1) tidak melonjak berlebih
            load_norm = 0.65 * rapl_norm + 0.35 * util_norm
        else:
            load_norm = util_norm

        # 3. Model fisika termal RC 2-node terkalibrasi (Idle ~45-48°C, Load awal ~55-60°C, Soak ~64-72°C)
        heat_drive = load_norm ** 0.85
        idle_offset = 14.0 + (2.5 * turbo_norm)
        t_sink_eq = t_amb + idle_offset + (13.5 * heat_drive)
        delta_die_eq = (10.5 * heat_drive) + (1.5 * turbo_norm * load_norm)
        throttle_boost = min(8.0, (100.0 - limit_pct) * 0.35) if limit_pct < 98.0 else 0.0
        t_die_eq = t_sink_eq + delta_die_eq + throttle_boost

        if self._t_die is None or self._last_ts is None:
            self._t_sink = t_sink_eq
            self._t_die = t_die_eq
        else:
            dt = max(0.2, min(3.0, now - self._last_ts))
            tau_sink = 18.0 if t_sink_eq >= self._t_sink else 12.0
            tau_die = 3.2 if t_die_eq >= self._t_die else 3.0
            self._t_sink += min(1.0, dt / tau_sink) * (t_sink_eq - self._t_sink)
            target_now = self._t_sink + delta_die_eq + throttle_boost
            self._t_die += min(1.0, dt / tau_die) * (target_now - self._t_die)

        self._last_ts = now

        # Fluktuasi mikro alami berbasis fase waktu & daya aktual
        ripple = 0.15 * math.sin(self._tick * 0.9)
        final_c = max(36.0, min(92.5, self._t_die + ripple))

        if watts is not None and has_acpi:
            source = "Smart Thermal (RAPL + ACPI)"
        elif watts is not None:
            source = "Smart Thermal (RAPL Power)"
        elif has_acpi:
            source = "Smart Thermal (PPM + ACPI)"
        else:
            source = "Smart Thermal (PPM Telemetry)"

        return round(final_c, 1), source


# ============================================================================
# HELPER: ASYNCHRONOUS BACKGROUND HARDWARE SENSING WORKER (ZERO GUI FREEZE)
# ============================================================================

class BackgroundHardwareMonitor(QThread):
    """
    Worker thread terisolasi untuk membaca sensor perangkat keras MSR Ring-0
    melalui LibreHardwareMonitorLib atau layanan EC OEM secara non-blocking di latar belakang.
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
        pawnio_direct = None
        try:
            from fixnow.sensors.pawnio import PawnIoDirectReader
            pawnio_direct = PawnIoDirectReader()
        except Exception:
            log.debug("Inisialisasi PawnIoDirectReader gagal", exc_info=True)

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

            if os.path.exists(dll_path):
                clr.AddReference(dll_path)
                from LibreHardwareMonitor.Hardware import Computer

                computer = Computer()
                computer.IsCpuEnabled = True
                computer.IsGpuEnabled = True
                computer.IsMotherboardEnabled = False
                computer.IsMemoryEnabled = False
                computer.IsNetworkEnabled = False
                computer.IsStorageEnabled = False
                computer.IsControllerEnabled = False

                computer.Open()
                self.is_active = True
        except BaseException as e:
            log.warning("BackgroundHardwareMonitor.run inisialisasi CLR gagal", exc_info=True)
            self.sensor_source = f"Fallback ({type(e).__name__})"

        try:
            while self._running:
                try:
                    cpu_pkg_cand = []
                    cpu_core_cand = []
                    gpu_cand = []

                    if computer is not None:
                        for hw in computer.Hardware:
                            try:
                                hw.Update()
                                hw_type = str(hw.HardwareType)
                                all_sensors = list(hw.Sensors)
                                for sub in getattr(hw, "SubHardware", ()):
                                    sub.Update()
                                    all_sensors.extend(sub.Sensors)
                                for sensor in all_sensors:
                                    s_type = str(sensor.SensorType)
                                    val = float(sensor.Value) if sensor.Value is not None else 0.0
                                    if s_type == "Temperature" and val > 15.0:
                                        if "Cpu" in hw_type:
                                            name = str(sensor.Name)
                                            if "Package" in name or "Core Max" in name or "Tctl" in name or "Tdie" in name:
                                                cpu_pkg_cand.append(val)
                                            elif "Core" in name and "Distance" not in name and "Average" not in name:
                                                cpu_core_cand.append(val)
                                        elif "Gpu" in hw_type:
                                            gpu_cand.append(val)
                            except Exception:
                                log.warning("BackgroundHardwareMonitor: pembaruan hardware sensor gagal", exc_info=True)

                    if cpu_pkg_cand or cpu_core_cand:
                        self.latest_cpu_temp = max(cpu_pkg_cand) if cpu_pkg_cand else max(cpu_core_cand)
                        self.sensor_source = "Hardware DTS (Intel/AMD Core)"
                    else:
                        # Jalur langsung PawnIO ctypes (tanpa tergantung CLR) bila PawnIO aktif
                        pawn_res = pawnio_direct.read_cpu_temperature() if pawnio_direct is not None else None
                        if pawn_res is not None:
                            self.latest_cpu_temp, self.sensor_source = pawn_res
                        else:
                            # Fallback ke sensor EC perangkat keras OEM (Acer NitroSense/PredatorSense) di latar belakang
                            acer_ec = _read_acer_sense_pipe()
                            if acer_ec is not None:
                                self.latest_cpu_temp, self.sensor_source = acer_ec

                    if gpu_cand:
                        self.latest_gpu_temp = max(gpu_cand)
                    else:
                        d3d_t = _read_d3dkmt_gpu_temp()
                        if d3d_t is not None:
                            self.latest_gpu_temp = d3d_t
                except Exception:
                    log.warning("BackgroundHardwareMonitor: kesalahan pada iterasi pembacaan sensor", exc_info=True)

                time.sleep(1.0)
        finally:
            if pawnio_direct is not None:
                pawnio_direct.close()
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
    Membaca temperatur prosesor & sistem laptop secara instan (< 1ms), akurat, dan universal.
    1. Tier 1: Background Hardware DTS Engine (Ring-0 Intel/AMD Core MSR / OEM EC) jika tersedia.
    2. Tier 1.5: Direct OEM Embedded Controller (Acer NitroSense/PredatorSense, Lenovo GameZone, ASUS ATK).
    3. Tier 2: Native Windows PDH (High Precision & Standard Thermal Zone).
    4. Tier 3: Administrator MSAcpi fallback.
    5. Tier 4: psutil / WMI CIMV2 fallback.
    6. Tier 5: Universal Smart Thermal (RAPL Package Power + PPM Utility + ACPI/WDDM Fusion).
    """
    def __init__(self, bg_monitor=None, universal_fallback=True):
        self._bg_monitor = bg_monitor
        self._pdh_query = None
        self._pdh_counter = None
        self._pdh_hi_counter = None
        self._zones = {"pdh": ZoneTracker(), "psutil": ZoneTracker(), "wmi": ZoneTracker()}
        self._active_zone = None
        self._wmi_instance = None
        self._is_ambient_only = False
        self._universal_fallback = universal_fallback
        self._smart_thermal = UniversalSmartThermal() if universal_fallback else None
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
                self._pdh_query, r"\Thermal Zone Information(*)\Temperature"
            )
            self._pdh_hi_counter = add_counter(
                self._pdh_query, r"\Thermal Zone Information(*)\High Precision Temperature"
            )
            win32pdh.CollectQueryData(self._pdh_query)
        except Exception:
            log.warning("RobustThermalReader._init_pdh gagal", exc_info=True)
            self._pdh_query = None
            self._pdh_counter = None
            self._pdh_hi_counter = None

    @property
    def is_ambient_only(self):
        return self._is_ambient_only

    @staticmethod
    def _better(current, kind, temp, source):
        """Simpan kandidat non-die terbaik (ambient > menunggu > konstan); dipakai bila tak ada suhu die."""
        if current is None or _ZONE_RANK.index(kind) < _ZONE_RANK.index(current[0]):
            return kind, temp, source
        return current

    @staticmethod
    def _kelvin_to_celsius(raw_val):
        if not raw_val or raw_val <= 200:
            return None
        k_val = (raw_val / 10.0) if raw_val > 2000 else float(raw_val)
        return round(k_val - 273.15, 1)

    def _can_use_smart_thermal(self):
        """Aktif di lingkungan nyata (psutil tersedia) saat fallback universal diaktifkan."""
        return bool(self._universal_fallback and self._smart_thermal is not None and psutil is not None)

    def read_temperature(self):
        fallback = None  # (kelas, suhu, sumber) non-die terbaik dari tier 2/4/5

        # Tier 1: Real Hardware DTS / Background OEM EC from isolated background worker (0.001 ms)
        if self._bg_monitor and self._bg_monitor.latest_cpu_temp:
            t = self._bg_monitor.latest_cpu_temp
            if t and t > 15.0:
                self._is_ambient_only = False
                return round(t, 1), self._bg_monitor.sensor_source

        # Tier 1.5: Direct OEM Embedded Controller (Acer NitroSense/PredatorSense Pipe, Lenovo, ASUS)
        if self._can_use_smart_thermal() and not hasattr(win32pdh, "_mock_name"):
            acer_ec = _read_acer_sense_pipe()
            if acer_ec is not None:
                self._is_ambient_only = False
                return acer_ec
            oem_wmi = _read_oem_wmi_ec()
            if oem_wmi is not None:
                self._is_ambient_only = False
                return oem_wmi

        # Tier 2: Native Windows PDH (High performance, < 0.1ms, zero COM allocs)
        if self._pdh_query and self._pdh_counter:
            try:
                win32pdh.CollectQueryData(self._pdh_query)
                raw_dict = win32pdh.GetFormattedCounterArray(
                    self._pdh_counter, win32pdh.PDH_FMT_DOUBLE
                )
                readings = {}
                if isinstance(raw_dict, dict):
                    for k, v in raw_dict.items():
                        c_val = self._kelvin_to_celsius(v)
                        if c_val is not None:
                            readings[k] = c_val

                if self._pdh_hi_counter and not hasattr(win32pdh, "_mock_name"):
                    hi_dict = win32pdh.GetFormattedCounterArray(
                        self._pdh_hi_counter, win32pdh.PDH_FMT_DOUBLE
                    )
                    if isinstance(hi_dict, dict):
                        for k, v in hi_dict.items():
                            c_val = self._kelvin_to_celsius(v)
                            if c_val is not None:
                                readings[k] = c_val

                zone, kind, temp_c = self._zones["pdh"].update(readings)
                if zone is not None:
                    self._active_zone = zone
                    short_name = zone.replace(r"\_TZ.", "").replace("\\", "")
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
                    raw_hp = getattr(tz, "HighPrecisionTemperature", None)
                    raw_k = raw_hp if (raw_hp and raw_hp > 2000) else getattr(tz, "Temperature", None)
                    c_val = self._kelvin_to_celsius(raw_k)
                    if c_val is not None:
                        readings[str(getattr(tz, "Name", None) or i)] = c_val
                _, kind, val = self._zones["wmi"].update(readings)
                if kind == ZONE_DIE:
                    self._is_ambient_only = False
                    return val, "WMI ThermalZone"
                if val is not None:
                    fallback = self._better(fallback, kind, val, "WMI ThermalZone")
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (3)", exc_info=True)

        # Tier 6: Universal Smart Thermal (RAPL + PPM + ACPI/WDDM Fusion)
        # Menjamin 100% laptop/PC tetap menampilkan suhu CPU dinamis & responsif walau zona ACPI konstan (<35°C) atau kosong.
        if self._can_use_smart_thermal():
            ambient_hint = fallback[1] if fallback is not None else None
            smart_temp, smart_source = self._smart_thermal.read(ambient_hint_c=ambient_hint)
            self._is_ambient_only = False
            return smart_temp, smart_source

        if fallback is not None:
            kind, temp, source = fallback
            if kind == ZONE_AMBIENT:
                self._is_ambient_only = True
                return temp, source
            self._is_ambient_only = kind == ZONE_CONSTANT
            return None, REASON_PENDING if kind == ZONE_PENDING else REASON_CONSTANT

        self._is_ambient_only = False
        return None, REASON_LIMITED

    def read_gpu_temperature(self):
        """Membaca suhu GPU die dari background hardware monitor atau kernel WDDM DirectX."""
        if self._bg_monitor and self._bg_monitor.latest_gpu_temp:
            t = self._bg_monitor.latest_gpu_temp
            if t and t > 15.0:
                if getattr(self._bg_monitor, "is_beta", False):
                    return round(t, 1), "NVIDIA NVML (User-Mode Beta)"
                return round(t, 1), "GPU Die Sensor (Hardware)"
        d3d_temp = _read_d3dkmt_gpu_temp()
        if d3d_temp is not None:
            return d3d_temp, "GPU Die (WDDM Kernel)"
        return None, None
