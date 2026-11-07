# Design

## Context

Motivasi ada di proposal.md. Kondisi kode saat ini:

- `ThermalCpuStressTab` (`main.py:2301`) menjalankan thread Python yang meng-hash blok 280 KB dengan SHA-256 dan menambah penghitung `ops`. Timer 1 detik (`_on_dynamic_tick`) membaca selisih `ops`, suhu, dan klok dari `SensorHub.snapshot()`. Proteksi suhu berhenti seketika di `cur_t >= 95.0` (`main.py:2618`) dan dilewati bila `is_ambient`.
- `GpuStressTesterTab` (`main.py:3118`) memakai `GpuStressCanvas`, `QOpenGLWidget` dengan fungsi tetap OpenGL 1.x lewat `ctypes` ke `opengl32.dll` dan display list sampai ~32.000 poligon. Proteksi di `main.py:3579` berhenti seketika di 92°C.
- `fixnow/core/gl_probe.py` memutuskan OpenGL layak bila versi >= 2.0 dan renderer bukan "GDI Generic" atau "Microsoft Basic Render Driver". Hasilnya sudah dipakai untuk menonaktifkan GPU Stress.
- `report_generator._aggregate_live_diagnostics` (`report_generator.py:842`) membaca atribut tab (`peak_temp`, `baseline_temp`, `cdm_widget.scores`). Bila stress test belum jalan, PDF tetap mencetak "Suhu Operasional Normal".
- Admin tidak ditangani di sini (ditunda). Pada akun non-admin, `snap.is_ambient_only` dapat bernilai benar sehingga suhu die tidak ada.

## Goals / Non-Goals

**Goals:**
- Skor CPU dan GPU yang reproducible di mesin yang sama dan jujur tentang kondisi ujinya.
- Berjalan di Windows 10/11 x64 pada CPU dan GPU lama sampai baru tanpa dependensi baru.
- Logika skor dan penjaga suhu berupa kode murni yang dapat diuji tanpa GUI dan tanpa perangkat keras.

**Non-Goals:**
- Skor yang sebanding antar-model CPU atau GPU berbeda (tidak ada normalisasi atau peringkat).
- Penyimpanan hasil, riwayat, atau perbandingan otomatis.
- Mengubah perilaku stress test bebas selain proteksi suhu yang baru.
- Menjalankan aplikasi sebagai Administrator secara default.

## Decisions

**D1. Logika murni di `fixnow/core/`, GUI tipis.** Dua modul baru: `thermal_guard.py` (mesin keadaan penjaga suhu) dan `benchmark.py` (dataclass `BenchmarkResult`, perhitungan skor dari sampel per detik, teks untuk PDF). Tab hanya memberi sampel tiap tick 1 detik dan menampilkan hasil. Alternatif: menaruh logika di tab seperti kode sekarang. Ditolak karena logika suhu dan skor tidak dapat diuji tanpa Qt.

**D2. Penjaga suhu: jendela 4 detik dengan median.** `ThermalGuard.feed(temp, now)` mengembalikan `CONTINUE` atau `STOP`.
- Pembacaan >= 95°C membuka jendela dengan suhu awal `T0`. Pembacaan < 95°C pada detik mana pun membatalkan jendela.
- Pada detik ke-4, uji berhenti bila median tiga pembacaan terakhir tidak lebih rendah dari `T0`. Median meredam derau sensor ±1°C; plateau di atas 95°C dan kenaikan menghentikan uji, penurunan nyata tidak.
- Batas mutlak: pembacaan >= 100°C menghentikan uji seketika tanpa jendela, karena 4 detik di Tjmax umum (100°C) terlalu berisiko.
- Hanya menerima suhu die valid; pembacaan ambient tidak diberikan ke penjaga. Satu instans per uji, dibuat ulang tiap mulai.
- Alternatif: ambang per-CPU dari Tjmax. Ditolak karena Tjmax tidak tersedia andal di semua CPU dan menambah kerumitan; 95°C dan 100°C berlaku universal.

