# Proposal: Bukti Visual Screenshot Otomatis Keyboard Tester pada Laporan PDF

## Why

Pada pengujian keyboard laptop di lapangan, tuts yang mati atau rusak secara elektrik/jalur putus tidak mengirimkan sinyal key-event sama sekali ke sistem operasi. Akibatnya, tombol rusak tersebut tidak dapat dibedakan secara otomatis dari tombol yang belum ditekan oleh teknisi, dan pada laporan PDF sebelumnya hanya tertulis jumlah tuts yang berhasil ditekan (misal "73 Tombol Berfungsi Normal") tanpa memperlihatkan tuts mana saja yang tidak merespons. 

Teknisi dan pelanggan membutuhkan bukti visual fisik langsung dalam laporan PDF resmi FIXNOW.id yang memperlihatkan denah keyboard hasil pengujian: tombol yang aktif menyala hijau (normal) dan tombol yang tidak menyala/gelap (mati/rusak fisik). Pengambilan bukti visual ini harus berjalan 100% otomatis saat dialog/pencetakan laporan dipanggil tanpa memerlukan langkah manual teknisi dan hanya mencakup area widget Keyboard Tester.

## What Changes

- **Otomatisasi Tangkapan Layar Widget Keyboard**: Menambahkan mekanisme penangkapan visual (`widget.grab()`) langsung pada container Keyboard & Trackpad Tester (`tab_keyboard`) saat dialog ekspor laporan dipanggil atau data laporan diagregasikan.
- **Konversi & Penyematan In-Memory Image (Base64)**: Mengonversi `QPixmap` tangkapan layar keyboard menjadi Base64 PNG data URI tanpa menyimpan file sampah sementara ke disk.
- **Integrasi Template HTML Laporan PDF**: Menyematkan gambar screenshot keyboard di bawah ringkasan status Keyboard pada tabel 2-kolom laporan PDF dengan styling rapi, border halus, dan legenda/keterangan yang jelas (*"Tuts hijau = aktif normal, Tuts gelap = tidak merespons/mati fisik"*).
- **Penyesuaian Keterangan Diagnosa Keyboard**: Menampilkan catatan eksplisit pada laporan jika terdapat tombol yang tidak merespons/rusak berdasarkan hasil pengujian visual.

## Capabilities

### Modified Capabilities
- `diagnostic-report-pdf`: Memperbarui requirement "Bukti Visual Matriks Keyboard Rusak" agar menggunakan tangkapan layar visual otomatis dari widget Keyboard Tester (`widget.grab()`) yang disematkan langsung dalam dokumen PDF, menjelaskan status tombol hijau vs gelap.

## Impact

- `main.py`: `KeyboardTesterTab` mengekspos method pengambil screenshot visual (`capture_keyboard_pixmap()`), dan `DiagnosticReportExportDialog` atau agregator laporan mengumpulkan data gambar tersebut.
- `report_generator.py`: Fungsi `generate_report_html()` dan `export_report_pdf()` menerima parameter data Base64 tangkapan layar keyboard dan merendernya dalam template HTML PDF.
- `test_report_export_suite.py`: Penambahan unit/integration test untuk memverifikasi penyematan screenshot keyboard dalam payload laporan dan hasil HTML/PDF.
