# Fluent Light UI Specification

## Purpose

Mendefinisikan spesifikasi standar tampilan visual antarmuka pengguna berbasis Windows 11 Fluent Light UI dan Brand Palette resmi FIXNOW.id untuk seluruh modul diagnostik pada FixNow Diagnostics.

## Requirements

### Requirement: Penerapan Palet Warna Resmi Brand
Aplikasi SHALL menerapkan lima token warna resmi brand FixNow (Ocean Blue #0169E9, Pure White #FFFFFF, Clover Green #25D366, Jet Black #000000, Chalk White #F4F4F4) sebagai fondasi visual utama antarmuka.

#### Scenario: Visualisasi elemen utama
- **WHEN** aplikasi FixNow Diagnostics dijalankan
- **THEN** latar jendela dan sidebar berwana Chalk White #F4F4F4, permukaan kartu berwarna Pure White #FFFFFF, judul dan metrik bernuansa Jet Black #000000, serta aksen primer menggunakan Ocean Blue #0169E9

### Requirement: Hierarki Kedalaman dan Card Layering
Aplikasi SHALL menyusun tata letak antarmuka dengan hierarki visual terstruktur di mana header modul menerapkan tata letak flat/borderless yang ramping tanpa container kartu bertumpuk, sedangkan area pengujian dan data telemetri utama dibungkus dalam kartu kerja (1px border #E2E8F0 dan sudut melengkung 8px) tanpa bayangan tebal.

#### Scenario: Tampilan kartu modul diagnostik
- **WHEN** modul diagnostik ditampilkan di area konten utama
- **THEN** header modul tampil ramping dan menyatu langsung dengan kanvas jendela, sedangkan kartu komponen memiliki kontras jelas terhadap latar belakang kanvas dengan pembatas tepi netral halus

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

### Requirement: Konsistensi Label Rilis Produksi Enterprise
Seluruh label teks navigasi, judul kartu pengujian, dan badge status modul pada antarmuka pengguna SHALL menggunakan terminologi resmi rilis produksi Enterprise yang stabil dan dilarang menampilkan teks uji coba internal ("BETA TESTER" atau "Beta Tester") pada mode operasi standar.

#### Scenario: Visualisasi navigasi dan header tab thermal
- **WHEN** aplikasi dijalankan dalam mode standar tanpa flag uji coba
- **THEN** subtitle sidebar menampilkan "HARDWARE SUITE • ENTERPRISE", tombol navigasi tab 6 bertuliskan "Suhu & Thermal (CPU)", judul kartu modul bertuliskan "Thermal Monitor & CPU Stress Diagnostic", dan status badge menampilkan indikator resmi Enterprise

### Requirement: Status Badge Dinamis dan Ringkas
Modul pengujian CPU dan GPU SHALL menggunakan indikator status berbasis badge ringkas 1 baris yang mencerminkan status operasional (seperti Siap Diuji, Berjalan, Lolos), dan dilarang menampilkan teks instruksi panjang saat sistem dalam status siaga (standby). Banner peringatan berukuran besar hanya SHALL muncul secara kondisional saat anomali atau kondisi darurat terdeteksi.

#### Scenario: Status siaga pada modul pengujian hardware
- **WHEN** pengguna membuka tab CPU Thermal atau GPU Stress Test saat belum ada pengujian aktif
- **THEN** antarmuka menampilkan status badge ringkas bersahabat (misalnya `[ ● Siap Diuji ]`) tanpa kalimat instruksi menekan tombol di sampingnya

#### Scenario: Peringatan anomali termal atau kegagalan
- **WHEN** sensor mendeteksi temperatur kritis di atas 95°C atau kegagalan pengujian
- **THEN** antarmuka menampilkan banner peringatan kontras tinggi dengan pesan proteksi darurat yang jelas

### Requirement: Efisiensi Salinan Mikro dan Beban Kognitif Rendah
Seluruh label, deskripsi modul, dan kartu aksi pada antarmuka pengguna SHALL mengutamakan keringkasan (efisiensi microcopy), bebas dari kalimat tutorial redundan di samping tombol aksi mandiri (self-explanatory), bebas dari karakter em dash (—), dan mematuhi standar antislop.

#### Scenario: Pembersihan teks deskripsi cetak laporan
- **WHEN** pengguna melihat kartu ekspor laporan PDF pada modul About/Laporan
- **THEN** kartu menyajikan judul resmi dan tombol aksi cetak tanpa paragraf penjelasan berulang mengenai isi diagnosa

