# Tasks

## 1. Penjaga Suhu (logika murni)

- [x] 1.1 Buat `fixnow/core/thermal_guard.py` berisi `ThermalGuard` (ambang 95°C, jendela 4 detik, median tiga pembacaan terakhir, batas mutlak 100°C) dan `test_thermal_guard.py`; verifikasi `pytest test_thermal_guard.py` lulus untuk skenario spec: turun di bawah 95°C membatalkan jendela, plateau 96°C 4 detik berhenti, fluktuasi ±1°C dengan median lebih rendah lanjut, 100°C berhenti seketika, jendela baru terbuka bila menembus lagi.
- [x] 1.2 Pasang `ThermalGuard` di `ThermalCpuStressTab._on_dynamic_tick` menggantikan `cur_t >= 95.0` (`main.py:2618`) dan di `GpuStressTesterTab._on_dynamic_tick` menggantikan `gpu_temp >= 92.0` (`main.py:3579`), hanya untuk suhu die non-ambient, dan buat instans baru tiap uji dimulai; verifikasi dengan tes yang memberi `ThermalGuard` palsu/suhu tiruan bahwa stress bebas CPU dan GPU berhenti pada plateau 96°C setelah 4 tick dan tidak berhenti pada 93°C, dan banner "PROTEKSI DARURAT" tampil.
- [x] 1.3 Ubah teks banner dan docstring GPU (`main.py:3124`) dari 92°C ke aturan baru; verifikasi dengan `grep` tidak ada lagi ">= 92" atau "≥ 92" di `main.py`.

## 2. Skor dan Hasil Benchmark (logika murni)

- [x] 2.1 Buat `fixnow/core/benchmark.py`: dataclass `BenchmarkResult` (skor burst, skor bertahan, penurunan, suhu puncak, klok rata-rata, kondisi uji, status akhir) dan fungsi hitung dari sampel per detik (buang detik 0, burst = detik 1-10, bertahan = 20 detik terakhir, "data tidak cukup" bila sampel kurang); verifikasi `test_benchmark_score.py` lulus untuk uji penuh, dihentikan sebelum 10 detik, dihentikan di detik 40, dan suhu/klok `None`.
- [x] 2.2 Tambah pembaca kondisi uji (charger via `psutil.sensors_battery`, desktop tanpa baterai, mode pemantauan suhu penuh/tidak terpantau) dan pemformat teks PDF ("Belum diuji", "Tidak tersedia", skor, penanda status); verifikasi tes untuk charger terpasang, baterai, dan desktop.

## 3. Benchmark CPU

- [x] 3.1 Spike pengukuran: tulis `fixnow/core/bench_worker.py` (kernel campuran integer, floating point, memori; tanpa impor Qt) dan ukur di laptop ini bahwa N proses `spawn` memuat semua inti ~100% dan memori per proses; catat angka dan keputusan (proses vs cadangan thread) di `docs/benchmark.md`. Verifikasi: skor ulang 3 kali bervariasi < 3% dan CPU total > 95%.
- [x] 3.2 Implementasikan jalur proses pekerja (memori bersama untuk penghitung, bendera berhenti, dan detak jantung; `terminate()` cadangan; penanganan `--bench-worker` paling awal di `main.py`) dan cadangan thread "mode terbatas" bila `spawn` gagal; verifikasi tes pekerja berhenti dan tidak ada proses anak tersisa setelah `shutdown()`.
- [x] 3.3 Tambahkan tombol "Jalankan Benchmark" dan tampilan hasil di `ThermalCpuStressTab`: 60 detik, semua thread logis, kontrol durasi/thread terkunci, `ThermalGuard` aktif, hasil tersimpan di `self.benchmark_result`, saling mengunci dengan stress bebas, berhenti saat pindah tab atau minimize (`is_busy()`/`on_deactivated()`); verifikasi tes UI offscreen bahwa tombol memulai, mengunci kontrol, dan mengisi `benchmark_result` memakai pekerja/waktu tiruan.
- [x] 3.4 Mode tanpa suhu die: bila `snap.is_ambient_only` atau suhu die `None`, batasi 20 detik, tampilkan banner "suhu tidak terpantau", status `limited`, tulis log (model CPU, sensor gagal, `is_admin()`); verifikasi tes dengan snapshot ambient-only berhenti di 20 detik dan log berisi ketiga informasi.
- [x] 3.5 Uji build beku: bangun dengan `build_exe.bat` lalu jalankan benchmark CPU dari exe; verifikasi tidak muncul jendela kedua, tidak ada proses yatim setelah aplikasi ditutup, dan hasil tercatat di `docs/benchmark.md`.

