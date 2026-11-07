"""Tes skor benchmark: burst, bertahan, penurunan, data tidak cukup, dan teks PDF."""
import dataclasses
import re
from unittest import mock

import pytest

from fixnow.core import benchmark as bm
from fixnow.core.benchmark import BenchmarkResult, Sample, Status, RunConditions, compute_result, report_html

COND = RunConditions(duration_s=60, threads=8, power="charger", monitoring="penuh")


def series(rates, temp=70.0, clock=3.0):
    return [Sample(r, temp, clock) for r in rates]


def test_full_run_burst_sustained_and_drop():
    # detik 0 = pemanasan (dibuang); detik 1-10 = 1000; detik 11-39 = 900; detik 40-59 = 800.
    rates = [50] + [1000] * 10 + [900] * 29 + [800] * 20
    assert len(rates) == 60
    res = compute_result("cpu", series(rates), COND, Status.COMPLETED)
    assert res.burst == 1000
    assert res.sustained == 800
    assert round(res.drop_pct, 1) == 20.0


def test_warmup_second_is_discarded():
    res = compute_result("cpu", series([5000] + [100] * 59), COND, Status.COMPLETED)
    assert res.burst == 100


def test_stopped_before_five_seconds_has_no_burst():
    res = compute_result("cpu", series([10, 100, 100, 100]), COND, Status.MANUAL_STOP)
    assert res.burst is None and res.sustained is None and res.drop_pct is None


def test_stopped_at_second_40_has_burst_and_sustained():
    res = compute_result("cpu", series([10] + [500] * 39), COND, Status.THERMAL_STOP, "plateau 96")
    assert res.burst == 500 and res.sustained == 500 and res.drop_pct == 0.0


def test_stopped_at_second_25_has_burst_only():
    res = compute_result("cpu", series([10] + [500] * 24), COND, Status.THERMAL_STOP)
    assert res.burst == 500 and res.sustained is None and res.drop_pct is None


def test_limited_20_second_run_has_burst_only():
    res = compute_result("cpu", series([10] + [500] * 19), RunConditions(duration_s=20, monitoring="tidak terpantau"),
                         Status.LIMITED)
    assert res.burst == 500 and res.sustained is None


def test_sustained_higher_than_burst_drop_is_zero_not_negative():
    res = compute_result("cpu", series([0] + [100] * 10 + [100] * 19 + [120] * 20), COND, Status.COMPLETED)
    assert res.drop_pct == 0.0


def test_unreadable_temperature_and_clock_are_none_not_zero():
    res = compute_result("cpu", [Sample(100.0)] * 60, COND, Status.COMPLETED)
    assert res.peak_temp is None and res.avg_clock is None
    text = report_html(res)
    assert "tidak terbaca" in text


def test_peak_temp_and_average_clock():
    samples = [Sample(100.0, t, c) for t, c in [(60, 3.0), (80, 3.2), (75, None)]] + [Sample(100.0)] * 10
    res = compute_result("cpu", samples, COND, Status.COMPLETED)
    assert res.peak_temp == 80
    assert round(res.avg_clock, 2) == 3.1


def test_report_not_tested_has_no_numbers():
    text = report_html(None)
    assert "Belum diuji" in text
    visible = re.sub(r"<[^>]+>", "", text)
    assert not any(ch.isdigit() for ch in visible)


def test_report_unavailable_gpu_shows_reason():
    text = report_html(None, unavailable_reason="hanya renderer bawaan Windows")
    assert "Tidak tersedia" in text and "renderer bawaan" in text


def test_report_full_run_contains_scores_and_conditions():
    res = compute_result("cpu", series([50] + [1000] * 59), COND, Status.COMPLETED)
    text = report_html(res)
    assert "Selesai" in text and "1,000 poin" in text and "60 dtk" in text and "8 thread" in text
    assert "charger terpasang" in text and "suhu terpantau" in text
    assert "tidak sebanding" not in text


def test_report_limited_and_thermal_stop_carry_markers():
    lim = compute_result("cpu", series([1] + [10] * 19),
                         RunConditions(duration_s=20, monitoring="tidak terpantau", power="baterai"), Status.LIMITED)
    text = report_html(lim)
    assert "Dibatasi" in text and "suhu tidak terpantau" in text and "baterai" in text and "tidak sebanding" in text
    stop = compute_result("cpu", series([1] + [10] * 14), COND, Status.THERMAL_STOP, "dihentikan di detik 15 karena suhu")
    text = report_html(stop)
    assert "Dihentikan karena suhu" in text and "detik 15" in text


def test_report_escapes_renderer_name():
    cond = RunConditions(duration_s=60, gpu_tier="full", renderer="<b>GPU</b> & Co")
    text = report_html(compute_result("gpu", series([1] + [10] * 59), cond, Status.COMPLETED))
    assert "&lt;b&gt;GPU&lt;/b&gt;" in text and "shader penuh" in text


def test_gpu_tier_light_marker():
    cond = RunConditions(duration_s=60, gpu_tier="light")
    assert "shader ringan" in report_html(compute_result("gpu", series([1] + [10] * 59), cond, Status.COMPLETED))


