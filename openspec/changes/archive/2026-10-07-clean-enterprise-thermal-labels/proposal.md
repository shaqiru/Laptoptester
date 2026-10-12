# Proposal: Clean Enterprise Thermal & Navigation Labels

## Why

Aplikasi FixNow Diagnostics telah mencapai versi rilis produksi stabil (v3.2.6 Enterprise). Namun, pada antarmuka pengguna (UI) di modul Thermal CPU dan navigasi sidebar masih terdapat sisa label pengujian internal seperti `HARDWARE SUITE • BETA TESTER`, `Thermal CPU (Beta Tester)`, dan badge `🧪 [BETA TESTER] Safe Thermal Engine`.

Label-label pengujian tersebut menimbulkan kebingungan bagi teknisi servis di lapangan seolah-olah aplikasi atau modul sensor temperatur masih berstatus uji coba/tidak stabil, padahal aplikasi secara default sudah menggunakan telemetri kernel produksi standar (`_lhm_lib` Ring-0) yang stabil. Standardisasi ini diperlukan agar tampilan antarmuka selaras 100% dengan identitas Enterprise resmi FixNow.

## What Changes

- **Pembaruan Subtitle Header Sidebar**: Mengubah teks `HARDWARE SUITE • BETA TESTER` menjadi `HARDWARE SUITE • ENTERPRISE` pada `main.py` dan `main_v2.0.py`.
- **Pembersihan Tombol Navigasi Tab 6**: Mengubah nama item navigasi sidebar dari `Thermal CPU (Beta Tester)` menjadi `Suhu & Thermal (CPU)` agar konsisten dengan dokumentasi rilis resmi v3.2.6.
- **Pembersihan Header Card Tab Thermal**: Mengubah judul kartu dari `Thermal Monitor & CPU Stress Diagnostic (Beta Tester)` menjadi `Thermal Monitor & CPU Stress Diagnostic`.
- **Standardisasi Badge Status Tab Thermal**: Mengubah badge ungu uji coba `🧪 [BETA TESTER] Safe Thermal Engine (Driverless User-Mode) & CPU Stress Test` menjadi badge status Enterprise resmi `⚡ [ENTERPRISE] Real-Time Thermal Telemetry & CPU Stress Diagnostic` dengan palet warna resmi Fluent/Enterprise (`#0369A1` / `#F0F9FF` border `#BAE6FD`).
- **Sinkronisasi Kode Produksi**: Memastikan perubahan diterapkan serempak pada `main.py` dan `main_v2.0.py`.

## Capabilities

### New Capabilities
*(Tidak ada kapabilitas baru yang diperkenalkan).*

### Modified Capabilities
- `fluent-light-ui`: Memperbarui standar penamaan dan label status rilis produksi Enterprise untuk memastikan seluruh komponen UI bebas dari label pengujian internal pada mode eksekusi standar.

## Impact

- **File Kode**: `main.py` dan `main_v2.0.py` (pembaruan string teks dan styling badge di `init_ui` dan `ThermalCpuStressTab`).
- **Test Suite**: Verifikasi kembali dengan `test_qa_suite.py`, `test_crash_analyzer_suite.py`, dan `test_endurance_suite.py` untuk menjamin nol regresi fungsional.
- **Build Executable**: Kompilasi ulang `dist/LaptopHardwareTester_v3.2.6.exe` via `LaptopHardwareTester_v3.2.6.spec`.
