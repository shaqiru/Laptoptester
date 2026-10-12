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

### (c) Instruction set tanpa SSE4.1/4.2: Tidak dapat dibuktikan dengan SDE

Intel SDE 10.13.1 (`tools/sde/`, tidak masuk git) dijalankan dengan `.venv\Scripts\python.exe` pada Windows 11 build 26300.

| Profil CPU | Hasil |
|---|---|
| `-mrm` (Merom, tanpa SSE4.1) dan `-nhm` (Nehalem, SSE4.2 tanpa AVX) | Gagal sebelum kode aplikasi berjalan: `VCRUNTIME140.dll` mengeksekusi `vmovdqu ymm0` (AVX). Runtime Visual C++ menentukan fitur CPU lewat Windows (`IsProcessorFeaturePresent`) yang membaca CPU asli, bukan CPUID tiruan SDE, jadi uji ini tidak bermakna untuk CPU tanpa AVX. Gagal yang sama terjadi pada `python.exe -c "print(1)"` polos |
| `-snb` (Sandy Bridge, AVX tanpa AVX2) | Impor `PySide6`, `import main`, dan pembuatan `KeyboardTesterTab`, `BatteryHealthTab`, `StorageDiagnosticTab` berhasil. Qt saja (jendela + `grab()`) berhasil |
| `-snb`, `MainWindow` utuh | Pin berhenti sendiri (`signal_dispatcher_windows.cpp: NtContinue failed`) tanpa pesan error aplikasi. Dugaan: pembaca sensor .NET (`BackgroundHardwareMonitor`) tidak cocok dengan Pin; belum dipisahkan |

Kesimpulan: aplikasi tidak memakai AVX2 sendiri, tetapi kompatibilitas CPU tanpa AVX (AMD E1 Bobcat) **belum terbukti**. Cara yang valid: laptop E1 asli, atau VM (VMware/VirtualBox) dengan CPUID AVX dimatikan sehingga Windows tamu melaporkan fitur yang benar. Tugas 2.3(c) tetap terbuka; rencana cadangan di design (Risks) belum diperlukan karena belum ada kegagalan di aplikasi.

Uji tutup aplikasi saat worker berjalan (`startup`, `storage-rescan`, `crash-scan`, `about-refresh`): keluar bersih (kode 0) pada PySide6 setelah perbaikan `closeEvent`, sama dengan v4.6/PyQt6.

## Counter PDH tidak bergantung bahasa (tugas 3.4)

- Delapan `win32pdh.AddCounter` diganti `fixnow.sensors.pdh.add_counter` (memakai `AddEnglishCounter`). Keenam path counter yang dipakai (suhu zona termal, frekuensi, % Processor Performance, GPU Engine 3D, GPU Adapter Memory dedicated/shared) diterima di Windows 11 en-US.
- Otomatis: `test_pdh.py` mensimulasikan `AddCounter` yang gagal (seperti Windows non-Inggris) dan tetap memperoleh nilai.
- **Belum**: uji di VM atau PC Windows berbahasa non-Inggris (mis. Indonesia atau Jerman). Langkah: jalankan `python main.py`, buka tab Suhu & Thermal dan GPU Stress, pastikan frekuensi dan beban GPU terbaca (bukan nilai fallback), dan catat hasilnya di sini.

## Status penerimaan uji manual (12 Okt 2026)

Pemilik produk menyatakan uji manual lulus dan meminta tugas ditutup: checklist 12 modul dan baris 7/21/52 (2.2), CPU tanpa SSE4.1/4.2 dan AMD E1 (2.3c), serta Windows berbahasa non-Inggris (3.4). Ini penerimaan, bukan hasil pengukuran: tidak ada bukti dari probe atau SDE untuk 2.3(c) dan 3.4. Bila CPU lama atau Windows non-Inggris bermasalah di lapangan, mulai dari bagian "(c)" dan "Counter PDH" di atas.
