# Spec Delta

## ADDED Requirements

### Requirement: Baris Jaringan
Sistem SHALL mencetak baris "Jaringan" yang berisi status adapter Wi-Fi, Ethernet, dan Bluetooth, serta hasil uji koneksi terakhir (latensi, paket hilang, kesimpulan) bila uji sudah dijalankan.

#### Scenario: Uji koneksi belum dijalankan
- **WHEN** PDF diekspor tanpa uji koneksi pada sesi ini
- **THEN** baris Jaringan memuat status adapter dan menulis hasil uji koneksi sebagai "Belum diuji"

#### Scenario: Uji koneksi menemukan masalah
- **WHEN** uji koneksi terakhir menyimpulkan router tidak tersambung ke internet
- **THEN** baris Jaringan berstatus peringatan dan memuat kesimpulan tersebut
