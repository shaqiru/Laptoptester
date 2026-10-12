# Catatan Kompatibilitas

## Toolchain Python 3.14 + PySide6 (tugas 2.3)

Lingkungan: Lenovo IdeaPad Flex 5 14IAU7, Intel Core i5-1235U, Windows 11 build 26300 en-US, akun non-admin. Python 3.14.7 x64, PySide6 6.11.2, pythonnet 3.2.1, clr_loader 0.3.1, PyInstaller 6.22.3. Tanggal: 12 Okt 2026.

### (a) LibreHardwareMonitor lewat pythonnet: Lulus

- `LibreHardwareMonitorLib, Version=0.9.4.0` termuat lewat runtime .NET Framework (`clr_loader.get_netfx()`).
- `Computer` (CPU + GPU) terbuka dan membaca 29 sensor bernilai, mis. `Load CPU Core #1 Thread #1`.
- Tidak ada sensor suhu bernilai: akun non-admin, sehingga driver WinRing0 tidak dimuat. Ini perilaku yang sama dengan v4.6 di akun ini; aplikasi memakai tier suhu berikutnya. Keputusan driver sensor ada di tugas 4.3.

### (b) Build PyInstaller `--onedir` dari PySide6: Lulus

- Build uji (`--onedir --windowed`, menyertakan `_lhm_lib`, `Suara`, ikon) selesai tanpa error; ukuran folder 159 MB; tidak ada PyQt6 terbundel.
- `FixNowTest.exe` menampilkan jendela utama ("FixNow Diagnostics v4.6 - Hardware Diagnostic Suite") dalam sekitar 3 detik.
- Working set saat jendela muncul: 329 MB, di atas target spec 300 MB untuk memori siaga. Belum ada lazy-loading tab (tugas 5.2); diukur ulang di tugas 4.6.

### (c) Instruction set tanpa SSE4.1/4.2: Belum diuji

- Butuh Intel SDE (unduhan dari intel.com) dan, bila ada, laptop AMD E1. Keduanya belum tersedia.
