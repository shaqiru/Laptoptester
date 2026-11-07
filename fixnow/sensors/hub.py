"""SensorHub: satu thread pemilik semua sensor lambat; antarmuka hanya membaca snapshot terakhir.

Semua query WMI/COM/PDH berjalan di thread hub. Thread GUI memanggil `snapshot()` yang hanya
menyalin nilai terakhir (tanpa I/O), sehingga satu sensor yang macet tidak dapat membekukan layar:
nilai terakhir tetap tampil dan sensor ditandai tertunda (`stale`).
"""
import atexit
import logging
import os
import threading
import time
from dataclasses import dataclass, field, fields
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Mapping, Optional

from PySide6.QtCore import QObject, Signal

from fixnow.core import gc_guard
from fixnow.sensors import wmi_pool
from fixnow.sensors.battery import BatteryData, read_battery_wmi

log = logging.getLogger("fixnow.sensors")

THERMAL = "thermal"
CPU_FREQ = "cpu_freq"
GPU = "gpu"
BATTERY = "battery"
DEVICE = "device"

STALE_AFTER_S = 5.0
HOLD_LAST_GOOD_S = 5.0  # lama suhu die valid terakhir dipertahankan bila pembacaan berikutnya kosong
ENV_DISABLE_BG_MONITOR = "FIXNOW_DISABLE_BG_MONITOR"

_EMPTY: Mapping = MappingProxyType({})


@dataclass(frozen=True)
class SensorSnapshot:
    """Nilai sensor pada satu saat. Tidak berubah setelah dibuat."""

    cpu_temp: Optional[float] = None
    cpu_temp_source: str = "Menghubungkan sensor temperatur..."
    is_ambient_only: bool = False
    gpu_temp: Optional[float] = None
    gpu_temp_source: Optional[str] = None
    cpu_ghz: Optional[float] = None
    cpu_base_mhz: float = 2000.0
    gpu: Mapping[str, Any] = _EMPTY
    battery: Optional[BatteryData] = None
    device_specs: Optional[Mapping[str, Any]] = None
    pnp_health: Optional[Mapping[str, Any]] = None
    stale: FrozenSet[str] = field(default_factory=frozenset)
    ready: FrozenSet[str] = field(default_factory=frozenset)

    def is_stale(self, sensor: str) -> bool:
        return sensor in self.stale

    def cpu_temp_label(self) -> str:
        """Nama sumber suhu CPU untuk ditampilkan; sama di semua modul. Diberi penanda bila data tertunda."""
        if self.is_stale(THERMAL):
            return f"{self.cpu_temp_source} - data tertunda"
        return self.cpu_temp_source


_FIELD_NAMES = {f.name for f in fields(SensorSnapshot)} - {"stale", "ready"}


class Source:
    """Satu jenis sensor: dibuat di thread hub (`setup`), dibaca berkala (`read`), ditutup (`close`)."""

    name = ""
    interval = 1.0
    # True untuk sumber yang lambat (detik) dan jarang: dijalankan di thread sendiri agar tidak menahan sensor 1 detik.
    own_thread = False

    def setup(self) -> None:  # pragma: no cover - default kosong
        pass

    def read(self) -> Dict[str, Any]:
        raise NotImplementedError

    def close(self) -> None:  # pragma: no cover - default kosong
        pass


class ThermalSource(Source):
    """Suhu CPU/GPU dari `RobustThermalReader`; sumber tier 1 (DTS) adalah monitor latar LibreHardwareMonitor."""

    name = THERMAL
    interval = 1.0

    def __init__(self, use_bg_monitor: bool = True, clock=time.monotonic):
        self._use_bg_monitor = use_bg_monitor
        self._clock = clock
        self._reader = None
        self._monitor = None
        self._last_good = None  # (suhu, sumber, waktu) pembacaan suhu die valid terakhir

    def setup(self) -> None:
        from fixnow.sensors.thermal import BackgroundHardwareMonitor, RobustThermalReader

        self._reader = RobustThermalReader()
        if not self._use_bg_monitor:
            return
        try:
            from experimental_thermal import UserModeThermalEngine, is_beta_thermal_enabled

            monitor = UserModeThermalEngine() if is_beta_thermal_enabled() else BackgroundHardwareMonitor()
        except Exception:
            log.warning("ThermalSource.setup: monitor beta tidak tersedia, memakai LibreHardwareMonitor", exc_info=True)
            monitor = BackgroundHardwareMonitor()
        monitor.start()
        self._reader.set_bg_monitor(monitor)
        self._monitor = monitor

    def read(self) -> Dict[str, Any]:
        temp, source = self._reader.read_temperature()
        ambient = self._reader.is_ambient_only
        now = self._clock()
        if temp is not None and not ambient:
            self._last_good = (temp, source, now)
        elif temp is None and self._last_good is not None:
            # Satu pembacaan kosong tidak boleh membuat indikator hilang; tahan nilai valid terakhir sebentar.
            held_temp, held_source, taken_at = self._last_good
            if now - taken_at <= HOLD_LAST_GOOD_S:
                temp, source, ambient = held_temp, f"{held_source} - data tertunda", False
            else:
                self._last_good = None
        gpu_temp, gpu_source = self._reader.read_gpu_temperature()
        return {
            "cpu_temp": temp,
            "cpu_temp_source": source,
            "is_ambient_only": ambient,
            "gpu_temp": gpu_temp,
            "gpu_temp_source": gpu_source,
        }

    def close(self) -> None:
        if self._monitor is not None:
            self._monitor.stop()
            self._monitor = None


