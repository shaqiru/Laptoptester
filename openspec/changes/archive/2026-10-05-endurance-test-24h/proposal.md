# Proposal: Fitur TEST 24 JAM (Endurance Test & Crash Diagnostics)

## Why

Setelah teknisi melakukan perbaikan mesin laptop (misal perbaikan jalur power, IC charging, VRM, reball/servis chipset atau prosesor), laptop wajib diuji ketahanannya secara kontinu (burn-in / endurance test) selama 24 jam untuk memastikan unit stabil sebelum diserahkan ke pelanggan. Kebiasaan teknisi memutar video YouTube selama 24 jam sering gagal karena internet mati/RTO, browser freeze, atau video buffering, sehingga mesin menjadi dingin dan pengujian terhenti.

Fitur ini menyediakan pengujian ketahanan offline mandiri (stand-alone synthetic endurance workload) yang mensimulasikan profil beban kerja video playback (beban konstan ringan-sedang ~15-25% CPU & GPU rendering/decode canvas 60 FPS tanpa butuh file video eksternal atau koneksi internet), dilengkapi digital countdown timer besar, display wake-lock, pencatatan session checkpoint setiap beberapa detik, serta deteksi dan analisis otomatis dump crash (ala WhoCrashed / Windows Minidump & Event Log) jika laptop mati atau BSOD sebelum 24 jam.

## What Changes

- Menambahkan tab navigasi baru **"TEST 24 JAM"** di sidebar aplikasi.
- **Synthetic Media Playback Simulation**: Simulasi beban rendering grafis dinamis 60 FPS (OpenGL / Animated Canvas render) dikombinasikan dengan timer thread reguler untuk mereplikasi beban hardware decode & presentation video YouTube tanpa memerlukan file MP4 eksternal ataupun internet.
- **Countdown Timer Digital**: Tampilan countdown jam digital besar (`HH:MM:SS`) dari preset 24 Jam (tersedia juga opsi 12 Jam, 6 Jam, 2 Jam, Custom) dengan progress bar.
- **Display Wake-Lock**: Mencegah Windows sleep, screen turn-off, atau hibernate menggunakan Windows API `SetThreadExecutionState`.
- **Session Checkpoint / Heartbeat**: Menyimpan progres pengujian dan status telemetri ke file JSON lokal secara berkala (setiap 5 detik).
- **Crash & Blue Screen (BSOD) Diagnostics**:
  - Mendeteksi jika pengujian sebelumnya mati mendadak (abnormal reboot / power-loss).
  - Menampilkan waktu laptop mati (contoh: "Laptop mati pada jam ke 08:12:40").
  - Memindai crash dump Windows (`C:\Windows\Minidump\*.dmp` dan Event Log ID 41 / 1001) untuk mengekstrak kode BugCheck (misal `0x00000124 WHEA_UNCORRECTABLE_ERROR`) dan modul/driver penyebab crash.
- Export laporan komprehensif seluruh pengujian disiapkan untuk fitur terpisah di masa mendatang.

## Capabilities

### New Capabilities
- `endurance-testing`: Pengujian ketahanan dan stabilitas sistem (burn-in 24 jam) berbasis synthetic workload simulation, digital countdown, wake-lock, session checkpointing, dan analisis crash dump Windows saat terjadi shutdown/BSOD tak terduga.

### Modified Capabilities
*(None)*

## Impact

- **UI & Navigation**: Tab baru di `main.py` dan tombol sidebar.
- **Dependencies**: Menggunakan pustaka standar Python dan Windows API bawaan (`ctypes`, `json`, `psutil`, `PyQt6.QtCore`, `PyQt6.QtWidgets`, `PyQt6.QtGui`). Tidak memerlukan file media eksternal berukuran besar.
