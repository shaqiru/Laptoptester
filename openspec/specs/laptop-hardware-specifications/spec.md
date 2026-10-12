# laptop-hardware-specifications Specification

## Purpose
Menyediakan kemampuan inspeksi, penyajian visual, dan penyalinan ringkasan spesifikasi lengkap perangkat keras laptop (termasuk nomor seri unit, merk, model, VGA/GPU terintegrasi dan diskrit, CPU, RAM, serta media penyimpanan) secara responsif dan tanpa lag.

## Requirements

### Requirement: Hardware Identity and Serial Number Detection
Aplikasi SHALL mendeteksi identitas resmi unit laptop yang mencakup merk pabrikan (Manufacturer), seri dan model produk (System Family, SKU, dan Product Name), Serial Number BIOS unit, Motherboard Serial Number, serta System UUID.

#### Scenario: Deteksi sukses pada perangkat laptop
- **WHEN** tab About Laptop dibuka atau fungsi pemindaian dipanggil
- **THEN** sistem menampilkan merk, model, dan serial number unit yang valid pada kartu identitas utama perangkat

#### Scenario: Fallback saat nomor seri tidak terdefinisi
- **WHEN** nilai serial number tidak dapat diakses dari BIOS atau bertuliskan Default String
- **THEN** sistem menampilkan fallback informatif tanpa menyebabkan aplikasi crash atau membeku

### Requirement: Graphics Adapter and VRAM Inspection
Aplikasi SHALL mendeteksi seluruh kartu grafis (GPU/VGA) yang terpasang pada laptop, mencakup Integrated Graphics maupun Dedicated Graphics (GPU diskrit), beserta kapasitas VRAM, versi driver, tanggal rilis driver, dan mode resolusi tampilan saat ini.

#### Scenario: Deteksi dual GPU (iGPU dan dGPU)
- **WHEN** laptop memiliki GPU terintegrasi (Intel/AMD) dan GPU diskrit (NVIDIA/AMD)
- **THEN** sistem menampilkan kartu terpisah untuk masing-masing GPU dengan detail nama, VRAM, dan driver yang akurat

#### Scenario: Deteksi single GPU
- **WHEN** laptop hanya memiliki GPU terintegrasi
- **THEN** sistem menampilkan kartu GPU aktif beserta kapasitas video memory dan resolusi layar aktif

### Requirement: Core Components Inspection
Aplikasi SHALL mengumpulkan dan menyajikan informasi mendalam komponen utama mencakup CPU (nama model, jumlah core fisik, logical threads, base clock resmi yang akurat), RAM (kapasitas total, frekuensi MHz, tipe modul, pabrikan RAM), Storage fisik (model SSD/HDD, tipe interface NVMe/SATA, kapasitas, status partisi), Motherboard & BIOS (vendor, versi, tanggal rilis), serta detail OS dan jaringan.

#### Scenario: Penyajian detail spesifikasi komponen
- **WHEN** pengguna melihat kartu-kartu rincian komponen pada tab About Laptop
- **THEN** seluruh informasi CPU (dengan base clock resmi dari hardware/PDH/Power API, bukan estimasi TSC), RAM, Storage, Motherboard, BIOS, OS, dan Jaringan disajikan dalam tata letak kartu yang rapi dan mudah dibaca

### Requirement: Persistent Bottom Navigation Placement
Aplikasi SHALL menempatkan tab "About Laptop" secara permanen di bagian paling bawah daftar navigasi sidebar, dipisahkan oleh pembatas visual dan berada tepat di atas footer aplikasi, terlepas dari adanya penambahan modul diagnostik baru.

#### Scenario: Navigasi ke tab About Laptop
- **WHEN** pengguna menekan tombol About Laptop di bagian bawah sidebar
- **THEN** sistem beralih ke tampilan About Laptop dan menandai tombol navigasi sebagai aktif

#### Scenario: Isolasi peralihan tab
- **WHEN** pengguna berpindah dari tab stress test, kamera, atau mikrofon ke tab About Laptop
- **THEN** sistem menghentikan aktivitas pengujian yang sedang berjalan di tab sebelumnya secara aman

### Requirement: Structured Specification Copying
Aplikasi SHALL menyediakan tombol aksi "Salin Spesifikasi" yang menyalin seluruh ringkasan spesifikasi laptop dalam format teks terstruktur dan rapi ke clipboard sistem untuk keperluan nota servis atau laporan pelanggan.

#### Scenario: Penyalinan berhasil ke clipboard
- **WHEN** pengguna menekan tombol "Salin Spesifikasi"
- **THEN** seluruh rincian spesifikasi laptop tersalin ke clipboard sistem dan antarmuka memberikan umpan balik visual bahwa data berhasil disalin

### Requirement: Non-Blocking Telemetry Inspection
Aplikasi SHALL menjalankan proses pemindaian hardware yang berpotensi memakan waktu (seperti WMI COM query) pada alur kerja terisolasi atau asynchronous agar antarmuka pengguna tetap responsif (0ms GUI freeze).

#### Scenario: Pembukaan instan antarmuka tab
- **WHEN** pengguna mengklik tab About Laptop pertama kali
- **THEN** antarmuka langsung terbuka seketika menggunakan data fast-path dan melengkapi data mendalam di latar belakang tanpa membuat antarmuka macet
