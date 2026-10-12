# Design: Akurasi Pelaporan Kesehatan Baterai dan Siklus Pengisian

## Context

Lihat `proposal.md` untuk rincian anomali pembacaan baterai yang selalu menghasilkan nilai 100% dan 0 siklus.
Saat ini, `BatteryHealthTab` di `main.py` menghitung `health` dari `FullChargedCapacity / DesignedCapacity`, namun hanya menuliskannya ke format string QLabel tanpa menyimpan variabel numerik terstruktur pada instance class. Di samping itu, panggilan WMI `BatteryCycleCount()` belum diintegrasikan, dan `_aggregate_live_diagnostics()` di `report_generator.py` mengandalkan atribut yang tidak ada sehingga selalu mengembalikan nilai default (wear = 0, cycle = 0).

## Goals / Non-Goals

**Goals:**
- **Zero Overhead / Ultra Cepat (< 0.001 ms)**: Mengutamakan pembacaan langsung dari memori cache RAM yang telah dikumpulkan `BatteryHealthTab` saat runtime aplikasi berjalan normal.
- **Data Terstruktur Lengkap**: Mengekspos atribut instance `health_pct`, `design_capacity`, `full_charge_capacity`, `wear_level_pct`, dan `cycle_count` pada `BatteryHealthTab`.
- **Integrasi Siklus Pengisian (Cycle Count)**: Membaca instance WMI `root\wmi` -> `BatteryCycleCount` dan menampilkan jumlah siklus aktual laptop.
- **Fail-Safe Fallback**: Menyediakan fungsi mandiri `collect_battery_diagnostics()` di `report_generator.py` untuk pemindaian WMI instan bila tab baterai belum diinisialisasi atau dibuka.
- **Format Laporan Presisi**: Menyajikan keterangan kesehatan baterai yang lengkap dan mudah dipahami di lembar PDF: persentase kesehatan riil, perbandingan mWh, persentase degradasi, dan jumlah siklus.

**Non-Goals:**
- Menjalankan background polling WMI frekuensi tinggi yang memboroskan baterai/CPU.
- Mengubah skema styling Fluent Light UI dari tab baterai yang sudah ada.

## Decisions

### 1. Dual-Tier Data Retrieval (Cache Memory Utama + WMI Fallback)
- **Pilihan**: Cek terlebih dahulu apakah `tab_battery` memiliki data numerik yang valid (`health_pct > 0`). Jika ya, gunakan data memori tersebut secara instan (0 ms latency). Jika tidak, jalankan `collect_battery_diagnostics()` satu kali via WMI.
- **Rasional**: Memberikan performa ekspor laporan PDF tercepat tanpa lag, namun tetap menjamin keakuratan 100% bila teknisi langsung mengekspor PDF segera setelah aplikasi dibuka.

### 2. Penambahan WMI `BatteryCycleCount`
- **Pilihan**: Mengakses `w_wmi.BatteryCycleCount()` di dalam namespace `root\wmi` bersamaan dengan `BatteryStaticData` dan `BatteryFullChargedCapacity`.
- **Rasional**: Windows menyediakan metrik siklus hardware resmi dari BMS baterai laptop melalui WMI ini. Di laptop pengujian, terbukti mengembalikan nilai nyata (misal: 408 siklus).

### 3. Format Keterangan Baterai pada Tabel 2-Kolom PDF
- **Pilihan**:
  - Jika `wear_level_pct > 40%` atau `health_pct < 60%`:
    `<span class='tag-danger'>Baterai Drop / Degradasi {wear:.1f}% (Kesehatan {health:.1f}%)</span><br>&bull; Kapasitas: {full:,} mWh / {design:,} mWh<br>&bull; Siklus Pengisian: {cycle} Siklus (Perlu pertimbangan ganti baterai).`
  - Jika normal / prima:
    `<span class='tag-success'>Kesehatan Baterai {health:.1f}% ({status_label})</span><br>&bull; Kapasitas: {full:,} mWh / {design:,} mWh (Degradasi {wear:.1f}%)<br>&bull; Siklus Pengisian: {cycle} Siklus.`
- **Rasional**: Memberikan transparansi kondisi fisik baterai kepada pemilik unit secara objektif dan profesional sesuai standar sertifikasi FIXNOW.id.

## Risks / Trade-offs

- **[Laptop PC Desktop / Baterai Tanpa Driver WMI]** → *Mitigasi*: Jika query WMI mengembalikan daftar kosong (pada PC Desktop atau baterai aftermarket tanpa chip SMBus terdaftar), sistem mencantumkan keterangan ramah: *"Baterai Tidak Terdeteksi / Desktop PC (Tersambung Listrik AC)"* tanpa memicu crash.
