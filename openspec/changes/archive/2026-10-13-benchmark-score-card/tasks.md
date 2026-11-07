# Tasks

Aturan kerja: semua penulisan hanya di `FixNowDiagnostic-V5\`. Jalankan `openspec` dan `git` dari folder ini, bukan dari folder induk. Setiap tugas yang mengubah kode diakhiri `pytest` dan `ruff check` hijau. Catat hasil uji di perangkat nyata hanya bila benar-benar dilakukan; yang belum diuji ditulis "belum diuji", bukan dicentang.

## 1. Logika Kartu Skor (tanpa Qt)

- [x] 1.1 Tambahkan `ScoreCardView` dan `score_card(result)` di `fixnow/core/benchmark.py` sesuai design D1 dan D4: kolom Awal, Bertahan, Turun ("-" bila `None`), baris status, alasan, penanda tidak sebanding, dan daftar baris detail; verifikasi dengan `test_benchmark_score_card.py` yang mencakup status selesai, dibatasi, dihentikan suhu, dihentikan manual dengan dan tanpa data cukup, gagal, serta hasil kosong
- [x] 1.2 Pastikan "Belum ada skor" hanya muncul bila `burst` dan `sustained` sama-sama `None`, dan frasa "data tidak cukup" tidak muncul di kolom kartu; verifikasi dengan tes yang memeriksa teks setiap kolom pada hasil dari `BenchmarkSession` nyata, bukan string karangan
- [x] 1.3 Verifikasi PDF tidak berubah: jalankan `test_benchmark_score.py` dan `test_report_benchmark.py` tanpa mengubahnya dan tambahkan satu tes yang membandingkan keluaran `report_html()` untuk setiap status dengan teks yang tercatat sebelum change

## 2. Widget Kartu Skor

- [x] 2.1 Buat `BenchmarkScoreCard` di `fixnow/ui/` (tiga kolom, baris status, tombol "Detail" yang melipat daftar detail, terlipat secara bawaan) memakai token warna dan `set_state`; verifikasi dengan tes offscreen untuk keadaan ada skor, tanpa skor, dan sebagian skor, termasuk teks penanda tidak sebanding yang terbaca tanpa bergantung warna
- [x] 2.2 Tambahkan tes buka dan tutup detail: bawaan tertutup, klik membuka, klik lagi menutup, dan nilai yang tidak terbaca tampil "tidak terbaca" bukan nol; verifikasi tes lulus

## 3. Pemasangan di Tab CPU dan GPU

- [x] 3.1 Di tab CPU, ganti `lbl_benchmark_result` dengan `BenchmarkScoreCard` di bawah `lbl_verdict_banner` dan `lbl_benchmark_warning`, isi dari `score_card(result)`, dan sembunyikan saat uji baru dimulai; verifikasi dengan tes yang menyelesaikan benchmark tiruan dan memeriksa kartu tampil serta tersembunyi lagi pada uji berikutnya
- [x] 3.2 Ganti nilai `or 0` pada kartu metrik ke-4 tab CPU dengan "-" bila tidak ada skor (design D5); verifikasi dengan tes untuk hasil tanpa skor ("-") dan dengan skor (angka skor Bertahan)
- [x] 3.3 Di tab GPU, pasang `BenchmarkScoreCard` dengan susunan yang sama; verifikasi dengan tes offscreen yang memakai hasil GPU tiruan, termasuk tingkat "ringan" dan benchmark dinonaktifkan karena OpenGL
- [x] 3.4 Verifikasi kartu tampil pada edisi teknisi dan publik: jalankan tes tab dengan `FIXNOW_EDITION=teknisi` dan `publik`; verifikasi isi kartu identik di keduanya
- [x] 3.5 Jalankan `test_ui_audit.py`, `test_ui_lint.py`, dan `test_window_sizes.py`; verifikasi semuanya lulus dan verdict card tetap muat pada 1366x768 skala 125% dengan detail terlipat (tangkapan layar offscreen disimpan di `docs/screenshots/`)

## 4. Dokumentasi dan Integrasi

- [x] 4.1 Perbarui `docs/benchmark.md` dengan cara membaca kartu skor, arti "-" dan "Belum ada skor", dan penanda tidak sebanding; verifikasi isi sesuai perilaku yang dicoba di aplikasi
- [x] 4.2 Jalankan seluruh suite (`pytest`, `ruff check`) dan `tools/parity_probe.py`; verifikasi tidak ada tes atau baris parity yang turun dari kondisi sebelum change, dan catat jumlah tes baru
  - Catatan: `pytest` 402 lulus (baseline rilis 6.1.0: 354) dan `ruff` bersih. `tools/parity_probe.py` baris 41 diperbarui untuk penjaga suhu 6.1.0 (plateau 96°C dengan jam tiruan); probe penuh 56 Lulus, 3 Belum diuji (baris manual 7, 21, 52), 2 N/A, 0 Gagal; `update_parity_matrix.py` menghasilkan 59 Lulus, 2 N/A, 0 Gagal, sama dengan v6.0.0.
- [x] 4.3 Coba benchmark CPU di GUI yang berjalan: selesai penuh, dihentikan di detik 1, dan dihentikan di tengah; catat hasil dan tangkapan layar di `docs/benchmark.md`. Benchmark GPU, mode dibatasi dengan sensor ambient asli, dan iGPU atau CPU lama dicatat "belum diuji" bila tidak sempat dilakukan

## Workflow follow-up

- Tentukan nomor versi rilis (6.1.1 atau 6.2.0) dan bangun ulang kedua edisi lewat `tools/make_release.py` setelah change ini selesai.
- Arsipkan change ini setelah tinjauan pemilik produk selesai.
