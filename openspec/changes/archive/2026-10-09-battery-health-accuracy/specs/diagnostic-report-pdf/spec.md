# Spec Delta: diagnostic-report-pdf

## MODIFIED Requirements

### Requirement: Tabel Pengujian Dua Kolom Ringkas
Sistem SHALL menampilkan tabel hasil diagnosa hardware laptop dalam 2 kolom bersih: Kolom Komponen dan Kolom Keterangan, tanpa kolom status terpisah dan tanpa pengelompokan kategori yang rumit, menyajikan data presisi untuk seluruh komponen termasuk kecepatan transfer storage serta kesehatan riil dan siklus baterai.

#### Scenario: Tampilan ringkas hasil pengujian
- **WHEN** hasil pemeriksaan komponen (Suhu/Thermal, Storage SSD beserta kecepatan Baca & Tulis, Baterai, Keyboard, LCD, Speaker, Webcam/Mic, Kestabilan OS) ditampilkan di PDF
- **THEN** tabel menyajikan nama Komponen di kolom kiri dan Keterangan temuan inti termasuk metrik kecepatan transfer storage (Read/Write MB/s) di kolom kanan.

#### Scenario: Pelaporan kondisi kesehatan dan siklus baterai akurat
- **WHEN** diagnosa baterai laptop internal diagregasi dan dicetak ke PDF
- **THEN** baris Baterai Internal menyajikan persentase kesehatan riil (Health %), kapasitas perbandingan (Full Charge / Design mWh), tingkat degradasi (Wear Level %), dan jumlah siklus pengisian (Cycle Count) yang bersumber dari pembacaan WMI aktual laptop tanpa menampilkan nilai default 100% atau 0 siklus jika baterai mengalami penurunan fungsi.
