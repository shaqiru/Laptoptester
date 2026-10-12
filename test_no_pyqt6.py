"""Lint: proyek memakai PySide6 (LGPL); string PyQt6 tidak boleh muncul lagi di kode atau dependensi."""
import os
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {".venv", ".git", ".agents", ".pytest_cache", "openspec", "docs", "build", "dist", "__pycache__"}
CHECKED_EXT = (".py", ".txt", ".ini", ".spec", ".bat")
FORBIDDEN = "PyQt6"
SELF = os.path.abspath(__file__)


def _iter_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            if name.endswith(CHECKED_EXT) and os.path.abspath(path) != SELF:
                yield path


class TestNoPyQt6(unittest.TestCase):
    def test_no_pyqt6_reference(self):
        hits = []
        for path in _iter_files():
            with open(path, encoding="utf-8", errors="ignore") as f:
                for lineno, line in enumerate(f, 1):
                    if FORBIDDEN in line:
                        hits.append(f"{os.path.relpath(path, ROOT)}:{lineno}: {line.strip()}")
        self.assertEqual(hits, [], "Referensi PyQt6 masih ada:\n" + "\n".join(hits))


if __name__ == "__main__":
    unittest.main()
