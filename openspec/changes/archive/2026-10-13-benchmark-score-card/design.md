# Design

## Context

Hasil benchmark ditampilkan di tab CPU (`main.py` sekitar baris 2937-2948) dan tab GPU (sekitar 3976-3988) lewat `lbl_benchmark_result`, sebuah `QLabel` rich text yang diisi `bench.report_html(result)`. Fungsi yang sama dipakai `report_generator.py` untuk sel keterangan PDF, jadi layar dan PDF kini berbagi satu teks. Model hasil (`BenchmarkResult`, `Status`) sudah berupa logika murni tanpa Qt di `fixnow/core/benchmark.py`.

Fakta yang membatasi pilihan:
- Skor Bertahan butuh minimal 30 detik data (`MIN_SUSTAINED_TOTAL`), jadi uji dibatasi 20 detik tidak pernah punya skor Bertahan dan Penurunan. Skor Awal butuh minimal 5 sampel setelah detik pertama.
- Tab CPU memakai kartu metrik ke-4 untuk "SKOR BENCHMARK" (`val_metric4`). Tab GPU memakai kartu ke-4 untuk VRAM dan tidak berubah.
- Suite saat ini 354 tes, termasuk `test_ui_audit.py` (satu aksi utama per kartu) dan `test_ui_lint.py`.

## Goals / Non-Goals

**Goals:**
- Teks kartu ditentukan oleh logika murni yang bisa diuji tanpa Qt, satu kali, dipakai kedua tab.
- Satu widget kartu dipakai bersama oleh tab CPU dan GPU.

**Non-Goals:**
- Tidak ada riwayat hasil, perbandingan antar-uji, atau penyimpanan skor ke disk.
- Tidak ada penilaian "normal atau lemah" terhadap skor (butuh data pembanding yang belum ada).
- Tidak mengubah perhitungan skor, proteksi suhu, kondisi uji, atau isi PDF.

## Decisions

**1. Model tampilan terpisah di `benchmark.py`, bukan teks HTML baru.**
Fungsi murni `score_card(result) -> ScoreCardView` mengembalikan dataclass: `burst`, `sustained`, `drop` (sudah berupa teks atau "-"), `status_line`, `reason` (kosong bila ada skor), `not_comparable` (bool), dan daftar baris detail. Widget hanya menggambar view itu.
Alternatif: membangun HTML kedua di samping `report_html()`. Ditolak karena logika kapan skor ada, kapan "-", dan kapan penanda tidak sebanding akan tersebar di string. Dengan dataclass, aturan di spec dapat diuji satu per satu.

**2. `report_html()` tidak disentuh.**
Kontrak spec "PDF tidak berubah" dipenuhi dengan tidak mengedit fungsi itu. Tes yang ada (`test_benchmark_score.py`, `test_report_benchmark.py`) menjadi pagar pengaman. Bagian teks yang kini dipakai bersama (label status, format angka) boleh dipakai ulang oleh kedua jalur lewat fungsi kecil yang sudah ada (`_fmt_score`, `_fmt_optional`, `STATUS_LABEL`), tetapi isi keluaran PDF harus identik.
Alternatif: memecah `report_html()` menjadi bagian-bagian. Ditolak untuk change ini karena risiko mengubah PDF tanpa sengaja lebih besar daripada manfaatnya.

**3. Satu widget `BenchmarkScoreCard` di `fixnow/ui/`, memakai token warna dan `set_state` yang sudah ada.**
Tiga kolom (Awal, Bertahan, Turun), baris status, tombol "Detail" yang melipat daftar baris detail. Dipakai di dua tab dan menggantikan `lbl_benchmark_result` di tempatnya, di bawah `lbl_verdict_banner` dan `lbl_benchmark_warning`.
Status tidak hanya lewat warna: penanda tidak sebanding berupa teks, sesuai prinsip v6.

**4. Aturan isi mengikuti nilai `None` pada hasil, bukan status.**
- "Belum ada skor" bila `burst` dan `sustained` keduanya `None`; alasan dari `stop_detail` atau label status.
- Kolom yang `None` ditulis "-".
- Penanda tidak sebanding bila status bukan `COMPLETED` dan ada minimal satu skor.
Dengan begitu kasus yang belum terpikir (misalnya sustained ada tapi burst `None`) tetap menghasilkan tampilan yang benar tanpa cabang baru.

**5. Kartu metrik ke-4 CPU dipertahankan, hanya diperbaiki nilai nolnya.**
`result.sustained or result.burst or 0` diganti jalur yang menulis "-" bila tidak ada skor. Satuan "poin" tetap karena skor memang tanpa arti baku (lihat `docs/benchmark.md`).

**6. Dua tab memakai kartu yang sama tanpa percabangan edisi.**
Edisi (`fixnow/edition.py`) tidak ditanyakan. Kartu ada di teknisi dan publik.

## Risks / Trade-offs

- [Hasil benchmark kini terlihat dua kali di tab CPU (kartu metrik dan kartu skor)] → Disengaja: satu angka untuk sekilas, kartu untuk rincian. Bila terasa berlebihan saat dicoba, kartu metrik bisa dikembalikan ke fungsi aslinya pada change lanjutan.
- [Tinggi verdict card bertambah dan memicu gulir di layar 1366x768 skala 125%] → Detail terlipat secara bawaan menjaga tinggi tetap kecil. Dicek manual di ukuran itu dan lewat `test_window_sizes.py`.
- [Kartu GPU belum diuji pada perangkat nyata] → Logika kartu diuji dengan hasil tiruan di kedua tab. Pengecekan visual di perangkat nyata tercatat sebagai belum diuji, bukan dicentang.
- [Teks alasan ("Dihentikan di detik 34") bergantung pada `stop_detail` yang formatnya dibuat di tempat lain] → Tes memakai nilai `stop_detail` nyata dari `BenchmarkSession`, bukan string karangan.

## Migration Plan

Tidak ada migrasi data: hasil tidak disimpan. Rilis memakai jalur build biasa (`tools/make_release.py`). Untuk membatalkan, kembalikan `lbl_benchmark_result` ke `report_html()`; tidak ada status lain yang berubah.

## Open Questions

- Nomor versi rilis (6.1.1 atau 6.2.0) ditentukan pemilik produk saat rilis, tidak memengaruhi spec atau tugas.
