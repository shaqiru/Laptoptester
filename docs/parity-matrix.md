# Matriks Kesetaraan Fitur (Parity) v4.6 → v6

Satu baris per scenario dari 7 spec utama di `openspec/specs/` (61 scenario). v6 hanya dirilis bila setiap baris berstatus **Lulus** atau tercatat sebagai keterbatasan perangkat yang disetujui (design D8).

**Cara verifikasi**: `Otomatis` = cukup uji pytest; `Manual` = langkah di laptop nyata; `Keduanya` = uji pytest ada tetapi hanya mencakup sebagian, sisanya manual.

**Uji v4.6**: uji di suite warisan yang menyentuh scenario ini. `(parsial)` berarti uji hanya memeriksa sebagian perilaku. `-` berarti belum ada uji.

**Status**: `Lulus`, `Gagal`, `N/A` (perangkat tidak punya hardware terkait, sebutkan alasannya), `Belum diuji`.

Laptop pengembang untuk kolom v4.6: _isi merek/model, CPU, GPU, Windows build_ · Tanggal uji: _isi_

## cpu-frequency-telemetry (4)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 1 | Multi-Tier Nominal Base Clock Detection | Deteksi base clock pada prosesor hybrid | Manual (bandingkan base clock dengan spesifikasi resmi CPU) | `test_qa_suite::TestFunctionalQA::test_05_dynamic_cpu_frequency_reader` (parsial) | Belum diuji | Belum diuji |
| 2 | Multi-Tier Nominal Base Clock Detection | Fallback bertingkat saat PDH tidak tersedia | Otomatis (patch PDH gagal) | - | Belum diuji | Belum diuji |
| 3 | Task Manager Synchronized Dynamic Frequency | Frekuensi real-time saat idle dan load | Manual (bandingkan dengan Task Manager) | - | Belum diuji | Belum diuji |
| 4 | Task Manager Synchronized Dynamic Frequency | Baseline throttling selama stress test | Manual | - | Belum diuji | Belum diuji |

## crash-analyzer (8)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 5 | Deteksi Kesiapan Crash Dump | Konfigurasi dump terbaca aktif | Keduanya | `test_crash_analyzer_suite::test_04_crash_control_status_and_event_log_fallback` (parsial) | Belum diuji | Belum diuji |
| 6 | Deteksi Kesiapan Crash Dump | Konfigurasi dump dinonaktifkan | Otomatis (patch registry `CrashDumpEnabled=0`) | - | Belum diuji | Belum diuji |
| 7 | Pemindaian dan Parsing Berkas Dump | Pemindaian minidump berhasil | Keduanya | `test_crash_analyzer_suite::test_03_synthetic_minidump_generator_and_binary_parser` | Belum diuji | Belum diuji |
| 8 | Pemindaian dan Parsing Berkas Dump | Tidak ditemukan berkas dump | Otomatis (folder Minidump kosong) | - | Belum diuji | Belum diuji |
| 9 | Korelasi Windows Event Log | Shutdown mendadak tanpa dump (Event ID 41) | Keduanya | `test_crash_analyzer_suite::test_04_crash_control_status_and_event_log_fallback` (parsial) | Belum diuji | Belum diuji |
| 10 | Rekomendasi Berbahasa Indonesia | Crash karena driver GPU (0x116, nvlddmkm.sys) | Otomatis | `test_crash_analyzer_suite::test_02_driver_lookup_and_crash_correlation` | Belum diuji | Belum diuji |
| 11 | Simulasi Crash Instan | Eksekusi simulasi crash tanpa dialog konfirmasi | Keduanya (dry run otomatis; crash sungguhan hanya di VM) | `test_crash_analyzer_suite::test_05_crash_simulator_dry_run` (parsial) | Belum diuji | Belum diuji |
| 12 | Integrasi Tab Crash Analyzer | Navigasi ke tab Crash Analyzer | Otomatis | `test_crash_analyzer_suite::test_06_crash_analyzer_ui_tab_initialization`, `test_qa_suite::TestStabilityQA::test_01_main_window_lifecycle_and_tab_navigation` | Belum diuji | Belum diuji |