## 4. Benchmark GPU

- [x] 4.1 Perluas `GlProbeResult` di `fixnow/core/gl_probe.py` dengan `tier` (`full` >= 3.0, `light` 2.x, `none`); verifikasi `test_gl_probe.py` diperbarui dan lulus untuk versi 4.6, 3.0, 2.1, 1.1, string tak terbaca, dan renderer Microsoft Basic.
- [x] 4.2 Spike pengukuran: shader fragment beriterasi pada FBO 1280x720 di `GpuStressCanvas` dengan batch draw pendek + `glFinish`; ukur di GPU ini bahwa beban GPU naik tinggi (kolom 3D load SensorHub), satu draw < 100 ms, dan skor ulang bervariasi < 3%; catat konstanta iterasi tiap tingkat di `docs/benchmark.md`.
- [x] 4.3 Implementasikan benchmark GPU di `GpuStressTesterTab`: tombol "Jalankan Benchmark", 60 detik, skor unit kerja per detik, burst/bertahan/penurunan, `ThermalGuard`, mode tanpa suhu 20 detik, hasil di `self.benchmark_result` dengan tingkat dan `GL_RENDERER`; tombol nonaktif dengan penjelasan bila tier `none`; verifikasi tes dengan kanvas/sampel tiruan, plus jalankan manual di laptop ini sampai selesai.
- [x] 4.4 Penanganan kegagalan: bila `render_failed` terpicu saat benchmark, hentikan dengan status gagal tanpa menjatuhkan aplikasi; verifikasi tes dengan kegagalan terinjeksi (pola `test_gl_probe.py`/`test_hub_injection.py`).

## 5. Laporan PDF

- [x] 5.1 Di `report_generator._aggregate_live_diagnostics`, baca `tab_thermal_stress.benchmark_result` dan `tab_gpu_stress.benchmark_result` dan tambahkan baris benchmark CPU dan GPU ("Belum diuji" bila `None`, "Tidak tersedia" bila tier `none`, skor + kondisi uji + status bila ada); verifikasi `test_report_export_suite.py` diperluas untuk tiga keadaan (belum diuji, selesai, dihentikan/dibatasi) dan tidak mencetak angka saat belum diuji.
- [x] 5.2 Ekspor PDF contoh dengan benchmark selesai dan satu tanpa benchmark dari aplikasi; verifikasi manual bahwa baris tampil rapi di A4 dan penanda "dibatasi"/"dihentikan karena suhu" terbaca (lampirkan ke `docs/benchmark.md`).

## 6. Dokumentasi dan Integrasi

- [x] 6.1 Lengkapi `docs/benchmark.md`: cara membaca skor, aturan membandingkan dua PDF (kondisi uji harus sama), perilaku proteksi suhu, arti "dibatasi", dan cara melaporkan perangkat tanpa sensor suhu; verifikasi tautan dan angka sesuai spike 3.1 dan 4.2.
- [x] 6.2 Jalankan seluruh suite (`pytest`) dan `ruff check`; verifikasi semua lulus dan tes yang bergantung pada proteksi lama (92/95°C seketika) sudah diperbarui, lalu cek ulang `test_ui_audit.py` dan `test_window_sizes.py` untuk tombol baru di layar 1366x768.
- [x] 6.3 Uji manual lintas kondisi di laptop ini: benchmark penuh CPU dan GPU, berhenti manual, pindah tab saat jalan, mode non-admin (suhu tidak terpantau); verifikasi hasil dicatat di `docs/benchmark.md`. Perangkat lain (iGPU lama, AMD E1) dicatat sebagai belum diuji bila tidak tersedia.

## Workflow follow-up

- Gabungkan setelah atau selaras dengan `holistic-quality-uplift` (berkas `main.py` dan `report_generator.py` sama).
- Archive change setelah ditinjau.
