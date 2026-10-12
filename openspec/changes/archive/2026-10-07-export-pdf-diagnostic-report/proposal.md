# Proposal: Export PDF Diagnostic Report (Laporan Laptop)

## Why

Teknisi di FIXNOW.id Bandung membutuhkan sarana formal, transparan, dan terpercaya untuk memberikan bukti hasil pemeriksaan kondisi laptop ke customer. Sebelumnya hasil uji hardware hanya terlihat di layar aplikasi per masing-masing tab dan belum memiliki mekanisme ekspor laporan cetak/digital resmi berstandar A4 PDF. Fitur ini memungkinkan teknisi menghasilkan laporan fisik/digital ringkas dengan logo maskot FIXNOW.id, waktu pembuatan hingga menit (WIB) untuk tracking *before & after service*, identitas perangkat, serta rincian temuan hardware (otomatis dari sistem dan verifikasi manual teknisi) yang disajikan dalam format 2 kolom super simpel (Komponen dan Keterangan).

## What Changes

- Menambahkan engine generator dokumen PDF resmi "LAPORAN LAPTOP" berbasis `PyQt6.QtPrintSupport.QPrinter` dan `QTextDocument` berstandar ukuran A4.
- Menyematkan logo resmi maskot kucing bulat berplang `FixNow.id` pada header laporan, dilengkapi tanggal dan jam pengujian presisi (WIB).
- Menghilangkan data pribadi pelanggan, nomor audit, inspektor QC, dan tanda tangan manual; laporan difokuskan secara murni dan objektif pada merek, seri/model, S/N, dan spesifikasi inti perangkat (CPU, RAM, Storage, OS).
- Menghadirkan tabel hasil audit 2 kolom yang ringkas:
  - Kolom 1: Nama Komponen (Suhu CPU & Thermal, SSD Storage, Baterai, Keyboard & Trackpad, LCD, Speaker, Webcam & Mic, Kestabilan Sistem).
  - Kolom 2: Keterangan kondisi nyata (misal: Overheat & Penurunan Performa Throttling 42%, Bad Sector SSD, Baterai Drop, 6 Tuts Mati, dsb.).
- Menampilkan lampiran bukti visual tangkapan layar keyboard (Dark Mode matrix scanner) yang menyorot tombol rusak warna merah ketika terdeteksi masalah keyboard.
- Melengkapi deteksi otomatis jalur kelistrikan, device manager error code (WMI / PnP Entity), dan status driver untuk modul Audio Speaker, Mikrofon, Webcam (deteksi Code 45 jika kabel fleksibel engsel putus), dan Controller lainnya.
- Menyediakan tombol akses cepat "📄 Cetak Laporan Laptop (PDF)" pada Header Bar aplikasi (`TopSystemInfoBar`) serta pada tab `AboutLaptopTab`.

## Capabilities

### New Capabilities
- `diagnostic-report-pdf`: Fitur pengumpulan data status hardware laptop (otomatis dan interaktif) serta generator dokumen cetak resmi PDF berlogo FIXNOW.id dengan layout 2-kolom ringkas dan bukti visual.

### Modified Capabilities
<!-- Tidak ada capability eksisting yang requirement-nya berubah -->

## Impact

- **UI / Frontend**: Penambahan tombol aksi di `TopSystemInfoBar` dan `AboutLaptopTab`, serta dialog form konfirmasi ekspor laporan (opsional catatan teknisi).
- **Backend / Engine**: Modul baru `report_generator.py` untuk mengagregasi data dari seluruh tab/sensor serta merender dokumen PDF A4 beresolusi tinggi.
- **Aset**: File gambar maskot kucing `fixnow_cat_final.png` diintegrasikan ke aset runtime aplikasi.
- **Dependencies**: Menggunakan modul bawaan PyQt6 (`QtPrintSupport`, `QtGui`) dan `wmi`, tanpa menambah dependency eksternal berat seperti ReportLab.
