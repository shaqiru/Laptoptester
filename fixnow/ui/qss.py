"""Stylesheet global aplikasi, dibangun dari token desain (``theme.py``).

``build_stylesheet()`` menggantikan literal ``MODERN_STYLE`` versi lama. ``_BASE`` mereproduksi stylesheet lama apa
adanya (uji ``test_ui_theme.py`` membandingkannya dengan salinan emas); blok sesudahnya menambah cincin fokus
keyboard, varian metrik/badge/banner, selector status ``[state=...]``, pil gradien, dan toast.
"""
from __future__ import annotations

from .theme import tq

_BASE = """
QMainWindow, QDialog {
    background-color: $canvas;
    color: $text;
    font-family: $font_family;
}

QWidget {
    color: $text;
    font-family: $font_family;
}

#SidebarFrame {
    background-color: $canvas;
    border-right: 1px solid $border;
}

#AppTitle {
    font-size: $font_lg;
    font-weight: 800;
    color: $text;
    letter-spacing: 0.3px;
}

#AppSubtitle {
    font-size: $font_2xs;
    font-weight: 700;
    color: $primary;
    letter-spacing: 0.8px;
}

QPushButton.NavBtn {
    background-color: transparent;
    color: $nav_text;
    border: none;
    border-radius: $radius;
    padding: 6px 12px;
    text-align: left;
    font-size: $font_md;
    font-weight: 500;
}

QPushButton.NavBtn:hover {
    background-color: $gray_hover;
    color: $text;
}

QPushButton.NavBtn:checked {
    background-color: $surface;
    color: $primary;
    font-weight: 700;
    border-left: 3px solid $primary;
}

#TopSystemInfoBar {
    background-color: $surface;
    border-bottom: 1px solid $border;
}

#BannerTag {
    font-size: $font_xs;
    font-weight: 700;
    color: $text_muted;
    letter-spacing: 1px;
}

#BannerBrand {
    font-size: $font_xl;
    font-weight: 700;
    color: $text;
}

#BannerLoc {
    font-size: $font_md;
    font-weight: 500;
    color: $text_muted;
}

#BannerPhone {
    font-size: $font_xl;
    font-weight: 700;
    color: $success;
}

QFrame.Card {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: $radius_lg;
    padding: 14px;
}

QLabel.CardTitle {
    font-size: $font_xl;
    font-weight: 700;
    color: $text;
}

QLabel.MetricValue {
    font-size: $font_3xl;
    font-weight: 700;
    color: $text;
}

QLabel.MetricLabel {
    font-size: $font_sm;
    color: $text_muted;
    font-weight: 600;
}

QPushButton.PrimaryBtn {
    background-color: $primary;
    color: $surface;
    border: none;
    border-radius: $radius;
    padding: 7px 18px;
    font-size: $font_lg;
    font-weight: 600;
}

QPushButton.PrimaryBtn:hover {
    background-color: $primary_hover;
}

QPushButton.PrimaryBtn:pressed {
    background-color: $primary_pressed;
}

QPushButton.SecondaryBtn {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: $radius;
    padding: 7px 18px;
    font-size: $font_lg;
    font-weight: 600;
}

QPushButton.SecondaryBtn:hover {
    background-color: $idle_bg;
    border-color: $slate_400;
}

QPushButton.DangerBtn {
    background-color: $danger;
    color: $surface;
    border: none;
    border-radius: $radius;
    padding: 7px 18px;
    font-size: $font_lg;
    font-weight: 600;
}

QPushButton.DangerBtn:hover {
    background-color: $danger_hover;
}

QProgressBar {
    background-color: $border;
    border: 1px solid $border_strong;
    border-radius: $radius_sm;
    text-align: center;
    color: $text;
    font-weight: bold;
    height: 18px;
}

QProgressBar::chunk {
    background-color: $primary;
    border-radius: 3px;
}

QScrollArea {
    border: none;
    background-color: $canvas;
}

QScrollArea > QWidget > QWidget {
    background-color: $canvas;
}

QComboBox {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: $radius;
    padding: 5px 12px 5px 10px;
    font-size: $font_md;
    font-weight: 500;
}

QComboBox:hover {
    border-color: $primary;
    background-color: $surface;
}

QComboBox:focus {
    border: 1px solid $primary;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: none;
}

QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid $text_muted;
    width: 0px;
    height: 0px;
    margin-right: 6px;
}

QComboBox QAbstractItemView {
    background-color: $surface;
    color: $text;
    selection-background-color: $primary;
    selection-color: $surface;
    border: 1px solid $border_strong;
    border-radius: $radius;
    padding: 4px;
    outline: none;
}

QScrollBar:vertical {
    border: none;
    background: $canvas;
    width: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: $border_strong;
    min-height: 24px;
    border-radius: $radius_sm;
}

QScrollBar::handle:vertical:hover {
    background: $slate_400;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

_EXTRA = """
QPushButton.PrimaryBtn:disabled, QPushButton.DangerBtn:disabled, QPushButton.SecondaryBtn:disabled {
    background-color: $slate_100;
    color: $slate_400;
    border: 1px solid $border_strong;
}

