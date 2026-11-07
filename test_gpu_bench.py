"""Beban benchmark GPU: sumber shader, penyesuaian batch, penurunan tingkat pada iGPU lemah, dan kegagalan render."""
from unittest import mock

import pytest

import main
from fixnow.core import benchmark as bench
from fixnow.core import gpu_bench
from fixnow.core.gl_probe import GlProbeResult


class FakeGl:
    def __init__(self):
        self.draws = 0
        self.finished = 0

    def glBegin(self, mode):
        pass

    def glEnd(self):
        self.draws += 1

    def glVertex2f(self, x, y):
        pass

    def glViewport(self, *a):
        pass

    def glFinish(self):
        self.finished += 1


def make_renderer(tier="full"):
    r = gpu_bench.GpuBenchRenderer(tier)
    r._gl = FakeGl()
    r._program = mock.Mock()
    r._fbo = mock.Mock()
    return r


def test_unknown_tier_is_rejected():
    with pytest.raises(ValueError):
        gpu_bench.GpuBenchRenderer("ultra")


def test_fragment_source_uses_tier_iterations_and_glsl_120():
    full = gpu_bench.fragment_source("full")
    light = gpu_bench.fragment_source("light")
    assert "#version 120" in full and f"i < {gpu_bench.ITERATIONS['full']};" in full
    assert f"i < {gpu_bench.ITERATIONS['light']};" in light
    assert gpu_bench.ITERATIONS["full"] > gpu_bench.ITERATIONS["light"]


def test_run_batch_draws_batch_size_units_and_finishes_gpu():
    r = make_renderer()
    r._batch = 7
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 0.05]):
        assert r.run_batch() == 7
    assert r._gl.draws == 7 and r._gl.finished == 1
    assert r.units_done == 7


def test_batch_grows_when_gpu_is_fast_and_shrinks_when_slow():
    r = make_renderer()
    r._batch = 10
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 0.005]):  # 5 ms: terlalu cepat
        r.run_batch()
    assert r._batch == 100
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 0.5]):  # 500 ms: terlalu lambat
        r.run_batch()
    assert r._batch == 10


def test_batch_never_below_one_or_above_max():
    r = make_renderer()
    r._batch = 1
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 5.0]):
        r.run_batch()
    assert r._batch == 1
    r._batch = 4000
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 0.0001]):
        r.run_batch()
    assert r._batch == gpu_bench.MAX_BATCH


def test_warm_up_downgrades_slow_full_tier_to_light():
    r = make_renderer("full")
    with mock.patch.object(r, "setup") as setup, mock.patch.object(gpu_bench.time, "perf_counter",
                                                                   side_effect=[0.0, 0.0, 0.8, 0.8, 0.0, 0.01]):
        # setup() dipalsukan; renderer tetap memakai FBO/program tiruan.
        setup.side_effect = lambda: (setattr(r, "_program", mock.Mock()), setattr(r, "_fbo", mock.Mock()))
        assert r.warm_up() is True
    assert r.tier == "light"
    assert r.units_done == 0 and r._batch == 1


def test_warm_up_keeps_full_tier_on_normal_gpu():
    r = make_renderer("full")
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 0.0, 0.02, 0.02]):
        assert r.warm_up() is False
    assert r.tier == "full" and r.units_done == 0


def test_warm_up_never_downgrades_light():
    r = make_renderer("light")
    with mock.patch.object(gpu_bench.time, "perf_counter", side_effect=[0.0, 0.0, 2.0, 2.0]):
        assert r.warm_up() is False
    assert r.tier == "light"


def test_release_drops_gpu_objects():
    r = make_renderer()
    r.release()
    assert r._program is None and r._fbo is None


# ---- kegagalan render di dalam paintGL: uji gagal, aplikasi hidup ----
def test_shader_failure_in_paint_marks_benchmark_failed_without_crash(qtbot):
    probe = GlProbeResult(True, "", "4.6.0", "Renderer Tiruan")
    tab = main.GpuStressTesterTab(gl_probe=lambda: probe)
    qtbot.addWidget(tab)
    tab.monitor_timer.stop()
    tab.anim_timer.stop()
    tab.start_benchmark()
    assert tab.is_benchmark_running and tab.canvas.bench_mode
    with mock.patch.object(gpu_bench.GpuBenchRenderer, "setup", side_effect=RuntimeError("fragment shader gagal dikompilasi")):
        tab.canvas.paintGL()  # _guard menangkap, memancarkan render_failed
    assert not tab.is_benchmark_running
    r = tab.benchmark_result
    assert r.status == bench.Status.FAILED and "shader gagal" in r.stop_detail
    assert not tab.btn_benchmark.isEnabled() and not tab.btn_toggle.isEnabled()
    assert "Rendering 3D gagal" in tab.lbl_verdict_banner.text()
    assert tab.canvas._failed


def test_canvas_benchmark_flags_roundtrip(qtbot):
    canvas = main.GpuStressCanvas()
    qtbot.addWidget(canvas)
    canvas.start_benchmark("light")
    assert canvas.bench_mode and canvas.bench_tier == "light" and canvas.bench_units == 0
    canvas.stop_benchmark()
    assert not canvas.bench_mode
