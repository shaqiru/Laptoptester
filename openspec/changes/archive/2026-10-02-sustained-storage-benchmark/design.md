# Design

## Context

Lihat `proposal.md` untuk latar belakang masalah. Saat ini `CdmBenchmarkWorker` mengeksekusi I/O dengan batasan ukuran file statis (misal 1024 MB) atau jumlah operasi statis (1.200 hingga 4.000 ops), sehingga selesai dalam waktu sub-detik pada SSD NVMe modern dan gagal mengukur kestabilan performa *sustained*.

## Goals / Non-Goals

**Goals:**
- Mengimplementasikan execution loop berbasis target waktu (default: 10 detik per sub-test) untuk seluruh 4 pengujian CDM (SEQ1M Q8T1, SEQ1M Q1T1, RND4K Q32T1, RND4K Q1T1).
- Menyediakan fase warm-up (0.5 detik) sebelum pencatatan metrik kecepatan resmi agar throughput terukur stabil tanpa noise inisialisasi thread.
- Menghadirkan pembaruan throughput live (setiap ~250–500 ms) via Qt Signal ke widget antarmuka sehingga teknisi dapat mengamati dinamika kecepatan secara *real-time*.
- Mempertahankan proteksi unbuffered kernel I/O (`FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH`) dan pembersihan otomatis buffer `VirtualFree` serta file sementara `.tmp`.

**Non-Goals:**
- Mengubah struktur visual tabel CDM atau menghapus tombol profil pengujian yang sudah ada di `SQLDiskMarkWidget`.
- Melakukan pengujian destruktif pada partisi raw atau sektor sistem.

## Decisions

### 1. Loop Berbasis Waktu Sirkular (Continuous Circular I/O)
- **Keputusan**: Pada pengujian Sequential, buffer file I/O berputar melingkar (memutar seek pointer kembali ke awal file jika mencapai batas file) hingga `elapsed >= target_seconds` (10.0 detik).
- **Rasional**: Mencegah membengkaknya ukuran file sementara di disk (tetap hemat ruang disk), namun I/O dapat terus berjalan secara sustained selama 10 detik penuh.
- **Alternatif yang Dipertimbangkan**: Membuat file temporer raksasa 20–40 GB (ditolak karena drive pelanggan yang hampir penuh akan gagal alokasi).

### 2. Random 4K Berbasis Waktu Kontinu
- **Keputusan**: Menghapus batas `total_ops=4000` dan `ops=1200`. Pengujian Random 4K berjalan dalam loop `while (time.perf_counter() - t0) < target_seconds:` dengan seek random 4K unbuffered.
- **Rasional**: Di drive berkecepatan tinggi (NVMe), ribuan operasi random dapat dilakukan secara natural dan menghasilkan angka IOPS/throughput yang representatif terhadap CrystalDiskMark.

### 3. Jendela Pengukuran dan Live Telemetry
- **Keputusan**: Menghitung throughput bergerak (rolling/live throughput) tiap 250–500 ms dan memancarkan sinyal `test_update.emit(test_key, mode, live_spd)`. Di akhir 10 detik, nilai throughput rata-rata pasca warm-up disimpan sebagai hasil final.
- **Rasional**: Memberikan feedback visual yang dinamis bagi teknisi bahwa hardware sedang diuji secara intensif.

## Risks / Trade-offs

- **[Peningkatan Durasi Uji]**: Pengujian mode "All" dengan 4 sub-test (Read & Write) akan memakan waktu sekitar $4 \times 2 \times 10 = 80$ detik per pass.  
  → *Mitigasi*: Tombol "Stop" tetap sangat responsif dengan flag `self.is_running = False` yang langsung memutus loop dalam < 100 ms. Pengguna juga dapat memilih menguji hanya satu baris (misal hanya SEQ1M Q8T1).
- **[Keausan Tulis SSD (Write Wear-out)]**: Penulisan kontinu selama 10 detik menulis lebih banyak data daripada pengujian kilat.  
  → *Mitigasi*: Kecepatan NVMe 3.000 MB/s selama 10 detik menulis ~30 GB, yang hanya merupakan ~0.01% dari total TBW SSD modern (>300 TBW), dan tetap dalam batas wajar standar benchmark industri.
