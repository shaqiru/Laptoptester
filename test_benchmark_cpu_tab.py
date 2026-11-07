"""Tab CPU: tombol benchmark, penguncian kontrol, proteksi suhu, mode tanpa suhu die, dan hasil untuk PDF."""
import logging
from unittest import mock

import pytest

import main
from fixnow.core import benchmark as bench
from fixnow.sensors.hub import SensorSnapshot

_CLOCK = iter(range(10, 10_000_000))


class FakeRunner:
    mode = "proses"

    def __init__(self, workers, healthy=True):
        self.workers = workers
        self._units = 0
        self._healthy = healthy
        self.stopped = False
        self.beats = 0

    def beat(self):
        self.beats += 1
        self._units += 100

    def total_units(self):
        return self._units

    def healthy(self):
        return self._healthy

    def stop(self):
        self.stopped = True

    def alive_count(self):
        return 0 if self.stopped else self.workers


def die_snap(temp=70.0):
    return SensorSnapshot(cpu_temp=temp, cpu_temp_source="CPU Package (tiruan)", is_ambient_only=False, cpu_ghz=3.0,
                          device_specs={"cpu": "CPU Tiruan"}, ready=frozenset({"thermal", "cpu_freq"}))


def ambient_snap():
    return SensorSnapshot(cpu_temp=30.0, cpu_temp_source="ACPI Ambient (tiruan)", is_ambient_only=True, cpu_ghz=3.0,
                          device_specs={"cpu": "CPU Tiruan"}, ready=frozenset({"thermal", "cpu_freq"}))


@pytest.fixture
def tab(qtbot):
    t = main.ThermalCpuStressTab()
    qtbot.addWidget(t)
    t.monitor_timer.stop()
    runners = []

    def factory(workers):
        r = FakeRunner(workers)
        runners.append(r)
        return r

    t._runner_factory = factory
    t.runners = runners
    return t


def drive(tab, snap, ticks):
    with mock.patch.object(main, "_guard_clock", lambda: float(next(_CLOCK))), \
            mock.patch.object(tab.hub, "snapshot", return_value=snap):
        for _ in range(ticks):
            tab._on_dynamic_tick()


def start(tab, snap):
    with mock.patch.object(tab.hub, "snapshot", return_value=snap):
        tab.start_benchmark()


def test_benchmark_start_locks_controls_and_enables_stop(tab):
    start(tab, die_snap())
    assert tab.is_benchmark_running
    assert not tab.btn_start.isEnabled() and not tab.btn_benchmark.isEnabled()
    assert not tab.combo_duration.isEnabled() and not tab.combo_threads.isEnabled()
    assert tab.btn_stop.isEnabled()
    assert not tab.lbl_benchmark_warning.isVisibleTo(tab)
    tab.stop_stress_test()


def test_benchmark_runs_60_seconds_then_fills_result(tab):
    start(tab, die_snap(72.0))
    drive(tab, die_snap(72.0), 59)
    assert tab.is_benchmark_running
    drive(tab, die_snap(72.0), 1)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.COMPLETED and r.conditions.duration_s == 60
    assert r.burst == 100 and r.sustained == 100 and r.peak_temp == 72.0
    assert tab.runners[0].stopped
    assert tab.btn_start.isEnabled() and tab.btn_benchmark.isEnabled() and tab.combo_threads.isEnabled()
    assert tab.benchmark_card.isVisibleTo(tab) and tab.benchmark_card.lbl_status.text() == "Selesai 60 dtk"
    assert [lbl.text() for lbl in tab.benchmark_card.lbl_values] == ["100 poin", "100 poin", "0.0%"]
    assert not tab.benchmark_card.details_open()
    assert tab.val_metric4.text() == "100 poin"
    assert tab.lbl_verdict_banner.text() == "✓ Benchmark selesai"


def test_benchmark_uses_all_logical_threads_without_choices(tab):
    import psutil
    start(tab, die_snap())
    assert tab.runners[0].workers == psutil.cpu_count(logical=True)
    tab.stop_stress_test()


def test_benchmark_and_stress_are_mutually_exclusive(tab):
    start(tab, die_snap())
    tab.start_stress_test()
    assert not tab.is_stress_running
    tab.stop_stress_test()
    tab.start_stress_test()
    tab.start_benchmark()
    assert not tab.is_benchmark_running
    tab.stop_stress_test()


def test_stop_button_and_tab_switch_abort_benchmark_with_manual_status(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 12)
    tab.stop_stress_test()  # dipanggil juga oleh MainWindow.switch_tab dan closeEvent
    assert not tab.is_benchmark_running
    assert tab.benchmark_result.status == bench.Status.MANUAL_STOP
    assert tab.benchmark_result.conditions.duration_s == 12
    assert tab.runners[0].stopped


def test_benchmark_plateau_96_stops_with_thermal_status(tab):
    start(tab, die_snap(70.0))
    drive(tab, die_snap(70.0), 15)
    drive(tab, die_snap(96.0), 5)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.THERMAL_STOP
    assert tab.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT")
    assert tab.runners[0].stopped


def test_benchmark_93_degrees_does_not_stop(tab):
    start(tab, die_snap(93.0))
    drive(tab, die_snap(93.0), 59)
    assert tab.is_benchmark_running
    tab.stop_stress_test()


