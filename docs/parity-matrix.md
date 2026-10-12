# Matriks Kesetaraan Fitur (Parity) v4.6 → v6

Satu baris per scenario dari 7 spec utama di `openspec/specs/` (61 scenario). v6 hanya dirilis bila setiap baris berstatus **Lulus** atau tercatat sebagai keterbatasan perangkat yang disetujui (design D8).

**Cara verifikasi**: `Otomatis` = cukup uji pytest; `Manual` = langkah di laptop nyata; `Keduanya` = uji pytest ada tetapi hanya mencakup sebagian, sisanya manual.

**Uji v4.6**: uji di suite warisan yang menyentuh scenario ini. `(parsial)` berarti uji hanya memeriksa sebagian perilaku. `-` berarti belum ada uji.

**Status**: `Lulus`, `Gagal` (perilaku v4.6 tidak memenuhi scenario; v6 wajib memperbaikinya atau pemilik produk menyetujuinya sebagai pengecualian), `N/A` (perangkat tidak punya hardware terkait), `Belum diuji`.

## Lingkungan uji v4.6

- Laptop: Lenovo IdeaPad Flex 5 14IAU7 (82R7), Intel Core i5-1235U (hybrid, base 1,30 GHz), Intel Iris Xe (satu GPU), RAM 16 GB LPDDR4, Intel SSD NVMe 512 GB, baterai internal (health 87,8%, 411 siklus), webcam internal
- Windows 11 Home Single Language build 26300, bahasa en-US, akun **non-admin**, laptop berjalan dengan **baterai** (tanpa charger)
- Kode: tag `baseline-v4.6`, Python 3.14.7, PyQt6 6.11.0
- Tanggal: 12 Okt 2026
- Metode: skrip probe menjalankan kode v4.6 asli (offscreen) dan mencatat bukti per baris; data tiruan hanya dipakai untuk kondisi yang tidak ada di laptop ini (BIOS "Default String", kamera Code 45, drive CRITICAL, suhu 96°C, checkpoint dari sesi yang terputus, registry dump nonaktif). Simulasi BSOD sungguhan dan mematikan paksa laptop **tidak** dijalankan.
- Tangkapan layar bukti: `docs/parity-evidence/v4.6/`

## cpu-frequency-telemetry (4)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 1 | Multi-Tier Nominal Base Clock Detection | Deteksi base clock pada prosesor hybrid | Manual (bandingkan base clock dengan spesifikasi resmi CPU) | `test_qa_suite::TestFunctionalQA::test_05_dynamic_cpu_frequency_reader` (parsial) | Lulus | Base 1300 MHz dari PDH, sesuai spesifikasi i5-1235U; nilai TSC registry 2496 MHz diabaikan | Belum diuji |
| 2 | Multi-Tier Nominal Base Clock Detection | Fallback bertingkat saat PDH tidak tersedia | Otomatis (patch PDH gagal) | - | Lulus | Tanpa PDH: 1300 MHz (Power API); tanpa PDH dan Power API: 1300 MHz (psutil/WMI); hanya registry: 2496 MHz; tidak ada crash | Belum diuji |
| 3 | Task Manager Synchronized Dynamic Frequency | Frekuensi real-time saat idle dan load | Manual (bandingkan dengan Task Manager) | - | Lulus | Idle 1,99-2,08 GHz, beban 12 thread 4,41-4,46 GHz (turbo maks i5-1235U 4,4 GHz). Rumus memakai counter `% Processor Performance` yang sama dengan Task Manager; perbandingan berdampingan dengan Task Manager tidak dilakukan | Belum diuji |
| 4 | Task Manager Synchronized Dynamic Frequency | Baseline throttling selama stress test | Manual | - | **Gagal** | Stress 15 detik: putusan "Thermal Throttling Terdeteksi: Penurunan 65,5%" pada 55,9°C dengan frekuensi tetap 4,37 GHz. Penurunan dihitung dari fluktuasi Ops/s, bukan frekuensi. Pembacaan sesaat 0,52 GHz juga muncul. Laptop memakai baterai; ulangi dengan charger untuk memastikan | Belum diuji |

