"""Tes model kartu skor benchmark (logika murni) dan jaminan PDF tidak berubah."""
import pytest

from fixnow.core import benchmark as bm
from fixnow.core.benchmark import (BenchmarkSession, RunConditions, Sample, Status, compute_result, report_html,
                                   score_card)

COND = RunConditions(threads=8, power="charger", monitoring="penuh")


def samples(n, rate=500.0):
    return [Sample(rate, 70.0, 3.0) for _ in range(n)]


def run_session(seconds, limited=False, stop=None, kind="cpu"):
    """Hasil dari BenchmarkSession nyata: stop='abort' menghentikan manual setelah `seconds` sampel, 'fail' menggagalkan."""
    session = BenchmarkSession(kind, COND, limited=limited)
    result = None
    for i in range(seconds):
        result = session.feed(500.0, 70.0, 3.0, now=float(i), temp_is_die=not limited)
        if result is not None:
            return result
    if stop == "abort":
        return session.abort()
    if stop == "fail":
        return session.fail("worker error")
    return result


def columns(view):
    return [view.burst, view.sustained, view.drop]


def test_completed_run_shows_all_three_columns_and_status():
    view = score_card(run_session(60))
    assert view.burst == "500 poin" and view.sustained == "500 poin" and view.drop == "0.0%"
    assert view.status_line == "Selesai 60 dtk"
    assert view.reason == "" and view.has_score and not view.not_comparable


def test_limited_run_has_burst_only_and_marker():
    view = score_card(run_session(20, limited=True))
    assert view.burst == "500 poin" and view.sustained == "-" and view.drop == "-"
    assert view.status_line == "Dibatasi 20 dtk"
    assert view.not_comparable and view.reason == ""


def test_manual_stop_after_burst_data_keeps_score_with_marker():
    view = score_card(run_session(25, stop="abort"))
    assert view.burst == "500 poin" and view.sustained == "-" and view.drop == "-"
    assert view.status_line == "Dihentikan di detik 25"
    assert view.not_comparable


def test_manual_stop_with_sustained_data_has_both_scores():
    view = score_card(run_session(34, stop="abort"))
    assert view.sustained == "500 poin" and view.drop == "0.0%" and view.not_comparable
    assert view.status_line == "Dihentikan di detik 34"


def test_manual_stop_at_second_one_has_no_score():
    view = score_card(run_session(1, stop="abort"))
    assert columns(view) == ["-", "-", "-"]
    assert view.reason == "Dihentikan di detik 1"
    assert not view.has_score and not view.not_comparable


def test_thermal_stop_with_score_is_marked_not_comparable():
    session = BenchmarkSession("cpu", COND)
    result = None
    for i in range(60):
        result = session.feed(500.0, 99.0, 3.0, now=float(i), temp_is_die=True)
        if result is not None:
            break
    assert result is not None and result.status == Status.THERMAL_STOP
    view = score_card(result)
    assert view.not_comparable == (view.burst != "-")
    assert view.status_line.startswith("Dihentikan karena suhu di detik")


def test_failed_run_has_no_score_and_failure_reason():
    view = score_card(run_session(0, stop="fail"))
    assert columns(view) == ["-", "-", "-"]
    assert view.reason == "Worker error"
    assert view.status_line == "Gagal"


def test_empty_result_without_stop_detail_uses_status_as_reason():
    view = score_card(compute_result("cpu", [], COND, Status.FAILED))
    assert view.reason == "Gagal"


CASES = [(1, "abort", False), (3, "abort", False), (60, None, False), (20, None, True), (34, "abort", False),
         (40, "abort", False), (0, "fail", False)]


@pytest.mark.parametrize("seconds,stop,limited", CASES)
def test_no_score_only_when_both_scores_missing(seconds, stop, limited):
    result = run_session(seconds, limited=limited, stop=stop)
    view = score_card(result)
    both_missing = result.burst is None and result.sustained is None
    assert (view.reason != "") == both_missing
    assert view.has_score == (not both_missing)


@pytest.mark.parametrize("seconds,stop,limited", CASES)
def test_insufficient_phrase_never_appears_in_card_columns(seconds, stop, limited):
    view = score_card(run_session(seconds, limited=limited, stop=stop))
    for text in columns(view) + [view.status_line] + [value for _, value in view.details]:
        assert bm.INSUFFICIENT not in text


