"""Token desain, QSS global, state semantik, dan toast (tugas 6.2, 6.3, 6.5, 6.6)."""
import pathlib
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QWidget

from fixnow.ui import theme
from fixnow.ui.qss import build_base_stylesheet, build_stylesheet
from fixnow.ui.status import health_state, percent_state, temp_state
from fixnow.ui.theme import SEMANTIC, STATE_ICONS, STATE_LABELS, STATES, contrast_ratio, tq
from fixnow.ui.toast import FADE_MS, MAX_VISIBLE, VISIBLE_MS, show_toast
from fixnow.ui.widgets import badge_text, set_badge, set_state

ROOT = pathlib.Path(__file__).parent
BRAND = {"#0169E9", "#FFFFFF", "#25D366", "#000000", "#F4F4F4"}  # Ocean Blue, Pure White, Clover Green, Jet Black, Chalk White


def test_base_stylesheet_equals_v46_golden():
    """Blok dasar hasil generate identik karakter-demi-karakter dengan MODERN_STYLE v4.6 (tidak berubah secara visual)."""
    golden = (ROOT / "test_data" / "modern_style_v4_6.qss").read_text(encoding="utf-8")
    assert build_base_stylesheet() == golden


def test_generated_qss_contains_five_brand_colors():
    qss = build_stylesheet().upper()
    for color in BRAND:
        assert color in qss, color


def test_no_unresolved_tokens_in_qss():
    assert "$" not in build_stylesheet()


def test_accent_change_propagates_everywhere(monkeypatch):
    """Satu perubahan token aksen primer mengubah tombol, pill navigasi, progress bar, dan fokus."""
    monkeypatch.setitem(theme.TOKENS, "primary", "#123456")
    qss = build_stylesheet()
    assert "#123456" in qss
    for selector in ("QPushButton.PrimaryBtn {", "QPushButton.NavBtn:checked {", "QProgressBar::chunk {", "QComboBox:focus {"):
        block = qss.split(selector, 1)[1].split("}", 1)[0]
        assert "#123456" in block, selector
    assert "#0169E9" not in qss


@pytest.mark.parametrize("state", STATES)
def test_status_text_contrast_at_least_4_5(state):
    fg = SEMANTIC[f"{state}_text"]
    assert contrast_ratio(fg, SEMANTIC[f"{state}_bg"]) >= 4.5
    assert contrast_ratio(fg, SEMANTIC["surface"]) >= 4.5


@pytest.mark.parametrize("state", STATES)
def test_every_state_has_icon_and_label(state):
    assert STATE_ICONS[state] and STATE_LABELS[state]
    text = badge_text(state)
    assert text.startswith(STATE_ICONS[state]) and STATE_LABELS[state] in text


def test_temp_state_is_one_function_for_all_tabs():
    assert temp_state(59.9) == "success" and temp_state(60.0) == "warning" and temp_state(88.0) == "danger"
    assert temp_state(64.9, "gpu") == "success" and temp_state(65.0, "gpu") == "warning"
    assert temp_state(95.0, ambient=True) == "idle" and temp_state(None) == "idle"
    assert percent_state(60) == "warning" and health_state(70) == "warning"


def test_set_state_sets_property_and_restyles(qtbot):
    lbl = QLabel("59 C")
    qtbot.addWidget(lbl)
    set_state(lbl, "warning", variant="metric")
    assert lbl.property("state") == "warning" and lbl.property("variant") == "metric"
    set_state(lbl, "danger")
    assert lbl.property("state") == "danger"
    with pytest.raises(ValueError):
        set_state(lbl, "oranye")


def test_set_state_applies_stylesheet_color(qtbot):
    """Warna label berubah mengikuti state tanpa stylesheet inline."""
    app = QApplication.instance()
    app.setStyleSheet(build_stylesheet())
    try:
        lbl = QLabel("x")
        qtbot.addWidget(lbl)
        set_state(lbl, "success", variant="metric")
        lbl.ensurePolished()
        assert lbl.palette().color(lbl.foregroundRole()).name().upper() == SEMANTIC["text"]  # normal = Jet Black
        set_state(lbl, "warning")
        lbl.ensurePolished()
        assert lbl.palette().color(lbl.foregroundRole()).name().upper() == SEMANTIC["warning_text"]
        set_state(lbl, "danger")
        lbl.ensurePolished()
        assert lbl.palette().color(lbl.foregroundRole()).name().upper() == SEMANTIC["danger_text"]
        assert lbl.styleSheet() == ""
    finally:
        app.setStyleSheet("")


def test_set_badge_text_has_non_color_cue(qtbot):
    lbl = QLabel()
    qtbot.addWidget(lbl)
    set_badge(lbl, "danger", "Gagal")
    assert lbl.text() == f"{STATE_ICONS['danger']} Gagal" and lbl.property("variant") == "badge"


# ---------------- toast ----------------
def _window(qtbot):
    win = QMainWindow()
    win.setCentralWidget(QWidget())
    win.resize(600, 400)
    qtbot.addWidget(win)
    win.show()
    return win


def test_toast_is_not_modal_and_does_not_block_input(qtbot):
    win = _window(qtbot)
    toast = show_toast(win, "Spesifikasi disalin")
    qtbot.waitUntil(toast.isVisible, timeout=1000)
    assert toast.windowModality() == Qt.WindowModality.NonModal
    assert QApplication.activeModalWidget() is None
    assert toast.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert toast.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert "Spesifikasi disalin" in toast.text()


def test_toast_disappears_within_4_seconds(qtbot):
    assert (VISIBLE_MS + FADE_MS) / 1000 < 4.0
    win = _window(qtbot)
    toast = show_toast(win, "Laporan tersimpan")
    mgr = win.centralWidget()._fixnow_toast_manager
    qtbot.waitUntil(lambda: toast not in mgr.active(), timeout=4000)
    qtbot.wait(FADE_MS + 100)


def test_toast_queue_is_capped(qtbot):
    win = _window(qtbot)
    for i in range(MAX_VISIBLE + 2):
        show_toast(win, f"pesan {i}")
    assert len(win.centralWidget()._fixnow_toast_manager.active()) == MAX_VISIBLE
