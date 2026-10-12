# Tasks: Implementasi Fitur TEST 24 JAM

## 1. Crash Analysis & Session Persistence Engine

- [x] 1.1 Implementasikan modul session persistence (`endurance_session.json`) dengan operasi atomic write, heartbeat update setiap 5 detik, dan verifikasi pembacaan status session.
- [x] 1.2 Implementasikan Win32 Display Wake-Lock helper (`SetThreadExecutionState`) untuk mengunci layar tetap menyala selama pengetesan dan melepasnya saat pengetesan selesai.
- [x] 1.3 Implementasikan modul diagnosa crash (pemeriksaan boot time vs last heartbeat, scan file `C:\Windows\Minidump\*.dmp`, serta query Windows Event Log ID 41 & 1001) untuk mengekstrak BugCheck Code dan driver penyebab crash.

## 2. Synthetic Endurance Workload & Visuals

- [x] 2.1 Bangun komponen visual canvas animasi 60 FPS (OpenGL / QPainter widget) yang menghasilkan beban grafis dan pacing frame konstan setara YouTube video playback (~15-25% utilitas).
- [x] 2.2 Hubungkan kontrol start, stop, dan timer interval pengujian dengan engine animasi.

## 3. UI Tab "TEST 24 JAM" & Telemetry

- [x] 3.1 Buat kelas widget `EnduranceTestTab` dengan tampilan countdown digital format `HH:MM:SS`, selector preset durasi (24h, 12h, 6h, 2h, Custom), dan status progress bar.
- [x] 3.2 Tampilkan panel telemetri real-time (Suhu CPU/GPU, Uptime, Status Charger AC/Baterai).
- [x] 3.3 Buat card/banner Crash Diagnostics Alert di bagian atas tab yang otomatis muncul jika sesi sebelumnya terputus/mati mendadak, menampilkan jam ke berapa laptop mati dan analisa BugCheck.

## 4. Integrasi Aplikasi & Verifikasi

- [x] 4.1 Tambahkan tombol tab "TEST 24 JAM" pada sidebar dan daftarkan ke stacked widget utama di `main.py`.
- [x] 4.2 Jalankan pengujian QA terisolasi untuk memverifikasi fungsionalitas countdown timer, wake-lock, write heartbeat, dan deteksi crash tanpa error sintaks atau regresi.
