# Proposal

## Why

Stress test CPU dan GPU sekarang hanya memberi verdict stabil atau throttling dalam satu sesi. Tidak ada skor tetap yang bisa dicetak, sehingga teknisi tidak punya angka nyata untuk menunjukkan ke pelanggan bahwa performa naik setelah laptop dibersihkan atau pasta termalnya diganti. Beban GPU saat ini (mesh sampai ~32.000 poligon lewat display list OpenGL 1.x) terlalu ringan untuk GPU modern dan FPS-nya dibatasi driver atau CPU, jadi tidak menantang dan tidak bisa menjadi benchmark. Proteksi suhu juga berhenti seketika di 95°C (CPU) dan 92°C (GPU), terlalu keras untuk CPU modern yang memang menyentuh 95°C sesaat saat boost.

## What Changes

- Menambah mode **Benchmark** terpisah di tab stress CPU dan tab stress GPU: satu tombol "Jalankan Benchmark", sekitar 60 detik, semua thread logis, tanpa pilihan durasi atau thread. Stress test bebas yang ada tetap untuk uji ketahanan.
- Benchmark CPU memakai beban campuran integer, floating point, dan memori (bukan hanya SHA-256) agar tidak bergantung pada instruksi SHA-NI dan tetap berjalan di CPU lama sampai terbaru. Melaporkan skor burst (10 detik pertama), skor bertahan (20 detik terakhir), persentase penurunan, suhu puncak, dan klok rata-rata.
- Benchmark GPU memakai beban fragment shader berat pada framebuffer luar layar dengan resolusi tetap, tanpa VSync, sehingga skor tidak bergantung ukuran jendela. Tiga tingkat otomatis menurut probe OpenGL: shader penuh (GL 3.0+), shader ringan (GL 2.x), atau dinonaktifkan dengan penjelasan. Skor berupa waktu untuk pekerjaan tetap, bukan FPS. GPU boleh sampai throttle.
- Proteksi suhu baru untuk CPU dan GPU, berlaku di benchmark maupun stress test bebas: ambang 95°C dengan jendela 4 detik; uji lanjut bila suhu kembali di bawah 95°C atau lebih rendah dari suhu awal jendela (toleransi ±1°C), selain itu dihentikan. Menggantikan henti seketika 95°C (CPU) dan 92°C (GPU).
- Bila suhu die tidak terbaca (sensor hanya ambient), benchmark tetap berjalan tetapi dibatasi 20 detik dengan peringatan, dan log mencatat model CPU/GPU, sensor yang gagal, dan status admin.
- Uji yang dihentikan karena suhu tetap menyimpan skor parsial dengan penanda "dihentikan di detik X karena suhu".
- Laporan PDF mendapat bagian benchmark: skor, kondisi uji (durasi, thread, charger, mode pemantauan suhu), dan status akhir. Bila belum dijalankan tertulis "Belum diuji", tidak pernah angka tebakan.
- Di luar cakupan: penyimpanan hasil, perbandingan otomatis sebelum/sesudah (dilakukan manual oleh teknisi dari dua PDF), dan menjalankan aplikasi sebagai Administrator secara default.

## Capabilities

### New Capabilities
- `hardware-benchmark`: Benchmark CPU dan GPU berdurasi tetap yang menghasilkan skor burst, skor bertahan, dan kondisi uji yang dapat dibandingkan antar-laporan, termasuk tingkat kemampuan GPU dan mode tanpa sensor suhu.
- `thermal-protection`: Aturan penghentian otomatis uji berbeban penuh (benchmark dan stress test bebas, CPU dan GPU) berdasarkan suhu 95°C dengan jendela 4 detik.

### Modified Capabilities
- `diagnostic-report-pdf`: Menambah bagian hasil benchmark pada tabel pengujian, termasuk status "Belum diuji" dan penanda uji yang dihentikan atau dibatasi.

## Impact

- `main.py`: `ThermalCpuStressTab` (worker beban, tombol benchmark, proteksi suhu di `main.py:2618`), `GpuStressTesterTab` dan `GpuStressCanvas` (renderer shader luar layar, proteksi di `main.py:3579`), tampilan hasil benchmark.
- `report_generator.py`: `_aggregate_live_diagnostics` membaca skor dan status benchmark dari tab; template HTML menambah baris benchmark.
- `fixnow/core/gl_probe.py`: hasil probe diperluas dengan tingkat kemampuan shader.
- Modul baru di `fixnow/` untuk logika murni (penjaga suhu, perhitungan skor) agar dapat diuji tanpa GUI.
- Tes baru untuk penjaga suhu, perhitungan skor, dan bagian PDF; tes yang ada (`test_gl_probe.py`, `test_report_export_suite.py`, `test_throttle_verdict.py`) diperiksa.
- Tidak ada dependensi baru. Change `holistic-quality-uplift` menyentuh berkas yang sama dan masih berjalan, sehingga urutan penggabungan perlu dijaga.
