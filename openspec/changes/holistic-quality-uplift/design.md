# Design: Holistic Quality Uplift (v6, Rilis Publik)

## Context

Motivasi ada di `proposal.md` (Why). Bagian ini mencatat temuan review yang membentuk pendekatan. Rujukan baris mengacu ke `..\main.py` v4.6 di folder induk `LaptopTester\`, yang menjadi sumber salinan dan tidak diubah.

**Arsitektur saat ini**
- `main.py` berisi sekitar 7.300 baris: stylesheet, audio engine, 12 kelas tab, pembaca sensor, worker benchmark, dan `MainWindow`. Modul fitur diimpor di tengah berkas (`main.py:7025-7027`).
- `storage_feature.py` (1.869 baris) menduplikasi kelas storage di `main.py:4807-7023` dan tidak diimpor oleh berkas mana pun.
- `endurance_feature.py:742` menjalankan `from main import _global_thermal_reader` setiap detik. Karena modul utama berjalan sebagai `__main__`, impor ini memuat `main.py` kedua kalinya dan membuat `RobustThermalReader` kedua yang tidak terhubung ke `BackgroundHardwareMonitor`. Tab TEST 24 JAM bisa menampilkan suhu dari sumber berbeda dengan tab Thermal. Ini contoh nyata "pembaruan yang merusak fitur lain" yang tidak tertangkap uji.

**Performa**
- `BatteryHealthTab.update_battery_data` (`main.py:2456`) membuat koneksi WMI baru di thread GUI setiap 5 detik sejak aplikasi dibuka. `DynamicCpuFrequencyReader` (`main.py:3020`) dan tier 3/5 `RobustThermalReader` (`main.py:2572`, `2835`) juga memanggil WMI di thread GUI.
- Timer Thermal (`main.py:3090`) dan GPU (`main.py:4158`) selalu aktif; `switch_tab` (`main.py:7219`) memakai rantai `hasattr` + indeks numerik.
- Stress CPU (`main.py:3638`) memakai thread + `hashlib.sha256` atas blok 272 KB. Ini memang paralel karena `hashlib` melepas GIL untuk buffer di atas 2 KB; tidak perlu diganti.

**Kompatibilitas (penting untuk rilis publik)**
- Delapan pemanggilan `win32pdh.AddCounter` memakai nama counter bahasa Inggris (`main.py:2731, 2890, 2976, 3844, 3850, 3856`, `about_laptop_feature.py:397`, `experimental_thermal.py:82`). Di Windows yang counter-nya dilokalkan, pemanggilan ini gagal dan sensor jatuh ke fallback WMI yang lambat.
- `_lhm_lib\LibreHardwareMonitorLib.dll` versi 0.9.4 memuat driver WinRing0, yang masuk daftar driver rentan dan dapat ditandai Microsoft Defender.
- `GpuStressCanvas(QOpenGLWidget)` (`main.py:3909`) dibuat saat start tanpa memeriksa kemampuan OpenGL. iGPU lama (AMD E1 Radeon HD 7310/8xxx, Intel HD generasi 1) di Windows 10 sering tanpa driver OpenGL memadai.
- `MainWindow.setMinimumSize(980, 620)` (`main.py:7038`) tidak muat di area kerja 1366x768 skala 125% (sekitar 1093x574 piksel logis setelah taskbar).
- Build memakai `uac_admin=True`, sehingga setiap pembukaan memunculkan UAC.
- PyQt6 berlisensi GPL v3.

**Kualitas kode**: 69 `except Exception` (46 diakhiri `pass`), tanpa `logging`; 222 `setStyleSheet` dan 494 literal warna; versi "v4.6" ditulis manual di enam lokasi; `requirements.txt` tidak mencantumkan `pywin32`, `pythonnet`, `clr_loader`.

**Batasan**: Windows 10 1809+/11 x64. Folder induk `LaptopTester\` read-only bagi change ini. Lima suite `unittest` warisan menjadi jaring pengaman awal.

## Goals / Non-Goals

**Goals:**
- Setiap perilaku dalam 7 spec utama tetap terpenuhi di v6 dan dibuktikan oleh uji otomatis atau checklist manual yang terdokumentasi.
- Nol pemanggilan WMI/COM di thread GUI; satu pemilik untuk setiap sensor.
- Berjalan di matriks platform pada spec `platform-compatibility`.
- Tampilan lebih sederhana dengan perubahan visual minimal.

**Non-Goals:**
- Sesi QC, riwayat sesi, dan laporan PDF berbasis sesi (ditunda setelah v6).
- Mengubah fitur Simulasi Crash.
- Mode gelap, ARM64, Windows 7/8, dan mengganti Qt dengan framework lain.
- Mengubah algoritme pengukuran (benchmark storage, kalkulasi frekuensi, kesehatan baterai), kecuali perbaikan API counter yang tidak bergantung bahasa.

## Decisions

### D1. Folder proyek baru dan baseline
Berkas aktif disalin dari `..\` ke `FixNowDiagnostic-V5\`: `main.py`, `*_feature.py` (kecuali `storage_feature.py`), `report_generator.py`, `experimental_thermal.py`, `_lhm_helper.py`, `_lhm_lib\`, `Suara\`, `app_icon.*`, `fixnow_cat_final.png`, `test_*.py`, `requirements.txt`, `README.md`. Tidak disalin: `main_v*.py`, `.spec` lama, PDF, mockup, `build\`, `dist\`, `*.tmp`, `Ninite.exe`. Git diinisialisasi di folder baru; commit pertama adalah salinan v4.6 apa adanya (tag `baseline-v4.6`) setelah suite warisan lulus di sana. Tidak ada perintah yang menulis ke `..\`.

### D2. Migrasi PySide6 dilakukan pertama, terpisah dari refactor
Migrasi dilakukan sebelum restrukturisasi agar regresi akibat binding dan akibat refactor tidak tercampur. Perubahan mekanis: impor `PyQt6.*` ke `PySide6.*`, `pyqtSignal`/`pyqtSlot` ke `Signal`/`Slot`, enum tetap berbentuk lengkap (sudah dipakai di kode), `QOpenGLWidget` dari `PySide6.QtOpenGLWidgets`. Versi dikunci ke Python 3.14 x64 (venv proyek: 3.14.7, keputusan pemilik produk karena 3.12 tidak terpasang) dan PySide6 6.11.x, seri Qt yang sama dengan baseline PyQt6 6.11. Dengan seri Qt yang sama, perbedaan perilaku setelah migrasi hanya berasal dari binding, bukan dari versi Qt.
- *Trade-off*: Qt 6.11 bukan rilis LTS; pembaruan keamanan Qt mengikuti seri berikutnya, bukan patch LTS. Dapat diterima karena aplikasi tidak memproses konten jaringan.
- *Alternatif*: Python 3.12/3.13 + Qt 6.8 LTS. Ditolak: tidak terpasang, dan baseline v4.6 di folder baru sudah lulus uji di 3.14 + Qt 6.11. Tetap menjadi rencana cadangan (lihat Risks).
- *Alternatif*: lapisan kompatibilitas `qtpy`. Ditolak: menambah dependensi untuk migrasi satu kali.
- *Alternatif*: tetap PyQt6 dengan GPL atau lisensi komersial. Ditolak oleh pemilik produk.

### D3. Paket `fixnow/` dengan ekstraksi bertahap
```
fixnow/
  __init__.py, __version__.py, app.py
  core/      logging_setup.py, paths.py, platform_info.py
  sensors/   hub.py, thermal.py, cpu_freq.py, battery.py, gpu.py, wmi_pool.py, pdh.py
  ui/        theme.py, qss.py, toast.py, widgets.py, icons.py
  tabs/      keyboard.py, speaker.py, lcd.py, webcam.py, mic.py, battery.py,
             thermal.py, gpu.py, storage/, endurance.py, crash.py, about.py
  reporting/ pdf.py