def test_power_state_variants():
    with mock.patch("psutil.sensors_battery", return_value=None):
        assert bm.read_power_state() == "desktop"
    with mock.patch("psutil.sensors_battery", return_value=mock.Mock(power_plugged=True)):
        assert bm.read_power_state() == "charger"
    with mock.patch("psutil.sensors_battery", return_value=mock.Mock(power_plugged=False)):
        assert bm.read_power_state() == "baterai"
    with mock.patch("psutil.sensors_battery", return_value=mock.Mock(power_plugged=None)):
        assert bm.read_power_state() == "tidak diketahui"
    with mock.patch("psutil.sensors_battery", side_effect=RuntimeError("x")):
        assert bm.read_power_state() == "tidak diketahui"


def test_result_dataclass_is_immutable():
    res = BenchmarkResult(kind="cpu", status=Status.COMPLETED, conditions=COND)
    with pytest.raises(dataclasses.FrozenInstanceError):
        res.burst = 1  # type: ignore[misc]


# ---- BenchmarkSession ----
from fixnow.core.benchmark import BenchmarkSession  # noqa: E402


def _run_session(session, temps, rate=100.0):
    for i, t in enumerate(temps):
        out = session.feed(rate, t, 3.0, float(i), temp_is_die=t is not None)
        if out is not None:
            return out
    return None


def test_session_completes_after_60_seconds():
    s = BenchmarkSession("cpu", RunConditions(threads=8, power="charger"))
    out = _run_session(s, [70.0] * 100)
    assert out.status == Status.COMPLETED
    assert out.conditions.duration_s == 60 and out.conditions.monitoring == "penuh"
    assert out.burst == 100 and out.sustained == 100 and out.peak_temp == 70.0


def test_session_limited_start_stops_at_20_seconds_with_warning_state():
    s = BenchmarkSession("cpu", RunConditions(threads=8), limited=True)
    out = _run_session(s, [None] * 100)
    assert out.status == Status.LIMITED and out.conditions.duration_s == 20
    assert out.conditions.monitoring == "tidak terpantau"
    assert out.peak_temp is None
    assert out.sustained is None


def test_session_thermal_stop_on_plateau_keeps_partial_score_and_detail():
    s = BenchmarkSession("cpu", RunConditions(threads=8))
    out = _run_session(s, [80.0] * 20 + [96.0] * 20)
    assert out.status == Status.THERMAL_STOP
    assert out.conditions.duration_s == 25  # 20 detik normal + jendela 4 detik + detik pembukaan
    assert out.burst == 100 and "detik 25" in out.stop_detail and "suhu" in out.stop_detail
    assert out.peak_temp == 96.0


def test_session_hard_limit_100_stops_immediately():
    s = BenchmarkSession("cpu", RunConditions())
    out = _run_session(s, [70.0, 70.0, 100.0, 70.0])
    assert out.status == Status.THERMAL_STOP and out.conditions.duration_s == 3


def test_session_transient_95_does_not_stop():
    s = BenchmarkSession("cpu", RunConditions())
    temps = [70.0] * 10 + [96.0, 96.0, 94.0, 96.0, 96.0] + [70.0] * 60
    assert _run_session(s, temps).status == Status.COMPLETED


def test_session_losing_die_temp_midway_stops_after_20_unmonitored_seconds():
    s = BenchmarkSession("cpu", RunConditions())
    out = _run_session(s, [70.0] * 10 + [None] * 40)
    assert out.status == Status.LIMITED and out.conditions.duration_s == 30
    assert out.conditions.monitoring == "tidak terpantau"


def test_session_brief_sensor_dropout_recovers():
    s = BenchmarkSession("cpu", RunConditions())
    temps = [70.0] * 10 + [None] * 5 + [70.0] * 60
    out = _run_session(s, temps)
    assert out.status == Status.COMPLETED
    assert out.conditions.monitoring == "tidak terpantau"  # sempat tidak terpantau, tercatat jujur


def test_session_abort_records_manual_stop_with_actual_duration():
    s = BenchmarkSession("cpu", RunConditions())
    _run_session(s, [70.0] * 12)
    out = s.abort()
    assert out.status == Status.MANUAL_STOP and out.conditions.duration_s == 12 and out.burst == 100
    assert s.abort() is out  # idempoten


def test_session_ignores_samples_after_finish():
    s = BenchmarkSession("cpu", RunConditions())
    _run_session(s, [70.0] * 100)
    first = s.result
    assert s.feed(5.0, 70.0, 3.0, 999.0, True) is first


def test_session_fail():
    s = BenchmarkSession("gpu", RunConditions())
    _run_session(s, [70.0] * 3)
    out = s.fail("konteks OpenGL gagal")
    assert out.status == Status.FAILED and "OpenGL" in out.stop_detail


def test_session_ambient_temp_is_not_recorded_as_peak():
    s = BenchmarkSession("cpu", RunConditions(), limited=True)
    for i in range(20):
        out = s.feed(100.0, 30.0, None, float(i), temp_is_die=False)
    assert out.peak_temp is None


def test_duration_defaults_to_sample_count_when_not_given():
    res = compute_result("cpu", series([1] + [10] * 14), RunConditions(threads=4), Status.COMPLETED)
    assert res.conditions.duration_s == 15
    assert "15 dtk" in report_html(res)