## diagnostic-report-pdf (9)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 13 | Header Branding dan Timestamp | Header tercetak dengan benar | Keduanya (periksa PDF secara visual) | `test_report_export_suite::test_02_html_generation_structure` | Belum diuji | Belum diuji |
| 14 | Identitas Perangkat Tanpa Data Pribadi | Identitas spesifikasi laptop ditampilkan | Keduanya | `test_report_export_suite::test_01_specs_and_pnp_scan` (parsial) | Belum diuji | Belum diuji |
| 15 | Tabel Pengujian Dua Kolom | Tampilan ringkas hasil pengujian | Keduanya | `test_report_export_suite::test_02_html_generation_structure` | Belum diuji | Belum diuji |
| 16 | Tabel Pengujian Dua Kolom | Kesehatan dan siklus baterai akurat | Keduanya (laptop dengan baterai aus) | `test_report_export_suite::test_06_battery_health_and_cycle_count_accuracy` | Belum diuji | Belum diuji |
| 17 | Keterangan Suhu dan Throttling | Suhu CPU overheat (> 85°C) | Otomatis (data suhu tiruan) | - | Belum diuji | Belum diuji |
| 18 | Bukti Visual Keyboard | Ada tombol keyboard tidak berfungsi | Keduanya | `test_report_export_suite::test_05_keyboard_screenshot_capture_and_html_pdf` | Belum diuji | Belum diuji |
| 19 | Bukti Visual Keyboard | Keyboard tanpa tombol rusak | Keduanya | `test_report_export_suite::test_05_keyboard_screenshot_capture_and_html_pdf` (parsial) | Belum diuji | Belum diuji |
| 20 | Deteksi Jalur dan Driver Hardware | Kamera terputus / Code 45 | Keduanya (fake tanpa kamera; manual dengan kamera dinonaktifkan di Device Manager) | `test_report_export_suite::test_01_specs_and_pnp_scan` (parsial) | Belum diuji | Belum diuji |
| 21 | Tombol Cetak Laporan | Teknisi menekan tombol cetak laporan | Keduanya (PDF terbuka di viewer default) | `test_report_export_suite::test_03_pdf_export_rendering`, `test_04_dialog_and_ui_integration` | Belum diuji | Belum diuji |

## endurance-testing (12)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 22 | Synthetic Endurance Workload | Mulai uji endurance sintetis | Keduanya | `test_endurance_suite::test_endurance_tab_ui_and_pause_resume` (parsial), `test_synthetic_canvas` | Belum diuji | Belum diuji |
| 23 | Synthetic Endurance Workload | Stop manual dengan konfirmasi | Keduanya | - | Belum diuji | Belum diuji |
| 24 | Synthetic Endurance Workload | Pause dan resume | Otomatis | `test_endurance_suite::test_endurance_tab_ui_and_pause_resume` | Belum diuji | Belum diuji |
| 25 | Countdown Digital Besar | Countdown berjalan real-time | Keduanya | - | Belum diuji | Belum diuji |
| 26 | Countdown Digital Besar | Uji selesai normal (PASSED) | Keduanya (preset durasi terpendek) | - | Belum diuji | Belum diuji |
| 27 | Pencegahan Sleep | Wake-lock aktif saat uji dimulai | Keduanya (`powercfg /requests`) | `test_endurance_suite::test_wake_lock` | Belum diuji | Belum diuji |
| 28 | Pencegahan Sleep | Wake-lock dilepas saat stop/selesai | Keduanya (`powercfg /requests`) | `test_endurance_suite::test_wake_lock` (parsial) | Belum diuji | Belum diuji |
| 29 | Heartbeat Sesi Berkala | Checkpoint tiap 5 detik | Otomatis | `test_endurance_suite::test_checkpoint_io` (parsial), `test_qa_suite::TestStabilityQA::test_05_endurance_test_session_and_crash_diagnostics` | Belum diuji | Belum diuji |
| 30 | Heartbeat Sesi Berkala | Stop bersih menulis `STOPPED_NORMAL` | Otomatis | `test_endurance_suite::test_crash_diagnostics_normal_clean` (parsial) | Belum diuji | Belum diuji |
| 31 | Deteksi Crash dan Interupsi | Shutdown mendadak atau BSOD terdeteksi | Keduanya (matikan paksa VM saat uji berjalan) | `test_endurance_suite::test_crash_diagnostics_abnormal` | Belum diuji | Belum diuji |
| 32 | Deteksi Crash dan Interupsi | Tanpa penghentian abnormal sebelumnya | Otomatis | `test_endurance_suite::test_crash_diagnostics_normal_clean` | Belum diuji | Belum diuji |
| 33 | Monitoring Suhu CPU Real-Time | Pembacaan suhu aktif | Keduanya | `test_endurance_suite::test_thermal_telemetry_reading` | Belum diuji | Belum diuji |

## fluent-light-ui (9)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 34 | Palet Warna Resmi Brand | Visualisasi elemen utama | Keduanya (uji QSS memuat 5 warna + tangkapan layar) | - | Belum diuji | Belum diuji |
| 35 | Hierarki Kedalaman dan Card Layering | Tampilan kartu modul diagnostik | Manual (tangkapan layar) | - | Belum diuji | Belum diuji |
| 36 | Indikator Navigasi Fluent Pill | Pemilihan tab pada navigasi | Manual (tangkapan layar) | - | Belum diuji | Belum diuji |
| 37 | Keterbacaan Telemetri Tinggi | Pembacaan metrik oleh teknisi | Keduanya (uji kontras token + tangkapan layar) | - | Belum diuji | Belum diuji |
| 38 | Kestabilan Fungsional Tanpa Regresi | Pengujian otomatis regresi | Otomatis (`pytest` seluruh suite; spec v4.6 menyebut 12 tes, saat ini `test_qa_suite.py` berisi 15) | `test_qa_suite.py` (15 tes) | Belum diuji | Belum diuji |
| 39 | Label Rilis Produksi Enterprise | Navigasi dan header tab thermal | Otomatis (periksa teks label) | - | Belum diuji | Belum diuji |
| 40 | Status Badge Dinamis dan Ringkas | Status siaga pada modul CPU/GPU | Keduanya | - | Belum diuji | Belum diuji |
| 41 | Status Badge Dinamis dan Ringkas | Peringatan anomali termal (> 95°C) | Otomatis (data suhu tiruan) | - | Belum diuji | Belum diuji |
| 42 | Microcopy Ringkas | Kartu cetak laporan tanpa paragraf berulang | Manual | - | Belum diuji | Belum diuji |

