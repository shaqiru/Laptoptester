# Spec Delta

## Purpose

Menyediakan kapabilitas diagnosa kesehatan media penyimpanan (SSD, NVMe, HDD), pemantauan telemetri S.M.A.R.T real-time, peringatan audio/visual anomali bad sector, serta pengujian kecepatan baca/tulis sekuensial yang aman untuk teknisi laptop.

## ADDED Requirements

### Requirement: Deteksi dan Pemilihan Perangkat Penyimpanan
Sistem SHALL mendeteksi seluruh perangkat penyimpanan fisik yang terpasang pada laptop (internal NVMe/SATA dan eksternal USB) dan menampilkannya dalam daftar pilihan dropdown.

#### Scenario: Deteksi banyak drive terpasang
- **WHEN** pengguna membuka tab Storage Diagnostic atau menekan tombol Refresh
- **THEN** sistem menampilkan daftar drive fisik beserta nomor disk, model, kapasitas, dan partisi Windows terkait

#### Scenario: Pemilihan drive aktif
- **WHEN** pengguna memilih drive tertentu dari dropdown
- **THEN** sistem memuat data telemetri S.M.A.R.T khusus untuk drive yang dipilih dalam waktu kurang dari 1 detik

### Requirement: Pembacaan Telemetri S.M.A.R.T Non-Destruktif
Sistem SHALL membaca atribut telemetri S.M.A.R.T dari perangkat penyimpanan secara instan tanpa menulis data ke disk (read-only).

#### Scenario: Pembacaan drive HDD
- **WHEN** drive bertipe HDD dipilih
- **THEN** sistem menampilkan nilai Reallocated Sector Count, Current Pending Sector, Uncorrectable Errors, Power-On Hours, Power Cycle Count, dan Suara/Suhu

#### Scenario: Pembacaan drive SSD / NVMe
- **WHEN** drive bertipe NVMe atau SATA SSD dipilih
- **THEN** sistem menampilkan Percentage Used (Wear-out), Total Bytes Written (TBW), Data Integrity Errors, Available Spare, dan Suhu

### Requirement: Evaluasi Status Kesehatan (Health Verdict)
Sistem SHALL mengevaluasi status kesehatan media penyimpanan ke dalam salah satu dari empat kategori: GOOD, WARNING, CRITICAL, atau UNKNOWN berdasarkan ambang batas atribut S.M.A.R.T.

#### Scenario: Kondisi penyimpanan normal
- **WHEN** tidak ditemukan bad sector, wear-out di bawah 90%, dan tidak ada error integritas media
- **THEN** sistem menampilkan badge hijau dengan status GOOD dan persentase kesehatan

#### Scenario: Terdeteksi bad sector atau keausan parah
- **WHEN** terdeteksi Reallocated Sector > 0, Pending Sector > 0, atau NVMe Critical Warning aktif
- **THEN** sistem menampilkan badge merah mencolok dengan status CRITICAL

### Requirement: Alarm Peringatan Audio dan Visual
Sistem SHALL membunyikan nada peringatan audio dan menampilkan banner visual mencolok saat terdeteksi drive dalam status CRITICAL.

#### Scenario: Pemicuan alarm audio saat drive bermasalah dipilih
- **WHEN** drive yang dipilih memiliki bad sector atau status CRITICAL dan opsi alarm audio aktif
- **THEN** sistem memainkan nada peringatan Windows alert beep dan menampilkan banner peringatan bahaya

### Requirement: Uji Performa Kecepatan Sekuensial yang Aman
Sistem SHALL menyediakan pengujian benchmark Sequential Read dan Sequential Write yang hanya berjalan secara manual menggunakan file sementara pada filesystem partisi aktif.

#### Scenario: Eksekusi benchmark sekuensial
- **WHEN** pengguna mengklik tombol "Mulai Uji Kecepatan"
- **THEN** sistem membuat file sementara berukuran terukur, menguji kecepatan tulis dan baca dengan uncached I/O, menampilkan hasil dalam MB/s, lalu menghapus file sementara tersebut

#### Scenario: Pembatalan uji performa
- **WHEN** pengguna berpindah tab atau menghentikan benchmark di tengah jalan
- **THEN** sistem menghentikan proses I/O dan membersihkan seluruh file sementara secara tuntas

### Requirement: Rekomendasi Instan untuk Teknisi
Sistem SHALL menghasilkan teks rekomendasi teknis otomatis berdasarkan ringkasan kondisi penyimpanan untuk mempermudah teknisi memberikan saran ke pelanggan.

#### Scenario: Rekomendasi untuk drive dengan bad sector
- **WHEN** drive terdeteksi memiliki pending atau reallocated sector
- **THEN** sistem menampilkan saran tindakan untuk segera melakukan backup data pelanggan dan penggantian ke SSD
