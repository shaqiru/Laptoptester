"""Telemetri GPU: NVML, PDH, dan identitas adapter. Dipindah apa adanya dari main.py."""
import ctypes
import logging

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


class NvmlReader:
    """
    Direct hardware telemetry reader for NVIDIA discrete GPUs via nvml.dll.
    Retrieves core temperature, graphics clock, and utilization rates.
    """
    def __init__(self):
        self.available = False
        self.handle = None
        self._init_nvml()

    def _init_nvml(self):
        try:
            self.nvml = ctypes.CDLL("nvml.dll")
            if self.nvml.nvmlInit_v2() == 0:
                count = ctypes.c_uint()
                if self.nvml.nvmlDeviceGetCount_v2(ctypes.byref(count)) == 0 and count.value > 0:
                    handle = ctypes.c_void_p()
                    if self.nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) == 0:
                        self.handle = handle
                        self.available = True
        except OSError as e:
            # Tidak ada nvml.dll = bukan GPU NVIDIA; kondisi normal, bukan kegagalan.
            log.info("NVML tidak tersedia: %s", e)
            self.available = False
        except Exception:
            log.warning("NvmlReader._init_nvml gagal", exc_info=True)
            self.available = False

    def get_temperature(self):
        if not self.available or not self.handle:
            return None
        temp = ctypes.c_uint()
        try:
            if self.nvml.nvmlDeviceGetTemperature(self.handle, 0, ctypes.byref(temp)) == 0:
                return float(temp.value)
        except Exception:
            log.warning("NvmlReader.get_temperature gagal", exc_info=True)
        return None

    def get_clock_mhz(self):
        if not self.available or not self.handle:
            return None
        clock = ctypes.c_uint()
        try:
            if self.nvml.nvmlDeviceGetClockInfo(self.handle, 0, ctypes.byref(clock)) == 0:
                return int(clock.value)
        except Exception:
            log.warning("NvmlReader.get_clock_mhz gagal", exc_info=True)
        return None

    def get_gpu_load(self):
        if not self.available or not self.handle:
            return None
        class NvmlUtilization(ctypes.Structure):
            _fields_ = [('gpu', ctypes.c_uint), ('memory', ctypes.c_uint)]
        util = NvmlUtilization()
        try:
            if self.nvml.nvmlDeviceGetUtilizationRates(self.handle, ctypes.byref(util)) == 0:
                return float(util.gpu)
        except Exception:
            log.warning("NvmlReader.get_gpu_load gagal", exc_info=True)
        return None


class GpuMetricsReader:
    """
    Comprehensive GPU Telemetry Engine:
    - Queries GPU 3D utilization and VRAM usage via Windows Performance Data Helper (PDH)
    - Queries GPU controller hardware details and VRAM size from Win32_VideoController
    - Integrates NVIDIA NVML telemetry when discrete NVIDIA GPU is present
    """
    def __init__(self):
        self.nvml = NvmlReader()
        self.pdh_query = None
        self.h_gpu_3d = None
        self.h_vram_sh = None
        self.h_vram_ded = None
        self.gpu_name = "GPU Terdeteksi"
        self.gpu_vram_total_mb = 0
        self.gpu_driver = ""
        self._detect_gpu_info()
        self._init_pdh()

    def _detect_gpu_info(self):
        if wmi:
            try:
                c = wmi_pool.connection()
                controllers = c.Win32_VideoController()
                chosen = None
                for vc in controllers:
                    name = str(getattr(vc, "Name", "")).strip()
                    if any(d in name.upper() for d in ["NVIDIA", "GEFORCE", "RTX", "GTX", "RADEON"]):
                        chosen = vc
                        break
                if not chosen and controllers:
                    chosen = controllers[0]

                if chosen:
                    self.gpu_name = getattr(chosen, "Name", "GPU Adapter")
                    raw_ram = getattr(chosen, "AdapterRAM", 0) or 0
                    self.gpu_vram_total_mb = int(raw_ram) // (1024 * 1024)
                    self.gpu_driver = getattr(chosen, "DriverVersion", "")
            except Exception:
                log.warning("GpuMetricsReader._detect_gpu_info gagal", exc_info=True)

    def _init_pdh(self):
        if not win32pdh:
            return
        try:
            self.pdh_query = win32pdh.OpenQuery()
            try:
                self.h_gpu_3d = add_counter(
                    self.pdh_query, r'\GPU Engine(*_engtype_3D)\Utilization Percentage'
                )
            except Exception:
                log.warning("GpuMetricsReader._init_pdh gagal", exc_info=True)
            try:
                self.h_vram_ded = add_counter(
                    self.pdh_query, r'\GPU Adapter Memory(*)\Dedicated Usage'
                )
            except Exception:
                log.warning("GpuMetricsReader._init_pdh gagal (2)", exc_info=True)
            try:
                self.h_vram_sh = add_counter(
                    self.pdh_query, r'\GPU Adapter Memory(*)\Shared Usage'
                )
            except Exception:
                log.warning("GpuMetricsReader._init_pdh gagal (3)", exc_info=True)
            win32pdh.CollectQueryData(self.pdh_query)
        except Exception:
            log.warning("GpuMetricsReader._init_pdh gagal (4)", exc_info=True)
            self.pdh_query = None

    def read_metrics(self):
        load_3d = None
        if self.nvml.available:
            load_3d = self.nvml.get_gpu_load()

        if load_3d is None and self.pdh_query and self.h_gpu_3d:
            try:
                win32pdh.CollectQueryData(self.pdh_query)
                res = win32pdh.GetFormattedCounterArray(self.h_gpu_3d, win32pdh.PDH_FMT_DOUBLE)
                total = sum(v for v in res.values() if v > 0)
                load_3d = min(100.0, total)
            except Exception:
                log.warning("GpuMetricsReader.read_metrics gagal", exc_info=True)
                load_3d = 0.0

        if load_3d is None:
            load_3d = 0.0

        vram_used_mb = 0.0
        if self.pdh_query:
            try:
                if self.h_vram_ded:
                    res_ded = win32pdh.GetFormattedCounterArray(self.h_vram_ded, win32pdh.PDH_FMT_DOUBLE)
                    vram_used_mb += sum(v for v in res_ded.values()) / (1024 * 1024)
                if self.h_vram_sh:
                    res_sh = win32pdh.GetFormattedCounterArray(self.h_vram_sh, win32pdh.PDH_FMT_DOUBLE)
                    vram_used_mb += sum(v for v in res_sh.values()) / (1024 * 1024)
            except Exception:
                log.warning("GpuMetricsReader.read_metrics gagal (2)", exc_info=True)

        clock_mhz = self.nvml.get_clock_mhz() if self.nvml.available else None
        nvml_temp = self.nvml.get_temperature() if self.nvml.available else None

        return {
            "load_3d": round(load_3d, 1),
            "vram_used_mb": round(vram_used_mb, 1),
            "clock_mhz": clock_mhz,
            "nvml_temp": nvml_temp,
            "gpu_name": self.gpu_name,
            "vram_total_mb": self.gpu_vram_total_mb,
            "driver": self.gpu_driver,
            "is_nvml": self.nvml.available,
        }
