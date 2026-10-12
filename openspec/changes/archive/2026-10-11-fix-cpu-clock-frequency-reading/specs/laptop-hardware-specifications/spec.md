# Spec Delta

## MODIFIED Requirements

### Requirement: Core Components Inspection
Aplikasi SHALL mengumpulkan dan menyajikan informasi mendalam komponen utama mencakup CPU (nama model, jumlah core fisik, logical threads, base clock resmi yang akurat), RAM (kapasitas total, frekuensi MHz, tipe modul, pabrikan RAM), Storage fisik (model SSD/HDD, tipe interface NVMe/SATA, kapasitas, status partisi), Motherboard & BIOS (vendor, versi, tanggal rilis), serta detail OS dan jaringan.

#### Scenario: Penyajian detail spesifikasi komponen
- **WHEN** pengguna melihat kartu-kartu rincian komponen pada tab About Laptop
- **THEN** seluruh informasi CPU (dengan base clock resmi dari hardware/PDH/Power API, bukan estimasi TSC), RAM, Storage, Motherboard, BIOS, OS, dan Jaringan disajikan dalam tata letak kartu yang rapi dan mudah dibaca
