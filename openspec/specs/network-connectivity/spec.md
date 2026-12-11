# network-connectivity Specification

## Purpose

Memeriksa apakah perangkat keras jaringan laptop (Wi-Fi, Ethernet, Bluetooth) terdeteksi dan berfungsi, serta mengukur kualitas koneksi ke jaringan lokal dan internet, untuk membedakan kerusakan laptop dari masalah jaringan pelanggan.

## Requirements

### Requirement: Status Adapter Jaringan Fisik
Sistem SHALL menampilkan setiap adapter Wi-Fi dan Ethernet fisik dengan status terhubung atau tidak dan kecepatan link. Adapter virtual (VPN, mesin virtual, tunnel) tidak ditampilkan.

#### Scenario: Wi-Fi terhubung
- **WHEN** adapter Wi-Fi terhubung ke jaringan
- **THEN** tab menampilkan adapter itu sebagai "Terhubung" beserta kecepatan link dalam Mbps

#### Scenario: Tidak ada adapter Wi-Fi
- **WHEN** tidak ada adapter Wi-Fi fisik yang terdeteksi
- **THEN** tab menampilkan "Adapter Wi-Fi tidak terdeteksi" dengan state bahaya dan menyarankan memeriksa adapter di Device Manager

### Requirement: Kualitas Sinyal Wi-Fi
Sistem SHALL menampilkan kuat sinyal (persen dan kategori Sangat baik / Baik / Lemah / Sangat lemah), pita frekuensi (2,4 / 5 / 6 GHz), dan standar Wi-Fi saat adapter Wi-Fi terhubung, dan menyegarkannya secara berkala.

#### Scenario: Sinyal lemah
- **WHEN** kuat sinyal di bawah 40%
- **THEN** sinyal ditampilkan dengan state peringatan dan keterangan bahwa koneksi lambat bisa disebabkan jarak ke router

#### Scenario: Wi-Fi tidak terhubung
- **WHEN** adapter Wi-Fi ada tetapi tidak terhubung
- **THEN** bagian sinyal menampilkan "-" dan keterangan "Tidak terhubung ke jaringan Wi-Fi", bukan nilai 0%

### Requirement: Uji Koneksi
Sistem SHALL menjalankan uji koneksi atas permintaan pengguna yang mengukur, untuk gateway lokal dan internet, rata-rata latensi, jitter, dan persentase paket hilang, serta memeriksa resolusi nama domain (DNS).

#### Scenario: Koneksi normal
- **WHEN** gateway dan internet menjawab tanpa paket hilang
- **THEN** tab menampilkan latensi dan jitter tiap tujuan dengan state sukses dan kesimpulan "Koneksi normal"

#### Scenario: Gateway menjawab, internet tidak
- **WHEN** gateway menjawab tetapi kedua tujuan internet tidak menjawab
- **THEN** kesimpulan menyatakan laptop terhubung ke router tetapi router tidak tersambung ke internet

#### Scenario: Gateway dan internet tidak menjawab
- **WHEN** tidak ada gateway, atau gateway dan kedua tujuan internet tidak menjawab
- **THEN** kesimpulan menyatakan laptop tidak terhubung ke jaringan lokal

#### Scenario: Gateway menolak ping tetapi internet menjawab
- **WHEN** gateway tidak menjawab ping tetapi tujuan internet menjawab
- **THEN** kesimpulan tetap "Koneksi normal" dengan catatan bahwa router tidak menjawab ping, dan baris gateway tidak diberi state bahaya

#### Scenario: Internet menjawab tetapi DNS gagal
- **WHEN** ping ke alamat internet berhasil tetapi resolusi nama domain gagal
- **THEN** kesimpulan menyatakan masalah ada di pengaturan DNS

### Requirement: Uji Koneksi Tidak Memblokir dan Dapat Dihentikan
Sistem SHALL menjalankan uji koneksi di luar thread antarmuka, menampilkan kemajuannya, dan menghentikannya saat pengguna berpindah tab atau menutup aplikasi.

#### Scenario: Menutup aplikasi saat uji berjalan
- **WHEN** jendela ditutup ketika uji koneksi masih berjalan
- **THEN** uji dihentikan dan aplikasi tertutup tanpa menunggu uji selesai

### Requirement: Deteksi Bluetooth
Sistem SHALL menampilkan apakah adapter Bluetooth ada, aktif atau dinonaktifkan, dan apakah drivernya bermasalah.

#### Scenario: Bluetooth dengan driver error
- **WHEN** adapter Bluetooth ada tetapi melaporkan kode error Device Manager
- **THEN** status Bluetooth ditampilkan dengan state bahaya beserta kode errornya

#### Scenario: Laptop tanpa Bluetooth
- **WHEN** tidak ada adapter Bluetooth
- **THEN** status Bluetooth adalah "Tidak terdeteksi" dengan state idle

### Requirement: Daftar Wi-Fi di Sekitar
Sistem SHALL menampilkan daftar jaringan Wi-Fi yang tertangkap adapter, satu baris per nama jaringan (BSS terkuat) diurutkan dari sinyal terkuat, berisi nama atau "Jaringan tersembunyi", sinyal 0-100% dengan bilah, RSSI (dBm), pita, dan penanda jaringan yang terhubung. Pemindaian SHALL berjalan di thread sendiri dan dapat diulang lewat tombol.

#### Scenario: Daftar tampil
- **WHEN** tab Jaringan dibuka dan adapter Wi-Fi aktif
- **THEN** daftar jaringan dari cache Windows tampil segera, lalu diperbarui setelah pemindaian baru selesai

#### Scenario: Windows menolak akses daftar Wi-Fi
- **WHEN** WLAN API menolak akses (izin lokasi untuk aplikasi desktop dimatikan)
- **THEN** daftar diganti keterangan cara mengizinkan akses lokasi di Pengaturan Windows, tanpa galat

#### Scenario: Panduan menilai antena
- **WHEN** daftar Wi-Fi ditampilkan
- **THEN** tab menyertakan panduan membandingkan sinyal jaringan yang sama dengan HP di posisi yang sama, tanpa memberi vonis antena rusak

#### Scenario: Uji koneksi sedang berjalan
- **WHEN** uji koneksi berjalan
- **THEN** tombol pindai nonaktif dan pemindaian otomatis tidak dimulai, agar pemindaian tidak mengganggu hasil ping

### Requirement: Privasi Data Jaringan
Sistem MUST NOT menampilkan alamat IP, alamat MAC, atau nama jaringan (SSID) di laporan PDF, dan MUST NOT mengirim data pengguna ke pihak luar. Lalu lintas keluar terbatas pada ICMP ke gateway dan dua alamat resolver publik serta satu kueri DNS.

#### Scenario: Ekspor laporan setelah uji koneksi
- **WHEN** laporan PDF diekspor setelah uji koneksi
- **THEN** baris Jaringan memuat status adapter dan hasil uji tanpa alamat IP, MAC, atau SSID

#### Scenario: Daftar Wi-Fi di sekitar
- **WHEN** daftar Wi-Fi di sekitar ditampilkan
- **THEN** nama jaringan hanya tampil di layar, tidak masuk laporan PDF maupun log, dan BSSID tidak ditampilkan
