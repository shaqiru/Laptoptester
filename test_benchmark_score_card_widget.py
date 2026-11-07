"""Tes offscreen widget BenchmarkScoreCard: keadaan ada skor, tanpa skor, sebagian skor, dan detail yang dilipat."""
from PySide6.QtWidgets import QWidget

from fixnow.core.benchmark import BenchmarkResult, NOT_COMPARABLE, Status, score_card
from fixnow.ui.benchmark_card import DETAIL_CLOSED, DETAIL_OPEN, BenchmarkScoreCard
from test_benchmark_score_card import run_session


def make_card(seconds, **kwargs):
    host = QWidget()
    card = BenchmarkScoreCard(host)
    host.show()
    card.set_view(score_card(run_session(seconds, **kwargs)))
    return host, card


def test_hidden_until_a_result_is_set():
    host = QWidget()
    card = BenchmarkScoreCard(host)
    host.show()
    assert not card.isVisible()


def test_full_run_shows_three_values_and_no_marker():
    host, card = make_card(60)
    assert card.isVisible() and card._columns.isVisible() and not card.lbl_no_score.isVisible()
    assert [lbl.text() for lbl in card.lbl_values] == ["500 poin", "500 poin", "0.0%"]
    assert card.lbl_status.text() == "Selesai 60 dtk"
    assert not card.lbl_marker.isVisible() and not card.lbl_reason.isVisible()


def test_no_score_shows_reason_and_no_numbers():
    host, card = make_card(1, stop="abort")
    assert card.lbl_no_score.isVisible() and not card._columns.isVisible()
    assert card.lbl_no_score.text() == "Belum ada skor"
    # Alasan sama dengan baris status: tampil satu kali saja (di baris status).
    assert card.lbl_status.text() == "Dihentikan di detik 1" and card.lbl_reason.text() == "Dihentikan di detik 1"
    assert not card.lbl_reason.isVisible()
    assert not card.lbl_marker.isVisible()


def test_failed_run_shows_no_score_with_reason():
    host, card = make_card(3, stop="fail")
    assert card.lbl_no_score.isVisible() and card.lbl_reason.text()
    assert card.lbl_reason.isVisible() and card.lbl_reason.text() != card.lbl_status.text()


def test_partial_score_keeps_card_and_marker_readable_without_color():
    host, card = make_card(20, limited=True)
    assert not card.lbl_no_score.isVisible() and card._columns.isVisible()
    assert [lbl.text() for lbl in card.lbl_values] == ["500 poin", "-", "-"]
    assert card.lbl_marker.isVisible() and NOT_COMPARABLE in card.lbl_marker.text()
    assert card.lbl_status.text() == "Dibatasi 20 dtk"


def test_details_closed_by_default_then_toggle():
    host, card = make_card(60)
    assert not card.details_open() and not card._detail.isVisible()
    assert card.btn_detail.text() == DETAIL_CLOSED
    card.btn_detail.click()
    assert card.details_open() and card._detail.isVisible()
    assert card.btn_detail.text() == DETAIL_OPEN
    card.btn_detail.click()
    assert not card.details_open() and not card._detail.isVisible()
    assert card.btn_detail.text() == DETAIL_CLOSED


def test_new_result_collapses_open_details():
    host, card = make_card(60)
    card.btn_detail.click()
    card.set_view(score_card(run_session(60)))
    assert not card.details_open() and not card._detail.isVisible()


def test_clear_hides_card():
    host, card = make_card(60)
    card.clear()
    assert not card.isVisible()


def test_unreadable_values_say_so_not_zero():
    result = BenchmarkResult(kind="cpu", status=Status.COMPLETED, burst=500.0, sustained=500.0, drop_pct=0.0,
                             peak_temp=None, avg_clock=None, conditions=run_session(60).conditions)
    host = QWidget()
    card = BenchmarkScoreCard(host)
    host.show()
    card.set_view(score_card(result))
    texts = card.detail_texts()
    assert "Suhu puncak: tidak terbaca" in texts
    assert "Klok rata-rata: tidak terbaca" in texts
    assert not any(" 0.0" in t or ": 0 " in t for t in texts[:2])