class CpuFreqSource(Source):
    name = CPU_FREQ
    interval = 1.0

    def __init__(self):
        self._reader = None

    def setup(self) -> None:
        from fixnow.sensors.cpu_freq import DynamicCpuFrequencyReader

        self._reader = DynamicCpuFrequencyReader()

    def read(self) -> Dict[str, Any]:
        return {"cpu_ghz": self._reader.get_current_ghz(), "cpu_base_mhz": self._reader.base_mhz}

    def close(self) -> None:
        if self._reader is not None:
            self._reader.close()
            self._reader = None


class GpuSource(Source):
    name = GPU
    interval = 1.0

    def __init__(self):
        self._reader = None

    def setup(self) -> None:
        from fixnow.sensors.gpu import GpuMetricsReader

        self._reader = GpuMetricsReader()

    def read(self) -> Dict[str, Any]:
        return {"gpu": MappingProxyType(dict(self._reader.read_metrics()))}


class BatterySource(Source):
    name = BATTERY
    interval = 10.0

    def read(self) -> Dict[str, Any]:
        return {"battery": read_battery_wmi()}


class DeviceInfoSource(Source):
    """Identitas perangkat dan status PnP (WMI). Jarang berubah, jadi dibaca saat mulai lalu tiap 5 menit."""

    name = DEVICE
    interval = 300.0
    own_thread = True  # enumerasi PnP lewat WMI memakan sekitar 9 detik

    def read(self) -> Dict[str, Any]:
        import report_generator

        return {
            "device_specs": MappingProxyType(report_generator.collect_system_specs()),
            "pnp_health": MappingProxyType(report_generator.scan_device_manager_health()),
        }


def default_sources(use_bg_monitor: bool = True):
    return [ThermalSource(use_bg_monitor), CpuFreqSource(), GpuSource(), BatterySource(), DeviceInfoSource()]