```
Kelas dipindah satu per satu; `main.py` me-re-export nama lama sampai semua uji diarahkan ke `fixnow.*`, lalu menjadi pemanggil tipis `fixnow.app.main()`.
- *Alternatif*: tulis ulang dari nol. Ditolak: banyak penanganan kasus OEM yang sudah teruji di lapangan.

### D4. `SensorHub`: satu worker thread pemilik semua sensor lambat
`SensorHub` memiliki satu `QThread`. Thread ini memanggil `pythoncom.CoInitialize()` sekali, menyimpan koneksi WMI per namespace, dan menjalankan jadwal: suhu 1 s, frekuensi 1 s, baterai 10 s, GPU 1 s. Hasil dikirim sebagai `SensorSnapshot` (dataclass immutable, dengan flag `stale` bila query melewati 5 detik) lewat sinyal; snapshot terakhir juga dapat dibaca sinkron. Hub dibuat sekali di `app.py` dan diinjeksi ke konstruktor tab, menggantikan `_global_thermal_reader` dan `from main import`. Urutan tier pembacaan tidak berubah.
- *Catatan implementasi (tugas 3.5-3.6)*: pekerja hub adalah `threading.Thread` daemon, bukan `QThread`, karena PySide6 membatalkan proses bila `QThread` masih berjalan saat keluar. Status `stale` dihitung saat snapshot dibaca (umur data > jadwal sensor + 5 detik), bukan dengan membatalkan query yang macet. Sumber lambat dan jarang (`device`: identitas perangkat dan PnP, sekitar 9 detik di laptop uji, sebelumnya dijalankan di thread GUI saat dialog laporan dibuka) berjalan di thread hub sendiri agar tidak menahan sensor 1 detik.
- *Catatan implementasi (gc_guard)*: thread hub banyak mengalokasi objek sehingga dapat menjalankan GC siklik dan membongkar widget Qt milik thread GUI dari thread hub; ini terbukti menyebabkan `access violation` di `Qt6Core` (sekitar 10-15% pada uji berulang, 0 dari 30 setelah perbaikan). `fixnow/core/gc_guard.py` mematikan GC otomatis dan menjalankannya dari `QTimer` di thread GUI (generasi muda tiap detik, penuh tiap 30 detik, dan penuh saat keluar).
- *Catatan implementasi (shutdown)*: `StorageDiagnosticTab.shutdown()` menolak pemindaian drive baru dan menunggu pekerjanya; tanpa itu menutup jendela dalam 80 ms pertama meninggalkan `QThread` yang berjalan dan proses abort saat keluar (`0xC0000409`). Protokol `shutdown()` untuk semua tab ada di tugas 5.1.
- `sensors/pdh.py` membungkus `win32pdh.AddEnglishCounter` (fallback ke `AddCounter` hanya bila fungsi tidak tersedia), sehingga counter tidak bergantung bahasa Windows.
- *Alternatif*: `QThreadPool` per query. Ditolak: setiap runnable perlu CoInitialize dan koneksi WMI baru.

### D5. Protokol siklus hidup tab, lazy-loading, dan degradasi anggun
Setiap tab mengimplementasikan `DiagnosticTab`: `module_id`, `on_activated()`, `on_deactivated()`, `is_busy()`, `shutdown()`, dan `availability() -> Availability(ok, reason, needs_admin)`. `MainWindow` membuat tab lewat factory saat pertama dibuka (menyerap `fast-startup-beta-02`). Bila konstruksi tab melempar exception, factory menampilkan panel "Modul tidak dapat dibuka" berisi alasan dan tautan ke log, alih-alih menjatuhkan aplikasi. `switch_tab` dan `closeEvent` memakai protokol ini (anggaran penutupan 3 detik). `changeEvent` menjeda tab saat minimize. Perilaku menghentikan stress/benchmark saat pindah tab dipertahankan sesuai spec `storage-diagnostics`; hanya TEST 24 JAM yang berjalan di latar.

### D6. Kompatibilitas platform
- **OpenGL**: sebelum `GpuStressCanvas` dibuat, `QOffscreenSurface` + `QOpenGLContext` menguji pembuatan konteks dan membaca `GL_VERSION`/`GL_RENDERER`. Konteks gagal, versi di bawah 2.0, atau renderer "GDI Generic"/"Microsoft Basic Render Driver" membuat GPU Stress `unavailable` dengan saran memperbarui driver.
- **Admin**: manifest `asInvoker` (tanpa `uac_admin`). Tab yang mendapat data lebih baik dengan admin (thermal ACPI, crash dump, S.M.A.R.T NVMe) melaporkan `needs_admin` dan memakai tombol "Jalankan ulang sebagai Administrator" yang sudah ada (`main.py:3579`).
- **Driver sensor**: WinRing0 tidak dibundel secara default. Tugas evaluasi memilih salah satu: (a) LibreHardwareMonitor versi yang tidak lagi memakai WinRing0, bila lolos pemindaian Defender; atau (b) tanpa driver kernel, dengan tier sensor tingkat pengguna (`UserModeThermalEngine`/NVML, PDH, ACPI). Keputusan dicatat di `docs/sensor-driver.md`.
- **Instruction set CPU**: aplikasi tidak mengompilasi kode native sendiri. Risiko ada pada biner Python/Qt (lihat Risks); diverifikasi dengan Intel SDE yang mengemulasikan CPU tanpa SSE4.1/4.2, serta di perangkat AMD E1 nyata.
- **Platform minimum**: `core/platform_info.py` mencatat versi Windows, build, bahasa, CPU, dan GPU ke log saat start. Installer Inno Setup memakai `MinVersion=10.0.17763` dan `ArchitecturesAllowed=x64compatible`.
- **Sumber daya rendah**: build `--onedir` tanpa UPX (tanpa ekstraksi ke `%TEMP%`); lazy-loading tab; modul berat (OpenGL, multimedia) diimpor di dalam factory tab.

### D7. Tampilan: penyederhanaan minimal
Tidak ada perubahan tata letak, urutan modul, maupun palet. Perubahan dibatasi pada:
1. `ui/theme.py` (token) dan `ui/qss.py` (stylesheet global dari token). `set_state(widget, state)` dengan selector `[state="..."]` menggantikan `setStyleSheet` inline. Warna di luar palet (`#059669`, `#EF4444`, `#F59E0B`) dipetakan ke token semantik.
2. Audit per kartu: satu tombol aksi utama; istilah teknis dipindah ke teks sekunder; kalimat instruksi yang mengulang label tombol dihapus (sesuai requirement microcopy yang sudah ada).
3. Status selalu teks/ikon + warna; `VirtualKeyBadge` yang sudah diuji mendapat tanda centang.
4. `ui/toast.py` untuk konfirmasi ringan; `QMessageBox` tetap untuk keputusan dan aksi merusak (termasuk Simulasi Crash).
5. Ukuran minimum jendela diturunkan agar muat 1366x768 @125%. Konten setiap tab dibungkus `QScrollArea`. Tinggi item navigasi sidebar dipadatkan agar 12 item, logo, dan footer muat tanpa menggulir.

