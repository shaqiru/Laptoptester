"""Banner "Butuh Administrator": penanda dan tombol jalankan ulang yang sama di setiap tab terbatas."""
import html

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from fixnow.core import elevation
from fixnow.sensors.pawnio import PAWNIO_URL
from fixnow.ui.theme import tq

BADGE_TEXT = "Butuh Administrator"
BUTTON_TEXT = "Jalankan ulang sebagai Administrator"
CANCELLED_TEXT = "Peluncuran sebagai Administrator dibatalkan; aplikasi tetap berjalan tanpa hak admin."


def _linkify(text: str) -> str:
    """Teks banner sebagai HTML aman; alamat PawnIO menjadi tautan yang dapat diklik."""
    return html.escape(text).replace(PAWNIO_URL, f'<a href="{PAWNIO_URL}">{PAWNIO_URL}</a>')


class AdminNeededBanner(QFrame):
    """Penanda di bagian atas tab yang datanya terbatas tanpa hak Administrator.

    `launcher` mengembalikan True bila instance admin baru diluncurkan; instance ini lalu ditutup.
    """

    def __init__(self, text: str, parent=None, launcher=None, quit_app=None):
        super().__init__(parent)
        self._launcher = launcher or elevation.relaunch_as_admin
        self._quit_app = quit_app or (lambda: QApplication.instance().quit())
        self.setStyleSheet(tq("""
            QFrame { background-color: $warning_bg; border: 1px solid $amber_300; border-radius: 6px; }
            QLabel { border: none; background: transparent; }
        """))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 6, 10, 6)
        outer.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.badge = QLabel(BADGE_TEXT)
        self.badge.setStyleSheet(tq("background-color: $amber_800; color: $surface; font-size: 10px; font-weight: 700; "
                                 "border-radius: 4px; padding: 2px 8px;"))
        row.addWidget(self.badge)
        self.lbl_text = QLabel(_linkify(text))
        self.lbl_text.setStyleSheet(tq("color: $amber_800; font-size: 11px; font-weight: 500;"))
        self.lbl_text.setWordWrap(True)
        self.lbl_text.setOpenExternalLinks(True)
        row.addWidget(self.lbl_text, 1)
        self.btn = QPushButton(BUTTON_TEXT)
        self.btn.setStyleSheet(tq("background-color: $warning_text; color: $surface; font-size: 11px; font-weight: 600; "
                               "padding: 6px 14px; border-radius: 5px; border: none;"))
        self.btn.clicked.connect(self.relaunch)
        row.addWidget(self.btn)
        outer.addLayout(row)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(tq("color: $amber_800; font-size: 10px;"))
        self.lbl_status.setVisible(False)
        outer.addWidget(self.lbl_status)

    def set_text(self, text: str) -> None:
        self.lbl_text.setText(_linkify(text))

    def relaunch(self) -> None:
        if self._launcher():
            self._quit_app()
            return
        self.lbl_status.setText(CANCELLED_TEXT)
        self.lbl_status.setVisible(True)
        QTimer.singleShot(6000, lambda: self.lbl_status.setVisible(False))
