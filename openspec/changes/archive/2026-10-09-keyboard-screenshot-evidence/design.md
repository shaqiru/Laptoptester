# Design: Bukti Visual Screenshot Otomatis Keyboard Tester

## Context

Lihat `proposal.md` untuk latar belakang masalah tuts mati fisik yang tidak mengirim sinyal key-event ke sistem operasi.
Saat ini, `main.py` mengelola antarmuka pengujian tuts di dalam `KeyboardTesterTab`. Ketika tombol cetak laporan ditekan, `DiagnosticReportExportDialog` di `report_generator.py` memanggil `_aggregate_live_diagnostics(self.parent_window)` untuk mengumpulkan data status semua komponen hardware laptop.

## Goals / Non-Goals

**Goals:**
- Mengambil tangkapan visual (`QPixmap`) khusus pada container widget Keyboard Tester secara otomatis saat proses pembuatan laporan PDF dipicu.
- Mengonversi `QPixmap` secara in-memory menjadi format Base64 PNG data URI (`data:image/png;base64,...`) tanpa menulis file sampah ke penyimpanan fisik.
- Menyematkan gambar denah keyboard hasil pengujian secara responsif di dalam laporan PDF A4 pada baris pengujian Keyboard.
- Memberikan teks legenda dan status temuan yang jelas: tombol hijau = normal, tombol gelap/belum ditekan = tidak merespons/mati fisik.
- Menjaga penanganan fallback yang aman jika antarmuka keyboard tidak tersedia.

**Non-Goals:**
- Mengambil screenshot seluruh layar komputer/desktop OS.
- Menambahkan tombol manual capture yang membebani alur kerja teknisi.
- Mengubah arsitektur listener keyboard yang sudah stabil.

## Decisions

### 1. Titik Pengambilan Snapshot Otomatis via `widget.grab()`
- **Pilihan**: Memanggil `capture_keyboard_pixmap()` langsung saat `_aggregate_live_diagnostics()` dijalankan dari `DiagnosticReportExportDialog` atau `MainWindow`.
- **Rasional**: Zero-friction untuk teknisi. Saat teknisi selesai menekan tuts dan menekan "Cetak Laporan (PDF)", snapshot denah keyboard langsung tertangkap dengan kondisi warna tuts terkini.
- **Alternatif yang Dipertimbangkan**: Tombol "Ambil Bukti Screenshot" manual di tab keyboard (Ditolak: menambah langkah kerja teknisi).

### 2. In-Memory Base64 Data URI untuk Penyematan Gambar
- **Pilihan**: Mengonversi `QPixmap` menggunakan `QByteArray` dan `QBuffer` format `PNG`, lalu di-encode menjadi string Base64 `data:image/png;base64,<payload>`.
- **Rasional**: Menghindari file cache I/O, aman terhadap izin folder sementara Windows, dan langsung tersemat secara mandiri (*self-contained*) di dalam template HTML untuk dicetak ke PDF oleh `QTextDocument` / `QPageLayout`.
- **Alternatif yang Dipertimbangkan**: Menyimpan ke folder `temp/keyboard_snap.png` (Ditolak: rentan file locking, permission issue, dan meninggalkan file sampah).

### 3. Integrasi Layout HTML Laporan PDF
- **Pilihan**: Menempatkan elemen `<img>` berbingkai halus (`max-width: 100%`, border abu-abu tipis, border-radius 6px) tepat di bawah keterangan tuts pada baris Keyboard di tabel 2-kolom laporan, dilengkapi legenda singkat (*"🟢 Hijau = Responsif Normal | ⚫ Gelap = Tidak Merespons / Mati Fisik"*).
- **Rasional**: Tetap selaras dengan standar estetika Fluent Light dan Apple HIG yang bersih, menjaga dokumen PDF tetap pas dalam lembar A4 tanpa elemen yang meluber.

## Risks / Trade-offs

- **[Ukuran Dokumen PDF membesar karena Base64]** → *Mitigasi*: Resolusi snapshot keyboard dikompresi ke format PNG dengan ukuran proporsional (lebar max ~550px), menjaga ukuran PDF tetap sangat ringan (< 500 KB) dan cepat digenerate (< 100ms).
- **[Widget Keyboard belum ter-render sempurna jika belum diklik]** → *Mitigasi*: `widget.grab()` di Qt mampu merender pohon widget beserta stylesheet-nya meskipun tidak sedang aktif di foreground tab. Jika snapshot gagal atau bernilai null, template HTML secara anggun menyembunyikan kontainer gambar tanpa memicu crash.
