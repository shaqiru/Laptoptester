# platform-compatibility Specification

## Purpose

Menetapkan platform dan hardware yang didukung FixNow Diagnostics untuk rilis publik, serta perilaku aplikasi di batas dukungan tersebut, agar aplikasi berjalan andal di laptop dan PC Windows dari prosesor lama hingga terbaru.

## Requirements

### Requirement: Platform Windows yang Didukung
Aplikasi SHALL berjalan di Windows 10 versi 1809 atau lebih baru dan Windows 11, arsitektur x64. Installer SHALL menolak dipasang di platform yang tidak didukung (Windows 7, 8, 8.1, atau 32-bit) dengan pesan kebutuhan minimum. Kebutuhan minimum yang sama SHALL tercantum di README dan halaman unduhan versi portable.

#### Scenario: Windows 10 22H2
- **WHEN** aplikasi dijalankan di Windows 10 22H2 x64
- **THEN** jendela utama terbuka dan seluruh modul dapat diakses

#### Scenario: Installer di Windows 7
- **WHEN** pengguna menjalankan installer di Windows 7
- **THEN** installer berhenti sebelum memasang berkas apa pun dan menampilkan pesan bahwa aplikasi membutuhkan Windows 10 64-bit atau lebih baru

### Requirement: Dukungan Keluarga Prosesor Intel dan AMD
Aplikasi SHALL berjalan dan seluruh modul yang tidak bergantung pada fitur khusus SHALL berfungsi pada prosesor Intel Core generasi 1 (Nehalem/Westmere) hingga terbaru, termasuk arsitektur hybrid P-core/E-core, serta AMD mulai seri E1 (Bobcat/Jaguar) hingga Ryzen terbaru. Aplikasi SHALL NOT mensyaratkan instruksi SSE4.1, SSE4.2, AVX, atau yang lebih baru.

#### Scenario: Laptop AMD E1-1200 (Bobcat)
- **WHEN** aplikasi dijalankan di laptop AMD E1-1200 dengan Windows 10
- **THEN** aplikasi terbuka tanpa error "illegal instruction", dan modul keyboard, speaker, LCD, baterai, storage, thermal, crash analyzer, serta About Laptop berfungsi

#### Scenario: Intel Core generasi 12 hybrid
- **WHEN** stress test CPU dijalankan di prosesor dengan P-core dan E-core
- **THEN** beban diterapkan ke seluruh thread logis dan frekuensi yang ditampilkan konsisten dengan Task Manager dalam selisih 10%

### Requirement: Sensor Tidak Bergantung Bahasa Windows
Pembacaan counter kinerja (frekuensi CPU, zona termal, beban dan memori GPU) SHALL berfungsi sama pada Windows dengan bahasa tampilan apa pun.

#### Scenario: Windows berbahasa Jerman
- **WHEN** aplikasi dijalankan di Windows dengan bahasa tampilan Jerman
- **THEN** frekuensi CPU dan beban GPU terbaca dari counter kinerja yang sama seperti di Windows berbahasa Inggris, tanpa jatuh ke fallback

### Requirement: GPU dengan Dukungan Grafis Terbatas
Sebelum menjalankan GPU Stress, aplikasi SHALL memeriksa kemampuan OpenGL perangkat. Bila tidak memadai (misalnya hanya Microsoft Basic Display Adapter atau OpenGL di bawah versi minimum render), GPU Stress SHALL dinonaktifkan dengan penjelasan dan saran memperbarui driver; tab GPU tetap menampilkan informasi GPU yang tersedia.

#### Scenario: Laptop tanpa driver grafis
- **WHEN** pengguna membuka tab GPU Stress di laptop yang hanya memakai Microsoft Basic Display Adapter
- **THEN** tombol Mulai dinonaktifkan, pesan menjelaskan driver grafis belum terpasang, dan aplikasi tidak crash

#### Scenario: Konteks OpenGL gagal saat berjalan
- **WHEN** pembuatan konteks OpenGL gagal di tengah pengujian
- **THEN** pengujian dihentikan, pesan kegagalan ditampilkan, kejadian dicatat di log, dan aplikasi tetap berjalan

### Requirement: Berjalan Tanpa Hak Administrator
Aplikasi SHALL dapat dibuka tanpa hak administrator. Fitur yang membutuhkan admin SHALL ditandai jelas dan menawarkan "Jalankan ulang sebagai Administrator"; fitur lain SHALL tetap berfungsi penuh.

#### Scenario: Pengguna menolak UAC
- **WHEN** aplikasi dibuka tanpa hak administrator
- **THEN** modul keyboard, speaker, LCD, webcam, mikrofon, baterai, dan About Laptop berfungsi, dan modul yang terbatas menampilkan penanda "Butuh Administrator" beserta tombol untuk menjalankan ulang

### Requirement: Bebas Peringatan Antivirus dari Driver Sensor
Distribusi rilis SHALL NOT menyertakan atau memuat driver kernel yang masuk daftar blokir driver rentan Microsoft atau terdeteksi oleh Microsoft Defender. Bila sensor tingkat driver tidak tersedia, aplikasi SHALL memakai sumber sensor tingkat pengguna.

#### Scenario: Pemindaian Microsoft Defender
- **WHEN** folder rilis dipindai dengan Microsoft Defender versi terbaru
- **THEN** tidak ada deteksi ancaman, dan tidak ada peringatan driver rentan saat aplikasi dijalankan

### Requirement: Perangkat dengan Sumber Daya Rendah
Aplikasi SHALL dapat dipakai pada perangkat dengan RAM 2 GB dan penyimpanan HDD. Jendela utama SHALL tampil dalam 10 detik setelah dijalankan dari HDD pada perangkat tersebut, dan pemakaian memori saat siaga SHALL di bawah 300 MB.

#### Scenario: Laptop AMD E1 dengan RAM 2 GB dan HDD
- **WHEN** aplikasi dijalankan pertama kali setelah boot di laptop AMD E1 dengan RAM 2 GB dan HDD
- **THEN** jendela utama tampil dalam 10 detik dan pemakaian memori proses saat siaga di tab Keyboard Tester di bawah 300 MB

### Requirement: Lisensi Komponen Pihak Ketiga
Distribusi rilis SHALL menyertakan berkas teks lisensi dan atribusi untuk setiap komponen pihak ketiga yang dibundel, dan SHALL NOT menyertakan komponen berlisensi GPL yang mewajibkan source code aplikasi dibuka.

#### Scenario: Pemeriksaan folder rilis
- **WHEN** folder rilis v6 diperiksa
- **THEN** terdapat berkas lisensi untuk Qt/PySide6 (LGPL), LibreHardwareMonitor (MPL-2.0), Python, dan dependensi lain, serta tidak ada PyQt6 di dalamnya
