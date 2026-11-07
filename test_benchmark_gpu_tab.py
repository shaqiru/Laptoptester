"""Tab GPU: tombol benchmark, tingkat shader, proteksi suhu, mode tanpa suhu die, kegagalan render, dan hasil untuk PDF."""
import logging
from unittest import mock

import pytest

import main
from fixnow.core import benchmark as bench
from fixnow.core.gl_probe import GlProbeResult
from fixnow.sensors.hub import SensorSnapshot

_CLOCK = iter(range(10, 10_000_000))
UNITS_PER_TICK = 20


def die_snap(temp=70.0, clock=1200):
    return SensorSnapshot(gpu_temp=None, is_ambient_only=False, cpu_ghz=3.0, ready=frozenset({"thermal", "gpu"}),
                          gpu={"nvml_temp": temp, "clock_mhz": clock, "gpu_name": "GPU Tiruan", "load_3d": 99.0})


def ambient_snap():
    return SensorSnapshot(cpu_temp=30.0, cpu_temp_source="ACPI Ambient (tiruan)", is_ambient_only=True, cpu_ghz=3.0,
                          ready=frozenset({"thermal", "gpu"}), gpu={"gpu_name": "GPU Tiruan"})


@pytest.fixture
def tab(qtbot):
    probe = GlProbeResult(True, "", "4.6.0", "Renderer Tiruan")
    t = main.GpuStressTesterTab(gl_probe=lambda: probe)
    qtbot.addWidget(t)
    t.monitor_timer.stop()
    t.anim_timer.stop()
    # Tanpa konteks OpenGL nyata di uji: kanvas hanya mencatat perintah mulai/berhenti.
    t.canvas.start_benchmark = mock.Mock(side_effect=lambda tier: setattr(t.canvas, "bench_tier", tier))
    t.canvas.stop_benchmark = mock.Mock()
    t.canvas.bench_units = 0
    return t


def drive(tab, snap, ticks):
    with mock.patch.object(main, "_guard_clock", lambda: float(next(_CLOCK))), \
            mock.patch.object(tab.hub, "snapshot", return_value=snap):
        for _ in range(ticks):
            tab.canvas.bench_units += UNITS_PER_TICK
            tab._on_dynamic_tick()


def start(tab, snap):
    with mock.patch.object(tab.hub, "snapshot", return_value=snap):
        tab.start_benchmark()


def test_start_locks_controls_and_starts_canvas_benchmark(tab):
    start(tab, die_snap())
    assert tab.is_benchmark_running
    tab.canvas.start_benchmark.assert_called_once_with("full")
    assert not tab.btn_benchmark.isEnabled() and not tab.combo_duration.isEnabled() and not tab.combo_intensity.isEnabled()
    assert tab.btn_toggle.text() == "Hentikan Benchmark GPU"
    assert tab.anim_timer.isActive()
    tab.stop_stress_test()


def test_runs_60_seconds_and_fills_result_with_tier_and_renderer(tab):
    start(tab, die_snap(72.0, 1500))
    drive(tab, die_snap(72.0, 1500), 59)
    assert tab.is_benchmark_running
    drive(tab, die_snap(72.0, 1500), 1)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.kind == "gpu" and r.status == bench.Status.COMPLETED and r.conditions.duration_s == 60
    assert r.burst == UNITS_PER_TICK and r.sustained == UNITS_PER_TICK
    assert r.peak_temp == 72.0 and r.avg_clock == 1500
    assert r.conditions.gpu_tier == "full" and r.conditions.renderer == "Renderer Tiruan"
    tab.canvas.stop_benchmark.assert_called_once()
    assert tab.btn_benchmark.isEnabled() and tab.btn_toggle.text() == "Mulai Stress Test GPU"
    assert tab.anim_timer.isActive() and tab.anim_timer.interval() == 33
    card = tab.benchmark_card
    assert card.isVisibleTo(tab) and card.lbl_status.text() == "Selesai 60 dtk" and not card.details_open()
    assert [lbl.text() for lbl in card.lbl_values] == [f"{UNITS_PER_TICK} poin", f"{UNITS_PER_TICK} poin", "0.0%"]
    detail = " ".join(card.detail_texts())
    assert "shader penuh" in detail and "Renderer Tiruan" in detail


def test_downgraded_tier_from_canvas_is_recorded(tab):
    start(tab, die_snap())
    tab.canvas.bench_tier = "light"  # warm_up menurunkan tingkat pada iGPU lemah
    drive(tab, die_snap(), 60)
    assert tab.benchmark_result.conditions.gpu_tier == "light"
    assert tab.benchmark_card.isVisibleTo(tab) and "shader ringan" in " ".join(tab.benchmark_card.detail_texts())


def test_unavailable_gpu_disables_benchmark_with_reason(qtbot):
    probe = GlProbeResult(False, "hanya renderer bawaan Windows", "1.1.0", "GDI Generic")
    t = main.GpuStressTesterTab(gl_probe=lambda: probe)
    qtbot.addWidget(t)
    t.monitor_timer.stop()
    assert not t.btn_benchmark.isEnabled()
    assert "renderer bawaan" in t.btn_benchmark.toolTip()
    t.start_benchmark()
    assert not t.is_benchmark_running