def test_unreadable_values_in_details_are_words_not_zero():
    result = compute_result("cpu", [Sample(100.0)] * 60, COND, Status.COMPLETED)
    details = dict(score_card(result).details)
    assert details["Suhu puncak"] == "tidak terbaca" and details["Klok rata-rata"] == "tidak terbaca"
    assert "Kondisi uji" in details


def test_gpu_clock_uses_mhz_and_cpu_uses_ghz():
    cpu = dict(score_card(run_session(60)).details)
    gpu = dict(score_card(run_session(60, kind="gpu")).details)
    assert cpu["Klok rata-rata"] == "3.00 GHz" and gpu["Klok rata-rata"] == "3 MHz"


# PDF tidak berubah: teks report_html() yang tercatat sebelum change ini.
GOLDEN = {
    "completed": "<b>Selesai</b><br>&bull; Skor awal (burst): <b>500 poin</b> | Skor bertahan: <b>500 poin</b> | Penurunan: 0.0%<br>&bull; Suhu puncak: 70.0 &deg;C | Klok rata-rata: 3.00 GHz<br>&bull; Kondisi uji: 60 dtk, 8 thread, charger terpasang, suhu terpantau",
    "limited": "<b>Dibatasi (suhu tidak terpantau)</b> &mdash; dibatasi 20 detik: suhu die tidak terbaca<br>&bull; Skor awal (burst): <b>500 poin</b> | Skor bertahan: <b>data tidak cukup</b> | Penurunan: data tidak cukup<br>&bull; Suhu puncak: 70.0 &deg;C | Klok rata-rata: 3.00 GHz<br>&bull; Kondisi uji: 20 dtk, daya tidak diketahui, suhu tidak terpantau (skor tidak sebanding dengan uji penuh 60 detik)",
    "thermal": "<b>Dihentikan karena suhu</b> &mdash; dihentikan di detik 40 karena suhu (plateau 96)<br>&bull; Skor awal (burst): <b>500 poin</b> | Skor bertahan: <b>500 poin</b> | Penurunan: 0.0%<br>&bull; Suhu puncak: 70.0 &deg;C | Klok rata-rata: 3 MHz<br>&bull; Kondisi uji: 40 dtk, shader penuh, daya tidak diketahui, suhu terpantau, GPU X (skor tidak sebanding dengan uji penuh 60 detik)",
    "manual": "<b>Dihentikan manual</b> &mdash; dihentikan manual di detik 34<br>&bull; Skor awal (burst): <b>500 poin</b> | Skor bertahan: <b>500 poin</b> | Penurunan: 0.0%<br>&bull; Suhu puncak: 70.0 &deg;C | Klok rata-rata: 3.00 GHz<br>&bull; Kondisi uji: 34 dtk, 8 thread, charger terpasang, suhu terpantau (skor tidak sebanding dengan uji penuh 60 detik)",
    "failed": "<b>Gagal</b> &mdash; worker error<br>&bull; Skor awal (burst): <b>data tidak cukup</b> | Skor bertahan: <b>data tidak cukup</b> | Penurunan: data tidak cukup<br>&bull; Suhu puncak: tidak terbaca | Klok rata-rata: tidak terbaca<br>&bull; Kondisi uji: 0 dtk, 8 thread, charger terpasang, suhu terpantau (skor tidak sebanding dengan uji penuh 60 detik)",
}


def golden_results():
    return {
        "completed": compute_result("cpu", samples(60), COND, Status.COMPLETED),
        "limited": compute_result("cpu", samples(20), RunConditions(monitoring="tidak terpantau"), Status.LIMITED,
                                  "dibatasi 20 detik: suhu die tidak terbaca"),
        "thermal": compute_result("gpu", samples(40), RunConditions(gpu_tier="full", renderer="GPU X"),
                                  Status.THERMAL_STOP, "dihentikan di detik 40 karena suhu (plateau 96)"),
        "manual": compute_result("cpu", samples(34), COND, Status.MANUAL_STOP, "dihentikan manual di detik 34"),
        "failed": compute_result("cpu", [], COND, Status.FAILED, "worker error"),
    }


@pytest.mark.parametrize("name", list(GOLDEN))
def test_report_html_is_identical_to_text_recorded_before_the_change(name):
    assert report_html(golden_results()[name]) == GOLDEN[name]
