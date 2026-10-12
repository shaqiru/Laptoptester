"""Logging aplikasi: berkas berotasi, deduplikasi pesan berulang, dan penangkap exception tak tertangani."""
import logging
import logging.handlers
import os
import sys
import threading
import time
import traceback

from PySide6.QtCore import QObject, Signal

from fixnow.core.paths import logs_dir

LOGGER_NAME = "fixnow"
LOG_FILENAME = "fixnow.log"
MAX_BYTES = 2 * 1024 * 1024
BACKUP_COUNT = 4  # 1 berkas aktif + 4 cadangan x 2 MB = 10 MB, batas total di spec
DEDUP_WINDOW_S = 600.0
FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"

# Pesan untuk pengguna; detail teknis hanya di log.
USER_MESSAGE = "Terjadi kesalahan tak terduga. Detail tersimpan di log (Tentang FixNow > Buka Folder Log)."


class DedupFilter(logging.Filter):
    """Meloloskan WARNING ke atas yang sama persis hanya sekali per jendela waktu.

    Loop sensor berjalan tiap detik; tanpa ini satu driver yang hilang membanjiri log.
    Pesan di bawah WARNING tidak disentuh. Kunci memakai logger, level, dan template pesan,
    sehingga argumen yang berubah (mis. nilai suhu) tetap dihitung sebagai pesan yang sama.
    """

    def __init__(self, window_s: float = DEDUP_WINDOW_S, clock=time.monotonic):
        super().__init__()
        self.window_s = window_s
        self._clock = clock
        self._last = {}
        self._lock = threading.Lock()

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno < logging.WARNING:
            return True
        key = (record.name, record.levelno, str(record.msg))
        now = self._clock()
        with self._lock:
            last = self._last.get(key)
            if last is not None and now - last < self.window_s:
                return False
            self._last[key] = now
        return True


def setup_logging(log_dir: str = None, level: int = logging.INFO) -> str:
    """Pasang handler berkas berotasi pada logger `fixnow`. Aman dipanggil berulang. Mengembalikan path berkas log."""
    log_dir = log_dir or logs_dir()
    os.makedirs(log_dir, exist_ok=True)
    path = os.path.join(log_dir, LOG_FILENAME)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    for h in logger.handlers:
        if getattr(h, "_fixnow_file", False) and h.baseFilename == os.path.abspath(path):
            return path
    handler = logging.handlers.RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    handler._fixnow_file = True
    handler.setFormatter(logging.Formatter(FORMAT))
    handler.addFilter(DedupFilter())
    logger.addHandler(handler)
    return path


def shutdown_logging() -> None:
    """Tutup dan lepas handler berkas (dipakai uji agar berkas log bisa dihapus)."""
    logger = logging.getLogger(LOGGER_NAME)
    for h in list(logger.handlers):
        if getattr(h, "_fixnow_file", False):
            logger.removeHandler(h)
            h.close()


class ErrorReporter(QObject):
    """Jembatan ke thread GUI: exception dari thread mana pun dipancarkan lewat sinyal (antrean otomatis)."""

    message = Signal(str)


_installed = None


def install_excepthooks(reporter: ErrorReporter = None) -> None:
    """Catat exception tak tertangani di thread utama dan thread Python ke log, lalu beri tahu GUI.

    Aplikasi tidak ditutup. Hook lama dipulihkan oleh `uninstall_excepthooks`.
    """
    global _installed
    if _installed is not None:
        uninstall_excepthooks()
    log = logging.getLogger(LOGGER_NAME + ".unhandled")
    prev_sys, prev_thread = sys.excepthook, threading.excepthook

    def _handle(exc_type, exc, tb, where):
        if issubclass(exc_type, KeyboardInterrupt):
            return
        log.error("Exception tak tertangani di %s", where, exc_info=(exc_type, exc, tb))
        if reporter is not None:
            try:
                reporter.message.emit(USER_MESSAGE)
            except Exception:  # noqa: BLE001 - pelapor tidak boleh menimbulkan exception baru di dalam hook
                log.debug("Gagal memancarkan pesan ke GUI:\n%s", traceback.format_exc())

    def _sys_hook(exc_type, exc, tb):
        _handle(exc_type, exc, tb, "thread utama/Qt")

    def _thread_hook(args):
        _handle(args.exc_type, args.exc_value, args.exc_traceback, f"thread {getattr(args.thread, 'name', '?')}")

    sys.excepthook = _sys_hook
    threading.excepthook = _thread_hook
    _installed = (prev_sys, prev_thread, _sys_hook, _thread_hook)


def uninstall_excepthooks() -> None:
    global _installed
    if _installed is None:
        return
    prev_sys, prev_thread, sys_hook, thread_hook = _installed
    if sys.excepthook is sys_hook:
        sys.excepthook = prev_sys
    if threading.excepthook is thread_hook:
        threading.excepthook = prev_thread
    _installed = None
