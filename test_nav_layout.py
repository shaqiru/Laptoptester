"""Sidebar: indeks tab lama tetap, tiga tab baru tampil setelah Crash Analyzer, About Laptop paling bawah."""
from PySide6.QtWidgets import QPushButton, QScrollArea

import main
from fixnow.sensors.hub import SensorHub


def _window(qtbot):
    win = main.MainWindow(sensor_hub=SensorHub(sources=[]))
    qtbot.addWidget(win)
    return win


def test_old_indices_are_unchanged(qtbot):
    win = _window(qtbot)
    assert win.nav_buttons[10].text().strip() == "Crash Analyzer"
    assert win.nav_buttons[11].text().strip() == "Windows Update"
    assert win.nav_buttons[12].text().strip() == "About Laptop"
    assert win.nav_buttons[main.TAB_DRIVER].text().strip() == "Driver && Perangkat"
    assert win.nav_buttons[main.TAB_NETWORK].text().strip() == "Jaringan"
    assert win.nav_buttons[main.TAB_PORTS].text().strip() == "Uji Port"


def test_new_tabs_sit_between_crash_analyzer_and_windows_update(qtbot):
    win = _window(qtbot)
    scroll = win.findChild(QScrollArea, "NavScroll")
    assert scroll is not None
    order = [b.text().strip() for b in scroll.widget().findChildren(QPushButton)]
    crash = order.index("Crash Analyzer")
    assert order[crash + 1:crash + 5] == ["Driver && Perangkat", "Jaringan", "Uji Port", "Windows Update"]
    assert "About Laptop" not in order  # di luar area gulir, tetap paling bawah


def test_switching_to_new_tabs_checks_their_buttons(qtbot):
    win = _window(qtbot)
    for idx in (main.TAB_DRIVER, main.TAB_NETWORK, main.TAB_PORTS):
        win.switch_tab(idx)
        assert win.stack.currentIndex() == idx
        assert [i for i, b in enumerate(win.nav_buttons) if b.isChecked()] == [idx]


def test_every_new_tab_has_an_icon(qtbot):
    win = _window(qtbot)
    for idx in (main.TAB_DRIVER, main.TAB_NETWORK, main.TAB_PORTS):
        assert idx in main.NAV_ICONS_SVG
        assert not win.nav_buttons[idx].icon().isNull()
