# Keputusan Driver Sensor (tugas 4.3)

Tanggal: 12 Okt 2026. Keputusan: **opsi (a) di design D6**, memakai LibreHardwareMonitor versi yang tidak lagi memakai WinRing0, tanpa membundel driver kernel apa pun.

## Temuan

| Komponen | Versi | WinRing0 | Driver lain | Catatan |
|---|---|---|---|---|
| `LibreHardwareMonitorLib.dll` (lama) | 0.9.4 | ya (teks `WinRing0`, `WinRing0x64`) | `inpoutx64` | Dimuat bila admin; driver WinRing0 masuk daftar blokir driver rentan Microsoft dan ditandai Defender saat diekstrak |
| `LibreHardwareMonitorLib.dll` (baru) | 0.9.6 (stabil terbaru di NuGet) | tidak ada | merujuk **PawnIO** | PawnIO adalah driver bertanda tangan yang dipasang terpisah oleh pengguna; tidak dibundel |
| `RAMSPDToolkit-NDD.dll` (dependensi) | 1.4.2 | merujuk sebagai teks | PawnIO | Hanya dipakai modul memori LHM, yang dimatikan di aplikasi ini; **tidak dibundel** |
| `DiskInfoToolkit.dll` (dependensi) | 1.1.2 | tidak | tidak | Hanya modul storage LHM (dimatikan); tidak dibundel |

`_lhm_lib` sekarang berisi LHM 0.9.6 dan dependensi terkelolanya (lihat `_lhm_lib/SOURCES.md` untuk versi, lisensi, dan SHA-256). `test_sensor_driver.py` menjaga agar tidak ada berkas `.sys/.inf/.cat` dan tidak ada penanda WinRing0, inpout, AsusIo, atau OpenLibSys di DLL mana pun yang dibundel.

## Bukti

- **Pemindaian Microsoft Defender** (`MpCmdRun.exe -Scan -ScanType 3`, mesin 4.18.26080.4, tanda tangan 1.459.680.0, 12 Okt 2026): folder baru "found no threats". Folder lama juga bersih pada pemindaian berkas; WinRing0 baru bermasalah ketika dimuat sebagai driver, dan versi baru tidak memuatnya.
- **Pemuatan lewat pythonnet** pada Windows 11 build 26300, akun non-admin: LHM 0.9.6 terbuka dalam 0,26 s (0.9.4: 2,22 s karena mencoba memuat driver) dan membaca 36 sensor (0.9.4: 29).
- Uji otomatis seluruh aplikasi dan probe parity tidak berubah setelah penggantian.

## Dampak pada sensor

Tanpa driver kernel, pembacaan MSR (suhu DTS per-core) tidak tersedia, sama seperti v4.6 di akun non-admin. Tier suhu berikutnya tetap bekerja (PDH zona termal, ACPI/MSAcpi bila admin, psutil, WMI), dan label sumber menampilkan tier yang dipakai. Cakupan sensor yang berkurang ditampilkan sebagai "Tidak tersedia" atau sebagai suhu ambient dengan banner "Butuh Administrator", bukan nilai karangan.

Bila teknisi menginginkan suhu DTS per-core penuh, mereka dapat memasang PawnIO dari situs resminya (https://pawnio.eu) dan menjalankan aplikasi sebagai Administrator; LHM 0.9.6 akan memakainya otomatis. Aplikasi tidak memasang atau memuat driver sendiri.

## Alasan memilih (a) daripada (b)

Opsi (b), tanpa LHM sama sekali, akan membuang tier suhu DTS bagi pengguna yang memasang PawnIO dan tidak memberi keuntungan keamanan tambahan, karena LHM 0.9.6 sendiri tidak membawa driver. Opsi (a) memenuhi spec "tidak menyertakan atau memuat driver kernel yang masuk daftar blokir" sekaligus mempertahankan jalur sensor tingkat driver yang opsional.

## Batas yang belum diuji

- Pemindaian Defender terhadap **installer dan folder rilis akhir** dijadwalkan di tugas 8.5.
- Pembacaan suhu dengan PawnIO terpasang belum diuji (perangkat ini tanpa PawnIO).
