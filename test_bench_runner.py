"""Tes runner benchmark CPU: proses pekerja berjalan, berhenti bersih, tidak meninggalkan proses yatim, dan cadangan thread."""
import subprocess
import sys
import time
from unittest import mock

import psutil
import pytest

from fixnow.core import bench_runner as br
from fixnow.core import bench_worker as bw


def _wait_units(runner, minimum=1, timeout=15.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        runner.beat()
        if runner.total_units() >= minimum:
            return True
        time.sleep(0.1)
    return False


def test_process_runner_produces_units_and_stops_cleanly():
    r = br.ProcessBenchmarkRunner(2)
    r.start()
    pids = [p.pid for p in r._procs]
    try:
        assert _wait_units(r, 4)
        assert r.healthy()
        assert r.alive_count() == 2
    finally:
        r.stop()
    assert r.alive_count() == 0
    assert all(not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE for pid in pids)


def test_stop_is_idempotent():
    r = br.ProcessBenchmarkRunner(1)
    r.start()
    r.stop()
    r.stop()


def test_worker_stops_when_parent_heartbeat_stops():
    # Induk "mati": detak jantung tidak pernah berubah, pekerja keluar sendiri setelah batas waktu.
    from multiprocessing import shared_memory
    shm = shared_memory.SharedMemory(create=True, size=bw.shm_size(1))
    shm.buf[:bw.shm_size(1)] = bytes(bw.shm_size(1))
    try:
        t0 = time.monotonic()
        done = bw.worker_loop(shm.buf, 0, heartbeat_timeout_s=0.5)
        assert done >= 8
        assert time.monotonic() - t0 < 5
    finally:
        shm.close()
        shm.unlink()


def test_worker_stops_on_stop_flag():
    from multiprocessing import shared_memory
    shm = shared_memory.SharedMemory(create=True, size=bw.shm_size(1))
    shm.buf[:bw.shm_size(1)] = bytes(bw.shm_size(1))
    bw._write_u64(shm.buf, bw.STOP_SLOT, 1)
    try:
        assert bw.worker_loop(shm.buf, 0) == 0
    finally:
        shm.close()
        shm.unlink()


def test_cli_rejects_bad_arguments():
    assert bw.run_cli(["--bench-worker"]) == 2
    assert bw.run_cli(["--bench-worker", "nama_tidak_ada", "x"]) == 2
    assert bw.run_cli(["--bench-worker", "nama_shm_tidak_ada_123", "0"]) == 3


def test_main_entry_handles_worker_flag_before_heavy_imports():
    out = subprocess.run([sys.executable, "main.py", "--bench-worker", "nama_shm_tidak_ada_123", "0"],
                         capture_output=True, timeout=60)
    assert out.returncode == 3  # keluar dari run_cli, tidak membuka aplikasi


def test_worker_command_frozen_uses_flag():
    with mock.patch.object(sys, "frozen", True, create=True):
        cmd = br.worker_command("abc", 3)
    assert cmd[1:] == [bw.FLAG_ARG, "abc", "3"]


def test_unit_kernel_is_deterministic_in_work_not_value_dependent():
    buf = bytearray(range(256)) * (192 * 1024 // 256)
    t0 = time.perf_counter()
    bw.run_unit(buf, 1)
    assert time.perf_counter() - t0 < 1.0


def test_fallback_to_threads_when_process_start_fails():
    with mock.patch.object(br.ProcessBenchmarkRunner, "start", side_effect=OSError("tiruan")):
        r = br.start_runner(2)
    try:
        assert r.mode == br.MODE_THREAD
        assert _wait_units(r, 2)
        assert r.healthy()
    finally:
        r.stop()
    assert r.alive_count() == 0


def test_thread_runner_stops():
    r = br.ThreadBenchmarkRunner(2)
    r.start()
    time.sleep(0.3)
    r.stop()
    assert r.alive_count() == 0


@pytest.mark.parametrize("n", [1, 3])
def test_runner_scales_worker_count(n):
    r = br.ProcessBenchmarkRunner(n)
    r.start()
    try:
        assert _wait_units(r, n)
        assert r.alive_count() == n
    finally:
        r.stop()


def test_low_memory_falls_back_to_thread_mode():
    with mock.patch.object(br, "enough_memory_for_processes", return_value=False):
        r = br.start_runner(2)
    try:
        assert r.mode == br.MODE_THREAD
    finally:
        r.stop()


def test_memory_check_thresholds():
    fake = mock.Mock(available=(8 * br.WORKER_MEMORY_MB * br.MEMORY_HEADROOM) * 1024 * 1024)
    with mock.patch("psutil.virtual_memory", return_value=fake):
        assert br.enough_memory_for_processes(8)
        assert not br.enough_memory_for_processes(9)
    with mock.patch("psutil.virtual_memory", side_effect=RuntimeError("x")):
        assert br.enough_memory_for_processes(64)


def test_u64_slots_roundtrip_across_byte_boundaries():
    # Regresi: pembacaan struct "sobek" pada 255 -> 256 membuat pekerja sehat dianggap mati di detik ~30.
    from multiprocessing import shared_memory
    shm = shared_memory.SharedMemory(create=True, size=bw.shm_size(2))
    try:
        for value in (0, 1, 255, 256, 65535, 65536, 2**32 - 1, 2**32, 2**48 + 12345, 2**63):
            bw._write_u64(shm.buf, bw.COUNTER_BASE, value)
            assert bw._read_u64(shm.buf, bw.COUNTER_BASE) == value
        assert bw._read_u64(shm.buf, bw.COUNTER_BASE + 1) == 0
    finally:
        shm.close()
        shm.unlink()


def test_healthy_keeps_worker_marked_once_progress_was_seen():
    r = br.ProcessBenchmarkRunner(1)
    r.start()
    try:
        assert _wait_units(r, 2)
        r._started_at -= br.SPAWN_GRACE_S + 1  # lewati masa tenggang
        assert r.healthy()
        assert 0 in r._progressed
        # pembacaan sesaat bernilai 0 tidak boleh membuat pekerja yang sudah terlihat berjalan dianggap mati
        with mock.patch.object(bw, "_read_u64", return_value=0):
            assert r.healthy()
    finally:
        r.stop()
