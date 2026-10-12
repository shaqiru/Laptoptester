# Spec Delta

## Purpose

Mendefinisikan spesifikasi standar tampilan visual antarmuka pengguna berbasis Windows 11 Fluent Light UI dan Brand Palette resmi FIXNOW.id untuk seluruh modul diagnostik pada FixNow Diagnostics.

## ADDED Requirements

### Requirement: Penerapan Palet Warna Resmi Brand
Aplikasi SHALL menerapkan lima token warna resmi brand FixNow (Ocean Blue #0169E9, Pure White #FFFFFF, Clover Green #25D366, Jet Black #000000, Chalk White #F4F4F4) sebagai fondasi visual utama antarmuka.

#### Scenario: Visualisasi elemen utama
- **WHEN** aplikasi FixNow Diagnostics dijalankan
- **THEN** latar jendela dan sidebar berwana Chalk White #F4F4F4, permukaan kartu berwarna Pure White #FFFFFF, judul dan metrik bernuansa Jet Black #000000, serta aksen primer menggunakan Ocean Blue #0169E9

### Requirement: Hierarki Kedalaman dan Card Layering
Aplikasi SHALL menyusun tata letak antarmuka dengan kedalaman dua lapis menggunakan batas tepi halus (1px border #E2E8F0) dan sudut melengkung 8px tanpa bayangan tebal.

#### Scenario: Tampilan kartu modul diagnostik
- **WHEN** modul diagnostik ditampilkan di area konten utama
- **THEN** kartu komponen memiliki kontras jelas terhadap latar belakang kanvas dengan pembatas tepi netral halus

### Requirement: Indikator Navigasi Fluent Pill
Bilah navigasi samping SHALL menggunakan indikator aktif bergaya Fluent Pill dengan bar vertikal 3px berwarna Ocean Blue #0169E9 pada item yang dipilih.

#### Scenario: Pemilihan tab pada navigasi
- **WHEN** pengguna berpindah antar modul pengujian
- **THEN** tab aktif menampilkan latar Pure White #FFFFFF, teks tebal Ocean Blue #0169E9, dan pill indicator di sisi kiri

### Requirement: Keterbacaan Telemetri Tinggi
Nilai metrik hardware (suhu, clock, kapasitas memori, persentase baterai) SHALL berukuran 24px-28px dengan font-weight 700 berwarna Jet Black #000000.

#### Scenario: Pembacaan metrik oleh teknisi
- **WHEN** data sensor diperbarui secara real-time
- **THEN** nilai angka tampil tegas dengan rasio kontras minimal 4.5:1 terhadap latar kartu putih

### Requirement: Kestabilan Fungsional Tanpa Regresi
Perubahan stylesheet antarmuka SHALL NOT mengubah fungsionalitas logika sensor, thread worker, maupun stabilitas lifecycle aplikasi.

#### Scenario: Pengujian otomatis regresi
- **WHEN** suite pengujian test_qa_suite.py dijalankan
- **THEN** seluruh 12 unit test berhasil lulus 100% tanpa error
