"""Pengukuran awal benchmark CPU: skor, variasi antar-ulangan, beban CPU total, memori per proses.

Dipakai untuk menentukan konstanta kernel dan mendokumentasikannya di docs/benchmark.md.
Jalankan: python tools/bench_spike.py [detik_per_ulangan] [ulangan]
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psutil  # noqa: E402

from fixnow.core.bench_runner import ProcessBenchmarkRunner, ThreadBenchmarkRunner  # noqa: E402


def measure(runner_cls, seconds):
    n = psutil.cpu_count(logical=True)
    r = runner_cls(n)
    r.start()
    try:
        time.sleep(1.5)  # pemanasan
        u0, t0 = r.total_units(), time.perf_counter()
        psutil.cpu_percent(None)
        mem = []
        while time.perf_counter() - t0 < seconds:
            time.sleep(1.0)
            r.beat()
            if hasattr(r, "_procs"):
                mem = [psutil.Process(p.pid).memory_info().rss / 1e6 for p in r._procs if p.poll() is None]
        cpu = psutil.cpu_percent(None)
        rate = (r.total_units() - u0) / (time.perf_counter() - t0)
        alive = r.alive_count()
    finally:
        r.stop()
    return rate, cpu, mem, alive, n


if __name__ == "__main__":
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 10
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    for cls in (ProcessBenchmarkRunner, ThreadBenchmarkRunner):
        rates = []
        for i in range(reps):
            rate, cpu, mem, alive, n = measure(cls, secs)
            rates.append(rate)
            extra = f" mem/proses {sum(mem) / len(mem):.0f} MB (total {sum(mem):.0f} MB)" if mem else ""
            print(f"{cls.mode} ulangan {i + 1}: {rate:,.0f} unit/dtk, CPU total {cpu:.0f}%, pekerja hidup {alive}/{n}{extra}", flush=True)
        spread = (max(rates) - min(rates)) / (sum(rates) / len(rates)) * 100
        print(f"  -> variasi {spread:.1f}%", flush=True)
