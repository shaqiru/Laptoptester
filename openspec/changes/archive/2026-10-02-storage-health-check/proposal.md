# Proposal: Storage Health & Performance Diagnostic

## Why

Teknisi laptop di FIXNOW.id membutuhkan diagnosa kesehatan media penyimpanan (SSD, NVMe, dan HDD) yang cepat, akurat, dan aman langsung di dalam aplikasi Laptop Tester. Saat ini, teknisi harus membuka tool pihak ketiga terpisah untuk memeriksa S.M.A.R.T, jam terbang, dan performa disk. Penambahan modul ke-9 ini memungkinkan deteksi instan kondisi drive tanpa merusak data pelanggan serta memberikan peringatan visual dan audio ketika ditemukan bad sector atau keausan kritis.

## What Changes

- **Modul Baru (Tab ke-9: Storage Diagnostic)**: Menambahkan modul pengujian penyimpanan lengkap ke dalam navigasi antarmuka PyQt6 Laptop Tester.
- **Deteksi Multi-Drive Dinamis**: Mendeteksi seluruh media penyimpanan fisik terpasang (Internal NVMe/SATA dan Eksternal USB) dengan pemilihan dropdown.
- **Pembacaan Telemetri S.M.A.R.T Aman (Read-Only & Instant)**:
  - Pembacaan metrik HDD: Reallocated Sector Count, Current Pending Sector, Uncorrectable Errors, Power-On Hours, Power Cycle Count, Temperature.
  - Pembacaan metrik SSD / NVMe: Percentage Used (Wear-out), Total Bytes Written (TBW), Data Integrity Errors, Available Spare, Media Temperature.
  - Verdict status: **GOOD (Hijau)**, **WARNING (Kuning)**, **CRITICAL (Merah)**, dan **UNKNOWN (Abu-abu)**.
- **Alarm Audio & Visual Bad Sector**: Peringatan bunyi khusus (*alert beep*) dan banner merah menyala jika terdeteksi bad sector atau anomali kritis.
- **Benchmark Kecepatan Sekuensial Aman (Manual & Terpisah)**:
  - Uji Sequential Read dan Sequential Write menggunakan file sementara (temp file) dengan uncached I/O (`FILE_FLAG_NO_BUFFERING` / `FILE_FLAG_WRITE_THROUGH`).
  - Pembersihan otomatis file benchmark setelah pengujian selesai.
  - Tidak menjalankan raw write ke `PhysicalDrive` demi keselamatan partisi dan data pengguna.
- **Rekomendasi Teknisi Instan**: Saran praktis otomatis berdasarkan kondisi drive (misal saran penggantian SSD, penambahan heatsink, atau backup segera).

## Capabilities

### New Capabilities
- `storage-diagnostics`: Mencakup deteksi perangkat penyimpanan, pembacaan telemetri S.M.A.R.T, alarm bahaya bad sector, dan pengujian performa kecepatan baca/tulis sekuensial yang aman.

### Modified Capabilities
*(None - ini adalah kemampuan baru dalam sistem)*

## Impact

- **Frontend UI**: Penambahan tombol tab modul ke-9 pada bilah navigasi dan tampilan antarmuka `StorageDiagnosticTab` bertema Modern Dark Minimalist v1.6.
- **Backend / Telemetri**: Pemanfaatan Windows CIM `StorageCmdlets` (`Get-PhysicalDisk`, `Get-StorageReliabilityCounter`) dan WMI / smartctl backend untuk mengekstrak data S.M.A.R.T secara terstruktur.
- **Sistem Keamanan**: Memastikan pengujian benchmark dilakukan secara non-destruktif pada volume aktif dan dapat dibatalkan sewaktu-waktu.
