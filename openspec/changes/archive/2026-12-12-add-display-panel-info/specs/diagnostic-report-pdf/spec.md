# Spec Delta: diagnostic-report-pdf

## MODIFIED Requirements

### Requirement: Identitas Perangkat Tanpa Data Pribadi
Sistem SHALL mencantumkan identitas perangkat yang diuji hanya berupa merek, seri/model, nomor seri (S/N), prosesor, RAM terpasang, storage utama, sistem operasi, serta tipe display dan kode panel LCD aktif, dan TIDAK mencantumkan data pribadi pelanggan.

#### Scenario: Identitas spesifikasi laptop ditampilkan
- **WHEN** dokumen PDF digenerate
- **THEN** tabel spesifikasi menampilkan Merek, Model, S/N, CPU, RAM, Storage, OS, dan ringkasan Layar / Panel LCD secara rapi dalam card bersudut lengkung khas modern UI.

## ADDED Requirements

### Requirement: Informasi Tipe Display dan Kode Panel di Laporan PDF
Sistem SHALL menampilkan ringkasan tipe display (ukuran fisik, resolusi native beserta refresh rate, dan tipe koneksi) beserta PNP ID dan model atau part number EDID panel utama pada laporan PDF, atau fallback informatif bila data EDID tidak tersedia.

#### Scenario: Laporan PDF memuat informasi panel LCD aktif
- **WHEN** laporan PDF diekspor pada laptop dengan data EDID panel aktif terbaca
- **THEN** dokumen PDF mencantumkan ukuran, resolusi native, serta PNP ID dan model/part EDID panel utama (misalnya `14.0" 1920x1200 @ 60Hz • LEN9125 / LEN140WUXGA`) tanpa menyertakan nomor seri monitor eksternal maupun data pribadi

#### Scenario: Laporan PDF diekspor saat EDID tidak tersedia
- **WHEN** laporan PDF diekspor pada perangkat atau lingkungan uji yang tidak menyediakan data EDID
- **THEN** dokumen PDF tetap terbit tanpa error dengan menampilkan resolusi aktif atau keterangan fallback yang aman pada bagian layar
