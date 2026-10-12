# Tasks: Clean Enterprise Thermal & Navigation Labels

## 1. Pembaruan Label Antarmuka (UI Labels & Badges)

- [x] 1.1 Perbarui label subtitle sidebar di `main.py` dan `main_v2.0.py` menjadi `HARDWARE SUITE • ENTERPRISE` dan verifikasi deklarasi string pada fungsi `init_ui`.
- [x] 1.2 Perbarui nama tombol navigasi tab index 6 di `main.py` dan `main_v2.0.py` menjadi `Suhu & Thermal (CPU)` dan pastikan integrasi signal tab switch tetap terhubung ke index 6.
- [x] 1.3 Perbarui judul kartu header dan status badge di `ThermalCpuStressTab` (`main.py` dan `main_v2.0.py`) menjadi judul Enterprise bersih dan badge `⚡ [ENTERPRISE] Real-Time Thermal Telemetry & CPU Stress Diagnostic` dengan palet styling biru Fluent.

## 2. Validasi & Pengujian QA

- [x] 2.1 Jalankan `test_qa_suite.py` dan verifikasi seluruh 15/15 pengujian fungsional dan stabilitas lulus 100%.
- [x] 2.2 Jalankan `test_crash_analyzer_suite.py` dan `test_endurance_suite.py` untuk memastikan tidak ada dampak regresi pada modul diagnostik lain.
- [x] 2.3 Jalankan `test_experimental_thermal.py` untuk memastikan kompatibilitas opsional flag `--beta-thermal` tetap terjaga.

## 3. Kompilasi Executable & Dokumentasi

- [x] 3.1 Kompilasi ulang executable standalone `dist/LaptopHardwareTester_v3.2.6.exe` via PyInstaller menggunakan `LaptopHardwareTester_v3.2.6.spec` dan verifikasi ukuran serta integritas binary.
- [x] 3.2 Sinkronkan catatan pembaruan label Enterprise pada `DOKUMENTASI_FITUR_v3.2.6.md`.
