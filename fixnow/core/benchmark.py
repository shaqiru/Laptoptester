"""Hasil benchmark CPU dan GPU: perhitungan skor dari sampel per detik, kondisi uji, dan teks untuk laporan PDF.

Logika murni tanpa Qt: tab memberi satu sampel per detik, modul ini menghitung skor burst (detik 1-10), skor
bertahan (20 detik terakhir), dan penurunan di antara keduanya. Skor hanya sebanding antara dua laporan dari
perangkat yang sama dengan kondisi uji yang sama, sehingga kondisi uji ikut dicatat dan dicetak.
"""
import dataclasses
import html
import logging
import statistics
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

log = logging.getLogger("fixnow.core")

BENCHMARK_SECONDS = 60
LIMITED_SECONDS = 20  # batas waktu bila suhu die tidak terbaca
BURST_SECONDS = 10
SUSTAINED_SECONDS = 20
MIN_BURST_SAMPLES = 5  # kurang dari ini, skor burst ditulis "data tidak cukup"
MIN_SUSTAINED_TOTAL = BURST_SECONDS + SUSTAINED_SECONDS  # jendela bertahan tidak boleh tumpang tindih dengan burst

NOT_TESTED = "Belum diuji"
NOT_AVAILABLE = "Tidak tersedia"
INSUFFICIENT = "data tidak cukup"
UNREADABLE = "tidak terbaca"


class Status(str, Enum):
    COMPLETED = "completed"
    THERMAL_STOP = "thermal_stop"
    LIMITED = "limited"
    MANUAL_STOP = "manual_stop"
    FAILED = "failed"


STATUS_LABEL = {
    Status.COMPLETED: "Selesai",
    Status.THERMAL_STOP: "Dihentikan karena suhu",
    Status.LIMITED: "Dibatasi (suhu tidak terpantau)",
    Status.MANUAL_STOP: "Dihentikan manual",
    Status.FAILED: "Gagal",
}


@dataclass(frozen=True)
class Sample:
    """Satu detik pengukuran: unit kerja per detik, suhu die (°C), dan klok (GHz untuk CPU, MHz untuk GPU)."""
    rate: float
    temp: Optional[float] = None
    clock: Optional[float] = None


@dataclass(frozen=True)
class RunConditions:
    duration_s: int = 0
    threads: int = 0
    power: str = "tidak diketahui"  # charger, baterai, desktop, tidak diketahui
    monitoring: str = "penuh"  # penuh, tidak terpantau
    gpu_tier: str = ""  # full, light, atau kosong untuk CPU
    renderer: str = ""
    mode: str = ""  # CPU: proses, thread (mode terbatas)


@dataclass(frozen=True)
class BenchmarkResult:
    kind: str  # cpu, gpu
    status: Status
    conditions: RunConditions
    burst: Optional[float] = None
    sustained: Optional[float] = None
    drop_pct: Optional[float] = None
    peak_temp: Optional[float] = None
    avg_clock: Optional[float] = None
    stop_detail: str = ""
    samples: List[Sample] = field(default_factory=list, compare=False, repr=False)


def _mean(values):
    return statistics.fmean(values) if values else None


def compute_result(kind: str, samples: List[Sample], conditions: RunConditions, status: Status,
                   stop_detail: str = "") -> BenchmarkResult:
    """Skor dari sampel per detik. Detik 0 dibuang (pemanasan); bagian yang datanya kurang menjadi None."""
    measured = list(samples[1:])
    burst_window = measured[:BURST_SECONDS]
    burst = _mean([s.rate for s in burst_window]) if len(burst_window) >= MIN_BURST_SAMPLES else None

    sustained = None
    if len(measured) >= MIN_SUSTAINED_TOTAL:
        sustained = _mean([s.rate for s in measured[-SUSTAINED_SECONDS:]])

    drop_pct = None
    if burst and sustained is not None:
        drop_pct = max(0.0, (burst - sustained) / burst * 100.0)

    temps = [s.temp for s in samples if s.temp is not None]
    clocks = [s.clock for s in samples if s.clock is not None]
    if not conditions.duration_s and samples:
        conditions = dataclasses.replace(conditions, duration_s=len(samples))
    return BenchmarkResult(
        kind=kind, status=status, conditions=conditions, burst=burst, sustained=sustained, drop_pct=drop_pct,
        peak_temp=max(temps) if temps else None, avg_clock=_mean(clocks), stop_detail=stop_detail,
        samples=list(samples),
    )


def read_power_state() -> str:
    """Status daya perangkat: charger, baterai, desktop (tanpa baterai), atau tidak diketahui."""
    try:
        import psutil
        battery = psutil.sensors_battery()
    except Exception:  # noqa: BLE001 - psutil tidak ada atau gagal; kondisi uji cukup ditulis tidak diketahui
        log.debug("read_power_state gagal", exc_info=True)
        return "tidak diketahui"
    if battery is None:
        return "desktop"
    if battery.power_plugged is None:
        return "tidak diketahui"
    return "charger" if battery.power_plugged else "baterai"


