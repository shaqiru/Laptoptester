"""Laporan PDF: baris benchmark CPU dan GPU ("Belum diuji", "Tidak tersedia", selesai, dihentikan suhu, dibatasi)."""
import os
import re
import types

import pytest

import report_generator
from fixnow.core import benchmark as bench
from fixnow.core.gl_probe import GlProbeResult


def _series(rates):
    return [bench.Sample(r, 70.0, 3.0) for r in rates]


def _result(kind, status, rates, **cond):
    base = dict(threads=8, power="charger", monitoring="penuh")
    if kind == "gpu":
        base.update(threads=0, gpu_tier="full", renderer="Renderer Tiruan")
    base.update(cond)
    return bench.compute_result(kind, _series(rates), bench.RunConditions(**base), status)


def fake_window(cpu_result=None, gpu_result=None, gl=None):
    cpu_tab = types.SimpleNamespace(benchmark_result=cpu_result)
    gpu_tab = types.SimpleNamespace(benchmark_result=gpu_result, gl=gl or GlProbeResult(True, "", "4.6.0", "Renderer Tiruan"))
    return types.SimpleNamespace(tab_thermal_stress=cpu_tab, tab_gpu_stress=gpu_tab)


def rows(window):
    return {i["component"]: i["description"] for i in report_report(window)}


def report_report(window):
    return report_generator.benchmark_report_items(window)


def visible(text):
    return re.sub(r"<[^>]+>", "", text)


def test_not_tested_rows_have_no_score_numbers():
    r = rows(fake_window())
    assert set(r) == {"Benchmark CPU", "Benchmark GPU"}
    for text in r.values():
        assert "Belum diuji" in text
        assert not any(ch.isdigit() for ch in visible(text))


def test_window_without_benchmark_tabs_is_still_not_tested():
    r = rows(types.SimpleNamespace())
    assert all("Belum diuji" in t for t in r.values())


def test_gpu_without_opengl_says_unavailable_with_reason():
    gl = GlProbeResult(False, "hanya renderer bawaan Windows (GDI Generic), driver grafis belum terpasang", "1.1.0", "GDI Generic")
    r = rows(fake_window(gl=gl))
    assert "Tidak tersedia" in r["Benchmark GPU"] and "driver grafis belum terpasang" in r["Benchmark GPU"]
    assert "Belum diuji" in r["Benchmark CPU"]


def test_completed_benchmarks_show_scores_conditions_and_status():
    cpu = _result("cpu", bench.Status.COMPLETED, [50] + [1000] * 59)
    gpu = _result("gpu", bench.Status.COMPLETED, [5] + [200] * 59)
    r = rows(fake_window(cpu, gpu))
    assert "1,000 poin" in r["Benchmark CPU"] and "Selesai" in r["Benchmark CPU"] and "8 thread" in r["Benchmark CPU"]
    assert "200 poin" in r["Benchmark GPU"] and "shader penuh" in r["Benchmark GPU"] and "Renderer Tiruan" in r["Benchmark GPU"]
    assert "charger terpasang" in r["Benchmark CPU"]


def test_thermal_stop_and_limited_carry_markers_in_pdf_rows():
    stop = bench.compute_result("cpu", _series([1] + [100] * 24), bench.RunConditions(threads=8), bench.Status.THERMAL_STOP,
                                "dihentikan di detik 25 karena suhu")
    lim = bench.compute_result("gpu", [bench.Sample(10.0)] * 20,
                               bench.RunConditions(duration_s=20, gpu_tier="light", monitoring="tidak terpantau"), bench.Status.LIMITED)
    r = rows(fake_window(stop, lim))
    assert "Dihentikan karena suhu" in r["Benchmark CPU"] and "detik 25" in r["Benchmark CPU"]
    assert "tidak sebanding" in r["Benchmark CPU"]
    assert "Dibatasi" in r["Benchmark GPU"] and "suhu tidak terpantau" in r["Benchmark GPU"] and "shader ringan" in r["Benchmark GPU"]


def test_dialog_aggregates_benchmark_rows_after_thermal_row():
    dialog = report_generator.DiagnosticReportExportDialog(main_window=fake_window(
        _result("cpu", bench.Status.COMPLETED, [1] + [500] * 59)))
    names = [i["component"] for i in dialog.test_items]
    assert names.index("Benchmark CPU") == names.index("Suhu CPU & Thermal") + 1
    assert names[names.index("Benchmark CPU") + 1] == "Benchmark GPU"
    by_name = {i["component"]: i["description"] for i in dialog.test_items}
    assert "500 poin" in by_name["Benchmark CPU"] and "Belum diuji" in by_name["Benchmark GPU"]


def test_html_and_real_pdf_contain_benchmark_rows(tmp_path):
    from PySide6.QtWidgets import QApplication  # noqa: F401 - QApplication dibuat conftest
    window = fake_window(_result("cpu", bench.Status.COMPLETED, [1] + [700] * 59))
    items = report_generator.benchmark_report_items(window)
    html = report_generator.generate_report_html(
        specs=report_generator.default_system_specs(), test_results=items, broken_keys=[],
        overall_status_title="HASIL", overall_status_desc="Uji", is_danger=False)
    assert "Benchmark CPU" in html and "Benchmark GPU" in html and "700 poin" in html and "Belum diuji" in html
    out = os.path.join(str(tmp_path), "benchmark.pdf")
    assert report_generator.export_pdf_file(html, out)
    assert os.path.getsize(out) > 5000


@pytest.mark.parametrize("name", ["Benchmark CPU", "Benchmark GPU"])
def test_unmeasured_value_is_never_zero_score(name):
    text = rows(fake_window())[name]
    assert "0 poin" not in text
