# Rilis v7.0.0: Driver & Perangkat, Jaringan, dan Uji Port

Versi mayor di atas 6.4.0. Tiga modul diagnostik baru, sehingga aplikasi kini memiliki 16 modul. Change OpenSpec:
`add-driver-network-port-modules`.

## Yang baru

- **Tab Driver & Perangkat** (kedua edisi): perangkat Device Manager yang error, tanpa driver (dengan Hardware ID), atau
  dinonaktifkan, dikelompokkan per kelas (Audio, Kamera, Jaringan, Bluetooth, USB, Display, Penyimpanan, Input) dengan
  arti kode ConfigManager dalam bahasa Indonesia. Data awal dari SensorHub; Pindai Ulang dapat dibatalkan.
- **Tab Jaringan** (kedua edisi): adapter Wi-Fi/Ethernet fisik dan kecepatan link; kuat sinyal, pita (2,4/5/6 GHz), dan
  standar Wi-Fi lewat WLAN API; status Bluetooth; uji koneksi berisi ping ke router, 1.1.1.1, dan 8.8.8.8 (rata-rata,
  jitter, paket hilang) serta cek DNS, dengan kesimpulan yang membedakan masalah laptop, router, internet, dan DNS.
  Router yang menolak ping tidak dianggap rusak bila internet menjawab.
- **Tab Uji Port** (kedua edisi): sesi terpandu per port dengan label yang dapat diubah dan ditambah. USB terdeteksi
  lewat `WM_DEVICECHANGE` beserta nama dan kecepatan (USB 1.1 / 2.0 / 3.x, peringatan bila perangkat USB 3 berjalan di
  USB 2.0), monitor lewat `screenAdded` (nama dan resolusi), card reader lewat event volume (kapasitas), jack audio lewat
  `waveOut` dengan konfirmasi nada uji bila Windows tidak melaporkan colok. Petunjuk muncul setelah 20 detik tanpa
  perangkat. Pemantauan berhenti saat pindah tab atau aplikasi ditutup.
- **Laporan PDF**: tiga baris baru (Driver & Perangkat, Jaringan, Port & Konektor). Modul yang belum dijalankan tertulis
  "Belum diuji", bukan "Normal". Baris Jaringan tidak memuat alamat IP, MAC, atau nama Wi-Fi.
- **Sidebar** kini dapat digulir; tiga tab baru ada setelah Crash Analyzer. About Laptop tetap di bawah.

## Perbaikan sejak 6.4.0

- Sensor: namespace WMI yang gagal (mis. Dell `root\dcim\sysman` di laptop non-Dell) tidak lagi dihubungkan ulang di
  setiap siklus; dicoba lagi setelah 60 detik.
- TEST 24 JAM: sesi yang sedang berjalan tidak lagi dikira sesi yang terputus karena crash (sebelumnya memicu pemindaian
  Event Log di thread antarmuka dan dapat membuat aplikasi macet).
- Storage Diagnostic: pemindaian drive dapat dibatalkan, sehingga menutup aplikasi tidak menunggu PowerShell selesai.
- `Win32_PnPEntity` kini dienumerasi sekali per siklus perangkat (sebelumnya dua kali), dengan kueri semi-sinkron yang
  dapat dibatalkan di antara item.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-7.0.0\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-7.0.0-portable.zip` | 70,6 MB | `b112941ee29bbc2572504296219534aa31f74ed422ea85ab1132cf30913d36f6` |
| Teknisi | `dist\FixNowTeknisi-7.0.0\FixNowTeknisi.exe` | `dist\FixNowTeknisi-7.0.0-portable.zip` | 71,9 MB | `1a44a4110e24b869ae6076111803112aa798e4ad2bc439a736b1ca3972733186` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Installer tidak dibangun (`--no-installer`).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0. Folder audio sesuai edisi (`Suara_NCS` di publik, `Suara` di
  teknisi); `Win11UpdateBlocker.exe` hanya ada di build Teknisi.
- `pytest`: 619 lulus, 1 dilewati (uji folder rilis, lulus setelah build: `test_licenses.py`). `ruff check`: bersih.
  `main.py --self-check` dari sumber: kode keluar 0 pada edisi Teknisi dan Publik.
- Batas waktu `test_shutdown_waits_for_a_running_drive_scan` dilonggarkan dari 2 ke 3 detik: peluncuran pertama skrip
  PowerShell pemindai drive tertahan sekitar 2 detik di `CreateProcess` (pemindaian antivirus) dan tidak dapat dibatalkan.
- Uji koneksi, pembacaan Wi-Fi, dan kecepatan USB dijalankan sungguhan di laptop pengembang (Lenovo 82R7): lihat
  `docs/screenshots/driver-network-port/` dan [compat-notes.md](compat-notes.md).

## Belum diuji

Butuh perangkat fisik dan belum dilakukan (tugas 4.2, 5.3, 5.4, 7.3 di change):

- Colok flashdisk USB 3 sungguhan: terdeteksi dalam 3 detik, kecepatan "USB 3.x"; flashdisk USB 3 di port USB 2
  menampilkan peringatan. Pembacaan kecepatan baru diverifikasi pada perangkat USB 1.1 dan 2.0 yang terpasang
  permanen (lihat [compat-notes.md](compat-notes.md)).
- Monitor HDMI/USB-C, kartu SD, dan headset (deteksi colok dan konfirmasi nada uji).
- Perangkat error buatan (menonaktifkan satu perangkat di Device Manager) dan uji koneksi di jaringan bermasalah.
- Klik tombol di `.exe` hasil build (hanya `--self-check`), pemindaian Microsoft Defender, dan installer.