Implementasi bagian ini memakai skill `antislop` + `antislop-ui` (warna, tata letak, status, fokus), `antislop-copywriting` bila mengubah label, dan `antislop-code` untuk kebersihan komentar saat memecah berkas. Sebelum menerapkan perubahan visual, tangkapan layar sebelum/sesudah per tab disajikan ke pemilik produk untuk disetujui.

### D8. Jaminan kesetaraan fitur (feature parity)
- **Matriks parity** (`docs/parity-matrix.md`): setiap requirement dan scenario dari 7 spec utama (`cpu-frequency-telemetry`, `crash-analyzer`, `diagnostic-report-pdf`, `endurance-testing`, `fluent-light-ui`, `laptop-hardware-specifications`, `storage-diagnostics`) menjadi satu baris berisi cara verifikasi (uji otomatis, uji manual, atau keduanya) dan status di v4.6 maupun v6.
- **Hardware tiruan**: `tests/fakes/` menyediakan backend sensor palsu (baterai ada/tidak, suhu tersedia/tidak, WMI lambat, PDH gagal, OpenGL tidak ada, tanpa kamera). Setiap tab diuji pada kombinasi tersebut tanpa hardware nyata.
- **Uji asap UI**: setiap tab dibuat, diaktifkan, dideaktivasi, dan di-shutdown dalam pytest-qt offscreen; uji gagal bila ada exception atau warning yang tidak tertangani di log.
- **Gerbang rilis**: v6 hanya dirilis bila semua baris parity hijau dan matriks perangkat (D9) lolos.
- **Aturan kerja**: setiap tugas refactor diakhiri `pytest` hijau. Uji baru ditulis sebelum memindahkan kode yang belum tercakup uji.