/* ---- Cincin fokus keyboard (Tab / Shift+Tab). Border menggantikan sebagian padding agar ukuran tidak berubah. ---- */
QPushButton.NavBtn:focus {
    border: 2px solid $primary;
    padding: 4px 10px;
}

QPushButton.PrimaryBtn:focus {
    border: 2px solid $primary_pressed;
    padding: 5px 16px;
}

QPushButton.SecondaryBtn:focus {
    border: 2px solid $primary;
    padding: 5px 16px;
}

QPushButton.DangerBtn:focus {
    border: 2px solid $danger_hover;
    padding: 5px 16px;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 2px solid $primary;
}

QCheckBox:focus, QRadioButton:focus, QSlider:focus {
    border: 1px solid $primary;
    border-radius: $radius_sm;
}

/* ---- Varian nilai metrik dan banner; ukuran di sini, warna dari aturan [state] di bawah. Nilai metrik berukuran
   24-28px, Jet Black saat normal, dan berwarna status hanya saat peringatan atau bahaya. ---- */
QLabel[variant="metric"] {
    font-size: $font_3xl;
    font-weight: 700;
}

QLabel[variant="metric_lg"] {
    font-size: 28px;
    font-weight: 700;
}

QLabel[variant="metric_sm"] {
    font-size: 16px;
    font-weight: 700;
    color: $text;
}

QLabel[variant="status"] {
    font-size: $font_md;
    font-weight: 800;
    border: 1px solid $border_strong;
    border-radius: $radius;
    padding: 6px 14px;
    color: $idle_text;
    background-color: $idle_bg;
}

*[variant="alert"] {
    font-size: $font_md;
    font-weight: 600;
    padding: 6px 12px;
    border-radius: $radius;
}

QLabel[variant="badge"] {
    font-size: $font_sm;
    font-weight: 700;
    border: 1px solid $border_strong;
    border-radius: 5px;
    padding: 4px 10px;
    color: $idle_text;
    background-color: $idle_bg;
}

QLabel[variant="metric_label"] {
    font-size: $font_xs;
    font-weight: 600;
    color: $idle_text;
}

QLabel[variant="status_text"] {
    font-size: $font_lg;
    font-weight: 700;
    color: $idle_text;
}

QLabel[variant="source"] {
    font-size: $font_sm;
    font-weight: 600;
    color: $info_text;
}

QLabel[variant="note"] {
    font-size: $font_sm;
    color: $text_muted;
}

QLabel[variant="note_xs"] {
    font-size: $font_xs;
    color: $text_muted;
}

QFrame[variant="divider"] {
    background-color: $border;
    max-height: 1px;
    margin: 4px 2px;
}