def _fmt_score(value: Optional[float]) -> str:
    return INSUFFICIENT if value is None else f"{value:,.0f} poin"


def _fmt_optional(value: Optional[float], unit: str, digits: int = 1) -> str:
    return UNREADABLE if value is None else f"{value:.{digits}f} {unit}"


def log_unmonitored(kind: str, model: str, sensor: str, admin: bool) -> None:
    """Catat perangkat yang suhu die-nya tidak terbaca supaya dapat ditindaklanjuti (model, sensor yang gagal, admin)."""
    log.warning("Benchmark %s dibatasi tanpa suhu die: model=%r sensor=%r admin=%s", kind.upper(), model, sensor, admin)


def conditions_text(result: BenchmarkResult) -> str:
    c = result.conditions
    parts = [f"{c.duration_s} dtk"]
    if c.threads:
        parts.append(f"{c.threads} thread")
    if c.mode == "thread":
        parts.append("mode terbatas (thread)")
    if c.gpu_tier:
        parts.append("shader penuh" if c.gpu_tier == "full" else "shader ringan")
    parts.append({"charger": "charger terpasang", "baterai": "baterai", "desktop": "desktop"}.get(c.power, "daya tidak diketahui"))
    parts.append("suhu terpantau" if c.monitoring == "penuh" else "suhu tidak terpantau")
    if c.renderer:
        parts.append(c.renderer)
    return ", ".join(parts)


def report_html(result: Optional[BenchmarkResult], unavailable_reason: str = "") -> str:
    """Isi sel keterangan benchmark di PDF. `result=None` berarti belum diuji; tidak pernah mencetak angka tebakan."""
    if result is None:
        if unavailable_reason:
            return f"<span style='font-weight:600'>{NOT_AVAILABLE}</span><br>&bull; {html.escape(unavailable_reason)}"
        return f"<span style='font-weight:600'>{NOT_TESTED}</span>"

    clock_unit = "GHz" if result.kind == "cpu" else "MHz"
    clock_digits = 2 if result.kind == "cpu" else 0
    drop = INSUFFICIENT if result.drop_pct is None else f"{result.drop_pct:.1f}%"
    conditions = html.escape(conditions_text(result))
    if result.status in (Status.LIMITED, Status.THERMAL_STOP, Status.MANUAL_STOP, Status.FAILED):
        conditions += " (skor tidak sebanding dengan uji penuh 60 detik)"
    lines = [
        f"<b>{html.escape(STATUS_LABEL[result.status])}</b>"
        + (f" &mdash; {html.escape(result.stop_detail)}" if result.stop_detail else ""),
        f"&bull; Skor awal (burst): <b>{_fmt_score(result.burst)}</b> | Skor bertahan: <b>{_fmt_score(result.sustained)}</b>"
        f" | Penurunan: {drop}",
        f"&bull; Suhu puncak: {_fmt_optional(result.peak_temp, '&deg;C')} | Klok rata-rata: "
        f"{_fmt_optional(result.avg_clock, clock_unit, clock_digits)}",
        f"&bull; Kondisi uji: {conditions}",
    ]
    return "<br>".join(lines)


NO_SCORE = "Belum ada skor"
NO_VALUE = "-"
NOT_COMPARABLE = "Tidak sebanding dengan uji penuh 60 detik"


@dataclass(frozen=True)
class ScoreCardView:
    """Isi kartu skor di layar. Teks sudah jadi; widget hanya menggambarnya."""
    burst: str
    sustained: str
    drop: str
    status_line: str
    reason: str  # kosong bila ada minimal satu skor
    not_comparable: bool
    details: List[tuple] = field(default_factory=list)  # pasangan (label, nilai)

    @property
    def has_score(self) -> bool:
        return not self.reason


def _card_score(value: Optional[float]) -> str:
    return NO_VALUE if value is None else f"{value:,.0f} poin"


def _status_line(result: BenchmarkResult) -> str:
    seconds = result.conditions.duration_s
    if result.status == Status.COMPLETED:
        return f"Selesai {seconds} dtk"
    if result.status == Status.LIMITED:
        return f"Dibatasi {seconds} dtk"
    if result.status == Status.THERMAL_STOP:
        return f"Dihentikan karena suhu di detik {seconds}"
    if result.status == Status.MANUAL_STOP:
        return f"Dihentikan di detik {seconds}"
    return STATUS_LABEL[result.status]


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


