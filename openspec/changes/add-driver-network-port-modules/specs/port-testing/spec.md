# Spec Delta

## Purpose

Memandu teknisi menguji port fisik laptop satu per satu (USB, video keluar, jack audio, card reader) dan mencatat port yang berfungsi, gagal, atau dilewati sebagai bukti untuk pelanggan.

## ADDED Requirements

### Requirement: Sesi Uji Port Terpandu
Sistem SHALL menyediakan sesi uji yang dimulai oleh pengguna, berisi daftar port yang dapat ditambah dan diberi label (mis. "USB kiri 1"), dan menandai setiap port Belum diuji, Lulus, Gagal, atau Dilewati.

#### Scenario: Memulai sesi
- **WHEN** pengguna menekan tombol mulai uji port
- **THEN** sesi dimulai dengan daftar jenis port bawaan (USB, Video keluar, Jack audio, Card reader) yang semuanya berstatus Belum diuji

#### Scenario: Menandai port gagal
- **WHEN** pengguna menandai port sebagai Gagal
- **THEN** port tercatat Gagal dan tetap Gagal sampai pengguna mengujinya ulang

#### Scenario: Port tidak ada di laptop
- **WHEN** laptop tidak memiliki card reader dan pengguna menandainya Dilewati
- **THEN** card reader tercatat Dilewati dan tidak dihitung sebagai gagal

### Requirement: Deteksi Colok USB
Sistem SHALL mendeteksi perangkat USB yang dicolokkan selama sesi berlangsung, menampilkan nama perangkatnya, dan menandai port USB yang sedang diuji sebagai Lulus. Kecepatan koneksi (USB 1.1 / 2.0 / 3.x) ditampilkan bila terbaca, atau "Kecepatan tidak terbaca" bila tidak.

#### Scenario: Flashdisk USB 3 dicolok
- **WHEN** flashdisk USB 3 dicolok ke port yang sedang diuji
- **THEN** dalam waktu 3 detik port itu tercatat Lulus dengan nama perangkat dan kecepatan "USB 3.x"

#### Scenario: Perangkat USB 3 tersambung di kecepatan USB 2
- **WHEN** perangkat yang mendukung USB 3 tersambung pada kecepatan USB 2.0
- **THEN** port tercatat Lulus dengan keterangan peringatan bahwa port berjalan di kecepatan USB 2.0

#### Scenario: Tidak ada perangkat terdeteksi
- **WHEN** 20 detik berlalu tanpa perangkat baru terdeteksi pada port yang sedang diuji
- **THEN** sistem menampilkan petunjuk untuk mencoba perangkat lain, dan pengguna dapat menandai port Gagal

#### Scenario: Perangkat yang sudah tercolok sebelum sesi
- **WHEN** sebuah perangkat USB sudah tercolok sebelum sesi dimulai
- **THEN** perangkat itu tidak dihitung sebagai bukti port lulus

### Requirement: Deteksi Video Keluar
Sistem SHALL mendeteksi monitor eksternal yang tersambung selama sesi dan menampilkan nama monitor dan resolusinya bila terbaca.

#### Scenario: Monitor HDMI dicolok
- **WHEN** monitor eksternal dicolok ke port HDMI yang sedang diuji
- **THEN** port tercatat Lulus dengan nama monitor dan resolusinya

### Requirement: Deteksi Jack Audio dan Card Reader
Sistem SHALL mendeteksi perangkat audio baru yang muncul saat jack audio dicolok, dan kartu memori yang dimasukkan ke card reader. Bila jack audio laptop tidak melaporkan pencolokan, sistem SHALL meminta konfirmasi manual dengan memutar nada uji.

#### Scenario: Kartu SD dimasukkan
- **WHEN** kartu SD dimasukkan ke card reader saat port card reader diuji
- **THEN** port tercatat Lulus dengan kapasitas kartu yang terbaca

#### Scenario: Jack tanpa deteksi colok
- **WHEN** headset dicolok tetapi Windows tidak melaporkan perubahan perangkat audio
- **THEN** sistem memutar nada uji dan meminta pengguna memilih "Terdengar" (Lulus) atau "Tidak terdengar" (Gagal)

### Requirement: Ringkasan Hasil Sesi
Sistem SHALL menampilkan ringkasan jumlah port Lulus, Gagal, Dilewati, dan Belum diuji, serta menyimpan hasil sesi selama aplikasi berjalan untuk laporan PDF.

#### Scenario: Sesi selesai dengan satu port gagal
- **WHEN** sesi selesai dengan lima port Lulus dan satu Gagal
- **THEN** ringkasan menampilkan state bahaya dan menyebut label port yang gagal

#### Scenario: Pemantauan dihentikan saat keluar tab
- **WHEN** pengguna berpindah tab atau menutup aplikasi saat sesi berjalan
- **THEN** pemantauan perangkat berhenti dan hasil yang sudah dicatat tetap tersimpan