**D3. Benchmark CPU memakai proses pekerja, bukan thread.** Beban campuran (integer, floating point, aliran memori) tidak dapat memuat semua inti lewat thread Python karena GIL; hashlib melepas GIL tetapi tidak mencakup floating point. Maka: satu proses pekerja per thread logis, kernel di `fixnow/core/bench_worker.py` yang tidak mengimpor Qt. Pekerja dijalankan sebagai `<exe> --bench-worker <shm> <indeks>` (pengembangan: `python -m fixnow.core.bench_worker`), **bukan** lewat `multiprocessing`: pada build PyInstaller, spawn mengimpor ulang skrip utama sehingga seluruh aplikasi dimuat di tiap anak. Penghitung unit, bendera berhenti, dan detak jantung induk ada di `multiprocessing.shared_memory`; pekerja berhenti sendiri bila induk tidak berdetak 10 detik, dan induk memakai `terminate()`/`kill()` sebagai cadangan, sehingga tidak ada proses yatim. Penghitung dibaca lewat `memoryview` bertipe `Q` (satu operasi 8 byte; pembacaan `struct` terbukti bisa "sobek" pada kelipatan 256 dan membuat pekerja sehat dianggap mati), dan `healthy()` mengingat pekerja yang pernah terlihat berjalan. Pekerja berprioritas di bawah normal. Pengukuran (docs/benchmark.md): 100% CPU, variasi 0,4%; memori ~4 MB per proses di mode pengembangan dan ~48 MB di build beku (hook PyInstaller memuat QtCore), sehingga `start_runner` memakai mode thread bila RAM kosong kurang dari pekerja x 50 MB x 1,5.
- Alternatif: `multiprocessing` spawn. Ditolak karena impor ulang aplikasi di build beku.
- Alternatif: thread dengan kernel hashlib/zlib. Tanpa floating point sehingga bertentangan dengan spec, 88-92% CPU, variasi 8,5%. Dipertahankan sebagai **cadangan** bila proses gagal dijalankan: hasil ditandai "mode terbatas (thread)" di kondisi uji.
- Satu unit kerja = satu blok kernel tetap; skor = unit per detik jumlah semua pekerja.

**D4. Perhitungan skor.** Sampel per detik `(unit/detik, suhu, klok)`. Skor burst = rerata detik 1-10; skor bertahan = rerata 20 detik terakhir; penurunan = `(burst - bertahan) / burst`. Detik 0 dibuang sebagai pemanasan. Bila uji berhenti sebelum data cukup (< 5 detik terukur untuk burst, < 30 detik terukur untuk bertahan agar jendelanya tidak tumpang tindih dengan burst), bagian itu ditulis "data tidak cukup", bukan angka; burst dari 5-9 detik tetap dilaporkan sebagai skor parsial bersama status uji. Dua skor yang dilaporkan adalah rerata, bukan puncak, supaya derau satu detik tidak menggeser hasil.

**D5. Benchmark GPU: shader pada FBO tetap.** Di dalam konteks `QOpenGLWidget` yang sudah ada, render ke `QOpenGLFramebufferObject` 1280x720, quad layar penuh dengan fragment shader beriterasi (GLSL 1.20 agar jalan di GL 2.1 sampai compat 4.x). Jumlah iterasi per tingkat tetap: penuh (GL >= 3.0) dan ringan (GL 2.x). Kerja dibagi dalam batch draw pendek, tiap batch diakhiri `glFinish` dan diukur dengan `perf_counter`, supaya waktu yang diukur adalah waktu GPU nyata. Skor = unit kerja per detik; burst, bertahan, penurunan dihitung sama dengan D4.
- Batch dibuat pendek (target < 100 ms di iGPU) agar tidak memicu Windows TDR (reset driver bila satu draw > ~2 detik).
- Alternatif: menambah poligon pada mesh lama. Ditolak: tetap dibatasi CPU/driver dan FPS tergantung ukuran jendela.
- Alternatif: kernel compute (OpenCL/CUDA). Ditolak: dependensi dan tidak ada di iGPU lama.

