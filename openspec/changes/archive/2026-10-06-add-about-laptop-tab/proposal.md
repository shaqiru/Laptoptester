# Proposal: Add "About Laptop" Tab for Hardware Specifications & Identity

## Why

Teknisi servis dan pengguna FixNow memerlukan akses cepat ke rincian spesifikasi lengkap dan nomor identitas unit laptop yang sedang diuji (seperti Serial Number unit, Merk, Seri model, detail kartu grafis / VGA internal maupun diskrit, memori, dan drive penyimpanan) tanpa harus membuka beragam utility Windows secara terpisah (seperti dxdiag, msinfo32, atau Device Manager). 

Menyediakan tab "About Laptop" terpadu yang diposisikan secara konsisten di bagian bawah navigasi sidebar memberikan efisiensi tinggi bagi teknisi saat mencatat nota servis, verifikasi klaim garansi, dan pembuatan laporan pelanggan.

## What Changes

- **Modul Baru Spesifikasi Perangkat (`about_laptop_feature.py`)**:
  - Mesin inspeksi spesifikasi hardware berbasis hybrid (fast-path Windows Registry/psutil + isolated background worker WMI/CIM/ctypes).
  - Ekstraksi nomor seri laptop (BIOS Serial Number, UUID unit, Motherboard Serial Number).
  - Ekstraksi merk, seri model, product SKU/Family laptop secara presisi.
  - Deteksi seluruh kartu grafis (VGA/GPU) aktif: Integrated Graphics (Intel/AMD) maupun Dedicated GPU (NVIDIA GeForce/AMD Radeon) lengkap dengan kapasitas VRAM, versi driver, tanggal driver, dan resolusi/refresh rate layar.
  - Deteksi spesifikasi pendukung: CPU (cores/threads/base clock), RAM (total kapasitas, tipe DDR/LPDDR, frekuensi MHz, jumlah modul/channel), Storage (model drive, interface NVMe/SATA, kapasitas, status partisi), Motherboard & BIOS (vendor, versi, tanggal rilis), serta detail OS dan jaringan.
- **Antarmuka Tab "About Laptop" (`AboutLaptopTab`)**:
  - Tata letak Modern Fluent Card-based UI yang responsif dan konsisten dengan tema FixNow.
  - Hero Identity Card dengan penonjolan S/N dan tombol salin cepat.
  - Kartu grafis visual untuk setiap GPU terdeteksi.
  - Tombol aksi utama "Salin Spesifikasi" untuk menyalin ringkasan teks terstruktur ke clipboard.
  - Tombol "Refresh Data" dan kolom filter/pencarian spesifikasi secara real-time.
- **Integrasi Sidebar Navigasi di `main.py`**:
  - Tab "About Laptop" diposisikan secara permanen di bagian bawah navigasi sidebar (di bawah area diagnostik, dipisahkan garis pemisah tipis tepat sebelum footer aplikasi).
  - Menambahkan ikon vektor SVG Lucide/Fluent khusus untuk About Laptop.
  - Integrasi ke `QStackedWidget` dan siklus hidup navigasi tab tanpa memengaruhi tab pengujian lainnya.
- **Pembaruan QA Test Suite (`test_qa_suite.py`)**:
  - Penambahan pengujian unit dan stabilitas untuk instansiasi tab ke-12 dan validasi ekstraksi data spesifikasi perangkat.

## Capabilities

### New Capabilities
- `laptop-hardware-specifications`: Menyediakan deteksi komprehensif identitas dan spesifikasi laptop (Serial Number, Merk/Model, GPU/VGA, CPU, RAM, Storage, BIOS, OS), visualisasi antarmuka tab "About Laptop" dengan posisi tetap di bawah sidebar, serta kemampuan menyalin ringkasan spesifikasi ke clipboard.

### Modified Capabilities
<!-- Tidak ada kemampuan lama yang mengalami perubahan requirement kontraktual -->

## Impact

- **File Terdampak**:
  - Modul baru: `about_laptop_feature.py`
  - Modifikasi: `main.py` (sidebar navigation, top system bar, dan stack widget)
  - Modifikasi: `test_qa_suite.py` (penyesuaian hitungan tab dari 11 menjadi 12 dan verifikasi fungsional)
- **Ketergantungan**: Menggunakan pustaka standar Python (`winreg`, `ctypes`, `subprocess`, `platform`) serta modul yang telah ada di proyek (`psutil`, `wmi`, `PyQt6`).
- **Backward Compatibility**: Tidak ada breaking change terhadap 11 tab diagnostik yang sudah ada sebelumnya.