## crash-analyzer (8)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 5 | Deteksi Kesiapan Crash Dump | Konfigurasi dump terbaca aktif | Keduanya | `test_crash_analyzer_suite::test_04_crash_control_status_and_event_log_fallback` (parsial) | Lulus | `CrashDumpEnabled=3` (Minidump), `C:\WINDOWS\Minidump` ada, status "Windows Crash Dump Siap" | Belum diuji |
| 6 | Deteksi Kesiapan Crash Dump | Konfigurasi dump dinonaktifkan | Otomatis (patch registry `CrashDumpEnabled=0`) | - | Lulus | Status tiruan nonaktif: label "NONAKTIF", "Perekaman Crash Dump Dinonaktifkan di Windows", tombol "Aktifkan Minidump" tampil dan aktif | Belum diuji |
| 7 | Pemindaian dan Parsing Berkas Dump | Pemindaian minidump berhasil | Keduanya | `test_crash_analyzer_suite::test_03_synthetic_minidump_generator_and_binary_parser` | Belum diuji | Perlu dijalankan sebagai Administrator (v4.6 selalu meminta admin). Sebagai non-admin: 2 berkas `.dmp` terdaftar, tetapi pembacaan ditolak ("Permission denied") dan aplikasi diam-diam menampilkan `0x00000000 UNKNOWN`, padahal Event Log mencatat `0xC000021A`. Relevan untuk mode `asInvoker` (tugas 4.2) | Belum diuji |
| 8 | Pemindaian dan Parsing Berkas Dump | Tidak ditemukan berkas dump | Otomatis (folder Minidump kosong) | - | Lulus | Folder kosong: 0 rekaman, ringkasan "Tidak ditemukan berkas crash dump (.dmp) maupun rekaman BSOD fatal" | Belum diuji |
| 9 | Korelasi Windows Event Log | Shutdown mendadak tanpa dump (Event ID 41) | Keduanya | `test_crash_analyzer_suite::test_04_crash_control_status_and_event_log_fallback` (parsial) | Lulus | Event 41 nyata (17 Sep 2026) tercatat sebagai "Kernel-Power (Mati Mendadak / Daya Putus)" | Belum diuji |
| 10 | Rekomendasi Berbahasa Indonesia | Crash karena driver GPU (0x116, nvlddmkm.sys) | Otomatis | `test_crash_analyzer_suite::test_02_driver_lookup_and_crash_correlation` | **Gagal** | Kesimpulan masalah grafis, DDU, dan pemantauan suhu GPU/VRAM ada; pemeriksaan daya **VRM tidak disebut** | Belum diuji |
| 11 | Simulasi Crash Instan | Eksekusi simulasi crash tanpa dialog konfirmasi | Keduanya (dry run otomatis; crash sungguhan hanya di VM) | `test_crash_analyzer_suite::test_05_crash_simulator_dry_run` (parsial) | Lulus | Kode `on_simulate_crash_clicked` memanggil `trigger_instant_bsod` langsung tanpa dialog atau jeda; dry run berhasil. Crash sungguhan tidak dijalankan | Belum diuji |
| 12 | Integrasi Tab Crash Analyzer | Navigasi ke tab Crash Analyzer | Otomatis | `test_crash_analyzer_suite::test_06_crash_analyzer_ui_tab_initialization`, `test_qa_suite::TestStabilityQA::test_01_main_window_lifecycle_and_tab_navigation` | Lulus | Tombol ke-11 "Crash Analyzer" membuka tab dan tertandai aktif | Belum diuji |