def test_benchmark_and_stress_are_mutually_exclusive(tab):
    start(tab, die_snap())
    tab.start_stress_test()
    assert not tab.is_stress_running
    tab.stop_stress_test()
    assert not tab.is_benchmark_running
    tab.start_stress_test()
    tab.start_benchmark()
    assert not tab.is_benchmark_running
    tab.stop_stress_test()


def test_toggle_button_stops_benchmark_with_manual_status(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 12)
    tab.toggle_stress_test()
    assert not tab.is_benchmark_running
    assert tab.benchmark_result.status == bench.Status.MANUAL_STOP and tab.benchmark_result.conditions.duration_s == 12


def test_plateau_96_stops_with_thermal_status_and_partial_score(tab):
    start(tab, die_snap(70.0))
    drive(tab, die_snap(70.0), 15)
    drive(tab, die_snap(96.0), 5)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.THERMAL_STOP and r.burst == UNITS_PER_TICK
    assert tab.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT")


def test_93_degrees_does_not_stop(tab):
    start(tab, die_snap(93.0))
    drive(tab, die_snap(93.0), 59)
    assert tab.is_benchmark_running
    tab.stop_stress_test()


def test_ambient_only_limits_to_20_seconds_warns_and_logs(tab, caplog):
    with caplog.at_level(logging.WARNING, logger="fixnow.core"):
        start(tab, ambient_snap())
    assert tab.lbl_benchmark_warning.isVisibleTo(tab)
    log_text = " ".join(rec.getMessage() for rec in caplog.records)
    assert "GPU Tiruan" in log_text and "admin=" in log_text
    drive(tab, ambient_snap(), 20)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.LIMITED and r.conditions.duration_s == 20 and r.peak_temp is None
    assert r.conditions.monitoring == "tidak terpantau"


def test_render_failure_marks_result_failed_without_crash(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 5)
    tab._on_render_failed("RuntimeError: shader gagal")
    assert not tab.is_benchmark_running
    assert tab.benchmark_result.status == bench.Status.FAILED
    assert "shader gagal" in tab.benchmark_result.stop_detail
    assert not tab.btn_benchmark.isEnabled()
    assert "Rendering 3D gagal" in tab.lbl_verdict_banner.text()


def test_pause_view_does_not_stop_rendering_during_benchmark(tab):
    start(tab, die_snap())
    tab.pause_view()
    assert tab.anim_timer.isActive()
    tab.stop_stress_test()


def test_rate_uses_real_elapsed_time_not_tick_count(tab):
    start(tab, die_snap())
    clock = iter([0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0])  # tick lambat: 2 detik per tick
    with mock.patch.object(main, "_guard_clock", lambda: next(clock)), \
            mock.patch.object(tab.hub, "snapshot", return_value=die_snap()):
        for _ in range(6):
            tab.canvas.bench_units += 40
            tab._on_dynamic_tick()
    tab.stop_stress_test()
    rates = [s.rate for s in tab.benchmark_result.samples]
    assert rates[0] == 40.0  # tick pertama dianggap 1 detik
    assert rates[1:] == [20.0] * 5  # 40 unit per 2 detik


def test_new_benchmark_clears_previous_result(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 60)
    assert tab.benchmark_result is not None
    start(tab, die_snap())
    assert tab.benchmark_result is None and not tab.benchmark_card.isVisibleTo(tab)
    tab.stop_stress_test()


def test_no_score_shows_dash_card_with_reason(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 1)
    tab.stop_stress_test()
    card = tab.benchmark_card
    assert card.isVisibleTo(tab) and card.lbl_no_score.isVisibleTo(tab) and card.lbl_reason.text() == "Dihentikan di detik 1"
    assert not card._columns.isVisibleTo(tab)


def test_limited_run_shows_marker_on_gpu_card(tab):
    start(tab, ambient_snap())
    drive(tab, ambient_snap(), 20)
    card = tab.benchmark_card
    assert card.lbl_status.text() == "Dibatasi 20 dtk" and card.lbl_marker.isVisibleTo(tab)
    assert [lbl.text() for lbl in card.lbl_values][1:] == ["-", "-"]


def test_card_stays_hidden_when_benchmark_disabled_by_opengl(qtbot):
    probe = GlProbeResult(False, "hanya renderer bawaan Windows", "1.1.0", "GDI Generic")
    t = main.GpuStressTesterTab(gl_probe=lambda: probe)
    qtbot.addWidget(t)
    t.monitor_timer.stop()
    t.start_benchmark()
    assert not t.is_benchmark_running and not t.benchmark_card.isVisibleTo(t)


@pytest.mark.parametrize("edition_key", ["teknisi", "publik"])
def test_card_content_identical_in_both_editions(tab, monkeypatch, edition_key):
    from fixnow.edition import _DEFINITIONS
    monkeypatch.setattr(main, "EDITION", _DEFINITIONS[edition_key])
    start(tab, die_snap(72.0, 1500))
    drive(tab, die_snap(72.0, 1500), 60)
    card = tab.benchmark_card
    assert card.isVisibleTo(tab) and card.lbl_status.text() == "Selesai 60 dtk"
    assert [lbl.text() for lbl in card.lbl_values] == [f"{UNITS_PER_TICK} poin", f"{UNITS_PER_TICK} poin", "0.0%"]
    assert card.detail_texts()[0] == "Suhu puncak: 72.0 °C"