class SensorHub(QObject):
    """Pemilik tunggal pembaca sensor. Buat satu per proses (lihat `default_hub`)."""

    snapshot_ready = Signal(object)

    def __init__(self, sources=None, stale_after: float = STALE_AFTER_S, clock=time.monotonic, parent=None):
        super().__init__(parent)
        self._sources = list(sources) if sources is not None else default_sources()
        self._stale_after = stale_after
        self._clock = clock
        self._stop = threading.Event()
        self._cond = threading.Condition()
        self._thread: Optional[threading.Thread] = None
        self._extra_threads: list = []
        self._values: Dict[str, Any] = {}
        self._last_ok: Dict[str, float] = {}
        self._ready = set()
        self._disabled = set()
        self._stale_logged = set()
        self._started_at = 0.0

    # --- siklus hidup -------------------------------------------------------------------
    def start(self) -> None:
        if self._thread is not None:
            return
        # Thread hub banyak mengalokasi objek; cegah ia membongkar objek Qt milik thread GUI lewat GC siklik.
        gc_guard.install()
        self._started_at = self._clock()
        self._stop.clear()
        main_group = [src for src in self._sources if not src.own_thread]
        self._thread = threading.Thread(target=self._run, args=(main_group, True), name="SensorHub", daemon=True)
        self._extra_threads = [
            threading.Thread(target=self._run, args=([src], False), name=f"SensorHub-{src.name}", daemon=True)
            for src in self._sources if src.own_thread
        ]
        self._thread.start()
        for t in self._extra_threads:
            t.start()

    def stop(self, timeout: float = 3.0, slow_timeout: float = 0.3) -> None:
        """Hentikan hub. Loop sensor ditunggu hingga `timeout`; sumber lambat (thread sendiri) hanya `slow_timeout`.

        Pembacaan lambat seperti enumerasi PnP (sekitar 9 detik) tidak dapat dibatalkan; thread-nya daemon,
        jadi dilepas saja saat aplikasi keluar agar penutupan tidak menunggu query itu selesai.
        """
        self._stop.set()
        deadline = time.monotonic() + timeout
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(max(0.0, deadline - time.monotonic()))
            if self._thread.is_alive():
                log.warning("%s tidak berhenti dalam %.1f detik (query sensor macet)", self._thread.name, timeout)
        for thread in self._extra_threads:
            if thread is not threading.current_thread():
                thread.join(slow_timeout)
                if thread.is_alive():
                    log.info("%s dilepas saat keluar: pembacaan lambat masih berjalan", thread.name)
        self._thread = None
        self._extra_threads = []

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # --- pembacaan dari thread GUI --------------------------------------------------------
    def snapshot(self) -> SensorSnapshot:
        """Nilai terakhir. Tidak melakukan I/O; aman dipanggil dari thread GUI."""
        now = self._clock()
        with self._cond:
            values = dict(self._values)
            last_ok = dict(self._last_ok)
            ready = frozenset(self._ready)
            sources = [(s.name, s.interval) for s in self._sources if s.name not in self._disabled]
        stale = set()
        for name, interval in sources:
            # Tertunda = melewati jadwalnya sendiri lebih dari `stale_after`; sensor 10 s tidak tertunda pada detik ke-6.
            ref = last_ok.get(name, self._started_at)
            if self._thread is not None and now - ref > interval + self._stale_after:
                stale.add(name)
        self._log_stale_transitions(stale)
        return SensorSnapshot(stale=frozenset(stale), ready=ready, **values)

    def wait_for(self, sensor: str, timeout: float = 5.0) -> bool:
        """Tunggu pembacaan pertama sensor (untuk uji dan skrip; jangan dipanggil dari alur GUI)."""
        end = time.monotonic() + timeout
        with self._cond:
            while sensor not in self._ready:
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return False
                self._cond.wait(remaining)
        return True

    # --- thread hub -----------------------------------------------------------------------
    def _run(self, sources, emit: bool = True) -> None:
        """Loop satu thread hub untuk sekelompok sumber (COM diinisialisasi di thread ini)."""
        try:
            wmi_pool.ensure_com()
        except Exception:
            log.warning("SensorHub: CoInitialize gagal", exc_info=True)
        active = []
        for src in sources:
            try:
                src.setup()
                active.append(src)
            except Exception:
                log.warning("Sensor %s tidak dapat dimulai", src.name, exc_info=True)
                with self._cond:
                    self._disabled.add(src.name)
        due = {s.name: 0.0 for s in active}
        try:
            while not self._stop.is_set():
                now = self._clock()
                for src in active:
                    if now < due[src.name]:
                        continue
                    self._read_one(src)
                    due[src.name] = self._clock() + src.interval
                if emit:
                    self.snapshot_ready.emit(self.snapshot())
                wait = max(0.02, min(due.values()) - self._clock()) if due else 0.5
                self._stop.wait(min(wait, 0.25))
        finally:
            for src in active:
                try:
                    src.close()
                except Exception:
                    log.warning("Sensor %s gagal ditutup", src.name, exc_info=True)
            wmi_pool.release()

    def _read_one(self, src: Source) -> None:
        try:
            data = src.read()
        except Exception:
            log.warning("Pembacaan sensor %s gagal", src.name, exc_info=True)
            return
        unknown = set(data) - _FIELD_NAMES
        if unknown:
            log.error("Sensor %s menghasilkan field tak dikenal: %s", src.name, sorted(unknown))
            data = {k: v for k, v in data.items() if k in _FIELD_NAMES}
        with self._cond:
            self._values.update(data)
            self._last_ok[src.name] = self._clock()
            self._ready.add(src.name)
            self._cond.notify_all()

    def _log_stale_transitions(self, stale) -> None:
        with self._cond:
            newly = stale - self._stale_logged
            self._stale_logged = set(stale)
        for name in newly:
            log.warning("Sensor %s tertunda lebih dari %.0f detik; nilai terakhir dipertahankan", name, self._stale_after)


_default: Optional[SensorHub] = None
_default_lock = threading.Lock()


def default_hub() -> SensorHub:
    """Hub tunggal proses; dibuat dan dijalankan pada pemakaian pertama."""
    global _default
    with _default_lock:
        if _default is None:
            hub = SensorHub(sources=default_sources(use_bg_monitor=os.environ.get(ENV_DISABLE_BG_MONITOR) != "1"))
            hub.start()
            atexit.register(hub.stop)
            _default = hub
        elif not _default.running:
            # Jendela sebelumnya menghentikan hub saat ditutup; jendela/tab berikutnya menghidupkannya lagi.
            _default.start()
        return _default


def shutdown_default_hub() -> None:
    global _default
    with _default_lock:
        hub, _default = _default, None
    if hub is not None:
        hub.stop()
