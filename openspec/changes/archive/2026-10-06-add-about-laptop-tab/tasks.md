# Tasks

## 1. Hardware Inspection Core Engine (`about_laptop_feature.py`)

- [x] 1.1 Implementasikan `LaptopSpecCollector` Tier 1 fast-path (Windows Registry & psutil) untuk membaca Merk, Seri, CPU, dan RAM dasar, serta verifikasi pengembalian data berjalan di bawah 10ms.
- [x] 1.2 Implementasikan Tier 2 deep inspection (WMI, Windows Display Registry, ctypes) untuk Serial Number BIOS, UUID, Motherboard S/N, deteksi dual GPU (nama, VRAM, versi driver, mode layar), modul RAM fisik, dan drive storage, serta verifikasi seluruh data terbaca tanpa error.
- [x] 1.3 Implementasikan formatter `generate_clipboard_text` untuk menyusun ringkasan teks spesifikasi yang rapi, dan verifikasi struktur teks memuat seluruh informasi utama (Identitas, CPU, VGA, RAM, Storage, OS).

## 2. UI Tab Implementation (`about_laptop_feature.py`)

- [x] 2.1 Bangun antarmuka `AboutLaptopTab` berbasis Modern Fluent Card UI (Hero Identity Card dengan tombol 1-klik Salin S/N, kartu grafis per-GPU, grid kartu CPU/RAM/Storage/OS, dan kolom filter pencarian).
- [x] 2.2 Integrasikan worker asynchronous `QThread` untuk memuat data Tier 2 di latar belakang, dan verifikasi antarmuka langsung terbuka seketika tanpa micro-freeze (0ms GUI stutter).
- [x] 2.3 Sambungkan tombol aksi "Salin Spesifikasi" ke clipboard sistem beserta indikator umpan balik visual, dan verifikasi data pada clipboard sesuai dengan laporan spesifikasi.

## 3. Sidebar Navigation & MainWindow Integration (`main.py`)

- [x] 3.1 Tambahkan definisi ikon vektor outline SVG untuk About Laptop pada `NAV_ICONS_SVG`.
- [x] 3.2 Integrasikan tombol About Laptop pada posisi permanen di bagian bawah sidebar (di bawah daftar alat pengujian dan di atas footer versi dengan garis pemisah tipis), serta daftarkan `self.tab_about_laptop` ke `QStackedWidget`.
- [x] 3.3 Sesuaikan logika `switch_tab` di `MainWindow` untuk mengelola transisi tab ke-12 dan memastikan penghentian aman aktivitas tab lain saat berpindah.

## 4. Test Suite & Verification (`test_qa_suite.py`)

- [x] 4.1 Perbarui pengujian siklus hidup tab di `test_qa_suite.py` untuk memvalidasi total 12 tab dan 12 tombol navigasi, serta uji navigasi bolak-balik ke tab About Laptop.
- [x] 4.2 Tambahkan unit test fungsional untuk instansiasi `AboutLaptopTab` dan fungsi pengumpulan spesifikasi, lalu jalankan seluruh QA test suite dan verifikasi 100% tes lulus.