QLabel[variant="badge"][state="success"], QLabel[variant="status"][state="success"] {
    color: $success_text;
    background-color: $success_bg;
    border-color: $success_border;
}

QLabel[variant="metric"][state="success"], QLabel[variant="metric_lg"][state="success"], QLabel[variant="metric_sm"][state="success"] {
    color: $text;
}

QLabel[variant="text"][state="success"], QLabel[variant="source"][state="success"], QLabel[variant="status_text"][state="success"] {
    color: $success_text;
}

*[variant="alert"][state="success"] {
    color: $success_text;
    background-color: $success_bg;
    border: 1px solid $success_border;
}

QPushButton.SecondaryBtn[state="success"] {
    background-color: $success_bg;
    color: $success_text;
    border-color: $success_border;
}

QLabel[variant="badge"][state="warning"], QLabel[variant="status"][state="warning"] {
    color: $warning_text;
    background-color: $warning_bg;
    border-color: $warning_border;
}

QLabel[variant="metric"][state="warning"], QLabel[variant="metric_lg"][state="warning"], QLabel[variant="metric_sm"][state="warning"],
QLabel[variant="text"][state="warning"], QLabel[variant="source"][state="warning"], QLabel[variant="status_text"][state="warning"] {
    color: $warning_text;
}

*[variant="alert"][state="warning"] {
    color: $warning_text;
    background-color: $warning_bg;
    border: 1px solid $warning_border;
}

QPushButton.SecondaryBtn[state="warning"] {
    background-color: $warning_bg;
    color: $warning_text;
    border-color: $warning_border;
}

QLabel[variant="badge"][state="danger"], QLabel[variant="status"][state="danger"] {
    color: $danger_text;
    background-color: $danger_bg;
    border-color: $danger_border;
}

QLabel[variant="metric"][state="danger"], QLabel[variant="metric_lg"][state="danger"], QLabel[variant="metric_sm"][state="danger"],
QLabel[variant="text"][state="danger"], QLabel[variant="source"][state="danger"], QLabel[variant="status_text"][state="danger"] {
    color: $danger_text;
}

*[variant="alert"][state="danger"] {
    color: $danger_text;
    background-color: $danger_bg;
    border: 1px solid $danger_border;
}

QPushButton.SecondaryBtn[state="danger"] {
    background-color: $danger_bg;
    color: $danger_text;
    border-color: $danger_border;
}

QLabel[variant="badge"][state="info"], QLabel[variant="status"][state="info"] {
    color: $info_text;
    background-color: $info_bg;
    border-color: $info_border;
}

QLabel[variant="metric"][state="info"], QLabel[variant="metric_lg"][state="info"], QLabel[variant="metric_sm"][state="info"],
QLabel[variant="text"][state="info"], QLabel[variant="source"][state="info"], QLabel[variant="status_text"][state="info"] {
    color: $info_text;
}

*[variant="alert"][state="info"] {
    color: $info_text;
    background-color: $info_bg;
    border: 1px solid $info_border;
}

QPushButton.SecondaryBtn[state="info"] {
    background-color: $info_bg;
    color: $info_text;
    border-color: $info_border;
}

QLabel[variant="badge"][state="idle"], QLabel[variant="status"][state="idle"] {
    color: $idle_text;
    background-color: $idle_bg;
    border-color: $idle_border;
}

QLabel[variant="metric"][state="idle"], QLabel[variant="metric_lg"][state="idle"], QLabel[variant="metric_sm"][state="idle"],
QLabel[variant="text"][state="idle"], QLabel[variant="source"][state="idle"], QLabel[variant="status_text"][state="idle"] {
    color: $idle_text;
}

*[variant="alert"][state="idle"] {
    color: $idle_text;
    background-color: $idle_bg;
    border: 1px solid $idle_border;
}

