"""Tes penjaga suhu: jendela 4 detik di 95°C, median tiga pembacaan, batas mutlak 100°C."""
from fixnow.core.thermal_guard import GuardDecision, ThermalGuard

CONTINUE = GuardDecision.CONTINUE
STOP = GuardDecision.STOP


def run(temps, guard=None):
    """Beri satu pembacaan per detik; kembalikan keputusan tiap detik."""
    guard = guard or ThermalGuard()
    return [guard.feed(t, float(i)) for i, t in enumerate(temps)]


def test_below_threshold_never_stops():
    assert set(run([60, 80, 94.9, 94.9, 94.9, 94.9, 94.9])) == {CONTINUE}


def test_93_degrees_does_not_stop_gpu_or_cpu():
    assert set(run([93.0] * 30)) == {CONTINUE}


def test_plateau_above_95_stops_after_window():
    out = run([96, 96, 96, 96, 96])
    assert out[:4] == [CONTINUE] * 4
    assert out[4] == STOP


def test_stop_reason_is_set_on_plateau():
    g = ThermalGuard()
    run([96] * 5, g)
    assert "tidak turun" in g.stop_reason


def test_dropping_below_95_cancels_window():
    # Naik ke 96 dua detik, turun 94, lalu 96 lagi: jendela baru, tidak berhenti pada detik 4 jendela lama.
    assert set(run([96, 96, 94, 96, 96, 96, 96])) == {CONTINUE}


def test_reentering_window_stops_after_its_own_four_seconds():
    out = run([96, 94, 96, 96, 96, 96, 96])
    assert out[:6] == [CONTINUE] * 6
    assert out[6] == STOP


def test_real_decline_continues():
    # 97 -> 95.5 pada akhir jendela: median tiga pembacaan terakhir lebih rendah dari 97.
    assert set(run([97, 96.8, 96.2, 95.8, 95.5])) == {CONTINUE}


def test_sensor_noise_of_one_degree_with_decline_continues():
    # Bergerak naik-turun 1°C tetapi median akhir (96.0) lebih rendah dari suhu awal (97.0).
    assert set(run([97, 96.5, 97.5, 96.0, 96.0])) == {CONTINUE}


def test_rising_temperature_stops():
    out = run([95.5, 96, 96.5, 97, 97.5])
    assert out[-1] == STOP


def test_hard_limit_stops_immediately():
    g = ThermalGuard()
    assert g.feed(100.0, 0.0) == STOP
    assert "100" in g.stop_reason


def test_hard_limit_without_window():
    assert run([80, 90, 101])[-1] == STOP


def test_continuing_decline_reanchors_window():
    # Turun terus tiap detik: tidak berhenti. Setelah window re-anchor, plateau baru tetap berhenti.
    out = run([99, 98.5, 98, 97.5, 97, 96.5, 96, 96, 96, 96, 96, 96, 96, 96])
    assert out[:6] == [CONTINUE] * 6
    assert out[-1] == STOP


def test_window_flag():
    g = ThermalGuard()
    assert not g.window_open
    g.feed(96, 0.0)
    assert g.window_open
    g.feed(90, 1.0)
    assert not g.window_open


def test_custom_threshold():
    g = ThermalGuard(warn_c=90.0, hard_limit_c=95.0)
    out = [g.feed(91, float(i)) for i in range(5)]
    assert out[-1] == STOP


# ---- penjaga terpasang di tab CPU dan GPU (stress test bebas) ----
from unittest import mock  # noqa: E402

import main  # noqa: E402
from fixnow.sensors.hub import SensorSnapshot  # noqa: E402


_CLOCK = iter(range(1000, 100000))  # satu jam tiruan yang terus berjalan antar-pemanggilan


def _drive_tab(tab, snap, ticks):
    with mock.patch.object(main, "_guard_clock", lambda: float(next(_CLOCK))), \
            mock.patch.object(tab.hub, "snapshot", return_value=snap):
        for _ in range(ticks):
            tab._on_dynamic_tick()


def _cpu_snap(temp):
    return SensorSnapshot(cpu_temp=temp, cpu_temp_source="CPU Package (tiruan)", is_ambient_only=False, cpu_ghz=3.0,
                          ready=frozenset({"thermal"}))


def _gpu_snap(temp):
    return SensorSnapshot(gpu_temp=temp, gpu_temp_source="GPU Die (tiruan)", is_ambient_only=False,
                          gpu={"load_3d": 90.0, "gpu_name": "Tiruan"}, ready=frozenset({"thermal", "gpu"}))


def test_cpu_stress_plateau_96_stops_after_four_ticks(qtbot):
    tab = main.ThermalCpuStressTab()
    qtbot.addWidget(tab)
    tab.monitor_timer.stop()
    tab.start_stress_test()
    _drive_tab(tab, _cpu_snap(96.0), 4)
    assert tab.is_stress_running
    _drive_tab(tab, _cpu_snap(96.0), 1)
    assert not tab.is_stress_running
    assert tab.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT")


def test_cpu_stress_93_degrees_keeps_running(qtbot):
    tab = main.ThermalCpuStressTab()
    qtbot.addWidget(tab)
    tab.monitor_timer.stop()
    tab.start_stress_test()
    _drive_tab(tab, _cpu_snap(93.0), 10)
    assert tab.is_stress_running
    tab.stop_stress_test()


def test_gpu_stress_93_degrees_keeps_running_and_96_plateau_stops(qtbot):
    from fixnow.core.gl_probe import GlProbeResult
    tab = main.GpuStressTesterTab(gl_probe=lambda: GlProbeResult(True, "", "4.6", "Tiruan"))
    qtbot.addWidget(tab)
    tab.monitor_timer.stop()
    tab.start_stress_test()
    _drive_tab(tab, _gpu_snap(93.0), 8)
    assert tab.is_stress_running
    tab._thermal_guard = main.ThermalGuard()
    _drive_tab(tab, _gpu_snap(96.0), 5)
    assert not tab.is_stress_running
    assert tab.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT")
