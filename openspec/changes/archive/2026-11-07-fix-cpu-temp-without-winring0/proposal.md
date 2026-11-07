# Proposal

## Why

Setelah LibreHardwareMonitor diganti ke 0.9.6 tanpa WinRing0 (change `holistic-quality-uplift`, tugas 4.3), suhu CPU di laptop Intel Gen 6/7 terbaca 24.9°C (nilai konstan zona ACPI, yaitu 298 K) dan kadang hilang, sedangkan di Lenovo Yoga Gen 12 tampil "N/A". Di v4.6 semuanya normal karena suhu die dibaca lewat driver WinRing0. Keputusan 4.3 mengasumsikan tier berikutnya (zona termal PDH, ACPI, WMI) cukup; asumsi itu hanya terbukti di laptop pengembangan (i5-1235U) dan gagal di perangkat lain.

## What Changes

- Sensor suhu yang konstan atau tidak bergerak (mis. 298 K) dan sensor suhu ruangan tidak lagi ditampilkan sebagai suhu CPU. Indikator menampilkan "Tidak tersedia" disertai alasan dan langkah memperbaikinya.
- Pembacaan suhu valid terakhir dipertahankan sampai batas waktu pendek bila satu tick membaca kosong, sehingga indikator tidak berkedip hilang.
- Aplikasi mendeteksi PawnIO. Bila terpasang dan aplikasi berjalan sebagai Administrator, suhu die per-core dibaca lewat LibreHardwareMonitor 0.9.6 (mengembalikan perilaku v4.6 tanpa driver yang diblokir). Bila belum, banner menjelaskan cara memasangnya. Aplikasi tidak memasang atau membundel driver.
- Menyelidiki dan, bila ada, memakai sumber non-driver untuk Yoga Gen 12 dan Gen 6/7 berdasarkan data zona termal dari perangkat tersebut.
- Teks status dan label sumber seragam di tab Thermal, GPU, dan Endurance.
- Tidak ada perubahan pada ambang proteksi suhu. Tidak mengembalikan WinRing0 atau LHM 0.9.4.

## Capabilities

### New Capabilities
- `cpu-temperature-telemetry`: pembacaan suhu CPU berlapis (die, zona termal, ambient), validasi sensor, penahan nilai terakhir, dan pesan "Tidak tersedia" yang jujur.

### Modified Capabilities
<!-- Tidak ada: thermal-protection sudah mensyaratkan suhu die valid dan tidak berubah. -->

## Impact

- Kode: `fixnow/sensors/thermal.py`, `fixnow/sensors/hub.py`, `fixnow/ui/status.py`, tampilan suhu di `main.py` (tab Thermal, GPU) dan `endurance_feature.py`.
- Tes: `test_thermal_guard.py`, `test_admin_mode.py`, `test_sensor_driver.py`, `test_experimental_thermal.py`, serta tes baru untuk validasi sensor konstan dan penahan nilai.
- Dokumen: `docs/sensor-driver.md` (koreksi klaim "tier berikutnya tetap bekerja"), `docs/compat-notes.md`.
- Tidak ada dependensi atau driver baru yang dibundel. PawnIO opsional dan dipasang pengguna.
- Berkaitan dengan syarat "Bebas Peringatan Antivirus dari Driver Sensor" pada change `holistic-quality-uplift`, yang tetap dipenuhi.