## diagnostic-report-pdf (9)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 13 | Header Branding dan Timestamp | Header tercetak dengan benar | Keduanya (periksa PDF secara visual) | `test_report_export_suite::test_02_html_generation_structure` | Lulus | Logo base64, "LAPORAN LAPTOP", timestamp `DD Mmm YYYY • HH:MM WIB`; tanpa nomor audit atau nama pemeriksa | Belum diuji |
| 14 | Identitas Perangkat Tanpa Data Pribadi | Identitas spesifikasi laptop ditampilkan | Keduanya | `test_report_export_suite::test_01_specs_and_pnp_scan` (parsial) | **Gagal** | Semua field ada dan tanpa data pelanggan, tetapi Processor tertulis "Intel64 Family 6 Model 154 Stepping 4, GenuineIntel" (bukan "12th Gen Intel Core i5-1235U") dan Model hanya "82R7" | Belum diuji |
| 15 | Tabel Pengujian Dua Kolom | Tampilan ringkas hasil pengujian | Keduanya | `test_report_export_suite::test_02_html_generation_structure` | Lulus | Dua kolom (Komponen 25%, Keterangan 75%), tanpa kolom status; 8 komponen; storage memuat "1043 MB/s (Baca) / 1078 MB/s (Tulis)" | Belum diuji |
| 16 | Tabel Pengujian Dua Kolom | Kesehatan dan siklus baterai akurat | Keduanya (laptop dengan baterai aus) | `test_report_export_suite::test_06_battery_health_and_cycle_count_accuracy` | Lulus | Data WMI nyata: health 87,8%, 46.070 / 52.500 mWh, degradasi 12,2%, 411 siklus | Belum diuji |
| 17 | Keterangan Suhu dan Throttling | Suhu CPU overheat (> 85°C) | Otomatis (data suhu tiruan) | - | Lulus | Puncak 91°C: "Overheat & Penurunan Performa (Throttling)", suhu standar, suhu puncak, catatan fan dan pasta termal | Belum diuji |
| 18 | Bukti Visual Keyboard | Ada tombol keyboard tidak berfungsi | Keduanya | `test_report_export_suite::test_05_keyboard_screenshot_capture_and_html_pdf` | Lulus | Tangkapan layar widget keyboard tersemat, keterangan "Tuts Hijau = Aktif Normal, Tuts Gelap = Tidak Merespons / Mati Fisik" | Belum diuji |
| 19 | Bukti Visual Keyboard | Keyboard tanpa tombol rusak | Keduanya | `test_report_export_suite::test_05_keyboard_screenshot_capture_and_html_pdf` (parsial) | Lulus | Tangkapan layar tetap disertakan walau tanpa tuts rusak | Belum diuji |
| 20 | Deteksi Jalur dan Driver Hardware | Kamera terputus / Code 45 | Keduanya (fake tanpa kamera; manual dengan kamera dinonaktifkan di Device Manager) | `test_report_export_suite::test_01_specs_and_pnp_scan` (parsial) | Lulus | Kamera tiruan Code 45: "Kamera Terputus (Code 45 / Fleksibel Putus)"; tanpa kamera: "Kamera Tidak Terdeteksi (Kabel / Modul Rusak)". Perilaku sesuai; teks berbeda dari kutipan spec | Belum diuji |
| 21 | Tombol Cetak Laporan | Teknisi menekan tombol cetak laporan | Keduanya (PDF terbuka di viewer default) | `test_report_export_suite::test_03_pdf_export_rendering`, `test_04_dialog_and_ui_integration` | Belum diuji | Tombol "Cetak Laporan (PDF)" ada di header dan tab About; kode memakai dialog simpan lalu `os.startfile`; PDF 74 KB berhasil dirender. Pembukaan di viewer belum dilihat langsung | Belum diuji |