**D6. Tingkat GPU dari probe.** `GlProbeResult` ditambah `tier` (`full`, `light`, `none`) diturunkan dari versi: >= 3.0 penuh, 2.x ringan, selain itu `none` (perilaku nonaktif yang ada tetap). Tingkat dicetak di kondisi uji karena skor `light` tidak sebanding dengan `full`.

**D7. Tanpa suhu die.** Bila `snap.is_ambient_only` atau suhu die `None` saat tombol benchmark ditekan, durasi dibatasi 20 detik, banner peringatan muncul, hasil berstatus `limited`, dan log mencatat model, sensor, serta `is_admin()`. Keputusan ini dibaca sekali di awal uji; bila suhu die tiba-tiba hilang di tengah uji, uji berlanjut sampai batas 20 detik terlewati lalu berhenti.

**D8. PDF membaca hasil dari atribut tab.** Mengikuti pola yang ada: `tab_thermal_stress.benchmark_result` dan tab GPU `benchmark_result` bertipe `BenchmarkResult | None`. `None` menghasilkan "Belum diuji"; tab GPU dengan `tier == none` menghasilkan "Tidak tersedia". Hasil hidup selama proses aplikasi; tidak ada penyimpanan, sesuai keputusan.

**D9. Tombol benchmark dan stress bebas saling mengunci.** Hanya satu uji berbeban penuh aktif dalam satu waktu per tab; pindah tab atau minimize menghentikan benchmark mengikuti perilaku stress yang ada (`is_busy()` dan `on_deactivated()`).

## Risks / Trade-offs

- [Pada build beku, pekerja adalah exe yang sama dan harus berhenti sebelum memuat aplikasi; antivirus juga bisa curiga pada exe yang menjalankan dirinya berulang] → penanganan `--bench-worker` di baris paling awal `main.py` sebelum impor berat, plus uji manual dari exe hasil build (bukan hanya `python main.py`).
- [Memori kecil: banyak proses pekerja di laptop RAM sempit] → pemeriksaan RAM kosong sebelum memilih mode proses (~48 MB per pekerja di build beku); cadangan thread (D3) bila RAM kurang atau proses gagal.
- [Laptop hybrid: konteks OpenGL Qt berjalan di iGPU sementara telemetri dari dGPU, atau sebaliknya] → hasil mencantumkan `GL_RENDERER` yang dipakai di kondisi uji supaya jelas GPU mana yang diuji; tidak memaksa pemilihan GPU di perubahan ini.
- [TDR atau driver reset di iGPU lemah] → batch pendek (D5); `render_failed` yang ada menangani kegagalan konteks dan menandai uji gagal tanpa menjatuhkan aplikasi.
- [Skor berubah antar-sesi karena beban latar, daya baterai, atau mode hemat daya] → kondisi uji mencatat charger dan mode pemantauan; skor tidak dijanjikan sebanding bila kondisinya berbeda.
- [Sensor die tidak ada di akun non-admin] → mode terbatas 20 detik (D7); perangkat yang terkena dilaporkan lewat log.
- [Berkas `main.py` dan `report_generator.py` juga diubah `holistic-quality-uplift`] → gabungkan setelah change itu, atau rebase; perubahan di sini dibuat sekecil mungkin pada kode lama.
- [Angka skor tidak punya satuan baku] → ditampilkan sebagai "poin" tanpa klaim perbandingan antar-model; teknisi membandingkan dua laporan perangkat yang sama.

## Open Questions

- Jumlah iterasi shader dan ukuran kernel CPU final ditentukan lewat pengukuran di laptop pengembangan (target: skor stabil dalam variasi < 3% antar-ulangan, dan satu draw GPU < 100 ms di iGPU). Nilai disimpan sebagai konstanta; tidak mengubah spec atau pembagian tugas.
