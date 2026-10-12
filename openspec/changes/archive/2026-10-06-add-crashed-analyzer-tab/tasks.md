# Tasks: Crashed Analyzer Implementation

## 1. Engine Decoding & Database BSOD

- [x] 1.1 Implementasi `BugCheckDatabase` di `crash_analyzer_feature.py` yang memuat kode BSOD umum (WHEA, VIDEO_TDR, IRQL, PAGE_FAULT, dll.) serta rekomendasi teknisi dalam bahasa Indonesia dan verifikasi mapping kodenya
- [x] 1.2 Implementasi `MinidumpDecoder` untuk membedah berkas `.dmp` biner dan pembacaan Event Log Windows (Event ID 1001 & 41) via PowerShell fallback
- [x] 1.3 Implementasi `CrashSimulator` untuk memicu bugcheck atau simulasi crash instan secara langsung menggunakan panggilan WinAPI / utilitas sistem

## 2. Antarmuka UI Crash Analyzer

- [x] 2.1 Bangun antarmuka `CrashAnalyzerTab(QWidget)` di `crash_analyzer_feature.py` dengan Fluent Light UI: kartu status kesiapan dump Windows, tombol aksi diagnostik, tabel riwayat crash, dan kartu detail rekomendasi solusi
- [x] 2.2 Hubungkan sinyal tombol "Scan & Analisis Dump", "Aktifkan Minidump", serta "Simulasi BSOD (Crash Test)" ke backend engine

## 3. Integrasi Navigasi & MainWindow

- [x] 3.1 Tambahkan definisi ikon SVG outline untuk Crash Analyzer pada kamus `NAV_ICONS_SVG` di `main.py`
- [x] 3.2 Tambahkan item navigasi `("Crash Analyzer", 10)` pada `nav_items` di sidebar dan inisialisasi `self.tab_crash_analyzer` ke dalam `self.stack` di `main.py`
- [x] 3.3 Uji peralihan tab (switch tab) antar semua 11 tab untuk memastikan tidak ada konflik atau freeze

## 4. Verifikasi & QA Test Suite

- [x] 4.1 Buat test suite baru `test_crash_analyzer_suite.py` yang memverifikasi parser dump biner sintetis, database BugCheck, dan inisialisasi widget UI PyQt6
- [x] 4.2 Jalankan seluruh pengujian (`test_qa_suite.py`, `test_endurance_suite.py`, dan `test_crash_analyzer_suite.py`) dan pastikan seluruh test berstatus PASS
