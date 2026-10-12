import logging
import os
import sys
import tempfile
import threading
import time
import unittest

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication

from fixnow.core import logging_setup as ls
from fixnow.core import paths


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _record(msg, level=logging.WARNING, name="fixnow.sensors"):
    return logging.LogRecord(name, level, __file__, 1, msg, None, None)


def _file_handlers():
    return [h for h in logging.getLogger("fixnow").handlers if getattr(h, "_fixnow_file", False)]


class TestDedup(unittest.TestCase):
    def test_identical_warning_logged_once_in_window(self):
        clock = _Clock()
        f = ls.DedupFilter(window_s=600, clock=clock)
        results = []
        for _ in range(60):  # satu pesan per detik selama satu menit
            results.append(f.filter(_record("Tier 1 gagal: driver tidak tersedia")))
            clock.t += 1
        self.assertEqual(results.count(True), 1)

    def test_logged_again_after_window(self):
        clock = _Clock()
        f = ls.DedupFilter(window_s=600, clock=clock)
        self.assertTrue(f.filter(_record("x")))
        clock.t += 601
        self.assertTrue(f.filter(_record("x")))

    def test_different_messages_and_info_are_not_suppressed(self):
        f = ls.DedupFilter(window_s=600, clock=_Clock())
        self.assertTrue(f.filter(_record("a")))
        self.assertTrue(f.filter(_record("b")))
        self.assertTrue(f.filter(_record("a", level=logging.INFO)))
        self.assertTrue(f.filter(_record("a", level=logging.INFO)))


class TestFileHandler(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        ls.shutdown_logging()
        self.tmp.cleanup()

    def test_rotation_limits_total_size_to_10mb(self):
        path = ls.setup_logging(self.tmp.name)
        handler = _file_handlers()[0]
        self.assertEqual(handler.maxBytes, 2 * 1024 * 1024)
        self.assertLessEqual((handler.backupCount + 1) * handler.maxBytes, 10 * 1024 * 1024)
        self.assertTrue(path.startswith(self.tmp.name))

    def test_setup_is_idempotent_and_writes(self):
        ls.setup_logging(self.tmp.name)
        ls.setup_logging(self.tmp.name)
        handlers = _file_handlers()
        self.assertEqual(len(handlers), 1)
        logging.getLogger("fixnow.test").warning("halo log")
        handlers[0].flush()
        with open(os.path.join(self.tmp.name, ls.LOG_FILENAME), encoding="utf-8") as f:
            self.assertIn("halo log", f.read())

    def test_data_dir_override(self):
        os.environ[paths.ENV_OVERRIDE] = os.path.join(self.tmp.name, "data")
        try:
            self.assertTrue(paths.logs_dir().endswith(os.path.join("data", "logs")))
            self.assertTrue(os.path.isdir(paths.logs_dir()))
        finally:
            del os.environ[paths.ENV_OVERRIDE]


class _BoomThread(QThread):
    def run(self):
        raise RuntimeError("boom-qthread")


class TestExcepthooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log_path = ls.setup_logging(self.tmp.name)
        self.reporter = ls.ErrorReporter()
        self.messages = []
        self.reporter.message.connect(self.messages.append)
        self.orig_sys, self.orig_thread = sys.excepthook, threading.excepthook
        ls.install_excepthooks(self.reporter)

    def tearDown(self):
        ls.uninstall_excepthooks()
        ls.shutdown_logging()
        self.tmp.cleanup()

    def _log_text(self):
        for h in _file_handlers():
            h.flush()
        with open(self.log_path, encoding="utf-8") as f:
            return f.read()

    def _pump_until(self, cond, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end and not cond():
            self.app.processEvents()
            time.sleep(0.01)

    def test_qthread_exception_logged_with_traceback_and_app_survives(self):
        t = _BoomThread()
        t.start()
        t.wait(5000)
        self._pump_until(lambda: self.messages)
        text = self._log_text()
        self.assertIn("boom-qthread", text)
        self.assertIn("Traceback", text)
        self.assertEqual(self.messages, [ls.USER_MESSAGE])
        self.app.processEvents()  # aplikasi masih hidup

    def test_python_thread_exception_logged(self):
        def boom():
            raise ValueError("boom-thread")

        th = threading.Thread(target=boom, name="probe")
        th.start()
        th.join()
        self._pump_until(lambda: self.messages)
        self.assertIn("boom-thread", self._log_text())

    def test_main_thread_hook_logged(self):
        try:
            raise KeyError("boom-main")
        except KeyError:
            sys.excepthook(*sys.exc_info())
        self.assertIn("boom-main", self._log_text())

    def test_uninstall_restores_hooks(self):
        ls.uninstall_excepthooks()
        self.assertIs(sys.excepthook, self.orig_sys)
        self.assertIs(threading.excepthook, self.orig_thread)


if __name__ == "__main__":
    unittest.main()
