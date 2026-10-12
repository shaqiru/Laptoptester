# Tasks

## 1. Backend Deteksi Drive & Pembaca S.M.A.R.T

- [x] 1.1 Implementasi `StorageDetector` untuk mendeteksi seluruh drive fisik (model, nomor disk, bus type NVMe/SATA/USB, kapasitas) dan relasi partisi Windows terkait. Verifikasi dengan menjalankan skrip test deteksi drive.
- [x] 1.2 Implementasi `StorageSmartReader` untuk mengekstrak telemetri S.M.A.R.T (PowerOnHours, TBW, Reallocated/Pending Sector, Wear %, Temperature) melalui PowerShell CIM `Get-StorageReliabilityCounter` dan WMI. Verifikasi output data terstruktur pada drive lokal.
- [x] 1.3 Implementasi fungsi evaluasi kesehatan `evaluate_storage_health` yang menghitung persentase kesehatan, verdict status (GOOD/WARNING/CRITICAL/UNKNOWN), dan rekomendasi teknisi FIXNOW.id. Verifikasi dengan unit test berbagai skenario data S.M.A.R.T.

## 2. Mesin Benchmark Kecepatan Sekuensial Aman

- [x] 2.1 Implementasi `StorageBenchmarkWorker` berbasis PyQt6 `QThread` yang menjalankan sequential write dan read berkecepatan tinggi dengan uncached I/O pada file sementara. Verifikasi pengujian I/O berjalan tanpa membekukan antarmuka.
- [x] 2.2 Implementasi proteksi ruang kosong minimal (>= 3 GB) dan pembersihan file sementara (`.fixnow_speedtest.tmp`) dalam blok `finally` saat tes selesai atau dibatalkan. Verifikasi bahwa tidak ada file sementara yang tersisa setelah benchmark.

## 3. Antarmuka UI (PyQt6) & Audio Alert

- [x] 3.1 Bangun kelas antarmuka `StorageDiagnosticTab` dengan gaya Minimalist v1.6 yang menyajikan Dropdown Drive, Kartu Status Kesehatan & Suhu, Grid Telemetri S.M.A.R.T, Panel Uji Kecepatan, dan Kartu Rekomendasi Teknisi.
- [x] 3.2 Integrasikan sistem alarm audio (`winsound.MessageBeep`) yang otomatis berbunyi ketika drive berstatus CRITICAL dipilih, dilengkapi tombol *toggle* senyapkan alarm.
- [x] 3.3 Daftarkan tombol tab navigasi ke-9 ("Storage Diagnostic") ke dalam bilah navigasi utama dan `QStackedWidget` di `main.py`. Verifikasi pergantian tab dan visual antarmuka.

## 4. Pengujian Sistem & Dokumentasi

- [x] 4.1 Uji coba menyeluruh pergantian multi-drive dan pembacaan S.M.A.R.T pada drive internal NVMe dan eksternal USB.
- [x] 4.2 Uji coba eksekusi benchmark sekuensial dan verifikasi akurasi pengukuran MB/s serta kelancaran proses pembatalan.
- [x] 4.3 Perbarui `DOKUMENTASI_FITUR.md` untuk mencantumkan dokumentasi lengkap Modul 9 (Storage Health & Performance Diagnostic).
