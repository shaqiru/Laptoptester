# Proposal: Fast Startup & Portable Distribution Beta 0.2

## Why

Peluncuran aplikasi saat ini membutuhkan waktu 3 hingga 5 detik ketika dibuka langsung dari flashdisk teknisi. Hal ini disebabkan oleh dekompresi bundle PyInstaller `--onefile` (56.5 MB diekstrak ke `%TEMP%` setiap kali dibuka) serta inisialisasi *eager* 11 tab diagnostik sekaligus sebelum jendela utama ditampilkan.

Peningkatan kecepatan buka hingga 70% (mencapai < 1.0 - 1.2 detik) sangat krusial bagi teknisi di lapangan untuk pengujian cepat unit laptop konsumen langsung dari USB flashdrive tanpa perlu proses instalasi.

## What Changes

- **Lazy Loading Tab Diagnostik**: Hanya menginisialisasi bilah samping (Sidebar), bilah informasi sistem atas (Top System Info Bar), dan Tab 0 (Keyboard Tester) saat peluncuran awal. Tab 1 sampai 10 (Speaker, LCD, Webcam, Mic, Battery, Thermal, GPU Stress, Storage, Endurance, Crash Analyzer) hanya diinisialisasi secara *on-demand* saat tombol navigasi tab terkait diklik.
- **Pemisahan Modul & Deferred Imports**: Memindahkan impor modul diagnostik berat (`crash_analyzer_feature`, `endurance_feature`, `storage_feature`, modul OpenGL/multimedia) ke dalam factory loader tab masing-masing sehingga tidak membebani cold start Python.
- **Distribusi Folder Portable Beta 0.2**: Menyediakan spesifikasi build baru berbasis folder portable (`--onedir`) dengan kompresi UPX dimatikan (`upx=False`) yang dikemas rapi dalam folder mandiri `LaptopHardwareTester_Beta_v0.2/`. Teknisi dapat langsung menjalankan executable dari USB flashdisk dengan nol *extraction overhead*.
- **Identitas Rilis Uji Coba (Beta 0.2)**: Menyematkan penanda versi uji coba "Beta 0.2 (Fast Launch Preview)" pada header dan window title agar terisolasi dari rilis stabil yang ada.

## Capabilities

### New Capabilities
- `fast-startup-lifecycle`: Mengatur arsitektur lazy initialization antarmuka bertingkat dan standar paket portable mandiri untuk memastikan cold launch di bawah 1 detik tanpa instalasi lokal.

### Modified Capabilities
*(Tidak ada perubahan requirement pada spesifikasi diagnostik yang sudah ada).*

## Impact

- **File Kode**: `main.py` (restrukturisasi `MainWindow.__init__`, implementasi `_create_tab()` dan lazy cache, penyesuaian event loop & switch tab).
- **Spesifikasi Build**: Penambahan skrip build `build_beta_portable.bat` dan file konfigurasi PyInstaller `LaptopHardwareTester_Beta_v0.2.spec`.
- **Hardware/OS**: Mengurangi konsumsi memori awal dan menghilangkan penulisan file sementara berulang ke disk laptop konsumen.