### D9. Matriks perangkat uji
Minimum sebelum rilis: (1) Intel Core generasi 1-3, (2) Intel generasi 12+ hybrid, (3) AMD E1 (Bobcat atau Jaguar), (4) AMD Ryzen, (5) PC desktop tanpa baterai, (6) VM Windows 10 berbahasa non-Inggris, (7) akun non-admin, (8) layar 1366x768 @125%. Hasil dicatat di `docs/release-v6.0.0.md`. Perangkat yang tidak tersedia secara fisik diganti VM atau emulasi, dan dicatat sebagai keterbatasan.

### D10. Logging, versi, build, tooling
- Logging: `RotatingFileHandler` 2 MB x 5 di `%LOCALAPPDATA%\FixNow\logs\`, `sys.excepthook` + `threading.excepthook`, filter deduplikasi, tombol "Buka Folder Log" di dialog About.
- Versi: `fixnow/__version__.py` (`6.0.0`) menjadi satu-satunya sumber untuk judul, sidebar, AppUserModelID, PDF, nama build, dan installer.
- Build: satu `FixNowDiagnostics.spec` (`--onedir`, x64, tanpa UPX, `asInvoker`), skrip Inno Setup, ZIP portable, dan folder `licenses/`.
- Tooling: `pytest` + `pytest-qt` (offscreen), `ruff` (`E`, `F`, `B`, `BLE001`, `S110`), dan uji lint yang menolak literal `#RRGGBB` di luar `ui/theme.py` serta impor `PyQt6`.

