# Proposal: Informasi Tipe Display dan Part Number Panel LCD di About Laptop

## Why

Teknisi servis dan pengguna sering perlu mengetahui tipe panel layar dan part number LCD saat mengganti layar pecah atau memverifikasi keaslian panel laptop tanpa harus membongkar bezel terlebih dahulu. Saat ini tab **About Laptop** hanya menampilkan resolusi layar aktif utama (`Mode Layar Aktif`) pada kartu GPU dan belum membaca identitas EDID panel fisik maupun menampilkannya di laporan PDF.

## What Changes

- **Inspeksi EDID Layar Aktif (`fixnow/core/display.py`)**: Membaca data EDID mentah dan parameter WMI `root\wmi` untuk monitor yang sedang aktif (`Active=True`) guna mengekstrak PNP/Hardware ID, pabrikan panel, model/part number dari descriptor EDID, ukuran fisik (inci dan rasio aspek), resolusi native dan refresh rate, serta tipe koneksi dan kedalaman warna.
- **Kejujuran Kode OEM**: Jika firmware laptop menimpa descriptor EDID dengan ID OEM (misalnya `LEN...`, `HPQ...`, `DEL...`), sistem menampilkannya apa adanya dengan penanda bahwa kode tersebut adalah ID OEM (bukan tebakan kamus lookup lokal), sambil tetap menampilkan part number asli apa adanya pada laptop yang tidak meng-override EDID.
- **Kartu Baru di About Laptop**: Menambahkan kartu **Layar & Panel LCD** pada tab **About Laptop** (`about_laptop_feature.py`) yang menampilkan **Panel Internal** terlebih dahulu, diikuti monitor eksternal aktif bila tercolok, dilengkapi tombol **Salin** untuk menyalin ID dan model panel serta terindeks oleh kotak pencarian.
- **Clipboard & Laporan PDF**: Menyertakan ringkasan tipe display dan ID/part panel ke teks **Salin Spesifikasi** (`generate_clipboard_text`) serta ke laporan diagnosa PDF A4 (`report_generator.py`).

## Capabilities

### New Capabilities

<!-- Tidak ada capability baru terpisah; fitur ini memperluas capability spesifikasi hardware dan laporan PDF yang sudah ada. -->

### Modified Capabilities

- `laptop-hardware-specifications`: Menambah requirement inspeksi tipe display dan identitas panel LCD berbasis EDID untuk semua layar aktif, tampilan kartu di About Laptop dengan tombol Salin, serta penyertaan ke ringkasan clipboard.
- `diagnostic-report-pdf`: Memperbarui requirement pelaporan agar tipe display dan kode/model panel LCD tercantum pada dokumen PDF.

## Impact

- **Kode baru**: Modul murni (tanpa Qt) `fixnow/core/display.py` untuk parsing byte EDID dan pemetaan kode vendor 3-huruf, plus unit test `test_display.py`.
- **Kode yang diubah**: `about_laptop_feature.py` (`LaptopSpecCollector.get_tier2_deep_specs` / `collect_all_specs`, `generate_clipboard_text`, `AboutLaptopTab`), `report_generator.py` (`collect_system_specs` / `_aggregate_live_diagnostics` / template HTML PDF), dan `FixNowDiagnostics.spec` / `fixnow/core/selfcheck.py` bila perlu (submodul `fixnow.core.*` otomatis tercakup oleh `selfcheck.py`).
- **Performa & Privasi**: Pembacaan WMI `root\wmi` dan Registry EDID berjalan di background worker (`SpecInspectionWorker`) sehingga GUI tetap non-blocking; 100% offline tanpa koneksi jaringan keluar dan tanpa tombol eksternal.
- **Kompatibilitas Edisi**: Kartu dan tombol **Salin** tersedia di edisi Teknisi dan Publik; ekspor PDF tetap mengikuti `EDITION.pdf_report`.
- **Di luar cakupan**: Kamus lookup offline pemetaan kode OEM ke daftar part kompatibel, deteksi jumlah pin konektor (30-pin/40-pin) atau jenis bracket fisik, serta tombol pencarian browser eksternal.