## endurance-testing (12)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 22 | Synthetic Endurance Workload | Mulai uji endurance sintetis | Keduanya | `test_endurance_suite::test_endurance_tab_ui_and_pause_resume` (parsial), `test_synthetic_canvas` | Lulus | Preset default "24 Jam", animasi interval 16 ms (~60 FPS), wake-lock aktif, tombol menjadi "Stop Test", "Pause Test" aktif | Belum diuji |
| 23 | Synthetic Endurance Workload | Stop manual dengan konfirmasi | Keduanya | - | Lulus | Dialog konfirmasi muncul; "No" tetap berjalan, "Yes" berhenti dan wake-lock dilepas | Belum diuji |
| 24 | Synthetic Endurance Workload | Pause dan resume | Otomatis | `test_endurance_suite::test_endurance_tab_ui_and_pause_resume` | Lulus | Pause: timer berhenti, checkpoint "PAUSED", tombol "Resume Test", detik tetap 6 selama 2 detik; resume lanjut ke 7 | Belum diuji |
| 25 | Countdown Digital Besar | Countdown berjalan real-time | Keduanya | - | Lulus | 24:00:00 menjadi 23:59:54 setelah 6 detik, progress bar diperbarui | Belum diuji |
| 26 | Countdown Digital Besar | Uji selesai normal (PASSED) | Keduanya (preset durasi terpendek) | - | Lulus | Target 3 detik (jalur kode sama dengan preset 10 menit): status "PASSED (24 JAM SUKSES)", dialog selesai, checkpoint "COMPLETED_PASSED", wake-lock dilepas | Belum diuji |
| 27 | Pencegahan Sleep | Wake-lock aktif saat uji dimulai | Keduanya (`powercfg /requests`) | `test_endurance_suite::test_wake_lock` | Lulus | Keempat flag ES_* dipakai, `SetThreadExecutionState` berhasil | Belum diuji |
| 28 | Pencegahan Sleep | Wake-lock dilepas saat stop/selesai | Keduanya (`powercfg /requests`) | `test_endurance_suite::test_wake_lock` (parsial) | Lulus | Release ke `ES_CONTINUOUS` berhasil saat stop manual dan saat selesai | Belum diuji |
| 29 | Heartbeat Sesi Berkala | Checkpoint tiap 5 detik | Otomatis | `test_endurance_suite::test_checkpoint_io` (parsial), `test_qa_suite::TestStabilityQA::test_05_endurance_test_session_and_crash_diagnostics` | **Gagal** | Interval 5000 ms, status "RUNNING", timestamp, elapsed, suhu CPU tertulis. Sisa durasi tidak ditulis (hanya target) dan suhu GPU selalu "--" | Belum diuji |
| 30 | Heartbeat Sesi Berkala | Stop bersih menulis `STOPPED_NORMAL` | Otomatis | `test_endurance_suite::test_crash_diagnostics_normal_clean` (parsial) | Lulus | Checkpoint "STOPPED_NORMAL" setelah stop manual | Belum diuji |
| 31 | Deteksi Crash dan Interupsi | Shutdown mendadak atau BSOD terdeteksi | Keduanya (matikan paksa VM saat uji berjalan) | `test_endurance_suite::test_crash_diagnostics_abnormal` | Lulus | Checkpoint "RUNNING" sebelum waktu boot: banner "CRASH DETECTED", waktu 01:02:03, kode 0xC000021A dari Event Log. Mematikan paksa sungguhan tidak dilakukan | Belum diuji |
| 32 | Deteksi Crash dan Interupsi | Tanpa penghentian abnormal sebelumnya | Otomatis | `test_endurance_suite::test_crash_diagnostics_normal_clean` | Lulus | "STOPPED_NORMAL", "COMPLETED_PASSED", dan tanpa checkpoint: banner tidak muncul | Belum diuji |
| 33 | Monitoring Suhu CPU Real-Time | Pembacaan suhu aktif | Keduanya | `test_endurance_suite::test_thermal_telemetry_reading` | Lulus | 53,9°C dari "Thermal Zone (TZS0)" | Belum diuji |

## fluent-light-ui (9)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 34 | Palet Warna Resmi Brand | Visualisasi elemen utama | Keduanya (uji QSS memuat 5 warna + tangkapan layar) | - | **Gagal** | Kelima warna ada di `MODERN_STYLE`; jendela dan sidebar #F4F4F4, kartu About putih. Kartu di tab Thermal berwarna #F4F4F4 (sama dengan kanvas), bukan #FFFFFF (`thermal-standby.png`) | Belum diuji |
| 35 | Hierarki Kedalaman dan Card Layering | Tampilan kartu modul diagnostik | Manual (tangkapan layar) | - | Lulus | Header modul tanpa kartu; `QFrame.Card` border 1px #E2E8F0, radius 8px, tanpa bayangan | Belum diuji |
| 36 | Indikator Navigasi Fluent Pill | Pemilihan tab pada navigasi | Manual (tangkapan layar) | - | Lulus | `NavBtn:checked`: latar #FFFFFF, teks #0169E9 tebal, `border-left: 3px solid #0169E9`; terlihat di tangkapan layar | Belum diuji |
| 37 | Keterbacaan Telemetri Tinggi | Pembacaan metrik oleh teknisi | Keduanya (uji kontras token + tangkapan layar) | - | **Gagal** | Nilai Thermal 20px (di bawah 24-28px). Nilai suhu berwarna: #059669 kontras 3,43:1, #F59E0B 1,95:1, #F97316 2,55:1 terhadap kartu; Battery Health 28px tetapi #059669 3,77:1. Nilai hitam (#0F172A) lolos 16:1 | Belum diuji |
| 38 | Kestabilan Fungsional Tanpa Regresi | Pengujian otomatis regresi | Otomatis (`pytest` seluruh suite; spec v4.6 menyebut 12 tes, saat ini `test_qa_suite.py` berisi 15) | `test_qa_suite.py` (15 tes) | Lulus | 40/40 lulus (`docs/baseline.md`), termasuk 15 tes `test_qa_suite.py` | Belum diuji |
| 39 | Label Rilis Produksi Enterprise | Navigasi dan header tab thermal | Otomatis (periksa teks label) | - | **Gagal** | Subtitle "HARDWARE SUITE • ENTERPRISE" dan judul kartu benar; tanpa "Beta Tester". Tombol nav tampil sebagai "Suhu T̲hermal (CPU)": `&` dibaca Qt sebagai penanda mnemonic sehingga hilang | Belum diuji |
| 40 | Status Badge Dinamis dan Ringkas | Status siaga pada modul CPU/GPU | Keduanya | - | Lulus | Thermal dan GPU: "● Siap Diuji", badge "Status: Standby", tanpa kalimat instruksi | Belum diuji |
| 41 | Status Badge Dinamis dan Ringkas | Peringatan anomali termal (> 95°C) | Otomatis (data suhu tiruan) | - | Lulus | Suhu tiruan 96°C saat stress: stress berhenti, banner "PROTEKSI DARURAT" merah dengan border 2px | Belum diuji |
| 42 | Microcopy Ringkas | Kartu cetak laporan tanpa paragraf berulang | Manual | - | Lulus | Kartu berisi judul "Laporan Laptop Resmi FixNow (PDF A4)" dan tombol saja. Catatan: em dash masih ada di judul "TEST 24 JAM — ENDURANCE & BURN-IN STABILITY" | Belum diuji |