QPushButton.SecondaryBtn[state="idle"] {
    background-color: $idle_bg;
    color: $idle_text;
    border-color: $idle_border;
}

QProgressBar[state="success"]::chunk {
    background-color: $success;
    border-radius: 3px;
}

QProgressBar[state="warning"]::chunk {
    background-color: $warning;
    border-radius: 3px;
}

QProgressBar[state="danger"]::chunk {
    background-color: $danger;
    border-radius: 3px;
}

QProgressBar[state="info"]::chunk {
    background-color: $primary;
    border-radius: 3px;
}

QProgressBar[state="idle"]::chunk {
    background-color: $slate_400;
    border-radius: 3px;
}

QFrame[variant="pill"] {
    border-radius: $radius_lg;
    border: 1px solid $slate_600;
}

QLabel[variant="pill_title"], QLabel[variant="pill_value"], QLabel[variant="pill_sub"] {
    background: transparent;
    border: none;
}

QLabel[variant="pill_title"] { font-size: $font_sm; font-weight: 600; }
QLabel[variant="pill_value"] { font-size: 15px; font-weight: 800; color: $surface; }
QLabel[variant="pill_sub"] { font-size: $font_md; font-weight: 700; }

QFrame[variant="pill"][state="info"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $blue_900, stop:1 $blue_500);
    border-color: $blue_700;
}
QLabel[variant="pill_title"][state="info"] { color: $blue_200; }
QLabel[variant="pill_sub"][state="info"] { color: $blue_300; }

QFrame[variant="pill"][state="warning"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $amber_900, stop:1 $warning);
    border-color: $amber_700;
}
QLabel[variant="pill_title"][state="warning"] { color: $amber_100; }
QLabel[variant="pill_sub"][state="warning"] { color: $amber_200; }

QFrame[variant="pill"][state="danger"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $red_900, stop:1 $danger);
    border-color: $danger;
}
QLabel[variant="pill_title"][state="danger"] { color: $red_100; }
QLabel[variant="pill_sub"][state="danger"] { color: $red_200; }

QFrame[variant="pill"][state="idle"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $slate_700, stop:1 $slate_500);
    border-color: $slate_600;
}
QLabel[variant="pill_title"][state="idle"] { color: $border; }
QLabel[variant="pill_sub"][state="idle"] { color: $border_strong; }

*[variant="alert"][emphasis="strong"] {
    font-weight: 700;
    padding: 10px 14px;
    border-width: 2px;
}

/* ---- VU meter (level mikrofon) ---- */
QProgressBar[variant="vu"] {
    background-color: $border;
    border: 1px solid $border_strong;
    border-radius: $radius;
}

QProgressBar[variant="vu"]::chunk {
    background-color: $success;
    border-radius: 5px;
}

QProgressBar[variant="vu"][state="warning"]::chunk {
    background-color: $warning;
    border-radius: 5px;
}

QProgressBar[variant="vu"][state="danger"]::chunk {
    background-color: $danger;
    border-radius: 5px;
}

/* ---- Toast: umpan balik non-modal ---- */
QLabel#FixNowToast {
    background-color: $slate_900;
    color: $surface;
    border: 1px solid $slate_700;
    border-left: 4px solid $primary;
    border-radius: $radius_lg;
    padding: 10px 16px;
    font-size: $font_md;
    font-weight: 600;
}

QLabel#FixNowToast[state="success"] { border-left-color: $success; }
QLabel#FixNowToast[state="warning"] { border-left-color: $warning; }
QLabel#FixNowToast[state="danger"] { border-left-color: $danger; }
"""


def build_stylesheet() -> str:
    """Kembalikan QSS aplikasi dengan semua ``$token`` terisi."""
    return tq(_BASE + _EXTRA)


def build_base_stylesheet() -> str:
    """Hanya blok yang setara dengan ``MODERN_STYLE`` versi lama (untuk uji kesetaraan visual)."""
    return tq(_BASE)
