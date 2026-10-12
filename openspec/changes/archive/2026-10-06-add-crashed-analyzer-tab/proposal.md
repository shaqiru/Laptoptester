# Proposal: Crashed Analyzer Tab

## Why

Laptop yang masuk ke servis teknisi sering kali mengalami keluhan mati mendadak atau Blue Screen of Death (BSOD), namun teknisi kesulitan mengetahui komponen atau driver spesifik yang bermasalah tanpa alat diagnostik terpadu. Fitur **Crashed Analyzer** (terinspirasi dari utilitas WhoCrashed) menyediakan analisis otomatis terhadap berkas crash dump Windows (`.dmp`) dan Event Log untuk mengidentifikasi driver penyebab, klasifikasi masalah (hardware vs driver), serta tombol pemicu simulasi crash instan untuk mempercepat validasi penulisan dump.

## What Changes

- **Tab Mandiri ke-11 "Crash Analyzer"**: Menambahkan tombol tab baru pada sidebar navigasi FixNow dengan ikon SVG Fluent yang bersih dan antarmuka terpadu.
- **Pemeriksaan Kesiapan Crash Dump Windows**: Mendeteksi konfigurasi registry Windows (`HKLM\SYSTEM\CurrentControlSet\Control\CrashControl`), direktori `C:\Windows\Minidump`, dan ketersediaan dump.
- **Engine Pemindaian & Analisis Dump**:
  - Membaca dan membedah berkas minidump (`C:\Windows\Minidump\*.dmp`) dan memori dump (`C:\Windows\MEMORY.DMP`).
  - Mengorelasikan dengan System Event Log (Event ID 1001 BugCheck dan Event ID 41 Kernel-Power).
  - Mengekstrak kode BugCheck (hex + nama simbolik), parameter, modul/driver penyebab crash (misal: `nvlddmkm.sys`, `rtwlanu.sys`, `ntoskrnl.exe`), serta waktu kejadian.
- **Diagnostik & Rekomendasi Bahasa Manusia**:
  - Menerjemahkan kerusakan ke dalam penjelasan bahasa Indonesia yang ramah teknisi.
  - Mengelompokkan kemungkinan penyebab (kerusakan hardware seperti RAM/GPU/VRM vs konflik driver).
- **Simulasi Crash Instan (Crash Test)**:
  - Tombol pengujian cepat yang mengeksekusi crash sistem terkontrol tanpa dialog/countdown peringatan berbelit untuk mempercepat pengujian teknisi di lapangan.
- **Penyimpanan Data di Tampilan Tab**:
  - Hasil analisis dan riwayat crash disimpan dan ditampilkan di dalam tampilan tab secara rapi (siap untuk integrasi ekspor global di masa mendatang).

## Capabilities

### New Capabilities

- `crash-analyzer`: Meliputi pemeriksaan konfigurasi dump Windows, pembacaan dan decoding biner berkas minidump/event log, pemetaan kode BugCheck ke modul driver penyebab, rekomendasi teknis bahasa Indonesia, serta pemicu simulasi crash sistem terkontrol.

### Modified Capabilities

*(Tidak ada perubahan requirement pada kapabilitas yang sudah ada)*

## Impact

- **File Baru**: `crash_analyzer_feature.py` berisi kelas `MinidumpDecoder`, `BugCheckDatabase`, `CrashSimulator`, dan `CrashAnalyzerTab(QWidget)`.
- **Integrasi `main.py`**:
  - Penambahan ikon tab ke-11 pada `NAV_ICONS_SVG`.
  - Penambahan item navigasi `("Crash Analyzer", 10)` pada `nav_items`.
  - Instansiasi `self.tab_crash_analyzer` dan penambahan ke `self.stack` di `MainWindow`.
- **Testing**: Penambahan test case di test suite untuk memverifikasi parser header dump, kamus BugCheck, dan inisialisasi tab UI.
