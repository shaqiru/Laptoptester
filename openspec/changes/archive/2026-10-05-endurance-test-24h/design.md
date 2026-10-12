# Design: Endurance Test 24 Jam (Synthetic YouTube Workload & Crash Analysis)

## Context
Aplikasi `LaptopHardwareTester` ditujukan untuk teknisi laptop pasca reparasi motherboard/mesin. Setelah perbaikan sirkuit daya/VRM/chipset, laptop perlu diuji beban kerja nyata sehari-hari (burn-in endurance test) nonstop selama 24 jam. Sebelumnya teknisi mengandalkan streaming YouTube online yang rentan putus koneksi internet atau browser hang.

## Goals / Non-Goals

**Goals:**
- Menyediakan simulasi beban kerja kontinu yang mereplikasi profil pemutaran video YouTube (~15-25% CPU, continuous GPU presentation & dynamic canvas render 60 FPS) secara offline tanpa file video eksternal.
- Menyediakan UI Countdown Timer digital berukuran besar (`HH:MM:SS`) dan indikator status visual modern.
- Mencegah Windows display timeout, sleep, dan hibernation menggunakan Win32 `SetThreadExecutionState`.
- Menyimpan status berkala (heartbeat) setiap 5 detik ke file JSON lokal (`endurance_session.json`) agar dapat mendeteksi kapan sistem mati mendadak.
- Mendeteksi insiden crash / restart abnormal saat aplikasi dibuka kembali, menganalisis file Minidump Windows (`C:\Windows\Minidump\*.dmp`) dan Event Log untuk menampilkan kode BSOD (BugCheck) dan modul driver penyebab kegagalan ala WhoCrashed.

**Non-Goals:**
- Pemutaran file video MP4/MKV eksternal (menggunakan synthetic procedural shader/canvas animation agar hemat ruang dan bebas dependensi file).
- Pembuatan sertifikat/export PDF terintegrasi penuh pada tahap ini (akan dibuat sebagai fitur tersendiri yang mencakup seluruh riwayat pengujian hardware).
- Stress test ekstrem 100% CPU/GPU (sudah ada tab CPU Thermal Stress dan FurMark GPU Stress terpisah).

## Decisions

1. **Synthetic YouTube-Profile Workload vs Video File Loop**:
   - *Pilihan*: Menggunakan synthetic canvas rendering (animasi grafis prosedural 60 FPS yang memicu GPU render pipeline dan CPU frame pacing teratur ~15-20%).
   - *Alasan*: Tidak memerlukan bundling file video berukuran ratusan MB, tidak bergantung pada codec video eksternal, dan menghasilkan profil beban daya/suhu yang sangat stabil menyerupai pemutaran video browser.

2. **Pencegahan Sleep (Display Wake-Lock)**:
   - *Pilihan*: Win32 API via `ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)` (`ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED`).
   - *Alasan*: Metode resmi Windows untuk video player dan presentasi tanpa mengubah power plan Windows secara permanen.

3. **Session Heartbeat & Crash Detection Architecture**:
   - *File Checkpoint*: Disimpan di direktori aplikasi atau `%APPDATA%\LaptopTester\endurance_session.json`.
   - *Format Data*:
     ```json
     {
       "session_id": "uuid",
       "start_timestamp": 1759634000.0,
       "target_duration_sec": 86400,
       "last_heartbeat_timestamp": 1759654000.0,
       "elapsed_seconds": 20000,
       "last_cpu_temp": 62,
       "status": "RUNNING"
     }
     ```
   - *Deteksi Crash*:
     Saat aplikasi dijalankan / tab dibuka:
     1. Jika file checkpoint ada dan status masih `"RUNNING"`:
        - Bandingkan waktu `last_heartbeat_timestamp` dengan `psutil.boot_time()`.
        - Jika sistem mengalami reboot (boot_time > last_heartbeat) atau jeda waktu tidak wajar, tandai sebagai `INTERRUPTED_CRASH`.
     2. Pindai folder `C:\Windows\Minidump\`:
        - Cari file `.dmp` dengan tanggal modifikasi yang mendekati `last_heartbeat_timestamp`.
        - Lakukan parsing biner sederhana pada header minidump Windows atau jalankan query `wevtutil` / PowerShell Get-WinEvent (Event ID 41 & 1001) untuk mengambil BugCheck Code (misal `0x00000124`) dan Parameter/Driver.
     3. Tampilkan Banner Merah di UI: "PENGUJIAN TERPUTUS: Laptop mati pada jam ke 05:33:20" beserta informasi BugCheck / WhoCrashed summary.

4. **UI Design & Ergonomics (`/antislop-ui`)**:
   - Mempertahankan Fluent Light UI resmi aplikasi (`COLOR_OCEAN_BLUE`, `COLOR_JET_BLACK`, `COLOR_SLATE_BORDER`, `COLOR_PURE_WHITE`).
   - Layout fungsional, bersih, ramah digunakan untuk teknisi: countdown timer digital monospace yang tegas, kartu telemetri yang rapi dengan kontras tinggi, tombol aksi kontras jelas (`PrimaryBtn` dan `DangerBtn`), tanpa gradasi berlebih atau efek floating yang tidak perlu.

5. **Efisiensi Ukuran File & Code Cleanliness (`/antislop-code`)**:
   - **Zero bloat assets**: Tidak menyertakan video MP4 eksternal (ukuran binary tetap ramping dan ringan).
   - **Komentar bersih**: Tidak ada komentar AI generik, dekorasi banner karakter repetitif (`===`), atau narasi langkah per langkah. Hanya komentar esensial terkait Windows API constraints, struktur binary dump, dan logika pemulihan sesi.


## Risks / Trade-offs

- **[Hak Akses C:\Windows\Minidump]** → Folder Minidump Windows terkadang memerlukan hak Administrator untuk dibaca.
  *Mitigasi*: Jika file `.dmp` terkunci akses atau teknisi tidak menjalankan sebagai Admin, sistem beralih ke pembacaan Windows Event Log via WMI / PowerShell Event 41 (Kernel-Power) dan 1001 (BugCheck) yang dapat diakses lebih leluasa.
- **[Overheating tak terkontrol pada laptop yang sangat rusak]** → Jika laptop mati karena thermal trip (proteksi BIOS), Windows mungkin tidak sempat menulis file Minidump (hanya Kernel-Power ID 41).
  *Mitigasi*: Catatan heartbeat menyimpan suhu terakhir sebelum mati (misal 98°C), sehingga teknisi langsung tahu penyebab matinya adalah overheat termal meskipun tidak ada BSOD.
