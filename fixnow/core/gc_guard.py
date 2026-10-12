"""Pengumpulan sampah siklik hanya di thread GUI.

Pengumpul sampah siklik Python berjalan di thread mana pun yang melewati ambang alokasinya. Thread
SensorHub banyak mengalokasi objek (enumerasi WMI), sehingga ia dapat menjalankan GC dan membongkar
widget atau objek Qt milik thread GUI dari thread hub. Pembongkaran QObject di luar thread pemiliknya
bertabrakan dengan loop event (use-after-free, `access violation` di Qt6Core).

Solusinya: GC otomatis dimatikan dan dijalankan oleh `QTimer` di thread GUI. Objek yang mati lewat
penghitung referensi tetap dibebaskan seketika oleh thread yang melepasnya, tetapi siklus hanya
dibongkar di thread GUI.
"""
import atexit
import gc
import logging

from PySide6.QtCore import QCoreApplication, QThread, QTimer

log = logging.getLogger("fixnow.core")

INTERVAL_MS = 1000
FULL_COLLECT_EVERY = 30  # tick; tick lainnya hanya generasi muda

_timer = None
_ticks = 0
_was_enabled = True
_atexit_registered = False


def _collect() -> None:
    global _ticks
    _ticks += 1
    gc.collect(2 if _ticks % FULL_COLLECT_EVERY == 0 else 1)


def _at_exit() -> None:
    """Bongkar semua siklus selagi Qt masih hidup.

    Dengan GC otomatis mati, sampah siklik berisi widget menumpuk. Bila dibiarkan, finalisasi interpreter
    membongkarnya setelah QApplication hancur dan proses crash saat keluar.
    """
    uninstall()
    gc.collect()


def install(interval_ms: int = INTERVAL_MS) -> bool:
    """Matikan GC otomatis dan jadwalkan pengumpulan di thread GUI. Idempoten. False bila belum ada QCoreApplication."""
    global _timer, _was_enabled, _atexit_registered
    if _timer is not None:
        return True
    app = QCoreApplication.instance()
    if app is None:
        log.debug("gc_guard: belum ada QCoreApplication, GC otomatis tetap menyala")
        return False
    if QThread.currentThread() is not app.thread():
        log.warning("gc_guard.install dipanggil bukan dari thread GUI; GC otomatis tetap menyala")
        return False
    _was_enabled = gc.isenabled()
    gc.disable()
    timer = QTimer(app)
    timer.setInterval(interval_ms)
    timer.timeout.connect(_collect)
    timer.start()
    _timer = timer
    if not _atexit_registered:
        atexit.register(_at_exit)
        _atexit_registered = True
    return True


def uninstall() -> None:
    """Kembalikan GC otomatis (untuk uji)."""
    global _timer
    if _timer is None:
        return
    _timer.stop()
    _timer.deleteLater()
    _timer = None
    if _was_enabled:
        gc.enable()


def installed() -> bool:
    return _timer is not None
