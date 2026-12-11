# Spec Delta

## ADDED Requirements

### Requirement: Baris Driver dan Perangkat
Sistem SHALL mencetak baris "Driver & Perangkat" di tabel pengujian yang berisi jumlah perangkat yang diperiksa dan daftar perangkat bermasalah (nama dan kode error, paling banyak lima, sisanya diringkas sebagai jumlah).

#### Scenario: Ada perangkat bermasalah
- **WHEN** PDF diekspor dan tiga perangkat melaporkan kode error
- **THEN** baris Driver & Perangkat berstatus bahaya dan memuat ketiga perangkat beserta kodenya

#### Scenario: Semua perangkat normal
- **WHEN** PDF diekspor dan tidak ada perangkat yang melaporkan kode error
- **THEN** baris Driver & Perangkat berstatus sukses dengan jumlah perangkat yang diperiksa

#### Scenario: Pemindaian belum selesai
- **WHEN** PDF diekspor sebelum pemindaian perangkat pertama selesai
- **THEN** baris Driver & Perangkat berisi "Belum diuji" dan bukan status sukses

### Requirement: Baris Jaringan
Sistem SHALL mencetak baris "Jaringan" yang berisi status adapter Wi-Fi, Ethernet, dan Bluetooth, serta hasil uji koneksi terakhir (latensi, paket hilang, kesimpulan) bila uji sudah dijalankan.

#### Scenario: Uji koneksi belum dijalankan
- **WHEN** PDF diekspor tanpa uji koneksi pada sesi ini
- **THEN** baris Jaringan memuat status adapter dan menulis hasil uji koneksi sebagai "Belum diuji"

#### Scenario: Uji koneksi menemukan masalah
- **WHEN** uji koneksi terakhir menyimpulkan router tidak tersambung ke internet
- **THEN** baris Jaringan berstatus peringatan dan memuat kesimpulan tersebut

### Requirement: Baris Port dan Konektor
Sistem SHALL mencetak baris "Port & Konektor" yang berisi jumlah port Lulus, Gagal, dan Dilewati beserta label setiap port yang Gagal, atau "Belum diuji" bila sesi uji port belum dijalankan.

#### Scenario: Sesi uji port dengan port gagal
- **WHEN** PDF diekspor setelah sesi uji port dengan satu port Gagal
- **THEN** baris Port & Konektor berstatus bahaya dan menyebut label port yang gagal

#### Scenario: Uji port belum dijalankan
- **WHEN** PDF diekspor tanpa sesi uji port
- **THEN** baris Port & Konektor berisi "Belum diuji" dan tidak ada status sukses
