# Spec Delta: diagnostic-report-pdf

## MODIFIED Requirements

### Requirement: Bukti Visual Matriks Keyboard Rusak
Sistem SHALL secara otomatis menangkap gambar visual (screenshot snapshot) dari widget Keyboard & Touchpad Tester saat pencetakan atau pembuatan laporan PDF dijalankan, dan menyematkan gambar tersebut sebagai bukti fisik langsung pada dokumen PDF di bawah keterangan Keyboard, dengan keterangan tuts aktif normal (hijau) dan tuts yang tidak merespons/mati fisik (gelap).

#### Scenario: Ditemukan tombol keyboard yang tidak berfungsi
- **WHEN** teknisi melakukan pengujian keyboard dan mencetak laporan PDF
- **THEN** sistem secara otomatis mengambil tangkapan layar widget Keyboard Tester tanpa tombol tambahan, dan menyematkannya ke dalam dokumen PDF dengan keterangan bahwa tuts berwarna hijau bekerja normal serta tuts yang tetap gelap tidak merespons atau mati fisik.

#### Scenario: Pengujian keyboard tanpa tombol rusak
- **WHEN** seluruh tuts yang diuji merespons dengan normal
- **THEN** dokumen PDF tetap menyertakan tangkapan layar visual keyboard yang memperlihatkan seluruh tuts telah berwarna hijau aktif sebagai bukti fisik kelayakan perangkat.
