# thermal-protection Specification

## Purpose

Mencegah uji berbeban penuh merusak atau mematikan laptop dengan menghentikan uji secara otomatis ketika suhu CPU atau GPU tetap kritis, tanpa menggugurkan uji pada perangkat sehat yang sesaat menyentuh suhu tinggi.

## Requirements

### Requirement: Jendela Suhu Kritis 95°C
Sistem SHALL, saat uji berbeban penuh (benchmark atau stress test bebas, CPU atau GPU) membaca suhu die ≥ 95°C, membuka jendela 4 detik dan tidak menghentikan uji seketika.

#### Scenario: Suhu sesaat menyentuh 95°C lalu turun
- **WHEN** suhu mencapai 95°C lalu kembali di bawah 95°C pada detik mana pun dalam 4 detik
- **THEN** uji berlanjut dan jendela dibatalkan.

### Requirement: Penghentian Bila Suhu Tidak Turun
Sistem SHALL menghentikan uji ketika 4 detik berlalu sejak suhu menembus 95°C dan suhu representatif (median tiga pembacaan terakhir) tidak lebih rendah dari suhu awal jendela, sehingga derau sensor sekitar ±1°C tidak membatalkan uji tetapi suhu mendatar atau naik menghentikannya.

#### Scenario: Suhu mendatar di atas 95°C
- **WHEN** suhu tetap 96°C selama 4 detik
- **THEN** uji dihentikan, banner proteksi darurat ditampilkan, dan hasil ditandai "dihentikan karena suhu" beserta detik penghentian.

#### Scenario: Fluktuasi kecil tidak membatalkan
- **WHEN** suhu bergerak naik-turun dalam ±1°C selama jendela dan median pembacaan terakhir akhirnya lebih rendah dari suhu awal jendela
- **THEN** uji berlanjut.

### Requirement: Batas Mutlak 100°C
Sistem SHALL menghentikan uji seketika, tanpa jendela 4 detik, bila suhu die valid mencapai 100°C atau lebih.

#### Scenario: Suhu melonjak ke 100°C
- **WHEN** suhu die terbaca 100°C
- **THEN** uji dihentikan seketika dan hasil ditandai "dihentikan karena suhu".

### Requirement: Aturan Sama untuk CPU dan GPU
Sistem SHALL memakai ambang dan jendela yang sama (95°C, 4 detik) untuk CPU dan GPU, menggantikan henti seketika di 95°C (CPU) dan 92°C (GPU), dan berlaku untuk benchmark maupun stress test bebas.

#### Scenario: GPU mencapai 93°C
- **WHEN** suhu GPU 93°C selama stress test bebas
- **THEN** uji tidak dihentikan karena belum mencapai 95°C.

### Requirement: Proteksi Hanya dengan Suhu Die Valid
Sistem SHALL menerapkan proteksi ini hanya pada suhu die yang valid dan SHALL tidak memakai suhu ambient sebagai dasar penghentian.

#### Scenario: Hanya sensor ambient
- **WHEN** suhu yang terbaca berasal dari sensor ambient
- **THEN** proteksi tidak diterapkan, dan perilaku benchmark mengikuti persyaratan "Benchmark Tanpa Sensor Suhu Die".
