# Technical Design: Export PDF Diagnostic Report (Laporan Laptop)

## Context

Aplikasi Laptop Hardware Tester dibangun menggunakan Python dan PyQt6 untuk Windows. Terdapat 12 tab diagnostik (`KeyboardTesterTab`, `SpeakerTesterTab`, `LCDTesterTab`, `WebcamTesterTab`, `MicrophoneTesterTab`, `BatteryHealthTab`, `ThermalCpuStressTab`, `GpuStressTesterTab`, `StorageDiagnosticTab`, `EnduranceTestTab`, `CrashAnalyzerTab`, `AboutLaptopTab`).

Sebelumnya, tidak ada modul agregasi data lintas tab yang dapat menghasilkan laporan cetak A4. Lihat `proposal.md` dan `specs/diagnostic-report-pdf/spec.md` untuk motivasi dan kontrak spesifikasi fungsional.

## Goals / Non-Goals

**Goals:**
- Membuat modul `report_generator.py` yang mengagregasikan status diagnostik dari seluruh tab hardware secara non-blocking.
- Merender dokumen A4 PDF menggunakan native `QPrinter(HighResolution)` dan `QTextDocument` dengan styling iOS HIG / Modern Fluent.
- Menghasilkan timestamp presisi `DD Mmm YYYY • HH:MM WIB` untuk pelacakan perbandingan sebelum dan sesudah pengerjaan (before/after service).
- Mengintegrasikan logo maskot kucing bulat berplang `FixNow.id` ke dalam dokumen PDF.
- Menampilkan tabel 2-kolom ringkas (Komponen dan Keterangan) dengan deskripsi tegas (misal: "Overheat & Penurunan Performa Throttling 42%").
- Menyematkan bukti visual diagram tuts keyboard rusak jika terjadi kegagalan input tuts.
- Menyediakan fungsi pemindaian otomatis status PnP/WMI untuk driver audio, mikrofon, kamera (Code 45 jika fleksibel terputus), dan modul wireless.
- Menambahkan tombol ekspor di `TopSystemInfoBar` dan `AboutLaptopTab`.

**Non-Goals:**
- Menggunakan library pihak ketiga eksternal seperti ReportLab, WeasyPrint, atau Node.js / Puppeteer (menjaga aplikasi tetap ringan dan mudah di-compile ke `.exe`).
- Menyimpan database riwayat laporan ke cloud server (semua laporan murni disimpan lokal di folder pengguna sebagai file PDF).
- Meminta input identitas pribadi customer (Nama, No HP) atau tanda tangan persetujuan.

## Decisions

### 1. Engine Rendering: PyQt6 Native `QPrinter` + `QTextDocument`
- **Pilihan**: Menggunakan `PyQt6.QtPrintSupport.QPrinter` dan `PyQt6.QtGui.QTextDocument(html)`.
- **Alasan**: Sudah tersedia bawaan di PyQt6, tidak menambah dependensi ukuran binary PyInstaller, menghasilkan teks berbasis vektor yang tajam pada printer 300/600 DPI, dan mendukung styling CSS/HTML secara fleksibel.
- **Alternatif yang ditolak**: 
  - *ReportLab*: Memerlukan dependensi pip baru dan syntax canvas imperatif yang kaku.
  - *Weasyprint / wkhtmltopdf*: Berat, membutuhkan runtime GTK/WebKit terpisah di Windows.

### 2. Format Tabel: 2 Kolom Ringkas (Komponen | Keterangan)
- **Pilihan**: Mengeliminasi kolom status terpisah dan baris pengelompokan (Kelompok A/B), menggantinya dengan 2 kolom: Komponen di kiri dan Keterangan hasil pemeriksaan di kanan.
- **Alasan**: Mencegah repetisi visual (badge merah berulang), langsung menyampaikan inti masalah ke pengguna/teknisi dalam 1 detik (*Norman's Gulf of Evaluation*), serta hemat ruang vertikal sehingga seluruh laporan muat dalam 1 halaman A4.

### 3. Maskot Branding: Circular Cat Mascot dengan Plang `FixNow.id`
- **Pilihan**: Menggunakan aset gambar lingkaran `fixnow_cat_final.png` di mana kucing memegang plang `FixNow.id`. Teks "LAPORAN LAPTOP" ditempatkan di header tanpa mengulang kata "FixNow.id" di luar logo.
- **Alasan**: Memenuhi identitas visual resmi yang ramah, profesional, dan unik untuk FIXNOW.id Bandung.

### 4. Pindai Otomatis Driver & Jalur Hardware (WMI & PnP)
- **Pilihan**: Menggunakan WMI query `Win32_SoundDevice` dan `Win32_PnPEntity` untuk mengecek `ConfigManagerErrorCode`.
- **Alasan**: Jika kabel webcam putus atau kendor di engsel laptop, Windows otomatis melaporkan error `Code 45` (Device Disconnected), atau `Code 28` jika driver hilang. Ini memungkinkan aplikasi mendeteksi masalah jalur kelistrikan/driver secara 100% otomatis tanpa perlu tebakan teknisi.

## Risks / Trade-offs

- **[Risk] Ukuran konten melebihi 1 halaman A4 jika teks rekomendasi atau keyboard map terlalu besar**:
  - *Mitigasi*: Optimasi padding, ukuran font 8.5-8.8pt, dan margin halaman 8-10mm sehingga seluruh dokumen terjamin pas dalam 1 lembar A4 standar.
- **[Risk] Path gambar logo hilang saat aplikasi di-bundle menjadi PyInstaller single exe**:
  - *Mitigasi*: Menggunakan helper `resource_path("fixnow_cat_final.png")` yang otomatis mengenali direktori sementara `sys._MEIPASS` saat di-pack ke `.exe`.
