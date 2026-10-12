# Design: Architecture and Implementation of "About Laptop" Feature

## Context

Aplikasi FixNow Diagnostics dibangun di atas Python dan PyQt6 untuk platform Windows 10/11 dengan arsitektur modular (`crash_analyzer_feature.py`, `endurance_feature.py`, `storage_feature.py`, dan `main.py`).

Untuk informasi motivasi dan latar belakang, lihat `proposal.md` dan `specs/laptop-hardware-specifications/spec.md`.

## Goals / Non-Goals

**Goals:**
- Mengembangkan modul mandiri `about_laptop_feature.py` yang memuat logika deteksi spesifikasi (`LaptopSpecCollector`) dan antarmuka visual (`AboutLaptopTab`).
- Mengimplementasikan mesin deteksi hybrid 2-tier (Fast-Path Registry < 5ms untuk render instan + Background QThread untuk query mendalam WMI/CIM/ctypes) guna menjamin responsivitas antarmuka 0ms GUI freeze.
- Menampilkan rincian identitas lengkap (Serial Number BIOS, Motherboard S/N, UUID, Merk, Model/Seri) dengan tombol salin instan.
- Mendeteksi seluruh kartu grafis (dual GPU: Intel/AMD terintegrasi + NVIDIA/AMD diskrit) beserta kapasitas VRAM, versi driver, dan resolusi layar aktif.
- Menempatkan tab "About Laptop" secara permanen di posisi terbawah navigasi sidebar (di bawah tombol diagnostik dan di atas footer aplikasi).
- Menyediakan format salin ringkasan spesifikasi terstruktur ke clipboard.

**Non-Goals:**
- Pembuatan fitur ekspor laporan PDF atau penyimpanan file laporan (akan dibuat pada fitur tersendiri sesuai arahan pengguna).
- Modifikasi pengaturan hardware atau overclocking.

## Decisions

### 1. Hybrid 2-Tier Hardware Telemetry Engine
- **Keputusan**: Menggunakan strategi 2-tier dalam pengumpulan data hardware:
  - *Tier 1 (Fast-Path)*: Mengambil merk, model, CPU, edisi OS, dan total RAM dari Windows Registry (`HKLM\HARDWARE\DESCRIPTION\System\BIOS`, `CentralProcessor`, `CurrentVersion`) serta `psutil`. Berjalan dalam < 5 milidetik saat inisialisasi tab.
  - *Tier 2 (Deep Inspection Worker)*: Menjalankan query WMI COM (`Win32_BIOS`, `Win32_VideoController`, `Win32_PhysicalMemory`, `Win32_DiskDrive`, `Win32_ComputerSystemProduct`) dan Win32 Display API di dalam background `QThread`.
- **Alternatif yang Dipertimbangkan**: Query WMI sinkron di main GUI thread. Ditolak karena query WMI COM dapat memakan waktu 200–500ms yang menimbulkan micro-stutter saat pengguna mengeklik tab.

### 2. Multi-GPU Discovery & VRAM Calculation
- **Keputusan**: Mengiterasi seluruh entri `Win32_VideoController` dan Registry Display Class (`{4d36e968-e325-11ce-bfc1-08002be10318}`) untuk mengidentifikasi GPU terintegrasi dan diskrit secara terpisah. Nilai `AdapterRAM` divalidasi terhadap potensi 32-bit integer signed overflow (`val + 2**32`).
- **Alternatif yang Dipertimbangkan**: Hanya membaca GPU utama. Ditolak karena laptop gaming dan workstation umumnya memiliki dual GPU (misal Intel Iris Xe + NVIDIA GeForce RTX).

### 3. Persistent Bottom Sidebar Navigation
- **Keputusan**: Di `MainWindow`, tombol navigasi "About Laptop" ditaruh setelah `side_layout.addStretch()`, tepat di atas `lbl_ver` (footer). Tombol ini dipisahkan oleh garis divider horizontal tipis (`#E2E8F0`). Di `QStackedWidget`, tab didaftarkan pada index ke-11.
- **Alternatif yang Dipertimbangkan**: Menaruh tombol di daftar `nav_items` atas. Ditolak karena pengguna menghendaki posisi "About Laptop" selalu di bawah, terpisah dari alat-alat pengujian aktif.

### 4. Format Salin Spesifikasi untuk Teknisi
- **Keputusan**: Format teks monospaced ASCII yang rapi dengan header FixNow Diagnostics, pemisahan kategori yang tegas (Identitas, CPU, GPU, RAM, Storage, OS), dan siap ditempel langsung ke chat WhatsApp atau nota servis.

## Risks / Trade-offs

- **[Risk] WMI Service lambat atau terblokir kebijakan sistem:**
  - *Mitigasi*: Implementasi fallback berlapis: Registry -> WMI -> PowerShell CIM -> psutil -> standard platform. Setiap parser dibungkus dalam blok try-except defensif sehingga tidak akan menimbulkan crash jika salah satu sensor tidak tersedia.
- **[Risk] Serial number unit bernilai generic seperti "To be filled by O.E.M." atau "Default string":**
  - *Mitigasi*: Deteksi string generic tersebut dan tampilkan status informatif serta rujuk Motherboard S/N atau UUID perangkat sebagai identitas unik alternatif.
- **[Risk] Memori LPDDR4/LPDDR5 melaporkan banyak channel/modul kecil on-board:**
  - *Mitigasi*: Kalkulasi total kapasitas RAM riil dari sistem operasi, lalu sajikan daftar modul terinci secara informatif (menampilkan part number dan frekuensi operasional).
