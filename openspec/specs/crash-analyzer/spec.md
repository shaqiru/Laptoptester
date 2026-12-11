# crash-analyzer Specification

## Purpose
Menyediakan kapabilitas diagnostik crash dump Windows dan pendeteksi penyebab Blue Screen of Death (BSOD) secara komprehensif, mencakup pembacaan biner minidump, korelasi event log, rekomendasi teknisi berbahasa Indonesia, serta pengujian crash buatan instan.

## Requirements

### Requirement: Deteksi Kesiapan Crash Dump Windows
Sistem SHALL mendeteksi status konfigurasi Windows Crash Control pada registry, ketersediaan direktori minidump, dan status paging file untuk memastikan sistem siap merekam dump ketika BSOD terjadi.

#### Scenario: Konfigurasi dump terbaca aktif
- **WHEN** pengguna membuka tab Crash Analyzer pada sistem dengan konfigurasi crash dump aktif
- **THEN** sistem menampilkan status kesiapan berwarna hijau dengan keterangan direktori minidump yang valid

#### Scenario: Konfigurasi dump dinonaktifkan
- **WHEN** sistem mendeteksi nilai CrashDumpEnabled bernilai 0 di registry
- **THEN** sistem menampilkan status peringatan dan menyediakan opsi untuk mengaktifkan konfigurasi Small Memory Dump (Minidump)

### Requirement: Pemindaian dan Parsing Biner Berkas Dump
Sistem SHALL memindai berkas `.dmp` pada direktori Minidump Windows dan mengekstrak kode BugCheck, parameter crash, serta modul driver kernel yang menjadi penyebab crash.

#### Scenario: Pemindaian berkas minidump berhasil
- **WHEN** pengguna menekan tombol "Scan & Analisis Dump" dan berkas dump ditemukan di direktori Minidump
- **THEN** sistem membedah header berkas dump dan menampilkan daftar kejadian crash beserta kode hex BugCheck dan nama driver penyebabnya

#### Scenario: Tidak ditemukan berkas dump
- **WHEN** direktori Minidump kosong dan tidak ada berkas dump
- **THEN** sistem menampilkan informasi bahwa tidak ada berkas crash dump yang tersimpan di sistem

### Requirement: Korelasi Windows Event Log
Sistem SHALL membaca System Event Log untuk Event ID 1001 (BugCheck) dan Event ID 41 (Kernel-Power) guna mendeteksi kejadian mati mendadak atau shutdown tidak wajar saat berkas dump gagal ditulis ke penyimpanan.

#### Scenario: Deteksi shutdown mendadak tanpa dump
- **WHEN** sistem mengalami insiden mati mendadak (Event ID 41) tanpa pembuatan berkas `.dmp`
- **THEN** sistem mencatat insiden tersebut dalam riwayat crash dengan kategori Kernel-Power mati daya mendadak / proteksi thermal

### Requirement: Rekomendasi Solusi Berbahasa Indonesia
Sistem SHALL menyediakan penjelasan analisis dan rekomendasi langkah perbaikan teknis dalam bahasa Indonesia berdasarkan klasifikasi kode BugCheck dan modul driver yang teridentifikasi.

#### Scenario: Crash disebabkan driver GPU
- **WHEN** kode BugCheck menunjukkan VIDEO_TDR_FAILURE (0x00000116) dengan modul driver nvlddmkm.sys
- **THEN** sistem menampilkan kesimpulan masalah grafis dan rekomendasi perbaikan berupa pengujian thermal GPU, pembersihan driver via DDU, dan pemeriksaan daya VRM

### Requirement: Simulasi Crash Sistem Aman (Edisi Teknisi)
Sistem SHALL menyediakan pemicu simulasi crash sistem (Crash Test) khusus pada edisi Teknisi yang meminta dialog konfirmasi sebelum eksekusi guna mencegah crash yang tidak disengaja dan memverifikasi kemampuan pencatatan dump.

#### Scenario: Eksekusi simulasi crash terkonfirmasi
- **WHEN** teknisi menekan tombol "Simulasi BSOD (Crash Test)" dan mengonfirmasi peringatan pada dialog
- **THEN** sistem memicu bugcheck sistem operasi atau pengujian crash terkontrol

