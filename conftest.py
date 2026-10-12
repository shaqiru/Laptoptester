import os
import sys

# Must be set before any Qt module creates a platform plugin.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
# Uji tidak memuat driver LibreHardwareMonitor; tier suhu berikutnya (PDH/WMI) tetap diuji.
os.environ["FIXNOW_DISABLE_BG_MONITOR"] = "1"

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication  # noqa: E402

# One QApplication for the whole session. Created at import time because some
# legacy suites build widgets at module level, before fixtures run.
_APP = QApplication.instance() or QApplication(["pytest", "-platform", "offscreen"])
