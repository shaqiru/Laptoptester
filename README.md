# FixNow Diagnostics

Aplikasi desktop Windows untuk menguji kondisi hardware laptop dan PC: 16 modul diagnostik & utilitas dalam satu jendela, ditambah laporan PDF A4 untuk pelanggan. Dibuat dengan Python dan PySide6 (Qt, LGPL).

## Kebutuhan minimum

| | |
|---|---|
| Windows | 10 versi 1809 atau lebih baru, atau Windows 11. 64-bit saja (Windows 7, 8, 8.1, dan 32-bit tidak didukung) |
| Layar | 1366x768 atau lebih besar. Konten tab yang lebih tinggi dari jendela dapat digulir |
| Hak akses | Pengguna biasa. Modul yang butuh Administrator menampilkan penanda "Butuh Administrator" dan tombol untuk menjalankan ulang |
| Prosesor | Intel Core generasi 1 sampai terbaru (termasuk hybrid P-core/E-core), AMD E1 sampai Ryzen terbaru. Aplikasi tidak memakai instruksi SSE4 atau AVX sendiri |
| RAM | 2 GB atau lebih |

Hasil uji di perangkat nyata tercatat di [docs/release-v6.0.0.md](docs/release-v6.0.0.md).

## 16 modul

| Modul | Fungsi |
|---|---|
| Keyboard Tester | Menandai tombol yang sudah ditekan (warna dan tanda centang), ghosting, scan code, touchpad |
| Speaker Tester | Nada uji kanal kiri, kanan, dan stereo |
| LCD / Dead Pixel | Layar penuh merah, hijau, biru, putih, hitam |
| Webcam Tester | Pratinjau kamera, pilih perangkat |
| Microphone Tester | VU meter real-time, rekam 5 detik dan putar ulang |
| Battery Health | Persentase, kesehatan (kapasitas penuh dibanding desain), siklus, tingkat degradasi |
| Suhu & Thermal (CPU) | Suhu, beban, clock, RAM, stress test CPU dengan deteksi throttling |
| GPU Stress Test | Suhu, beban, FPS, VRAM, uji 3D (dinonaktifkan dengan penjelasan bila OpenGL tidak memadai) |
| Storage Diagnostic | Status S.M.A.R.T., Percentage Used, Available Spare, benchmark baca/tulis |
| TEST 24 JAM | Uji ketahanan dengan checkpoint tiap 5 detik dan deteksi penghentian abnormal |
| Crash Analyzer | Membaca minidump dan Event Log, rekomendasi perbaikan, simulasi BSOD |
| Driver & Perangkat | Perangkat Device Manager yang error, tanpa driver (dengan Hardware ID), atau dinonaktifkan, beserta ringkasan per kelas (Audio, Kamera, Jaringan, Bluetooth, USB, Display, Penyimpanan, Input) |
| Jaringan | Adapter Wi-Fi/Ethernet dan kecepatan link, sinyal/pita/standar Wi-Fi, status Bluetooth, uji koneksi (ping router dan internet, jitter, paket hilang, DNS), daftar Wi-Fi di sekitar (sinyal %, dBm, pita) untuk menilai antena. Tanpa IP, MAC, atau SSID di laporan |
| Uji Port | Sesi terpandu per port: USB (nama dan kecepatan 1.1/2.0/3.x), video keluar, jack audio (dengan nada uji), card reader; Lulus, Gagal, atau Dilewati |
| Windows Update | Manajemen jeda 35 hari, Mode 1 (s/d 2077), Mode 2 (Total Lockdown), blokir driver, pembersih cache, dan cadangan JSON |
| About Laptop | Identitas, serial number, CPU, RAM, GPU, storage, BIOS, OS, jaringan, cetak laporan PDF |

## Menjalankan dari kode sumber

Perlu Python 3.14 x64.

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

Log tersimpan di `%LOCALAPPDATA%\FixNow\logs\`. Dialog About punya tombol "Buka Folder Log".

Tab Windows Update (khusus edisi Teknisi) menyimpan cadangan kondisi awal (`cadangan-kondisi-awal.json`) dan `riwayat.log` di `%ProgramData%\FixNow.id\Win11UpdateBlocker\`. Lokasinya mesin-wide, bukan per pengguna, agar cadangan tetap ditemukan oleh akun Administrator mana pun dan oleh tool mandiri `tools\Win11UpdateBlocker.exe`. Bila cadangan gagal disimpan, tindakan pemblokiran dibatalkan.

## Menjalankan uji

```bash
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check
```

Uji berjalan offscreen tanpa hardware khusus dan memakai sumber sensor tiruan. Probe kesetaraan fitur terhadap 7 spec utama (`docs/parity-matrix.md`):

```bash
.venv\Scripts\python.exe tools\parity_probe.py
.venv\Scripts\python.exe tools\update_parity_matrix.py
```

## Build

Build `--onedir` tanpa UPX; hasilnya folder `dist\FixNowDiagnostics-<versi>\` berisi `FixNowDiagnostics.exe`.

```bash
build_exe.bat
```

Paket rilis (ZIP portable, installer Inno Setup, dan `SHA256SUMS.txt`) dibuat dari folder itu:

```bash
.venv\Scripts\python.exe tools\make_release.py
```

Installer memerlukan [Inno Setup 6](https://jrsoftware.org/isinfo.php); tanpanya hanya ZIP dan checksum yang dibuat. Versi hanya didefinisikan di `fixnow/__version__.py`.

## Repositori & Git Remote

- Repositori remote resmi: [https://github.com/shaqiru/Laptoptester.git](https://github.com/shaqiru/Laptoptester.git)
- Branch utama: `main`
- Seluruh kontribusi, rilis, dan push online diarahkan ke repositori di atas.

## Lisensi pihak ketiga

Teks lisensi semua komponen yang dibundel ada di [licenses/](licenses/THIRD_PARTY.md): Qt dan PySide6 (LGPL-3.0, dipakai sebagai DLL terpisah tanpa modifikasi), LibreHardwareMonitor (MPL-2.0), Python, psutil, WMI, pywin32, pythonnet, dan pustaka .NET pendukung. Aplikasi tidak membundel atau memuat driver kernel.

## Dokumen proyek

- [docs/ui-changes.md](docs/ui-changes.md): perubahan tampilan dan bukti tangkapan layar
- [docs/parity-matrix.md](docs/parity-matrix.md): kesetaraan fitur terhadap spec
- [docs/sensor-driver.md](docs/sensor-driver.md): keputusan driver sensor
- [docs/compat-notes.md](docs/compat-notes.md): catatan kompatibilitas platform
- [docs/release-v7.0.0.md](docs/release-v7.0.0.md): catatan rilis terbaru