def test_ambient_only_limits_to_20_seconds_warns_and_logs(tab, caplog):
    with caplog.at_level(logging.WARNING, logger="fixnow.core"):
        start(tab, ambient_snap())
    assert tab.lbl_benchmark_warning.isVisibleTo(tab)
    assert "tidak terpantau" in tab.lbl_benchmark_warning.text()
    log_text = " ".join(rec.getMessage() for rec in caplog.records)
    assert "CPU Tiruan" in log_text and "ACPI Ambient" in log_text and "admin=" in log_text
    drive(tab, ambient_snap(), 19)
    assert tab.is_benchmark_running
    drive(tab, ambient_snap(), 1)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.LIMITED and r.conditions.duration_s == 20
    assert r.conditions.monitoring == "tidak terpantau" and r.peak_temp is None
    assert tab.benchmark_card.lbl_marker.isVisibleTo(tab) and "tidak sebanding" in tab.benchmark_card.lbl_marker.text().lower()


def constant_sensor_snap():
    """Zona ACPI konstan: pembaca tidak memberi angka suhu, hanya alasan, dan menandai sensor sebagai ambient."""
    return SensorSnapshot(cpu_temp=None, cpu_temp_source="Sensor suhu ruangan saja (zona ACPI konstan)", is_ambient_only=True,
                          cpu_ghz=3.0, device_specs={"cpu": "CPU Tiruan"}, ready=frozenset({"thermal", "cpu_freq"}))


def test_constant_sensor_without_number_is_limited_like_ambient(tab):
    start(tab, constant_sensor_snap())
    assert tab.lbl_benchmark_warning.isVisibleTo(tab)
    drive(tab, constant_sensor_snap(), 20)
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.LIMITED and r.conditions.duration_s == 20
    assert r.conditions.monitoring == "tidak terpantau" and r.peak_temp is None


def test_unhealthy_process_workers_fall_back_to_thread_mode(tab):
    first = FakeRunner(4, healthy=False)
    tab._runner_factory = lambda workers: first
    start(tab, die_snap())
    fallback = FakeRunner(4)
    with mock.patch.object(main, "start_runner", return_value=fallback) as sr:
        drive(tab, die_snap(), 1)
    sr.assert_called_once_with(4, prefer_process=False)
    assert first.stopped and tab.is_benchmark_running
    assert tab._bench_runner is fallback
    tab.stop_stress_test()


def test_worker_death_midway_fails_without_crashing(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 10)
    tab.runners[0]._healthy = False
    drive(tab, die_snap(), 1)
    assert not tab.is_benchmark_running
    assert tab.benchmark_result.status == bench.Status.FAILED
    assert tab.runners[0].stopped


def test_runner_factory_failure_shows_message_and_keeps_app_alive(tab):
    def boom(workers):
        raise OSError("tiruan")

    tab._runner_factory = boom
    start(tab, die_snap())
    assert not tab.is_benchmark_running
    assert "gagal dimulai" in tab.lbl_verdict_banner.text()
    assert tab.btn_benchmark.isEnabled()


def test_new_benchmark_clears_previous_result(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 60)
    assert tab.benchmark_result is not None
    start(tab, die_snap())
    assert tab.benchmark_result is None and not tab.benchmark_card.isVisibleTo(tab)
    tab.stop_stress_test()


def test_card_shows_after_finish_and_hides_again_on_next_run(tab):
    assert not tab.benchmark_card.isVisibleTo(tab)
    start(tab, die_snap())
    assert not tab.benchmark_card.isVisibleTo(tab)
    drive(tab, die_snap(), 60)
    assert tab.benchmark_card.isVisibleTo(tab)
    start(tab, die_snap())
    assert not tab.benchmark_card.isVisibleTo(tab)
    tab.stop_stress_test()
    assert tab.benchmark_card.isVisibleTo(tab)


def test_metric_card_shows_dash_not_zero_when_no_score(tab):
    start(tab, die_snap())
    drive(tab, die_snap(), 1)
    tab.stop_stress_test()
    r = tab.benchmark_result
    assert r.burst is None and r.sustained is None
    assert tab.val_metric4.text() == "-"
    assert tab.sub_metric4_info.text() == bench.STATUS_LABEL[r.status]
    assert tab.benchmark_card.lbl_no_score.isVisibleTo(tab) and tab.benchmark_card.lbl_reason.text() == "Dihentikan di detik 1"


def test_metric_card_shows_burst_when_only_burst_exists(tab):
    start(tab, ambient_snap())
    drive(tab, ambient_snap(), 20)
    r = tab.benchmark_result
    assert r.burst is not None and r.sustained is None
    assert tab.val_metric4.text() == f"{r.burst:,.0f} poin"


@pytest.mark.parametrize("edition_key", ["teknisi", "publik"])
def test_card_content_identical_in_both_editions(tab, monkeypatch, edition_key):
    from fixnow.edition import _DEFINITIONS
    monkeypatch.setattr(main, "EDITION", _DEFINITIONS[edition_key])
    start(tab, die_snap(72.0))
    drive(tab, die_snap(72.0), 60)
    card = tab.benchmark_card
    snapshot = ([lbl.text() for lbl in card.lbl_values], card.lbl_status.text(), card.lbl_reason.text(), card.detail_texts())
    assert card.isVisibleTo(tab)
    assert snapshot[0] == ["100 poin", "100 poin", "0.0%"] and snapshot[1] == "Selesai 60 dtk"
    assert snapshot[3][0] == "Suhu puncak: 72.0 °C"
