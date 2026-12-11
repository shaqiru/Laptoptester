# Spec Delta

## ADDED Requirements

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