#### Scenario: Pembatalan simulasi crash
- **WHEN** pengguna membatalkan dialog peringatan simulasi BSOD
- **THEN** sistem tidak memicu crash dan kembali ke tampilan normal

### Requirement: Integrasi Tab Navigasi Crash Analyzer
Sistem SHALL mengintegrasikan antarmuka Crash Analyzer sebagai Tab mandiri ke-11 pada sidebar navigasi aplikasi FixNow.

#### Scenario: Navigasi ke tab Crash Analyzer
- **WHEN** pengguna mengklik tombol "Crash Analyzer" pada sidebar navigasi
- **THEN** aplikasi menampilkan tampilan antarmuka Crash Analyzer dengan seluruh kontrol diagnostik dan riwayat crash

### Requirement: Pembacaan Hasil Windows Memory Diagnostic dari Event Log
Sistem SHALL membaca Windows System Event Log untuk provider `Microsoft-Windows-MemoryDiagnostics-Results` guna mengambil status pengujian RAM fisik terakhir beserta waktu eksekusi dan ringkasan hasilnya.

#### Scenario: Hasil tes memori tercatat lolos tanpa error
- **WHEN** pengguna memindai crash atau menyegarkan status di tab Crash Analyzer dan Event Log memiliki entri `MemoryDiagnostics-Results` tanpa temuan error
- **THEN** sistem menampilkan status hasil uji RAM terakhir sebagai lolos (*No errors detected*) lengkap dengan stempel waktu pengujian

#### Scenario: Hasil tes memori mendeteksi kerusakan hardware
- **WHEN** Event Log `MemoryDiagnostics-Results` mencatat ditemukannya kesalahan perangkat keras memori
- **THEN** sistem menampilkan peringatan kritis bahwa modul RAM fisik terindikasi bermasalah lengkap dengan waktu pengujian dan saran penggantian/isolasi keping RAM

#### Scenario: Belum ada riwayat Windows Memory Diagnostic
- **WHEN** Event Log tidak memiliki entri `MemoryDiagnostics-Results`
- **THEN** sistem menampilkan status bahwa Windows Memory Diagnostic belum pernah dijalankan atau riwayatnya tidak tersedia

### Requirement: Peluncuran Windows Memory Diagnostic (mdsched.exe) Terkonfirmasi
Sistem SHALL menyediakan aksi untuk meluncurkan utilitas bawaan Windows `mdsched.exe` dengan dialog konfirmasi yang menjelaskan bahwa pengujian berjalan pada mode restart berikutnya sebelum proses eksekusi dimulai.

#### Scenario: Teknisi mengonfirmasi peluncuran mdsched.exe
- **WHEN** pengguna menekan tombol peluncuran Uji RAM (`mdsched.exe`) dan menyetujui dialog konfirmasi
- **THEN** sistem menjalankan `mdsched.exe` agar pengguna dapat memilih jadwal restart dan memindai RAM fisik di luar sistem operasi

#### Scenario: Teknisi membatalkan peluncuran mdsched.exe
- **WHEN** pengguna menekan tombol batal pada dialog konfirmasi peluncuran `mdsched.exe`
- **THEN** sistem tidak mengeksekusi `mdsched.exe` dan tetap berada pada tampilan normal

### Requirement: Kontekstualisasi Uji RAM untuk BugCheck Terkait Memori
Sistem SHALL menyoroti status `MemoryDiagnostics-Results` dan aksi peluncuran `mdsched.exe` pada panel detail rekomendasi ketika insiden crash yang dipilih memiliki indikasi penyebab terkait RAM atau manajemen memori.

#### Scenario: Insiden crash mengarah ke RAM atau memori
- **WHEN** pengguna memilih insiden crash dengan kategori RAM/memori (seperti `MEMORY_MANAGEMENT` atau `PAGE_FAULT_IN_NONPAGED_AREA`)
- **THEN** panel rekomendasi menampilkan hasil `MemoryDiagnostics-Results` terkini serta ajakan langsung untuk menjalankan Windows Memory Diagnostic (`mdsched.exe`) apabila belum diuji setelah crash terjadi
