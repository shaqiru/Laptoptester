"""Sidebar: indeks tab lama tetap, tab Jaringan tampil setelah Crash Analyzer, About Laptop paling bawah."""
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
    assert win.nav_buttons[main.TAB_NETWORK].text().strip() == "Jaringan"


def test_removed_modules_are_not_in_the_sidebar(qtbot):
    win = _window(qtbot)
    labels = [b.text().strip() for b in win.nav_buttons]
    assert "Driver && Perangkat" not in labels and "Uji Port" not in labels
    assert not hasattr(win, "tab_driver") and not hasattr(win, "tab_ports")


def test_network_tab_sits_between_crash_analyzer_and_windows_update(qtbot):
    win = _window(qtbot)
    scroll = win.findChild(QScrollArea, "NavScroll")
    assert scroll is not None
    order = [b.text().strip() for b in scroll.widget().findChildren(QPushButton)]
    crash = order.index("Crash Analyzer")
    assert order[crash + 1:crash + 3] == ["Jaringan", "Windows Update"]
    assert "About Laptop" not in order  # di luar area gulir, tetap paling bawah


def test_switching_to_the_network_tab_checks_its_button(qtbot):
    win = _window(qtbot)
    win.switch_tab(main.TAB_NETWORK)
    assert win.stack.currentIndex() == main.TAB_NETWORK
    assert [i for i, b in enumerate(win.nav_buttons) if b.isChecked()] == [main.TAB_NETWORK]


def test_network_tab_has_an_icon(qtbot):
    win = _window(qtbot)
    assert main.TAB_NETWORK in main.NAV_ICONS_SVG
    assert not win.nav_buttons[main.TAB_NETWORK].icon().isNull()
