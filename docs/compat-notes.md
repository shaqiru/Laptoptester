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

## Waktu start dan memori build `--onedir` (tugas 4.6)

Build: `FixNowDiagnostics-6.0.0` (PyInstaller 6.22.3, tanpa UPX, 160 MB), dijalankan dari disk sebagai akun non-admin. Perangkat: Lenovo IdeaPad Flex 5 14IAU7 (Core i5-1235U, 16 GB RAM, SSD NVMe), Windows 11 build 26300. **Ini satu-satunya perangkat yang tersedia dan jauh lebih kuat dari target spec (AMD E1, RAM 2 GB, HDD)**, jadi angka di bawah adalah batas bawah, bukan bukti bahwa target terpenuhi di perangkat lemah.

| Ukuran | Hasil | Target spec | Status |
|---|---|---|---|
| Waktu dari peluncuran sampai jendela tampil | 2,0 - 2,3 detik (8 kali jalan); satu kali 12,6 detik yang tidak terulang (kemungkinan pemindaian antivirus atas berkas build baru) | di bawah 10 detik dari HDD pada perangkat lemah | terpenuhi di perangkat ini, belum terbukti di perangkat target |
| Memori siaga di tab Keyboard, private working set | 165 - 187 MB | di bawah 300 MB | terpenuhi |
| Memori siaga, working set total (termasuk halaman DLL bersama) | 340 - 363 MB | di bawah 300 MB (bila "memori" dibaca sebagai working set total) | **melebihi 13 - 21%** bila dibaca demikian |
| Commit (private bytes) | 244 - 266 MB | - | - |
| Penutupan jendela | 1,2 - 1,5 detik, kode keluar 0 | maksimal 3 detik | terpenuhi |

### Asal memori (platform Windows nyata, RSS / USS)

| Langkah | RSS | USS |
|---|---|---|
| Aplikasi + impor + SensorHub | 76 MB | 41 MB |
| + tab Keyboard | 107 MB | 58 MB |
| + tab GPU Stress (kanvas OpenGL dan driver grafis) | 231 MB | 123 MB |
| + tab Webcam (QtMultimedia) | 263 MB | 143 MB |
| `MainWindow` dengan 12 tab (semua dibuat saat start) | 271 MB | 146 MB |

Waktu pembuatan tab di mesin ini kecil (Speaker dan Webcam masing-masing sekitar 0,2 detik, lainnya di bawah 0,1 detik); impor `main` 0,4 detik dan `QApplication` 0,34 detik.

### Rencana perbaikan (tugas 5.2, lazy-loading tab)

- Hanya tab Keyboard dibuat saat start. Perkiraan memori siaga turun ke sekitar 107 MB RSS (sekitar 58 MB USS) ditambah overhead exe, jadi di bawah 300 MB pada kedua cara membaca.
- Penyumbang terbesar adalah kanvas OpenGL (+124 MB RSS) dan QtMultimedia (+32 MB RSS); keduanya dibuat hanya saat tab GPU atau Webcam pertama dibuka.
- Waktu start ikut turun karena 11 tab tidak dibangun saat jendela pertama tampil.
- Setelah 5.2 selesai, ukur ulang dengan prosedur yang sama dan perbarui tabel ini. Pengukuran di AMD E1 dengan RAM 2 GB dan HDD tetap perlu dilakukan di perangkat itu.

## Kecepatan USB lewat IOCTL hub (change add-driver-network-port-modules, tugas 5.1)

Catatan historis: tab Uji Port beserta `tools/usb_speed_spike.py`, `fixnow/core/usb_speed.py`, dan `test_usb_speed.py`
dihapus di v7.1.1 karena fiturnya tidak terpakai. Temuan di bawah tetap dicatat sebagai bukti bahwa jalur ini
pernah terbukti bekerja tanpa hak Administrator.

Spike `tools/usb_speed_spike.py` dijalankan 11 Des 2026 di Lenovo 82R7 (i5-1235U, Windows 11 26300), **tanpa hak
Administrator**. Host controller: Intel USB 3.10 dan 3.20 eXtensible Host Controller, serta USB4 Host Router.

| Perangkat | Kecepatan terbaca | Waktu baca |
|---|---|---|
| Logitech receiver (VID_046D&PID_C542) | USB 1.1 (Full Speed) | 4,2 ms |
| Intel Wireless Bluetooth (internal) | USB 1.1 (Full Speed) | 0,9 ms |
| Goodix fingerprint (internal) | USB 2.0 | 1,0 ms |
| Integrated Camera, perangkat komposit | USB 2.0 (juga terbaca dari antarmuka `MI_00`) | 0,9 ms |

Hasil: 4 dari 4 perangkat terbaca. Jalur `CM_Get_Parent` -> `CM_DRP_ADDRESS` -> `GUID_DEVINTERFACE_USB_HUB` ->
`IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX` dan `_EX_V2` berhasil dibuka dengan `CreateFileW(GENERIC_WRITE)`
oleh pengguna biasa. ID yang tidak ada menghasilkan "Kecepatan tidak terbaca" tanpa error.

Belum terverifikasi di perangkat nyata: perangkat SuperSpeed (flashdisk USB 3) dan peringatan "USB 3 di kecepatan
USB 2.0". Keduanya diuji dengan struktur tiruan di `test_usb_speed.py` dan masuk daftar uji manual tugas 7.3.
