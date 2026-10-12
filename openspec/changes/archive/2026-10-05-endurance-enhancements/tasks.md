# Tasks: Endurance Testing Enhancements

## 1. Core Thermal & Background Persistence Fixes

- [x] 1.1 Perbaiki integrasi pembacaan suhu CPU pada `_update_telemetry` dengan memanggil `_global_thermal_reader.read_temperature()`.
- [x] 1.2 Perkuat `WakeLockManager` dengan flag `ES_AWAYMODE_REQUIRED` dan ubah timer detik ke `Qt.TimerType.PreciseTimer` agar tetap berjalan stabil saat window diminimize.

## 2. UI Controls & State Machine

- [x] 2.1 Satukan tombol Start/Stop menjadi satu tombol toggle `btn_action` dengan perubahan warna/label dinamis dan dialog konfirmasi sebelum pengujian dihentikan.
- [x] 2.2 Tambahkan tombol `btn_pause` untuk mendukung jeda (pause) dan melanjutkan (resume) pengujian dengan status checkpoint `PAUSED`.

## 3. Verifikasi & Pengujian

- [x] 3.1 Update suite pengujian unit `test_endurance_suite.py` untuk menguji pause/resume, wake-lock away-mode, dan validasi pembacaan suhu.
- [x] 3.2 Jalankan unit test dan verifikasi visual GUI bebas error sintaks.
