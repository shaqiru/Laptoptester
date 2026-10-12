"""Satu sumber versi: tidak ada literal versi lain di kode, dan UI memakai `__version__`."""
import os
import re
import unittest

from PySide6.QtWidgets import QApplication

from fixnow.__version__ import APP_ID, __version__

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {".venv", ".git", ".agents", ".pytest_cache", "openspec", "docs", "build", "dist", "__pycache__", "tools", "licenses"}
# "v4.6", "Version 5.0", "v6_0_0" dan sejenisnya, kecuali di berkas definisi versi.
LITERAL = re.compile(r"(?:\bv|Version\s+)\d+[._]\d+(?:[._]\d+)?\b", re.IGNORECASE)


def _source_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            if name.endswith(".py") and not name.startswith("test_") and name != "__version__.py":
                yield path


class TestSingleVersionSource(unittest.TestCase):
    def test_version_format(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        self.assertIn(__version__.replace(".", "_"), APP_ID)

    def test_no_other_version_literal(self):
        hits = []
        for path in _source_files():
            with open(path, encoding="utf-8", errors="ignore") as f:
                for n, line in enumerate(f, 1):
                    code = line.split("#", 1)[0]
                    if LITERAL.search(code):
                        hits.append(f"{os.path.relpath(path, ROOT)}:{n}: {line.strip()[:100]}")
        self.assertEqual(hits, [], "Literal versi ditemukan:\n" + "\n".join(hits))

    def test_window_title_and_footer_use_version(self):
        app = QApplication.instance() or QApplication([])
        import main
        win = main.MainWindow()
        try:
            self.assertIn(__version__, win.windowTitle())
            texts = [lbl.text() for lbl in win.findChildren(main.QLabel)]
            self.assertTrue(any(f"FixNow v{__version__} Enterprise" in t for t in texts))
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
