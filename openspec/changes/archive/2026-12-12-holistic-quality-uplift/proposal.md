# Proposal: Holistic Quality Uplift (FixNow Diagnostics v6, Rilis Publik)

## Why

FixNow Diagnostics v4.6 kaya fitur (12 modul), tetapi belum siap dibagikan ke publik. Pembaruan sebelumnya beberapa kali membuat fitur lain berhenti berfungsi tanpa terdeteksi. Antarmuka sesekali macet karena query WMI berjalan di thread GUI. Sensor diam-diam gagal di Windows berbahasa non-Inggris. GPU Stress berisiko crash pada iGPU lama tanpa OpenGL memadai. Jendela minimum tidak muat di layar 1366x768 yang umum pada laptop murah. Driver sensor WinRing0 memicu peringatan antivirus. Dari sisi hukum, PyQt6 berlisensi GPL v3, sehingga aplikasi closed-source tidak boleh didistribusikan dengan PyQt6. v6 harus berjalan andal di laptop dan PC Windows 10/11, mulai dari Intel Core generasi 1 dan AMD E1 hingga prosesor terbaru.

## What Changes

**Lokasi kerja**
- Seluruh pengembangan dilakukan di folder baru `FixNowDiagnostic-V5\`. Folder `LaptopTester\` (v4.6) tidak diubah sama sekali agar tetap menjadi cadangan yang bisa dijalankan dan di-build.

**1. Jaminan fitur berfungsi**
- Checklist kesetaraan fitur (feature parity) diturunkan dari 7 spec utama. Setiap fitur v4.6 harus lolos di v6 sebelum rilis.
- Uji otomatis dengan penyedia hardware tiruan, ditambah matriks uji di perangkat nyata (Intel lama/baru, AMD E1/Ryzen, dengan/tanpa baterai, webcam, dan dGPU).

**2. Kode**
- **BREAKING (internal)**: migrasi PyQt6 ke PySide6 (lisensi LGPL) tanpa mengubah perilaku.
- Memecah `main.py` (sekitar 7.300 baris) menjadi paket `fixnow/` secara bertahap.
- Satu layanan sensor bersama yang diinjeksi ke tab; menghapus `from main import ...`.
- Menghapus kode mati (`storage_feature.py`, salinan kelas storage yang tidak diimpor).
- Logging berkas berotasi menggantikan `except: pass` yang diam.
- Satu sumber versi (`6.0.0`).

**3. Performa**
- Semua query WMI/COM dipindah ke worker thread.
- Timer tab berhenti saat tab tidak terlihat atau jendela diminimalkan.
- Penutupan aplikasi bersih dalam 3 detik.

**4. Tampilan: lebih simpel, bukan desain ulang**
- Tata letak sidebar, palet brand, dan urutan modul tetap.
- Yang disederhanakan: label bahasa sehari-hari, satu aksi utama per kartu, status selalu bertanda teks/ikon (tidak hanya warna), toast untuk konfirmasi ringan, dan warna dari token terpusat.
- Jendela muat di layar 1366x768 pada skala 125%.

**5. Kompatibilitas dan rilis publik**
- Windows 10 (1809+) dan 11, x64. Windows 7/8 dan 32-bit ditolak dengan pesan jelas.
- Pembacaan counter PDH yang tidak bergantung bahasa Windows.
- Deteksi kemampuan OpenGL; GPU Stress dinonaktifkan dengan penjelasan bila tidak didukung.
- Sensor tingkat driver yang tidak memicu peringatan antivirus.
- Aplikasi dapat berjalan tanpa hak admin dengan fitur terbatas yang dijelaskan.
- Build `--onedir` x64, dikemas sebagai installer (menolak Windows 7/8/32-bit) dan ZIP portable, disertai berkas lisensi pihak ketiga (PySide6/Qt LGPL, LibreHardwareMonitor MPL-2.0).

**Ditunda setelah v6**: Sesi QC (nomor tiket, checklist, riwayat) dan laporan PDF berbasis sesi.
**Tidak berubah**: fitur Simulasi Crash pada Crash Analyzer tetap seperti v4.6.

## Capabilities

### New Capabilities
- `app-runtime-lifecycle`: Perilaku runtime: telemetri non-blocking, sumber sensor tunggal, aktivitas tab mengikuti visibilitas, degradasi anggun saat hardware tidak ada, logging dan penanganan error, versi tunggal, penutupan bersih.
- `platform-compatibility`: Platform dan hardware yang didukung: versi Windows dan arsitektur, keluarga CPU Intel/AMD, Windows non-Inggris, GPU tanpa OpenGL memadai, mode tanpa admin, dan bebas peringatan antivirus dari driver sensor.

### Modified Capabilities
- `fluent-light-ui`: Menambah token desain terpusat, status tidak hanya warna, umpan balik non-blocking, fokus terlihat, muat di layar kecil, dan kesederhanaan aksi/label. Requirement regresi "12 unit test" diganti menjadi seluruh suite melalui satu perintah.

## Impact

- **Kode** (di folder baru, disalin dari v4.6): `main.py` (dipecah), `endurance_feature.py`, `about_laptop_feature.py`, `crash_analyzer_feature.py`, `report_generator.py`, `experimental_thermal.py`, `_lhm_helper.py`; `storage_feature.py` tidak ikut disalin.
- **Dependensi**: `PyQt6` diganti `PySide6`; deklarasi eksplisit `pywin32`, `pythonnet`, `clr_loader`; dev: `pytest`, `pytest-qt`, `ruff`, `pyinstaller`. `_lhm_lib` dievaluasi ulang (versi dan driver).
- **Build**: satu `.spec` `--onedir` x64 yang membaca versi dari paket, skrip installer (Inno Setup), dan ZIP portable.
- **Data pengguna**: folder `%LOCALAPPDATA%\FixNow\logs`. Tidak ada data pribadi yang dikumpulkan.
- **Change lain**: lazy-loading dari `fast-startup-beta-02` diserap oleh change ini (tugas struktur tab).
