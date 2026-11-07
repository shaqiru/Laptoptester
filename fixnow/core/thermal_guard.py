"""Penjaga suhu untuk uji berbeban penuh (benchmark dan stress test bebas, CPU dan GPU).

Suhu die yang menyentuh 95°C sesaat itu wajar pada CPU modern saat boost, jadi uji tidak dihentikan seketika.
Penjaga membuka jendela 4 detik saat suhu menembus 95°C: uji lanjut bila suhu kembali di bawah 95°C atau
turun dari suhu awal jendela, dan berhenti bila suhu mendatar atau naik. Pada 100°C uji berhenti seketika.
"""
import statistics
from enum import Enum
from typing import List, Optional

WARN_C = 95.0
HARD_LIMIT_C = 100.0
WINDOW_SECONDS = 4.0
MEDIAN_SAMPLES = 3  # median tiga pembacaan terakhir meredam derau sensor sekitar ±1°C


class GuardDecision(Enum):
    CONTINUE = "continue"
    STOP = "stop"


class ThermalGuard:
    """Mesin keadaan penjaga suhu. Satu instans per uji; pemanggil memberi satu pembacaan suhu die per tick.

    `now` adalah detik monotonik apa pun yang dipakai pemanggil; hanya selisihnya yang berarti. Hanya suhu die
    valid yang boleh diberikan: pembacaan ambient tidak boleh menghentikan uji.
    """

    def __init__(self, warn_c: float = WARN_C, hard_limit_c: float = HARD_LIMIT_C, window_s: float = WINDOW_SECONDS):
        self.warn_c = warn_c
        self.hard_limit_c = hard_limit_c
        self.window_s = window_s
        self._window_start: Optional[float] = None
        self._window_temp: float = 0.0
        self._samples: List[float] = []
        self.stop_reason = ""

    @property
    def window_open(self) -> bool:
        return self._window_start is not None

    def feed(self, temp: float, now: float) -> GuardDecision:
        if temp >= self.hard_limit_c:
            self.stop_reason = f"suhu {temp:.1f}°C mencapai batas {self.hard_limit_c:.0f}°C"
            return GuardDecision.STOP

        if temp < self.warn_c:
            self._window_start = None
            self._samples.clear()
            return GuardDecision.CONTINUE

        if self._window_start is None:
            self._window_start = now
            self._window_temp = temp
            self._samples = [temp]
            return GuardDecision.CONTINUE

        self._samples.append(temp)
        if now - self._window_start < self.window_s:
            return GuardDecision.CONTINUE

        representative = statistics.median(self._samples[-MEDIAN_SAMPLES:])
        if representative >= self._window_temp:
            self.stop_reason = (
                f"suhu {representative:.1f}°C tidak turun selama {self.window_s:.0f} detik di atas {self.warn_c:.0f}°C"
            )
            return GuardDecision.STOP

        # Turun tetapi masih di atas batas: jendela baru dari suhu yang lebih rendah, penurunan harus berlanjut.
        self._window_start = now
        self._window_temp = representative
        self._samples = [temp]
        return GuardDecision.CONTINUE
