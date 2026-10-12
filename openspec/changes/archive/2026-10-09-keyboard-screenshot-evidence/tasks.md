# Tasks

## 1. Widget Capture & In-Memory Encoding

- [x] 1.1 Implementasikan method `capture_keyboard_base64()` pada `KeyboardTesterTab` di `main.py` menggunakan `widget.grab()`, `QBuffer`, dan Base64 encoding. Verifikasi method mengembalikan data URI Base64 PNG yang valid tanpa menulis file sementara ke disk.
- [x] 1.2 Integrasikan pengambilan snapshot keyboard otomatis ke dalam `_aggregate_live_diagnostics()` di `report_generator.py`. Verifikasi kunci `keyboard_screenshot_b64` terisi secara otomatis dari instance `tab_keyboard`.

## 2. Report HTML & PDF Layout Integration

- [x] 2.1 Perbarui template `generate_report_html()` di `report_generator.py` untuk menyematkan gambar visual keyboard denah tuts dengan styling Fluent/Apple HIG dan legenda status (🟢 Hijau = Normal | ⚫ Gelap = Tidak Merespons/Mati Fisik). Verifikasi output HTML menyematkan tag `<img>` Base64 secara responsif di dalam lembar A4.
- [x] 2.2 Sesuaikan teks ringkasan pemeriksaan Keyboard pada tabel agar merujuk ke bukti visual gambar tuts jika terdapat tuts yang tidak merespons atau belum aktif. Verifikasi tampilan teks selaras dengan visual.

## 3. Testing & Verification

- [x] 3.1 Perbarui dan jalankan `test_report_export_suite.py` untuk memastikan pembuatan laporan dengan payload tangkapan layar keyboard berjalan lancar dan dokumen PDF ter-render dengan sukses.
- [x] 3.2 Lakukan verifikasi CLI OpenSpec (`openspec validate`) untuk memastikan seluruh artefak spesifikasi dan relasi terverifikasi 100%.
