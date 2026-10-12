# Laptop Hardware Tester (Diagnostic Suite)

Aplikasi desktop Windows modern berbasis Python dan PyQt6 untuk menguji kondisi hardware laptop secara komprehensif.

---

## 🎯 5 Fitur Utama

1. **Keyboard & Ghosting Tester**
   - Mendeteksi penekanan tombol secara real-time.
   - Layout keyboard visual interaktif yang menandai tombol yang sudah diuji (hijau) dan tombol yang sedang ditekan (cyan).
   - Mendeteksi input simultan (ghosting), scan code, dan virtual key code.
   - Tombol reset pengujian.

2. **Speaker Tester (Left & Right Channel)**
   - Menguji output suara kanal Kiri (Left) dan Kanan (Right) secara terpisah menggunakan generator gelombang suara PCM stereo in-memory bawaan Windows (`winsound`).
   - Fitur pengujian kedua speaker (stereo) dan tombol hentikan suara seketika.

3. **LCD / Dead Pixel Tester**
   - Mode layar penuh (Fullscreen) tanpa bingkai (borderless) yang menutupi seluruh layar dan taskbar Windows.
   - Siklus warna berurutan: **Merah ➜ Hijau ➜ Biru ➜ Putih ➜ Hitam ➜ Kembali ke Menu**.
   - Navigasi mudah: Klik kiri / Spasi untuk ganti warna, ESC / Klik kanan untuk keluar kapan saja.

4. **Battery Health Diagnostic**
   - Membaca persentase baterai real-time dan status pengisian daya (Plugged in / Discharging) via `psutil`.
   - Menghitung **Kesehatan Baterai (Health %)** dari perbandingan `Full Charge Capacity` vs `Design Capacity` via Windows WMI (`root\wmi: BatteryStaticData` & `BatteryFullChargedCapacity`).
   - Estimasi sisa waktu baterai dan indikator wear level.

5. **Suhu & Thermal Monitor**
   - Membaca temperatur CPU laptop dalam derajat Celcius (°C) via sensor ACPI Windows (`MSAcpi_ThermalZoneTemperature`) di WMI.
   - Dilengkapi indikator beban CPU (%), frekuensi clock (GHz), dan utilisasi RAM (GB).
   - Indikator status suhu dinamis: Dingin, Optimal, Panas, hingga Peringatan Throttling.

---

## 🚀 Panduan Instalasi & Menjalankan

### 1. Install Dependencies
Buka Terminal / Command Prompt / PowerShell di folder proyek ini:

```bash
pip install -r requirements.txt
```

Atau instalasi manual:
```bash
pip install PyQt6 psutil WMI pyinstaller
```

### 2. Jalankan Program
```bash
python main.py
```

> **Tips:** Untuk membaca sensor suhu ACPI dan data WMI baterai secara maksimal pada laptop OEM tertentu, jalankan terminal atau shortcut dengan **"Run as Administrator"**.

---

## 📦 Panduan Build Menjadi File .EXE Portable (PyInstaller)

Gunakan perintah PyInstaller berikut untuk membuat **1 file .exe portable mandiri**:

```bash
pyinstaller --onefile --noconsole --name "LaptopHardwareTester" main.py
```

### Penjelasan Flag:
- `--onefile`: Mengemas seluruh aplikasi dan dependensinya menjadi satu file `.exe` tunggal.
- `--noconsole`: Menyembunyikan jendela command prompt hitam di latar belakang saat aplikasi dibuka.
- `--name "LaptopHardwareTester"`: Memberi nama file output menjadi `LaptopHardwareTester.exe`.

### Opsi Tambahan (Hak Akses Administrator Otomatis):
Jika ingin file `.exe` langsung meminta hak akses Administrator saat dibuka (agar sensor suhu ACPI dan WMI baterai selalu terbaca tanpa perlu klik kanan Run as Admin):
```bash
pyinstaller --onefile --noconsole --uac-admin --name "LaptopHardwareTester" main.py
```

File executable hasil build akan berada di dalam folder:
`dist\LaptopHardwareTester.exe`
