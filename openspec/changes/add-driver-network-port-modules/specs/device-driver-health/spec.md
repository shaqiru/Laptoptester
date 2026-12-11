# Spec Delta

## Purpose

Menampilkan kondisi driver dan perangkat yang tercatat di Device Manager Windows agar teknisi dapat menemukan perangkat yang error, nonaktif, atau tanpa driver tanpa membuka Device Manager satu per satu.

## ADDED Requirements

### Requirement: Daftar Perangkat Bermasalah
Sistem SHALL menampilkan setiap perangkat Device Manager yang memiliki kode error ConfigManager selain 0, lengkap dengan nama perangkat, kelas perangkat, nomor kode, dan arti kode dalam bahasa Indonesia.

#### Scenario: Perangkat dengan driver error
- **WHEN** ada perangkat dengan kode error 28 (driver tidak terpasang)
- **THEN** daftar memuat nama perangkat, kelasnya, "Code 28", dan keterangan "Driver belum terpasang"

#### Scenario: Kode error yang tidak dikenal
- **WHEN** sebuah perangkat melaporkan kode error yang tidak ada di tabel arti kode
- **THEN** daftar tetap memuat perangkat itu dengan nomor kodenya dan keterangan "Kode tidak dikenal"

#### Scenario: Tidak ada perangkat bermasalah
- **WHEN** semua perangkat melaporkan kode 0
- **THEN** tab menampilkan status sukses "Semua perangkat berfungsi normal" dan jumlah perangkat yang diperiksa

### Requirement: Perangkat Nonaktif dan Tanpa Driver Dibedakan
Sistem SHALL memisahkan perangkat yang dinonaktifkan (kode 22, atau 29 oleh firmware) dan perangkat tanpa driver (kode 28) dari perangkat yang rusak, dan menampilkan masing-masing dengan state yang berbeda. Perangkat berkode 0 tetap dianggap normal walaupun tidak memiliki layanan driver sendiri.

#### Scenario: Perangkat dinonaktifkan
- **WHEN** adapter Bluetooth dinonaktifkan di Device Manager
- **THEN** perangkat itu tampil dengan state peringatan dan keterangan "Dinonaktifkan", bukan state bahaya

#### Scenario: Perangkat tanpa driver
- **WHEN** ada perangkat "Unknown device" tanpa driver
- **THEN** perangkat itu tampil di kelompok "Tanpa driver" dengan Hardware ID-nya agar teknisi dapat mencari driver yang sesuai

### Requirement: Ringkasan per Kelas Perangkat
Sistem SHALL menampilkan ringkasan status untuk kelas perangkat penting: Audio, Kamera, Jaringan, Bluetooth, USB, Display, Penyimpanan, dan Input. Setiap kelas berstatus Normal, Bermasalah, atau Tidak ditemukan.

#### Scenario: Kelas tanpa perangkat
- **WHEN** tidak ada perangkat Bluetooth sama sekali
- **THEN** kelas Bluetooth berstatus "Tidak ditemukan" dengan state idle, bukan bahaya

#### Scenario: Kelas dengan satu perangkat bermasalah
- **WHEN** salah satu dari dua perangkat audio melaporkan kode error
- **THEN** kelas Audio berstatus "Bermasalah" dan menyebut jumlah perangkat yang bermasalah

### Requirement: Pemindaian Tidak Memblokir Antarmuka
Sistem SHALL memindai Device Manager di luar thread antarmuka, menampilkan penanda sedang memindai, dan menyediakan tombol pindai ulang.

#### Scenario: Membuka tab saat pemindaian berjalan
- **WHEN** pengguna membuka tab sebelum pemindaian pertama selesai
- **THEN** tab menampilkan "Memindai perangkat..." dan antarmuka tetap responsif

#### Scenario: Pindai ulang setelah memasang driver
- **WHEN** pengguna menekan tombol pindai ulang
- **THEN** daftar diperbarui dengan hasil pemindaian baru tanpa menutup aplikasi

### Requirement: Hanya Membaca
Sistem MUST NOT memasang, memperbarui, menonaktifkan, atau menghapus driver maupun perangkat dari tab ini.

#### Scenario: Pemeriksaan tanpa perubahan sistem
- **WHEN** tab Driver & Perangkat digunakan pada edisi mana pun
- **THEN** tidak ada perubahan pada konfigurasi perangkat atau driver Windows
