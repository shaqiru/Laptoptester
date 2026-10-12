# Checklist Manual Tugas 2.2 (PySide6)

Bagian otomatis sudah selesai: `docs/parity-matrix.md` (kolom Status v6). Yang tersisa hanya hal yang butuh mata, telinga, atau perangkat. Waktu sekitar 10 menit.

Jalankan dari `FixNowDiagnostic-V5\`:

```
.venv\Scripts\python.exe main.py
```

## A. Uji asap 12 modul (kembali ke sini bila ada yang aneh dibanding v4.6)

| # | Modul | Periksa |
|---|---|---|
| 1 | Keyboard Tester | Tekan beberapa tombol dan klik touchpad kiri/kanan: tuts jadi hijau |
| 2 | Speaker Tester | Kiri, kanan, dan keduanya terdengar; tombol stop menghentikan suara |
| 3 | LCD / Dead Pixel | Layar penuh bergilir merah, hijau, biru, putih, hitam; ESC keluar |
| 4 | Webcam Tester | Pratinjau kamera tampil; stop mematikan lampu kamera |
| 5 | Microphone Tester | Bicara: indikator level bergerak |
| 6 | Battery Health | Persen, health, dan siklus tampil (sebelumnya 87,8% dan 411 siklus) |
| 7 | Suhu & Thermal | Angka berubah tiap detik; Mulai lalu Hentikan stress berfungsi |
| 8 | GPU Stress | Kanvas 3D bergerak (ini yang memakai `QOpenGLWidget` hasil migrasi); Hentikan berfungsi |
| 9 | Storage Diagnostic | Drive terdaftar, S.M.A.R.T tampil; benchmark pendek berjalan dan bisa dihentikan |
| 10 | TEST 24 JAM | Mulai lalu Stop (jawab Yes): countdown berjalan, status kembali STOPPED |
| 11 | Crash Analyzer | Scan berjalan; jangan tekan Simulasi Crash |
| 12 | About Laptop | Spesifikasi tampil, termasuk kartu Jaringan; Salin Spesifikasi memunculkan toast "Spesifikasi disalin" di pojok kanan bawah |

Lalu tutup jendela dengan tombol X di tengah salah satu pengujian (mis. benchmark Storage berjalan). Aplikasi harus tertutup dalam beberapa detik tanpa jendela error.

## B. Baris matriks yang menunggu langkah manual

| Baris | Langkah | Hasil |
|---|---|---|
| 7 | Jalankan terminal sebagai Administrator, `main.py`, buka Crash Analyzer, Scan: dump terbaca dengan kode bukan `0x00000000` | |
| 21 | Tab About Laptop, Cetak Laporan (PDF): dialog simpan muncul, PDF terbuka di viewer default | |
| 52 | Colok flashdisk USB, Storage Diagnostic, Pindai Ulang Drive: flashdisk muncul di daftar | |

Cukup balas dengan nomor yang ada masalahnya, atau "semua oke".

## C. Tambahan setelah SensorHub (tugas 3.x)

| Langkah | Harapan |
|---|---|
| Menu Tentang FixNow, Buka Folder Log | Windows Explorer terbuka di `%LOCALAPPDATA%\FixNow\logs` dan ada `fixnow.log` |
| Tab Suhu & Thermal dan TEST 24 JAM berdampingan | Angka suhu CPU dan teks "Sensor: ..." sama di kedua tab |
| Buka dialog Cetak Laporan dalam 10 detik pertama setelah aplikasi dibuka | Tombol "Simpan & Buka PDF" nonaktif dengan keterangan "Membaca data perangkat...", lalu aktif sendiri; UI tidak beku |
| Cetak Laporan (PDF) setelah itu | Merek, model, dan nomor seri di PDF benar (bukan "Laptop PC") |
| Tutup jendela segera setelah dibuka (di bawah 1 detik) | Aplikasi keluar tanpa jendela error |
| (Opsional, VM/PC Windows berbahasa non-Inggris) Tab Suhu & Thermal dan GPU Stress | Frekuensi dan beban GPU terbaca, bukan nilai cadangan; catat di `docs/compat-notes.md` (tugas 3.4) |

## D. Tambahan kelompok 6 (tampilan)

| Langkah | Harapan |
|---|---|
| Tab Storage Diagnostic | Hanya "Mulai Tes" yang biru; empat sub-uji abu-abu dengan nama teknis di tooltip; baris Percentage Used dan Available Spare terisi |
| Tab Keyboard Tester, tekan beberapa tombol | Tombol yang sudah diuji bertanda centang kecil di pojok kanan atas, bukan hanya berubah warna |
| Tab Battery Health dan Storage, tekan Tab berulang | Fokus berpindah sesuai urutan visual; kontrol yang terfokus berbingkai biru |
| Tab Suhu & Thermal dan GPU Stress | Kartu putih, angka 26 px hitam; suhu 60 derajat ke atas berwarna oranye tua, 88 derajat ke atas merah |
| Tab Crash Analyzer | Hanya "Scan & Analisis Dump" yang biru; "Simulasi BSOD" abu-abu bernada merah, perilakunya tidak berubah |
| Bandingkan `docs/screenshots/after/` dengan jendela asli | Tidak ada teks terpotong atau tombol keluar kartu |
