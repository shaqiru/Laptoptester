import os
import time
import unittest
from unittest import mock

import win32pdh

from fixnow.sensors import pdh

ROOT = os.path.dirname(os.path.abspath(__file__))
PERF_PATH = r"\Processor Information(_Total)\% Processor Performance"


class TestPdhLanguageIndependent(unittest.TestCase):
    def test_value_obtained_even_when_localized_add_counter_fails(self):
        # Simulasi Windows non-Inggris: AddCounter menolak nama Inggris.
        with mock.patch.object(win32pdh, "AddCounter", side_effect=win32pdh.error(-1073738824, "PdhAddCounter", "No such counter")):
            query = win32pdh.OpenQuery()
            try:
                counter = pdh.add_counter(query, PERF_PATH)
                win32pdh.CollectQueryData(query)
                time.sleep(0.2)
                win32pdh.CollectQueryData(query)
                _, value = win32pdh.GetFormattedCounterValue(counter, win32pdh.PDH_FMT_DOUBLE)
            finally:
                win32pdh.CloseQuery(query)
        self.assertGreater(value, 0.0)

    def test_falls_back_to_add_counter_only_when_english_variant_missing(self):
        fake = mock.Mock(spec=["AddCounter"])
        fake.AddCounter.return_value = "h"
        with mock.patch.object(pdh, "win32pdh", fake):
            self.assertEqual(pdh.add_counter("q", "p"), "h")
        fake.AddCounter.assert_called_once_with("q", "p")

    def test_no_direct_add_counter_calls_in_application_code(self):
        skip = {".venv", ".git", ".agents", "build", "dist", "tools", "openspec", "__pycache__", ".pytest_cache"}
        hits = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in skip]
            for name in filenames:
                path = os.path.join(dirpath, name)
                if not name.endswith(".py") or name.startswith("test_") or path.endswith(os.path.join("sensors", "pdh.py")):
                    continue
                with open(path, encoding="utf-8", errors="ignore") as f:
                    for n, line in enumerate(f, 1):
                        if "win32pdh.AddCounter(" in line:
                            hits.append(f"{os.path.relpath(path, ROOT)}:{n}")
        self.assertEqual(hits, [], "Pakai fixnow.sensors.pdh.add_counter: " + ", ".join(hits))


if __name__ == "__main__":
    unittest.main()
