# Design: Storage Health & Performance Diagnostic

## Context

Aplikasi Laptop Tester adalah aplikasi desktop berbasis Python dan PyQt6 yang telah berjalan dengan elevasi hak Administrator (UAC). Saat ini aplikasi memiliki 8 modul pengujian hardware dengan antarmuka Minimalist v1.6. Modul ke-9 ini akan mengintegrasikan deteksi media penyimpanan, pembacaan data S.M.A.R.T, dan benchmark kecepatan sekuensial yang aman ke dalam arsitektur yang sudah ada. Lihat `proposal.md` untuk latar belakang dan motivasi.

## Goals / Non-Goals

**Goals:**
- Menambahkan `StorageDiagnosticTab` ke dalam PyQt6 `QStackedWidget` dan bilah navigasi utama.
- Menyediakan dropdown multi-drive untuk memilih storage internal (NVMe, SATA SSD, HDD) dan eksternal (USB).
- Membaca telemetri S.M.A.R.T secara instan (< 1 detik) dan non-destruktif tanpa menulis data apa pun ke disk.
- Mengevaluasi status kesehatan (GOOD / WARNING / CRITICAL / UNKNOWN) dengan alarm audio (`winsound.MessageBeep`) jika ditemukan bad sector atau keausan kritis.
- Mengimplementasikan pengujian Sequential Read/Write terpisah pada background thread (`QThread`) dengan file sementara yang dibersihkan otomatis.
- Menyajikan ringkasan spesifikasi dan rekomendasi praktis teknisi berorientasi QC servis laptop FIXNOW.id.

**Non-Goals:**
- Pengujian Random 4K (dieliminasi karena waktu uji lama, memicu sistem lag, dan menambah keausan flash cell SSD).
- Raw disk write ke `\\.\PhysicalDrive` (dilarang keras demi menjamin keamanan partisi dan data pengguna).
- Pengujian write otomatis saat pembacaan kesehatan (benchmark hanya berjalan jika tombol diklik manual).

## Decisions

### 1. Ekstraksi S.M.A.R.T Berbasis Native Windows CIM & WMI
- **Pilihan**: Menggunakan PowerShell CIM cmdlets (`Get-PhysicalDisk`, `Get-StorageReliabilityCounter`) dan WMI sebagai backend telemetri utama.
- **Rasional**: Karena aplikasi sudah berjalan sebagai Administrator (UAC), `Get-StorageReliabilityCounter` menyediakan data suhu, jam terbang (`PowerOnHours`), total pembacaan/penulisan (`ReadErrorsTotal`, `WriteErrorsTotal`), serta persentase keausan media (`Wear`) secara native tanpa perlu mendistribusikan binary eksternal `smartctl.exe`.
- **Alternatif yang Dipertimbangkan**: Membawa binary `smartctl.exe` ke dalam bundel PyInstaller. Ini tetap dapat disediakan sebagai fallback jika drive USB tertentu tidak mendukung CIM StorageCmdlets.

### 2. Eksekusi Benchmark via Background `QThread`
- **Pilihan**: Menjalankan benchmark kecepatan sekuensial dalam kelas `QThread` terpisah (`StorageBenchmarkWorker`) yang berkomunikasi via sinyal PyQt6 (`pyqtSignal`).
- **Rasional**: Mencegah UI membeku (*freezing*) selama operasi baca/tulis file sementara berukuran 512MB / 1GB dan memungkinkan pengguna membatalkan proses sewaktu-waktu.
- **Alternatif yang Dipertimbangkan**: Menjalankan I/O langsung di thread utama UI (ditolak karena menyebabkan Windows "Not Responding").

### 3. I/O Aman dengan Penjaminan Kapasitas dan Penghapusan File
- **Pilihan**: Sebelum membuat file benchmark sementara (`.fixnow_speedtest.tmp`), sistem memeriksa kapasitas kosong partisi menggunakan `shutil.disk_usage`. Jika ruang kosong < 3 GB, benchmark ditolak dengan pesan peringatan. File selalu dihapus di blok `finally:` bahkan jika pengujian diinterupsi.
- **Rasional**: Mencegah volume Windows penuh mendadak dan memastikan tidak ada sampah file yang tertinggal pada laptop pelanggan.

### 4. Audio Peringatan Bad Sector via Built-in `winsound`
- **Pilihan**: Menggunakan `winsound.MessageBeep(winsound.MB_ICONHAND)` dan nada `winsound.Beep(1000, 400)`.
- **Rasional**: Sangat ringan, menggunakan API bawaan Windows tanpa dependensi file MP3/WAV eksternal, dan langsung menarik perhatian teknisi saat drive kritis terpilih.

## Risks / Trade-offs

- **[Risk] Query CIM memakan waktu jika disk dalam kondisi rusak parah/hang** → **Mitigasi**: Jalankan query dengan timeout dan tampilkan indikator loading yang responsif tanpa memblokir aplikasi.
- **[Risk] Partisi drive berstatus Read-Only atau memiliki proteksi BitLocker tanpa izin tulis** → **Mitigasi**: Tangani exception permission pada pengujian benchmark dan nonaktifkan tombol benchmark dengan pesan informatif jika volume tidak dapat ditulisi.
- **[Risk] Pembacaan temperatur tidak didukung oleh enclosure USB murah** → **Mitigasi**: Tampilkan status "N/A" secara graceful tanpa membuat aplikasi error.