def score_card(result: BenchmarkResult) -> ScoreCardView:
    """Model kartu skor dari hasil benchmark. Aturan mengikuti nilai None, bukan status: "Belum ada skor" hanya
    bila burst dan bertahan sama-sama None, dan kolom yang kosong ditulis "-"."""
    has_score = result.burst is not None or result.sustained is not None
    status_line = _status_line(result)
    reason = ""
    if not has_score:
        if result.status == Status.MANUAL_STOP or not result.stop_detail:
            reason = status_line
        else:
            reason = _sentence(result.stop_detail)
    clock_unit = "GHz" if result.kind == "cpu" else "MHz"
    clock_digits = 2 if result.kind == "cpu" else 0
    return ScoreCardView(
        burst=_card_score(result.burst),
        sustained=_card_score(result.sustained),
        drop=NO_VALUE if result.drop_pct is None else f"{result.drop_pct:.1f}%",
        status_line=status_line,
        reason=reason,
        not_comparable=has_score and result.status != Status.COMPLETED,
        details=[
            ("Suhu puncak", _fmt_optional(result.peak_temp, "°C")),
            ("Klok rata-rata", _fmt_optional(result.avg_clock, clock_unit, clock_digits)),
            ("Kondisi uji", conditions_text(result)),
        ],
    )


class BenchmarkSession:
    """Satu pengujian benchmark yang berjalan: menerima sampel per detik, menjaga suhu, dan menghasilkan hasil akhir.

    Tab memanggil `feed` sekali per detik. `limited=True` berarti suhu die tidak terbaca saat uji dimulai: uji
    dibatasi 20 detik. Bila suhu die hilang di tengah uji, uji berhenti setelah 20 detik berturut-turut tanpa
    pemantauan, sehingga tidak pernah ada lebih dari 20 detik beban penuh tanpa pengaman.
    """

    def __init__(self, kind: str, conditions: RunConditions, limited: bool = False, guard=None):
        from fixnow.core.thermal_guard import ThermalGuard
        self.kind = kind
        self.limited = limited
        self.guard = guard or ThermalGuard()
        self.duration_s = LIMITED_SECONDS if limited else BENCHMARK_SECONDS
        self._conditions = conditions
        self._samples: List[Sample] = []
        self._unmonitored_streak = 0
        self._ever_unmonitored = limited
        self.result: Optional[BenchmarkResult] = None

    @property
    def elapsed(self) -> int:
        return len(self._samples)

    @property
    def finished(self) -> bool:
        return self.result is not None

    def _finish(self, status: Status, detail: str = "") -> BenchmarkResult:
        monitoring = "tidak terpantau" if self._ever_unmonitored else "penuh"
        cond = dataclasses.replace(self._conditions, duration_s=len(self._samples), monitoring=monitoring)
        self.result = compute_result(self.kind, self._samples, cond, status, detail)
        return self.result

    def feed(self, rate: float, temp: Optional[float], clock: Optional[float], now: float,
             temp_is_die: bool) -> Optional[BenchmarkResult]:
        """Tambahkan sampel satu detik. Mengembalikan hasil akhir bila uji berakhir pada sampel ini, selain itu None."""
        if self.result is not None:
            return self.result
        from fixnow.core.thermal_guard import GuardDecision
        die_temp = temp if (temp_is_die and temp is not None) else None
        self._samples.append(Sample(rate, die_temp, clock))

        if die_temp is not None:
            self._unmonitored_streak = 0
            if self.guard.feed(die_temp, now) == GuardDecision.STOP:
                return self._finish(Status.THERMAL_STOP, f"dihentikan di detik {len(self._samples)} karena suhu ({self.guard.stop_reason})")
        else:
            self._unmonitored_streak += 1
            self._ever_unmonitored = True
            if self._unmonitored_streak >= LIMITED_SECONDS:
                return self._finish(Status.LIMITED, f"dibatasi {len(self._samples)} detik: suhu die tidak terbaca")

        if len(self._samples) >= self.duration_s:
            return self._finish(Status.LIMITED if self.limited else Status.COMPLETED,
                                "dibatasi 20 detik: suhu die tidak terbaca" if self.limited else "")
        return None

    def update_conditions(self, **changes) -> None:
        """Perbarui kondisi uji yang baru diketahui setelah mulai (mis. mode pekerja beralih ke thread)."""
        self._conditions = dataclasses.replace(self._conditions, **changes)

    def abort(self) -> BenchmarkResult:
        """Dihentikan teknisi (tombol Hentikan, pindah tab, atau aplikasi ditutup)."""
        if self.result is not None:
            return self.result
        return self._finish(Status.MANUAL_STOP, f"dihentikan manual di detik {len(self._samples)}")

    def fail(self, reason: str) -> BenchmarkResult:
        if self.result is not None:
            return self.result
        return self._finish(Status.FAILED, reason)
