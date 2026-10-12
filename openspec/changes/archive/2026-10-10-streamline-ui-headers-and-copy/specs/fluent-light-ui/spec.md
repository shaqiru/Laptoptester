# Spec Delta

## MODIFIED Requirements

### Requirement: Hierarki Kedalaman dan Card Layering
Aplikasi SHALL menyusun tata letak antarmuka dengan hierarki visual terstruktur di mana header modul menerapkan tata letak flat/borderless yang ramping tanpa container kartu bertumpuk, sedangkan area pengujian dan data telemetri utama dibungkus dalam kartu kerja (1px border #E2E8F0 dan sudut melengkung 8px) tanpa bayangan tebal.

#### Scenario: Tampilan kartu modul diagnostik
- **WHEN** modul diagnostik ditampilkan di area konten utama
- **THEN** header modul tampil ramping dan menyatu langsung dengan kanvas jendela, sedangkan kartu komponen memiliki kontras jelas terhadap latar belakang kanvas dengan pembatas tepi netral halus

## ADDED Requirements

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
