# cpu-temperature-telemetry Specification

## Purpose

Menjamin indikator suhu CPU hanya menampilkan suhu yang dapat dipercaya, tetap stabil saat pembacaan sesaat gagal, dan menjelaskan dengan jujur bila suhu die tidak tersedia, termasuk di laptop Intel Gen 6/7 dan Lenovo Yoga Gen 12 tanpa driver sensor yang diblokir.

## Requirements

### Requirement: Suhu Konstan Bukan Suhu CPU
Sistem SHALL tidak menampilkan sebagai suhu CPU nilai dari zona termal yang konstan atau tidak bergerak selama jendela pengamatan, atau yang berada di bawah ambang suhu ambient, dan SHALL memperlakukannya sebagai suhu ruangan.

#### Scenario: Zona ACPI konstan 298 K
- **WHEN** satu-satunya zona termal yang terbaca bernilai 298 K (24.9°C) tanpa berubah selama jendela pengamatan
- **THEN** indikator CPU tidak menampilkan 24.9 sebagai suhu CPU, melainkan "Tidak tersedia" dengan keterangan bahwa sensor hanya memberi suhu ruangan.

#### Scenario: Zona yang bergerak tetap dipakai
- **WHEN** sebuah zona termal berubah lebih dari 0,4°C dalam jendela pengamatan dan bernilai wajar untuk CPU
- **THEN** nilai itu ditampilkan sebagai suhu CPU dengan nama sumbernya.

### Requirement: Penahan Nilai Valid Terakhir
Sistem SHALL mempertahankan suhu CPU valid terakhir sampai 5 detik bila pembacaan berikutnya kosong atau gagal, memberi penanda data tertunda, lalu menampilkan "Tidak tersedia" setelah batas itu.

#### Scenario: Satu pembacaan kosong
- **WHEN** satu pembacaan sensor kosong setelah beberapa pembacaan valid
- **THEN** indikator tetap menampilkan nilai valid terakhir dan tidak berubah menjadi "N/A".

#### Scenario: Pembacaan kosong berkepanjangan
- **WHEN** semua pembacaan kosong selama lebih dari 5 detik
- **THEN** indikator menampilkan "Tidak tersedia" disertai alasan.

### Requirement: Pesan Tidak Tersedia yang Jujur
Sistem SHALL, saat suhu die tidak tersedia, menampilkan "Tidak tersedia" bersama alasan dan langkah yang dapat dilakukan pengguna (menjalankan sebagai Administrator, memasang PawnIO), dan SHALL tidak menampilkan angka karangan.

#### Scenario: Tanpa Administrator dan tanpa PawnIO
- **WHEN** aplikasi berjalan tanpa hak Administrator dan tidak ada sensor die yang terbaca
- **THEN** indikator menampilkan "Tidak tersedia" dengan keterangan butuh Administrator, dan petunjuk memasang PawnIO.

#### Scenario: Tampilan seragam di semua tab
- **WHEN** suhu CPU tidak tersedia
- **THEN** tab Thermal, GPU (cadangan suhu SoC), dan Endurance menampilkan status dan alasan yang sama.

### Requirement: Suhu Die dengan PawnIO
Sistem SHALL membaca suhu die per-core melalui sensor tingkat driver bila PawnIO terpasang dan aplikasi berjalan sebagai Administrator, dan SHALL tidak memasang, membundel, atau memuat driver kernel sendiri.

#### Scenario: PawnIO terpasang
- **WHEN** PawnIO terpasang dan aplikasi berjalan sebagai Administrator di laptop Intel Gen 6/7
- **THEN** suhu die ditampilkan sebagai suhu CPU dengan sumber "Hardware DTS" dan tidak ditandai ambient.

#### Scenario: PawnIO tidak terpasang
- **WHEN** PawnIO tidak terpasang
- **THEN** aplikasi berjalan normal tanpa pesan kesalahan, tidak memuat driver apa pun, dan memakai sumber suhu berikutnya atau "Tidak tersedia".

### Requirement: Pemilihan Zona Termal Stabil
Sistem SHALL tidak berpindah-pindah antar zona termal setiap pembacaan, dan SHALL mempertahankan zona terpilih selama zona itu terus memberi nilai valid.

#### Scenario: Dua zona dengan variasi berbeda
- **WHEN** dua zona termal valid terbaca bergantian bergerak
- **THEN** indikator memakai satu zona yang sama pada pembacaan berturut-turut dan nama sumber tidak berganti-ganti.
