# Design: Clean Enterprise Thermal & Navigation Labels

## Context

Lihat `proposal.md` untuk latar belakang dan motivasi. Saat ini kode aplikasi mendefinisikan elemen visual antarmuka di `main.py` dan `main_v2.0.py` dengan beberapa string label sisa tahap beta:
1. `app_subtitle`: `HARDWARE SUITE • BETA TESTER` pada header bilah navigasi samping (L6856).
2. Nav button index 6: `("Thermal CPU (Beta Tester)", 6)` (L6875).
3. Header card title di `ThermalCpuStressTab`: `Thermal Monitor & CPU Stress Diagnostic (Beta Tester)` (L2898).
4. Status badge di `ThermalCpuStressTab`: `🧪 [BETA TESTER] Safe Thermal Engine (Driverless User-Mode) & CPU Stress Test` (L2902).

## Goals / Non-Goals

**Goals:**
- Menghilangkan seluruh sisa label uji coba visual pada mode standar aplikasi.
- Menyesuaikan penamaan tab dan subtitle dengan identitas resmi FixNow Enterprise (`HARDWARE SUITE • ENTERPRISE`, `Suhu & Thermal (CPU)`).
- Menjaga konsistensi 100% antara `main.py` dan `main_v2.0.py`.
- Mempertahankan kelulusan 100% pada semua suite pengujian QA (`test_qa_suite.py`, `test_crash_analyzer_suite.py`, `test_endurance_suite.py`).

**Non-Goals:**
- Menghapus modul `experimental_thermal.py` atau argumen `--beta-thermal`. Flag tersebut tetap dipertahankan sebagai utilitas pengujian khusus pengembang saat dipanggil secara eksplisit.
- Mengubah logika pembacaan sensor atau algoritma pengujian stres CPU.

## Decisions

### 1. Standardisasi Penamaan Tab Navigasi
- **Keputusan**: Mengubah teks tombol navigasi tab index 6 menjadi `Suhu & Thermal (CPU)`.
- **Rasional**: Nama ini konsisten dengan dokumen rilis resmi (`DOKUMENTASI_FITUR_v3.2.6.md`) dan daftar modul diagnostik perusahaan.
- **Alternatif yang Dipertimbangkan**: `Thermal CPU` (terlalu singkat dan tidak memuat konteks sensor suhu).

### 2. Standardisasi Badge Status di Tab Thermal
- **Keputusan**: Mengubah badge ungu menjadi badge Enterprise resmi bernuansa Fluent Blue (`#0369A1` teks, `#F0F9FF` background, `#BAE6FD` border):
  `⚡ [ENTERPRISE] Real-Time Thermal Telemetry & CPU Stress Diagnostic`.
- **Rasional**: Memberikan penegasan profesional kepada teknisi bahwa modul berjalan pada telemetri produksi stabil (Ring-0 LibreHardwareMonitor).
- **Alternatif yang Dipertimbangkan**: Menghapus badge sepenuhnya (kurang ideal karena menyisakan ruang vertikal kosong di bawah header card).

### 3. Pemeliharaan Sinkronisasi File
- **Keputusan**: Seluruh perubahan string diterapkan secara identik pada `main.py` dan `main_v2.0.py`.
- **Rasional**: Menjaga kedua file tetap berada pada versi rilis yang sama persis untuk mencegah perbedaan perilaku saat pengujian maupun build.

## Risks / Trade-offs

- **[Risk] Regresi Pengujian Otomatis** → *Mitigasi*: Telah diverifikasi bahwa `test_qa_suite.py`, `test_crash_analyzer_suite.py`, dan `test_endurance_suite.py` tidak memiliki assertion terhadap teks "Beta Tester". Test suite akan dijalankan ulang pasca-implementasi.
- **[Risk] Build Inconsistency** → *Mitigasi*: Menjalankan build PyInstaller menggunakan `LaptopHardwareTester_v3.2.6.spec` untuk memastikan file executable di `dist/` ter-update dengan perubahan terbaru.
