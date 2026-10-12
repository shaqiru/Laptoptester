# Tasks: Export PDF Diagnostic Report (Laporan Laptop)

## 1. Modul Inti Generator Laporan & Deteksi Jalur Driver

- [x] 1.1 Buat modul `report_generator.py` yang mengagregasikan spesifikasi perangkat keras (Brand, Model, S/N, CPU, RAM, SSD, OS) dan verifikasi fungsionalitasnya berjalan tanpa error.
- [x] 1.2 Implementasikan fungsi pemindaian status driver dan koneksi hardware via WMI/PnP (`Win32_SoundDevice`, `Win32_PnPEntity`) untuk deteksi otomatis speaker, mic, dan webcam (termasuk deteksi Code 45 jika kabel fleksibel terputus).
- [x] 1.3 Pastikan aset logo kucing `fixnow_cat_final.png` terdaftar dan dapat diakses dengan aman melalui helper `resource_path()`.

## 2. Formatting Dokumen PDF & Rendering A4

- [x] 2.1 Implementasikan fungsi rendering HTML/CSS format A4 yang menyusun Header (Logo Kucing FixNow.id, Judul "LAPORAN LAPTOP", Timestamp presisi jam:menit WIB), Callout Status Ringkasan, dan Card Spesifikasi Perangkat.
- [x] 2.2 Buat template tabel pengujian 2-kolom ringkas (Komponen dan Keterangan) dengan deskripsi tegas untuk kondisi overheat & throttling CPU, kesehatan SSD, baterai, speaker, LCD, dan webcam.
- [x] 2.3 Implementasikan generator bukti visual matriks keyboard (Dark Mode map) yang menyorot tuts-tuts yang mati dengan warna merah jika terdeteksi masalah keyboard.
- [x] 2.4 Integrasikan engine cetak PDF berbasis `PyQt6.QtPrintSupport.QPrinter` dan `QTextDocument` dengan margin 8-10mm, dan verifikasi dokumen PDF dapat digenerate serta otomatis terbuka di PDF viewer sistem.

## 3. Integrasi UI & Tombol Aksi di Aplikasi

- [x] 3.1 Tambahkan tombol "📄 Cetak Laporan Laptop (PDF)" dengan aksen warna Ocean Blue pada Header Bar aplikasi (`TopSystemInfoBar` di `main.py`).
- [x] 3.2 Tambahkan card dan tombol cetak laporan serupa di dalam tab `AboutLaptopTab` (`about_laptop_feature.py`).
- [x] 3.3 Buat dialog konfirmasi ekspor yang menampilkan ringkasan status hardware dan input catatan teknisi opsional sebelum mengekspor PDF.
- [x] 3.4 Jalankan pengujian menyeluruh (integration test) untuk memverifikasi alur lengkap mulai dari penekanan tombol di UI hingga PDF terbuka sempurna dengan logo kucing dan format 2-kolom ringkas.