## laptop-hardware-specifications (9)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 43 | Identitas dan Nomor Seri | Deteksi sukses pada laptop | Keduanya | `test_qa_suite::TestFunctionalQA::test_10_about_laptop_specifications` (parsial) | Lulus | "LENOVO IdeaPad Flex 5 14IAU7 (82R7)", S/N PW03X3FA, UUID, serial motherboard (`about-laptop.png`) | Belum diuji |
| 44 | Identitas dan Nomor Seri | Fallback saat S/N "Default String" | Otomatis (WMI tiruan) | - | **Gagal** | Tidak crash, tetapi BIOS tiruan "Default String" membuat kartu menampilkan teks "Default String" apa adanya, bukan fallback informatif | Belum diuji |
| 45 | Inspeksi GPU dan VRAM | Dual GPU (iGPU + dGPU) | Manual (laptop dengan dGPU) | - | N/A | Laptop uji hanya punya iGPU; uji di perangkat matriks D9 | Belum diuji |
| 46 | Inspeksi GPU dan VRAM | Single GPU | Manual | - | Lulus | Kartu "Intel Iris Xe Graphics", iGPU, 2,0 GB VRAM, driver 32.0.101.7085 (3-3-2026), 1920 x 1200 @ 60Hz | Belum diuji |
| 47 | Inspeksi Komponen Inti | Detail CPU, RAM, Storage, Motherboard, BIOS, OS, jaringan | Keduanya | `test_qa_suite::TestFunctionalQA::test_10_about_laptop_specifications` (parsial) | **Gagal** | CPU (10 core, 12 thread, base 1300 MHz), modul RAM, storage, motherboard, BIOS, OS tersedia. Informasi **jaringan tidak ada** di tab About Laptop | Belum diuji |
| 48 | Navigasi About Laptop di Bawah | Navigasi ke tab About Laptop | Otomatis | `test_qa_suite::TestStabilityQA::test_01_main_window_lifecycle_and_tab_navigation` (parsial) | Lulus | Tombol terakhir di bawah pembatas, membuka tab dan tertandai aktif | Belum diuji |
| 49 | Navigasi About Laptop di Bawah | Isolasi peralihan tab (stress/kamera/mic berhenti) | Otomatis | `test_qa_suite::TestStabilityQA::test_01_main_window_lifecycle_and_tab_navigation` | Lulus | Stress CPU yang berjalan berhenti saat pindah ke About Laptop | Belum diuji |
| 50 | Salin Spesifikasi Terstruktur | Penyalinan ke clipboard berhasil | Keduanya | `test_qa_suite::TestFunctionalQA::test_10_about_laptop_specifications` (parsial) | Lulus | Clipboard 1.254 karakter terstruktur; tombol berubah menjadi "✓ Spesifikasi Disalin!" | Belum diuji |
| 51 | Inspeksi Telemetri Non-Blocking | Tab About Laptop terbuka instan | Keduanya | - | Lulus | Tier 1 0,001 detik; tier 2 (WMI) 0,18 detik di worker | Belum diuji |

