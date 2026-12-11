# Spec Delta: laptop-hardware-specifications

## ADDED Requirements

### Requirement: Display Panel and EDID Inspection
Aplikasi SHALL membaca data EDID dan status koneksi monitor yang sedang aktif secara non-blocking pada latar belakang, menampilkan informasi panel internal laptop terlebih dahulu lalu monitor eksternal aktif bila terpasang, mencakup PNP ID, pabrikan panel, model atau part number EDID, ukuran fisik serta rasio aspek, resolusi native beserta refresh rate, dan tipe sinyal beserta kedalaman warna.

#### Scenario: Panel internal menampilkan part number asli dari EDID
- **WHEN** EDID layar internal memuat string model atau part number pabrikan panel secara langsung (bukan kode OEM generik)
- **THEN** sistem menampilkan kartu Layar & Panel LCD berpenanda panel internal dengan PNP ID, nama pabrikan panel, part number tersebut, ukuran inci dan rasio, resolusi native beserta refresh rate, serta tipe koneksi dan kedalaman warna

#### Scenario: Firmware menimpa EDID dengan label OEM
- **WHEN** EDID layar internal hanya menyediakan kode OEM pabrikan laptop atau label generik tanpa part number panel asli
- **THEN** sistem menampilkan PNP ID dan descriptor OEM tersebut apa adanya disertai keterangan bahwa nilai tersebut merupakan kode OEM (tanpa menebak part number pengganti), beserta ukuran fisik, resolusi native, dan tipe sinyal

#### Scenario: Monitor eksternal aktif terpasang bersamaan dengan panel internal
- **WHEN** pengguna membuka About Laptop saat laptop terhubung ke monitor eksternal yang sedang aktif dan pernah terhubung ke monitor lain di masa lalu
- **THEN** sistem menampilkan panel internal di urutan pertama dan monitor eksternal yang sedang aktif di bawahnya, tanpa menampilkan monitor lama yang sudah tidak terpasang

#### Scenario: Data EDID tidak tersedia atau gagal dibaca
- **WHEN** informasi EDID tidak dapat diakses oleh sistem operasi atau berjalan di lingkungan tanpa monitor EDID
- **THEN** sistem menampilkan fallback informatif dengan resolusi layar aktif tanpa membuat antarmuka macet atau aplikasi crash

### Requirement: Display Panel Copy Action
Aplikasi SHALL menyediakan tombol "Salin" pada kartu Layar & Panel LCD untuk menyalin ringkasan identitas dan tipe panel ke clipboard secara instan dengan umpan balik non-blocking, tanpa menyediakan tombol pencarian ke situs eksternal.

#### Scenario: Menyalin identitas panel LCD dari kartu
- **WHEN** pengguna menekan tombol "Salin" pada kartu Layar & Panel LCD dan data panel sudah siap
- **THEN** identitas panel (PNP ID dan model atau part number EDID beserta spesifikasi ringkasnya) tersalin ke clipboard sistem dan antarmuka menampilkan notifikasi toast non-modal

## MODIFIED Requirements

### Requirement: Structured Specification Copying
Aplikasi SHALL menyediakan tombol aksi "Salin Spesifikasi" yang menyalin seluruh ringkasan spesifikasi laptop dalam format teks terstruktur dan rapi ke clipboard sistem, termasuk tipe display aktif dan identitas panel LCD (PNP ID serta model atau part number EDID), untuk keperluan nota servis atau laporan pelanggan.

#### Scenario: Penyalinan berhasil ke clipboard
- **WHEN** pengguna menekan tombol "Salin Spesifikasi"
- **THEN** seluruh rincian spesifikasi laptop termasuk tipe display dan identitas panel LCD tersalin ke clipboard sistem dan antarmuka memberikan umpan balik visual bahwa data berhasil disalin
