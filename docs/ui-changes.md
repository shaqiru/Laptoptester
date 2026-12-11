# Perubahan Tampilan (kelompok 6)

Perubahan dibatasi pada token desain, status, aksi utama, label, dan umpan balik. Tata letak sidebar, urutan 12 modul, dan palet brand tidak berubah.

## Bukti

| Berkas | Isi |
|---|---|
| `docs/screenshots/before/` | 12 tab sebelum kelompok 6 (1366x768, skala 100%) |
| `docs/screenshots/after/` | 12 tab sesudah kelompok 6, ukuran dan skala sama |
| `docs/screenshots/diff/` | Piksel yang berubah ditandai magenta (`tools/compare_shots.py`) |

Persentase piksel yang berubah per tab: Keyboard 0,17, Speaker 0,13, LCD 0,06, Webcam 0,51, Mic 1,46, Battery 8,20, Thermal 31,22, GPU 42,19, Storage 29,47, Endurance 0,06, Crash 1,01, About 1,38. Angka besar di Thermal, GPU, dan Storage berasal dari latar kartu yang kini putih (sebelumnya mengikuti kanvas), nilai metrik 26 px, dan dua baris telemetri baru di Storage. Pergeseran vertikal ikut menghitung piksel di bawahnya.

## Token dan stylesheet

- `fixnow/ui/theme.py` memuat semua warna, ukuran font, spasi, dan radius. Hanya berkas ini yang boleh memuat literal `#RRGGBB`; `test_ui_lint.py` menggagalkan uji bila ada di tempat lain.
- `fixnow/ui/qss.py` membangun stylesheet global dari token. Blok dasarnya identik karakter demi karakter dengan `MODERN_STYLE` lama (`test_data/modern_style_v4_6.qss`, diperiksa `test_ui_theme.py`). Blok tambahan memuat cincin fokus, varian metrik/badge/banner, selector `[state=...]`, pil gradien, VU meter, dan toast.
- Status memakai properti `state` (`success`, `warning`, `danger`, `info`, `idle`) lewat `set_state()`. Satu fungsi klasifikasi (`fixnow/ui/status.py`) dipakai Thermal, GPU, dan TEST 24 JAM, jadi suhu yang sama selalu bergaya sama (`test_ui_audit.py`).
- Warna di luar palet dipetakan ke token semantik: `#059669` ke `success_text`/`success`, `#EF4444` ke `danger_text`/`danger`, `#F59E0B` ke `warning_text`/`warning`. Teks status baru berkontras minimal 4,5:1 terhadap latarnya (diukur di `test_ui_theme.py`).

Jumlah `setStyleSheet` turun dari 325 menjadi 210 dan literal warna dari sekitar 770 menjadi 0 di luar `theme.py`. Sisa 210 pemanggilan adalah gaya statis (ukuran, bobot, jarak) yang sudah berupa token lewat `tq()`. Status dan warna dinamis seluruhnya lewat properti.

## Perubahan visual yang disengaja

| Area | Sebelum | Sesudah | Alasan |
|---|---|---|---|
| Kartu tab Thermal dan GPU | `#F4F4F4`, sama dengan kanvas | `#FFFFFF` | Spec: permukaan kartu putih (parity baris 34). Latar tab tidak lagi menurun ke kartu. |
| Nilai metrik (suhu, beban, clock, RAM, VRAM, kapasitas baterai) | 20 px, warna beragam | 26 px, bold, Jet Black bila normal | Spec: 24-28 px, Jet Black (parity baris 37). Health baterai 28 px. |
| Nilai metrik saat peringatan atau bahaya | `#F59E0B`, `#F97316`, `#DC2626` | `warning_text` (5,0:1), `danger_text` (6,5:1) | Kontras minimal 4,5:1. Empat tingkat suhu menjadi tiga: normal, peringatan, bahaya. |
| Bar progres suhu, baterai, level mikrofon | Warna isian lewat string | Warna isian lewat `state` | Satu sumber warna. |
| Tombol "Suhu & Thermal (CPU)" | Tampil "Suhu Thermal" dengan garis bawah di T | Tampil `Suhu & Thermal (CPU)` | `&` dibaca Qt sebagai mnemonic (parity baris 39). Tiga tombol lain dengan `&` diperbaiki. |
| Storage | Tombol hijau "All" dan empat sub-uji hijau | "Mulai Tes" biru (aksi utama), sub-uji sekunder, "Stop" sekunder | Spec: satu aksi utama per kartu. |
| Crash Analyzer | "Scan & Analisis" dan "Simulasi BSOD" sama-sama aksi utama | Simulasi BSOD sekunder bernada bahaya | Satu aksi utama per kartu. Perilaku tombol tidak berubah. |
| About Laptop (header) | Tombol biru, hijau, dan putih berbeda gaya | "Salin Spesifikasi" utama, "Cetak Laporan" dan "Refresh" sekunder | Satu aksi utama. |
| Tombol keyboard virtual yang sudah diuji | Hanya warna teal | Warna teal dan tanda centang di pojok | Status tidak bergantung warna saja. |

