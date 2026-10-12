# Spec Delta

## MODIFIED Requirements

### Requirement: Uji Performa Kecepatan Sekuensial yang Aman
Sistem SHALL menyediakan pengujian benchmark Sequential Read/Write dan Random 4K Read/Write yang berjalan secara manual berbasis durasi waktu berkelanjutan (sustained 10 detik per sub-test) dengan pembaruan telemetri kecepatan secara live ke antarmuka pengguna menggunakan file sementara pada filesystem partisi aktif.

#### Scenario: Eksekusi benchmark sekuensial dan random 4K sustained
- **WHEN** pengguna mengklik tombol "All" atau tombol uji sub-test pada modul benchmark storage
- **THEN** sistem mengeksekusi I/O unbuffered secara kontinu selama 10 detik penuh per sub-test, memancarkan pembaruan throughput live tiap 250-500 ms ke tabel hasil, mengunci nilai kecepatan puncak/stabil di akhir jendela waktu, lalu menghapus file sementara secara aman

#### Scenario: Pembatalan uji performa
- **WHEN** pengguna mengklik tombol Stop, berpindah tab, atau menutup aplikasi di tengah pengujian
- **THEN** sistem segera membatalkan thread worker I/O, menghentikan loop waktu, dan membersihkan seluruh file sementara serta buffer memori secara tuntas
