import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication, QPushButton

from fixnow.core import paths


class TestAboutDialogLogButton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_open_log_folder_button_opens_explorer_on_logs_dir(self):
        import main
        with tempfile.TemporaryDirectory() as tmp:
            os.environ[paths.ENV_OVERRIDE] = tmp
            try:
                dlg = main.AboutFixNowDialog()
                btn = next(b for b in dlg.findChildren(QPushButton) if b.text() == "Buka Folder Log")
                with mock.patch.object(main.os, "startfile") as start:
                    btn.click()
                start.assert_called_once_with(os.path.join(tmp, "logs"))
                self.assertTrue(os.path.isdir(os.path.join(tmp, "logs")))
            finally:
                del os.environ[paths.ENV_OVERRIDE]


if __name__ == "__main__":
    unittest.main()
