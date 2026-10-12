"""Tata letak pada layar 1366x768 pada skala 100% dan 125% (spec fluent-light-ui dan platform-compatibility)."""
import os
import sys
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import main  # noqa: E402
import layout_check  # noqa: E402


class TestWindowSizing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_minimum_size_fits_a_1366x768_screen_at_125_percent(self):
        # Area kerja 1366x768 @125% setelah taskbar 40 px: sekitar 1093 x 582 piksel logis.
        self.assertLessEqual(main.MIN_WINDOW_SIZE[0], 1093)
        self.assertLessEqual(main.MIN_WINDOW_SIZE[1], 582)

    def test_initial_size_follows_a_small_work_area(self):
        class Screen:
            @staticmethod
            def availableGeometry():
                class G:
                    @staticmethod
                    def width():
                        return 1093

                    @staticmethod
                    def height():
                        return 582
                return G

        with mock.patch.object(QApplication, "primaryScreen", return_value=Screen):
            self.assertEqual(main.MainWindow._initial_size(), (1093, 582))

    def test_initial_size_is_default_on_a_large_screen(self):
        self.assertEqual(main.DEFAULT_WINDOW_SIZE, (1180, 720))

    def test_sidebar_fits_the_minimum_window_height(self):
        win = main.MainWindow(sensor_hub=main.default_hub())
        try:
            sidebar = win.nav_buttons[0].parentWidget()
            self.assertLessEqual(sidebar.sizeHint().height(), main.MIN_WINDOW_SIZE[1])
        finally:
            win.close()

    def test_tabs_scroll_instead_of_forcing_a_large_window(self):
        win = main.MainWindow(sensor_hub=main.default_hub())
        try:
            win.show()
            self.assertLessEqual(win.minimumSize().width(), main.MIN_WINDOW_SIZE[0])
            for i in range(win.stack.count()):
                page = win.stack.widget(i)
                self.assertLessEqual(page.minimumSizeHint().width(), 700, f"tab {i} memaksa jendela lebar")
        finally:
            win.close()


class TestLayoutAtScale(unittest.TestCase):
    def _check(self, scale):
        res = layout_check.run(scale)
        self.assertEqual(res["window"], res["logical_target"], "jendela tidak dapat mengecil sampai area kerja")
        self.assertEqual(res["chrome"], [], f"bilah samping/atas bermasalah pada skala {scale}: {res['chrome']}")
        problems = {tab: issues for tab, issues in res["tabs"].items() if issues}
        self.assertEqual(problems, {}, f"teks terpotong pada skala {scale}: {problems}")

    def test_100_percent(self):
        self._check(1.0)

    def test_125_percent(self):
        self._check(1.25)


if __name__ == "__main__":
    unittest.main()
