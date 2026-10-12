import logging
import os
import sys
import tempfile
import unittest

from fixnow.core import logging_setup, platform_info


class TestPlatformInfo(unittest.TestCase):
    def test_describe_has_every_field_and_real_values(self):
        info = platform_info.describe()
        for key in ("windows", "build", "language", "arch", "cpu", "gpu", "ram_gb", "python"):
            self.assertIn(key, info)
        self.assertTrue(info["windows"].startswith("Windows"), info["windows"])
        self.assertRegex(info["build"], r"^\d+\.\d+\.\d+$")
        self.assertNotIn("Family", info["cpu"])
        self.assertNotEqual(info["ram_gb"], "?")

    def test_cpu_name_cleaning(self):
        self.assertEqual(platform_info.clean_cpu_name("AMD E1-1200 APU with Radeon(tm) HD Graphics"),
                         "AMD E1-1200 APU with Radeon HD Graphics")

    def test_log_line_written_once_per_call_with_all_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = logging_setup.setup_logging(tmp)
            try:
                platform_info.log_platform_info()
                for h in logging.getLogger("fixnow").handlers:
                    h.flush()
                with open(path, encoding="utf-8") as f:
                    lines = [ln for ln in f if "Platform:" in ln]
            finally:
                logging_setup.shutdown_logging()
        self.assertEqual(len(lines), 1)
        for part in ("Windows", "CPU:", "GPU:", "RAM:", "build"):
            self.assertIn(part, lines[0])

    def test_main_logs_platform_exactly_once_per_start(self):
        # Jalur main() asli: satu baris Platform per start.
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        import main
        from PySide6.QtWidgets import QApplication

        existing = QApplication.instance() or QApplication([])
        orig_exec, orig_qapp = QApplication.exec, main.QApplication
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["FIXNOW_DATA_DIR"] = tmp
            QApplication.exec = lambda self: 0
            # Qt hanya mengizinkan satu QApplication: main() mendapat yang sudah ada.
            main.QApplication = type("QApplication", (QApplication,), {"__new__": lambda cls, *a, **k: existing})
            try:
                try:
                    main.main()
                except SystemExit:
                    pass
                for w in existing.topLevelWidgets():
                    if isinstance(w, main.MainWindow):
                        w.close()
                logging_setup.shutdown_logging()
                with open(os.path.join(tmp, "logs", "fixnow.log"), encoding="utf-8") as f:
                    count = sum(1 for ln in f if "Platform:" in ln)
            finally:
                QApplication.exec, main.QApplication = orig_exec, orig_qapp
                del os.environ["FIXNOW_DATA_DIR"]
                logging_setup.uninstall_excepthooks()
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
