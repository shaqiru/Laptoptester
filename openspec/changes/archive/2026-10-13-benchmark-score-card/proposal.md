# Proposal: Kartu Skor Benchmark

## Why

Setelah benchmark CPU atau GPU selesai, hasilnya tampil di layar sebagai empat baris teks panjang yang sama dengan sel keterangan di PDF (`report_html()`). Skor, suhu, klok, dan kondisi uji bercampur sehingga angka yang paling penting sulit ditemukan. Pada uji yang dihentikan, teks "data tidak cukup" muncul berulang. Kartu metrik ke-4 di tab CPU juga bisa mencetak "0 poin" saat tidak ada skor, yang menyesatkan. Perlu satu kartu khusus skor yang bisa dibaca sekilas oleh teknisi maupun pengguna awam di edisi publik.

## What Changes

- Kartu **Skor Benchmark** di tab Suhu & Thermal (CPU) dan tab GPU Stress, di dalam verdict card tepat di bawah banner status, menggantikan teks panjang yang sekarang. Isinya tiga angka: Awal (burst), Bertahan, Turun, serta satu baris status ("Selesai 60 dtk").
- Detail (suhu puncak, klok rata-rata, kondisi uji) pindah ke bagian **detail yang dapat dilipat** di bawah kartu, terlipat secara bawaan.
- Perilaku bila tidak ada skor: kartu menampilkan "Belum ada skor" dengan satu baris alasan. Bagian skor yang datanya kurang ditulis "-", dan istilah "data tidak cukup" cukup muncul sekali, di alasan.
- Uji yang tidak sebanding dengan uji penuh 60 detik (dibatasi, dihentikan suhu, dihentikan manual setelah data cukup) tetap menampilkan skor yang ada, dengan penanda "tidak sebanding".
- Kartu metrik ke-4 di tab CPU tetap ada. Saat tidak ada skor ia menampilkan "-" dan bukan "0 poin".
- Berlaku untuk **semua edisi** (teknisi dan publik), tanpa percabangan per edisi.
- PDF tidak berubah: `report_html()` tetap menjadi satu-satunya sumber teks laporan, dan tampilan layar dipisah darinya.

## Capabilities

### New Capabilities

Tidak ada.

### Modified Capabilities

- `hardware-benchmark`: menambah requirement tampilan hasil di layar (kartu skor, detail terlipat, aturan saat skor tidak ada atau tidak sebanding). Requirement skor, kondisi uji, dan laporan PDF tidak berubah.

## Impact

- **Kode**: `fixnow/core/benchmark.py` (model tampilan kartu sebagai logika murni, tanpa Qt), `fixnow/ui/` (widget kartu skor), `main.py` (dua tab: CPU sekitar baris 2605-2615 dan 2937-2948, GPU sekitar baris 3560-3564 dan 3976-3988).
- **Tidak berubah**: `report_generator.py`, perhitungan skor, proteksi suhu, kondisi uji.
- **Tes**: tes logika kartu per status, tes widget (offscreen), dan penyesuaian `test_ui_audit.py` serta `test_ui_lint.py` bila ada aturan yang tersentuh. Suite yang ada (354 tes) harus tetap lulus.
- **Rilis**: kandidat 6.1.1 atau bagian dari 6.2.0. Keputusan nomor versi ada di pemilik produk.
