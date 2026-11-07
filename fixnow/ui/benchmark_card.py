"""Kartu skor benchmark: tiga kolom (Awal, Bertahan, Turun), baris status, dan detail yang terlipat.

Widget hanya menggambar ``ScoreCardView``; semua aturan isi ada di ``fixnow.core.benchmark.score_card``.
"""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from fixnow.core.benchmark import NO_SCORE, NOT_COMPARABLE, ScoreCardView

from .theme import STATE_ICONS
from .widgets import set_state

DETAIL_CLOSED = "Detail"
DETAIL_OPEN = "Sembunyikan detail"
COLUMN_TITLES = ("Awal", "Bertahan", "Turun")


class BenchmarkScoreCard(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("BenchmarkScoreCard")
        self.setVisible(False)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 4, 0, 4)
        root.setSpacing(6)

        self.lbl_no_score = QLabel(NO_SCORE)
        self.lbl_no_score.setProperty("variant", "status_text")
        root.addWidget(self.lbl_no_score)

        self._columns = QWidget()
        grid = QGridLayout(self._columns)
        grid.setContentsMargins(0, 0, 0, 0)
        self.lbl_titles: list[QLabel] = []
        self.lbl_values: list[QLabel] = []
        for col, title in enumerate(COLUMN_TITLES):
            head = QLabel(title)
            head.setProperty("variant", "metric_label")
            value = QLabel("-")
            value.setProperty("variant", "metric_sm")
            grid.addWidget(head, 0, col)
            grid.addWidget(value, 1, col)
            self.lbl_titles.append(head)
            self.lbl_values.append(value)
        root.addWidget(self._columns)

        self.lbl_status = QLabel("Belum ada hasil")  # teks status tidak boleh kosong; diganti saat hasil tiba
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setProperty("variant", "alert")
        root.addWidget(self.lbl_status)

        self.lbl_reason = QLabel("")
        self.lbl_reason.setWordWrap(True)
        self.lbl_reason.setProperty("variant", "note")
        root.addWidget(self.lbl_reason)

        self.lbl_marker = QLabel(f"{STATE_ICONS['warning']} {NOT_COMPARABLE}")
        self.lbl_marker.setWordWrap(True)
        self.lbl_marker.setProperty("variant", "note")
        root.addWidget(self.lbl_marker)

        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        self.btn_detail = QPushButton(DETAIL_CLOSED)
        self.btn_detail.setProperty("class", "SecondaryBtn")
        self.btn_detail.setCheckable(True)
        self.btn_detail.toggled.connect(self._on_toggled)
        bar.addWidget(self.btn_detail)
        bar.addStretch(1)
        root.addLayout(bar)

        self._detail = QWidget()
        self._detail.setVisible(False)
        detail_layout = QVBoxLayout(self._detail)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.setSpacing(2)
        self._detail_layout = detail_layout
        self._detail_labels: list[QLabel] = []
        root.addWidget(self._detail)

    # ---- API ----
    def set_view(self, view: ScoreCardView) -> None:
        """Isi kartu dari ``view`` dan tampilkan. Detail kembali terlipat setiap hasil baru."""
        has_score = view.has_score
        self.lbl_no_score.setVisible(not has_score)
        self._columns.setVisible(has_score)
        if has_score:
            for label, text in zip(self.lbl_values, (view.burst, view.sustained, view.drop), strict=True):
                label.setText(text)

        self.lbl_status.setText(view.status_line)
        if not has_score:
            state = "idle"
        elif view.not_comparable:
            state = "warning"
        else:
            state = "success"
        set_state(self.lbl_status, state, variant="alert")

        self.lbl_reason.setText(view.reason)
        # Uji dihentikan manual: alasan sama dengan baris status, jangan tampil dua kali.
        self.lbl_reason.setVisible(bool(view.reason) and view.reason != view.status_line)
        self.lbl_marker.setVisible(view.not_comparable)

        self._set_details(view.details)
        self.btn_detail.setChecked(False)
        self.setVisible(True)

    def clear(self) -> None:
        """Sembunyikan kartu (uji baru dimulai)."""
        self.btn_detail.setChecked(False)
        self.setVisible(False)

    def details_open(self) -> bool:
        return self.btn_detail.isChecked()

    def detail_texts(self) -> list[str]:
        return [label.text() for label in self._detail_labels]

    # ---- internal ----
    def _set_details(self, details: list[tuple]) -> None:
        while len(self._detail_labels) < len(details):
            label = QLabel("")
            label.setWordWrap(True)
            label.setProperty("variant", "note")
            self._detail_layout.addWidget(label)
            self._detail_labels.append(label)
        for index, label in enumerate(self._detail_labels):
            if index < len(details):
                name, value = details[index]
                label.setText(f"{name}: {value}")
                label.setVisible(True)
            else:
                label.setVisible(False)

    def _on_toggled(self, checked: bool) -> None:
        self._detail.setVisible(checked)
        self.btn_detail.setText(DETAIL_OPEN if checked else DETAIL_CLOSED)
