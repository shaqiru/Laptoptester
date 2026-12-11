# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Kestabilan Fungsional Tanpa Regresi
Perubahan stylesheet antarmuka SHALL NOT mengubah fungsionalitas logika sensor, thread worker, maupun stabilitas lifecycle aplikasi.

#### Scenario: Pengujian otomatis regresi
- **WHEN** seluruh suite pengujian proyek dijalankan dengan satu perintah uji dari root proyek
- **THEN** semua test pada seluruh suite (termasuk lima suite warisan v4.6: QA, crash analyzer, endurance, thermal eksperimental, ekspor laporan) lulus 100% tanpa error