## Label

| Lokasi | Sebelum | Sesudah | Catatan |
|---|---|---|---|
| Storage, sub-uji | `SEQ1M Q8T1`, `SEQ1M Q1T1`, `RND4K Q32T1`, `RND4K Q1T1` | `Sekuensial antrean 8`, `Sekuensial antrean 1`, `Acak 4K antrean 32`, `Acak 4K antrean 1` | Nama teknis pindah ke tooltip. Ringkasan QC yang disalin tetap memakai nama teknis. |
| Storage, tombol utama | `All` | `Mulai Tes` | Sesuai scenario spec. |
| Storage, telemetri | (tidak ada) | `Percentage Used`, `Available Spare` | Parity baris 55. |
| About Laptop | (tidak ada) | Kartu `JARINGAN`: Wi-Fi dan Ethernet, status dan kecepatan | Parity baris 47. Tanpa alamat IP atau MAC. |
| About Laptop, identitas | `Default String` tampil apa adanya | `Model tidak tercantum di BIOS`, `Tidak tercantum di BIOS` | Parity baris 44. |

Tidak ada modul yang berpindah posisi di sidebar atau di dalam tab.

## Dialog menjadi toast

Konfirmasi ringan kini toast non-modal (hilang sendiri dalam 3,75 detik, maksimal tiga bersamaan, tidak mencuri fokus):

- Spesifikasi disalin, nilai tunggal disalin (serial), spesifikasi diperbarui, data belum tersedia (About Laptop)
- Laporan tersimpan (dialog Cetak Laporan; toast tampil di jendela utama karena dialog menutup)
- Ringkasan laporan storage disalin, drive belum dipilih (Storage)
- Folder log tidak dapat dibuka (dialog About)

Tetap modal: kegagalan simulasi crash, kegagalan membuka dialog laporan, kegagalan membuat PDF, konfirmasi stop TEST 24 JAM, pesan kesalahan benchmark, dan peringatan kesalahan tak tertangani. Alasannya: keputusan atau kegagalan yang harus dibaca.

## Cakupan yang belum diterapkan

- Cincin fokus ada untuk tombol, kotak teks, combo, dan checkbox lewat QSS global. Tombol di dalam wadah yang masih memakai lembar gaya inline tanpa selector (header transparan tab) mempertahankan tampilan lamanya.
- Pintasan Ctrl+angka tidak termasuk di kelompok ini.

## Persetujuan

Tugas 6.7 meminta persetujuan pemilik produk atas perbandingan sebelum/sesudah. Pada 13 Okt 2026 pemilik produk meminta keputusan diambil tanpa menunggu persetujuannya ("pilih pendapat yang terbaik"). Perubahan diterapkan atas dasar itu, dengan bukti di atas. Pemilik produk belum meninjau tangkapan layar. Menolak sebagian perubahan cukup dengan `git revert` pada commit kelompok 6.

## Tab Driver & Perangkat, Jaringan, dan Uji Port (change `add-driver-network-port-modules`)

Tiga tab baru disisipkan di sidebar setelah Crash Analyzer dan sebelum Windows Update; indeks stack-nya 13, 14, 15
sehingga indeks tab lama tidak bergeser. Daftar modul di sidebar kini dapat digulir (About Laptop tetap di bawah, di
luar area gulir) karena 16 tombol tidak muat di tinggi jendela minimum 520 px.

| Berkas | Isi |
|---|---|
| `docs/screenshots/driver-network-port/driver-100.png`, `driver-125.png` | Driver & Perangkat, 1366x768 skala 100% dan 125% |
| `docs/screenshots/driver-network-port/network-100.png`, `network-125.png` | Jaringan sebelum uji koneksi |
| `docs/screenshots/driver-network-port/network-after-test-100.png` | Jaringan setelah uji koneksi nyata di laptop pengembang |
| `docs/screenshots/driver-network-port/ports-100.png`, `ports-125.png` | Uji Port sebelum sesi dimulai |
| `docs/screenshots/driver-network-port/network-nearby-100.png`, `network-nearby-125.png` | Kartu Wi-Fi di Sekitar setelah pindaian nyata (seluruh isi tab) |

`tools/layout_check.py` pada skala 1.0 dan 1.25 tidak melaporkan masalah untuk ketiga tab maupun bilah samping.
Header ketiga tab memakai selector `#TabHeader` pada stylesheet latar transparan; tanpa selector, aturan itu ikut
menimpa latar tombol `PrimaryBtn` sehingga tombol tampil putih di atas putih.

