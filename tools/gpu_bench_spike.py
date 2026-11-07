"""Pengukuran awal benchmark GPU: unit/detik, durasi satu draw, ukuran batch, dan variasi antar-ulangan.

Dipakai untuk menentukan jumlah iterasi shader tiap tingkat dan mendokumentasikannya di docs/benchmark.md.
Jalankan: python tools/gpu_bench_spike.py [detik_per_ulangan] [ulangan] [tingkat]
Biarkan monitor GPU (Task Manager > GPU atau nvidia-smi) terbuka untuk melihat beban GPU saat berjalan.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtGui import QGuiApplication, QOffscreenSurface, QOpenGLContext  # noqa: E402

from fixnow.core import gpu_bench  # noqa: E402


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    tiers = sys.argv[3].split(",") if len(sys.argv) > 3 else ["full", "light"]

    app = QGuiApplication(sys.argv)  # noqa: F841 - harus hidup selama konteks dipakai
    surface = QOffscreenSurface()
    surface.create()
    ctx = QOpenGLContext()
    assert ctx.create(), "konteks OpenGL tidak dapat dibuat"
    assert ctx.makeCurrent(surface), "konteks OpenGL tidak dapat diaktifkan"
    f = ctx.functions()
    print("GL_VERSION :", f.glGetString(0x1F02))
    print("GL_RENDERER:", f.glGetString(0x1F01))

    for tier in tiers:
        rates = []
        for i in range(reps):
            r = gpu_bench.GpuBenchRenderer(tier)
            r.setup()
            r.warm_up()  # pemanasan: kompilasi, alokasi, kalibrasi tingkat
            t0 = time.perf_counter()
            units = 0
            worst = 0.0
            while time.perf_counter() - t0 < seconds:
                units += r.run_batch()
                worst = max(worst, r.last_batch_s)
            rate = units / (time.perf_counter() - t0)
            rates.append(rate)
            print(f"{tier} ulangan {i + 1}: {rate:,.1f} unit/dtk | batch terakhir {r._batch} unit | batch terlama {worst * 1000:.0f} ms"
                  f" | satu unit ~{1000 / rate:.2f} ms", flush=True)
            r.release()
        spread = (max(rates) - min(rates)) / (sum(rates) / len(rates)) * 100
        print(f"  -> {tier}: variasi {spread:.1f}%", flush=True)
    ctx.doneCurrent()


if __name__ == "__main__":
    main()