## storage-diagnostics (10)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Bukti / catatan v4.6 | Status v6 |
|---|---|---|---|---|---|---|---|
| 52 | Deteksi dan Pemilihan Drive | Banyak drive terpasang | Keduanya (colok flashdisk USB) | `test_qa_suite::TestFunctionalQA::test_04_storage_detector` (parsial) | Belum diuji | Laptop hanya punya satu drive: "[Disk 0] INTEL SSDPEKNW512GZL (NVMe SSD - 477 GB) [G:, C:]", pindai 1,4 detik. Perlu flashdisk USB terpasang | Belum diuji |
| 53 | Deteksi dan Pemilihan Drive | Pemilihan drive aktif (< 1 detik) | Manual | - | Lulus | `on_drive_selected` 0,001 detik | Belum diuji |
| 54 | Telemetri S.M.A.R.T Read-Only | Pembacaan drive HDD | Manual (perlu HDD) | - | N/A | Laptop uji tanpa HDD; uji di perangkat matriks D9 | Belum diuji |
| 55 | Telemetri S.M.A.R.T Read-Only | Pembacaan drive SSD/NVMe | Manual | - | **Gagal** | Suhu 40°C, health 96% (dari wear 4%), Total Host Writes 15,41 TB, Media & Data Errors 0 tampil. **Available Spare tidak ditampilkan**; Percentage Used hanya tersirat lewat health % (`storage.png`) | Belum diuji |
| 56 | Evaluasi Status Kesehatan | Kondisi normal (GOOD) | Otomatis (atribut S.M.A.R.T tiruan) | - | Lulus | GOOD, 97%; drive nyata GOOD 96%, badge "Good" | Belum diuji |
| 57 | Evaluasi Status Kesehatan | Bad sector atau keausan parah (CRITICAL) | Otomatis (atribut S.M.A.R.T tiruan) | - | Lulus | Reallocated 4, pending 1: CRITICAL, badge merah "Bad" | Belum diuji |
| 58 | Alarm Audio dan Visual | Alarm saat drive CRITICAL dipilih | Keduanya | - | Lulus | Banner bahaya tampil dan `MessageBeep(MB_ICONHAND)` dipanggil sekali; bunyi tidak didengar langsung | Belum diuji |
| 59 | Uji Kecepatan Sekuensial Aman | Benchmark sekuensial dan random 4K sustained | Keduanya | `test_qa_suite::TestStabilityQA::test_04_time_bounded_benchmark_execution_and_telemetry` | Lulus | Uji time-bounded dengan telemetri lulus; uji cepat laporan 1043 MB/s baca, 1078 MB/s tulis | Belum diuji |
| 60 | Uji Kecepatan Sekuensial Aman | Pembatalan uji (Stop, pindah tab, tutup aplikasi) | Otomatis | `test_qa_suite::TestStabilityQA::test_03_benchmark_unbuffered_io_temporary_cleanup` (parsial) | Lulus | Uji pembatalan membersihkan berkas sementara; `switch_tab` dan `closeEvent` memanggil `stop_benchmark` | Belum diuji |
| 61 | Rekomendasi Instan | Rekomendasi untuk drive dengan bad sector | Otomatis (atribut S.M.A.R.T tiruan) | - | Lulus | "Segera lakukan BACKUP DATA pelanggan ... penggantian unit (upgrade ke SSD baru)" | Belum diuji |

## Ringkasan v4.6

| Status | Jumlah | Baris |
|---|---|---|
| Lulus | 46 | sisanya |
| Gagal | 10 | 4, 10, 14, 29, 34, 37, 39, 44, 47, 55 |
| N/A | 2 | 45, 54 |
| Belum diuji | 3 | 7 (perlu admin), 21 (lihat PDF terbuka), 52 (perlu flashdisk) |

Temuan di luar 61 scenario (tidak masuk hitungan): bilah atas menampilkan "Windows 10 Hom..." di Windows 11; teks "Cetak Laporan (PDF)" dan nomor WA di bilah atas terpotong pada lebar 1180 px.