## laptop-hardware-specifications (9)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 43 | Identitas dan Nomor Seri | Deteksi sukses pada laptop | Keduanya | `test_qa_suite::TestFunctionalQA::test_10_about_laptop_specifications` (parsial) | Belum diuji | Belum diuji |
| 44 | Identitas dan Nomor Seri | Fallback saat S/N "Default String" | Otomatis (WMI tiruan) | - | Belum diuji | Belum diuji |
| 45 | Inspeksi GPU dan VRAM | Dual GPU (iGPU + dGPU) | Manual (laptop dengan dGPU) | - | Belum diuji | Belum diuji |
| 46 | Inspeksi GPU dan VRAM | Single GPU | Manual | - | Belum diuji | Belum diuji |
| 47 | Inspeksi Komponen Inti | Detail CPU, RAM, Storage, Motherboard, BIOS, OS, jaringan | Keduanya | `test_qa_suite::TestFunctionalQA::test_10_about_laptop_specifications` (parsial) | Belum diuji | Belum diuji |
| 48 | Navigasi About Laptop di Bawah | Navigasi ke tab About Laptop | Otomatis | `test_qa_suite::TestStabilityQA::test_01_main_window_lifecycle_and_tab_navigation` (parsial) | Belum diuji | Belum diuji |
| 49 | Navigasi About Laptop di Bawah | Isolasi peralihan tab (stress/kamera/mic berhenti) | Otomatis | `test_qa_suite::TestStabilityQA::test_01_main_window_lifecycle_and_tab_navigation` | Belum diuji | Belum diuji |
| 50 | Salin Spesifikasi Terstruktur | Penyalinan ke clipboard berhasil | Keduanya | `test_qa_suite::TestFunctionalQA::test_10_about_laptop_specifications` (parsial) | Belum diuji | Belum diuji |
| 51 | Inspeksi Telemetri Non-Blocking | Tab About Laptop terbuka instan | Keduanya | - | Belum diuji | Belum diuji |

## storage-diagnostics (10)

| # | Requirement | Scenario | Cara verifikasi | Uji v4.6 | Status v4.6 | Status v6 |
|---|---|---|---|---|---|---|
| 52 | Deteksi dan Pemilihan Drive | Banyak drive terpasang | Keduanya (colok flashdisk USB) | `test_qa_suite::TestFunctionalQA::test_04_storage_detector` (parsial) | Belum diuji | Belum diuji |
| 53 | Deteksi dan Pemilihan Drive | Pemilihan drive aktif (< 1 detik) | Manual | - | Belum diuji | Belum diuji |
| 54 | Telemetri S.M.A.R.T Read-Only | Pembacaan drive HDD | Manual (perlu HDD) | - | Belum diuji | Belum diuji |
| 55 | Telemetri S.M.A.R.T Read-Only | Pembacaan drive SSD/NVMe | Manual | - | Belum diuji | Belum diuji |
| 56 | Evaluasi Status Kesehatan | Kondisi normal (GOOD) | Otomatis (atribut S.M.A.R.T tiruan) | - | Belum diuji | Belum diuji |
| 57 | Evaluasi Status Kesehatan | Bad sector atau keausan parah (CRITICAL) | Otomatis (atribut S.M.A.R.T tiruan) | - | Belum diuji | Belum diuji |
| 58 | Alarm Audio dan Visual | Alarm saat drive CRITICAL dipilih | Keduanya | - | Belum diuji | Belum diuji |
| 59 | Uji Kecepatan Sekuensial Aman | Benchmark sekuensial dan random 4K sustained | Keduanya | `test_qa_suite::TestStabilityQA::test_04_time_bounded_benchmark_execution_and_telemetry` | Belum diuji | Belum diuji |
| 60 | Uji Kecepatan Sekuensial Aman | Pembatalan uji (Stop, pindah tab, tutup aplikasi) | Otomatis | `test_qa_suite::TestStabilityQA::test_03_benchmark_unbuffered_io_temporary_cleanup` (parsial) | Belum diuji | Belum diuji |
| 61 | Rekomendasi Instan | Rekomendasi untuk drive dengan bad sector | Otomatis (atribut S.M.A.R.T tiruan) | - | Belum diuji | Belum diuji |
