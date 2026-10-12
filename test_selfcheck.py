"""Pemeriksaan mandiri build (tugas 8.2): lulus pada kode sumber, gagal terdeteksi, dan --self-check keluar dengan kode 0."""
import os
import subprocess
import sys

from fixnow.core import selfcheck

ROOT = os.path.dirname(os.path.abspath(__file__))


def test_import_check_passes_for_the_project():
    assert selfcheck.check_imports() == []


def test_import_check_reports_missing_module():
    failures = selfcheck.check_imports(extra=["modul_yang_tidak_ada_xyz"])
    assert len(failures) == 1 and "modul_yang_tidak_ada_xyz" in failures[0]


def test_data_files_exist_in_source_tree():
    assert selfcheck.check_data_files() == []


def test_missing_data_file_is_reported():
    failures = selfcheck.check_data_files(resolve=lambda rel: os.path.join(ROOT, "tidak_ada", rel))
    assert len(failures) == len(selfcheck.REQUIRED_DATA)


def test_sensor_hub_check_passes_with_fake_hub():
    from fixnow.sensors import hub as hubmod
    from fixnow.sensors.hub import SensorHub
    from test_sensor_hub import FakeSource

    def factory():
        return SensorHub(sources=[FakeSource(hubmod.CPU_FREQ, {"cpu_ghz": 3.0, "cpu_base_mhz": 1300.0})])

    assert selfcheck.check_sensor_hub(factory) == []


def test_sensor_hub_check_reports_failure():
    def broken():
        raise RuntimeError("hub rusak")

    failures = selfcheck.check_sensor_hub(broken)
    assert len(failures) == 1 and "hub rusak" in failures[0]


def test_self_check_flag_exits_zero_without_opening_a_window():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", FIXNOW_DISABLE_BG_MONITOR="1")
    result = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "--self-check"], env=env, cwd=ROOT,
                            capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip().endswith("OK")
