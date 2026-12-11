# Proposal: Modul Cek Driver, Jaringan, dan Uji Port

> **Diperbarui di v7.1.1:** tab Driver & Perangkat dan Uji Port dihapus karena tidak terpakai (lihat bagian 9 di tasks.md). Hanya tab Jaringan dan baris laporan Jaringan yang tetap ada.

## Why

Keluhan yang paling sering dibawa pelanggan ke teknisi adalah "internet lemot/WiFi hilang", "port USB/HDMI tidak jalan", dan "suara/kamera hilang setelah instal ulang". FixNow saat ini belum bisa menguji ketiganya: tidak ada modul jaringan, tidak ada uji port, dan hasil pemindaian Device Manager yang sudah dikumpulkan SensorHub (`pnp_errors`) tidak pernah ditampilkan, baik di layar maupun di PDF. Akibatnya laporan untuk laptop bekas atau pasca-servis melewatkan komponen yang paling sering rusak.

## What Changes

- **Tab baru "Driver & Perangkat"**: daftar semua perangkat di Device Manager yang bermasalah (kode error ConfigManager beserta artinya dalam bahasa Indonesia), perangkat yang dinonaktifkan, dan perangkat tanpa driver. Ringkasan per kelas (Audio, Kamera, Jaringan, Bluetooth, USB, Display, dll.). Hanya membaca; tidak memasang atau menghapus driver.
- **Tab baru "Jaringan"**: adapter Wi-Fi/Ethernet fisik (status, kecepatan link), kuat sinyal dan pita Wi-Fi bila terhubung, uji koneksi (ping ke gateway dan ke internet: rata-rata, jitter, paket hilang), status resolusi DNS, serta deteksi adapter Bluetooth (ada/tidak, aktif/nonaktif, error driver). Tanpa menampilkan alamat IP, MAC, atau nama jaringan (SSID) di laporan.
- **Tab baru "Uji Port"**: uji terpandu. Teknisi mencolokkan perangkat ke tiap port satu per satu, aplikasi mendeteksi kejadian colok dan mencatat jenis serta kecepatan USB (2.0 / 3.x) bila terbaca. Juga deteksi monitor eksternal (HDMI/DisplayPort/USB-C), perangkat audio yang tercolok ke jack, dan kartu memori di card reader. Teknisi memberi label pada tiap port (mis. "USB kiri 1") dan dapat menandai port Gagal atau Dilewati.
- **Laporan PDF**: tiga baris baru di tabel pengujian (Driver & Perangkat, Jaringan, Port & Konektor). Modul yang belum dijalankan dicetak "Belum diuji", bukan "Normal".
- Ketiga tab tersedia di **edisi Teknisi dan Publik** (semuanya hanya membaca). Tombol ekspor PDF tetap mengikuti aturan edisi yang ada.
- Sidebar menampung 16 tab pada jendela minimum (860x520) tanpa terpotong.

## Capabilities

### New Capabilities

- `device-driver-health`: pemindaian status driver dan perangkat di Device Manager, klasifikasi kode error, dan tampilannya.
- `network-connectivity`: diagnosa adapter jaringan, kualitas Wi-Fi, uji koneksi ke gateway dan internet, serta deteksi Bluetooth.
- `port-testing`: uji port terpandu untuk USB, video keluar, jack audio, dan card reader.

### Modified Capabilities

- `diagnostic-report-pdf`: menambah requirement baris laporan untuk tiga modul baru, termasuk aturan "Belum diuji".

## Impact

- **Kode baru**: logika murni (tanpa Qt) di `fixnow/core/` untuk klasifikasi perangkat, pengukuran jaringan, dan sesi uji port; tiga modul tab (`driver_feature.py`, `network_feature.py`, `port_test_feature.py`) mengikuti pola `*_feature.py` yang ada.
- **Kode yang berubah**: `main.py` (navigasi, stack, `switch_tab`, `closeEvent`), `report_generator.py` (`scan_device_manager_health` diperluas dengan detail per perangkat; `_aggregate_live_diagnostics` menambah tiga baris), `fixnow/sensors/hub.py` (data DEVICE memuat daftar perangkat terperinci).
- **Indeks tab**: tab baru ditambah di indeks 13–15 agar indeks lama (Windows Update 11, About Laptop 12) yang dipakai uji dan `tools/parity_probe.py` tidak bergeser. `test_qa_suite.py` dan `test_windows_update_feature.py` yang memeriksa jumlah tab (13) perlu diperbarui.
- **Dependensi**: tidak ada paket baru; memakai WMI, `psutil`, `netsh`/WLAN API, `ping` Windows, dan SetupAPI/`ctypes`.
- **Jaringan keluar**: uji koneksi mengirim ICMP ke gateway lokal dan dua resolver publik (1.1.1.1, 8.8.8.8) serta satu kueri DNS. Tidak ada uji kecepatan unduh dan tidak ada data pengguna yang dikirim.
- **Di luar cakupan**: memasang/memperbarui driver, speed test bandwidth, uji Thunderbolt/daya pengisian USB-C, mode QC terpandu lintas modul (direncanakan terpisah).
- **Rilis**: kandidat v6.5.0; keputusan nomor versi ada di pemilik produk.