## Risks / Trade-offs

- [Regresi saat migrasi binding dan memecah berkas] → PySide6 dimigrasi terpisah dulu; ekstraksi per kelas dengan shim re-export; `pytest` hijau setiap langkah; matriks parity; tag git per fase.
- [`pythonnet` 3.2.1 dan PyInstaller 6.22.3 sudah terpasang di Python 3.14, tetapi pemuatan `LibreHardwareMonitorLib.dll` lewat .NET dan executable hasil build belum terbukti di 3.14] → Diverifikasi di tugas 2.3. Bila gagal, venv dibuat ulang dengan Python 3.13 dan seri PySide6 yang sama; keputusan dicatat di `docs/compat-notes.md`.
- [Biner Python 3.14/Qt 6.11 mungkin memakai instruksi yang tidak ada di AMD E1 Bobcat (tanpa SSE4.1/4.2)] → Verifikasi awal di fase migrasi dengan Intel SDE dan perangkat nyata. Bila gagal: coba versi PySide6/Python lain yang lolos; bila tetap gagal, batas dukungan dinaikkan ke E1 Jaguar (E1-2100 ke atas) dan didokumentasikan.
- [Data sensor berkurang tanpa WinRing0] → Sumber tingkat pengguna diprioritaskan; perbedaan cakupan sensor dicatat di `docs/sensor-driver.md` dan ditampilkan sebagai "Tidak tersedia", bukan nilai palsu.
- [COM apartment] → Objek WMI hanya hidup di thread `SensorHub`; uji memverifikasi tidak ada WMI dari thread GUI.
- [PyInstaller tidak menemukan modul tab lazy] → `hiddenimports` eksplisit dan flag `--self-check` pada executable hasil build.
- [Executable tanpa tanda tangan memicu SmartScreen] → Dicatat sebagai Open Question; tidak memblokir fungsi aplikasi.
- [Perangkat uji tidak semuanya tersedia] → VM/emulasi dan pencatatan keterbatasan di dokumen rilis.

## Migration Plan

1. **Fase 0 – Folder dan baseline**: salin berkas aktif, git init, kunci dependensi, suite warisan lulus, tag `baseline-v4.6`.
2. **Fase 1 – PySide6**: migrasi binding, verifikasi instruction set, tag `phase1-pyside6`.
3. **Fase 2 – Runtime**: versi, logging, `SensorHub`, PDH tanpa bahasa, hapus impor melingkar.
4. **Fase 3 – Kompatibilitas**: OpenGL probe, `asInvoker`, keputusan driver sensor, ukuran minimum.
5. **Fase 4 – Struktur**: protokol tab, lazy-loading, degradasi anggun, ekstraksi paket.
6. **Fase 5 – Tampilan simpel**: token, status, toast, audit aksi/label, dengan persetujuan tangkapan layar.
7. **Fase 6 – Parity dan matriks perangkat**: semua baris parity hijau.
8. **Fase 7 – Rilis**: build, installer, ZIP, lisensi, tag `v6.0.0`.

Rollback: folder `LaptopTester\` v4.6 tetap utuh dan dapat di-build; setiap fase di folder baru memiliki tag git.

## Open Questions

- Sertifikat code signing untuk mengurangi peringatan SmartScreen: beli sertifikat atau rilis tanpa tanda tangan dulu. Tidak mengubah build selain satu langkah penandatanganan opsional.
- Kanal distribusi publik (situs FixNow, GitHub Releases, atau lainnya). Tidak memengaruhi isi paket rilis.
