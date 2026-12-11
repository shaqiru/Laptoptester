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
- **WHEN** seluruh suite pengujian proyek dijalankan dengan satu perintah uji dari root proyek
- **THEN** semua test pada seluruh suite (termasuk lima suite warisan v4.6: QA, crash analyzer, endurance, thermal eksperimental, ekspor laporan) lulus 100% tanpa error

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

### Requirement: Token Desain Terpusat
Seluruh warna, ukuran font, spasi, dan radius sudut pada antarmuka SHALL berasal dari satu set token desain. Status visual (normal, peringatan, bahaya, sukses, aktif) SHALL diterapkan lewat properti status pada widget, bukan stylesheet inline per widget.

#### Scenario: Perubahan warna aksen brand
- **WHEN** nilai token aksen primer diubah di satu tempat
- **THEN** tombol utama, pill navigasi, progress bar, dan fokus input di semua tab ikut berubah tanpa edit lain

#### Scenario: Perubahan status metrik
- **WHEN** suhu CPU melewati ambang peringatan
- **THEN** nilai metrik berubah ke gaya "peringatan" yang sama persis di tab Thermal, GPU, dan TEST 24 JAM

### Requirement: Penyederhanaan Tanpa Desain Ulang
Penyederhanaan tampilan SHALL mempertahankan tata letak sidebar, urutan dan nama modul, palet brand, serta posisi kontrol utama v4.6. Pengguna v4.6 SHALL dapat menemukan setiap fitur di tempat yang sama.

#### Scenario: Pengguna lama membuka v6
- **WHEN** pengguna yang terbiasa dengan v4.6 membuka v6
- **THEN** sidebar menampilkan modul yang sama dengan urutan yang sama, dan tombol Mulai/Stop setiap modul berada di kartu yang sama

### Requirement: Satu Aksi Utama dan Label Sehari-hari
Setiap kartu pengujian SHALL memiliki paling banyak satu tombol bergaya aksi utama. Label tombol dan status SHALL memakai kata kerja atau kondisi yang dipahami pengguna awam; istilah teknis (misalnya "Q32T1", "PDH", "DTS") hanya muncul di teks sekunder.

#### Scenario: Kartu benchmark storage
- **WHEN** pengguna membuka tab Storage Diagnostic
- **THEN** hanya tombol "Mulai Tes" yang bergaya aksi utama, sedangkan tombol sub-test tampil sebagai tombol sekunder

#### Scenario: Label sumber sensor
- **WHEN** suhu CPU ditampilkan
- **THEN** nilai dan statusnya tampil dalam teks utama, sedangkan nama sumber sensor tampil kecil sebagai teks sekunder

### Requirement: Status Tidak Bergantung Warna Saja
Setiap indikator status (lulus, gagal, peringatan, siaga) SHALL menyertakan teks atau ikon selain warna, dan teks status SHALL memenuhi kontras minimal 4.5:1 terhadap latarnya.

#### Scenario: Pengguna dengan buta warna merah-hijau
- **WHEN** modul keyboard menandai tombol yang sudah diuji dan yang belum
- **THEN** perbedaan keduanya tetap terbaca melalui penanda bentuk atau ikon, bukan hanya hijau versus abu-abu

### Requirement: Umpan Balik Non-Blocking
Konfirmasi aksi ringan (tersalin ke clipboard, laporan tersimpan) SHALL ditampilkan sebagai notifikasi singkat yang hilang sendiri dalam 3-4 detik tanpa memblokir interaksi. Dialog modal SHALL hanya dipakai untuk aksi yang membutuhkan keputusan atau bersifat merusak.

#### Scenario: Menyalin spesifikasi
- **WHEN** pengguna menekan "Salin Spesifikasi"
- **THEN** notifikasi "Spesifikasi disalin" muncul di dalam jendela dan hilang sendiri tanpa perlu klik OK

#### Scenario: Aksi berisiko
- **WHEN** pengguna menekan simulasi crash sistem
- **THEN** dialog konfirmasi modal tetap ditampilkan sebelum aksi dijalankan

### Requirement: Fokus Keyboard Terlihat
Di luar tab Keyboard Tester, seluruh kontrol interaktif SHALL dapat dicapai dengan Tab/Shift+Tab dalam urutan visual dan memiliki indikator fokus yang terlihat.

#### Scenario: Navigasi tanpa mouse
- **WHEN** pengguna menekan Tab berulang kali di tab Battery Health
- **THEN** fokus berpindah sesuai urutan visual dan kontrol yang terfokus memiliki cincin fokus yang terlihat

### Requirement: Muat di Layar Kecil dan Skala DPI Tinggi
Antarmuka SHALL tampil utuh tanpa teks penting terpotong atau kontrol tumpang tindih pada layar 1366x768 dengan skala 100% dan 125%, serta pada layar 1920x1080 dengan skala 100%, 125%, 150%, dan 200%. Ukuran minimum jendela SHALL muat di area kerja 1366x768 pada skala 125% (termasuk taskbar).

#### Scenario: Laptop 1366x768 skala 125%
- **WHEN** aplikasi dibuka di laptop 1366x768 dengan skala Windows 125%
- **THEN** jendela muat di layar tanpa bagian yang keluar dari area kerja, dan konten tab yang lebih tinggi dapat digulir

#### Scenario: Laptop 1920x1080 skala 150%
- **WHEN** aplikasi dibuka pada layar 1920x1080 dengan skala 150%
- **THEN** seluruh label navigasi, nilai metrik, dan tombol di setiap tab tampil utuh tanpa elipsis yang menyembunyikan informasi penting

