# Proposal: Akurasi Pelaporan Kesehatan Baterai dan Siklus Pengisian pada Laporan PDF

## Why

Saat ini, laporan diagnosa hardware laptop resmi (PDF) selalu menampilkan status baterai *"Kesehatan Baterai 100% (Sehat)"* dan *"0 Siklus"* secara keliru. Hal ini disebabkan agregator laporan membaca atribut `wear_level_pct` dan `cycle_count` dari `tab_battery`, namun kelas `BatteryHealthTab` tidak pernah menyimpan atribut numerik tersebut ke instance memory (hanya memformat string ke label UI). Selain itu, query siklus pengisian (`BatteryCycleCount`) belum diintegrasikan, sehingga laporan tidak mencerminkan degradasi riil baterai pelanggan (misalnya kesehatan nyata 86.3% dan 408 siklus).

Diperlukan perbaikan arsitektur pelaporan baterai yang super ringan: mengutamakan pembacaan langsung dari cache memori yang sudah ada di `BatteryHealthTab` (latency ~0 ms, 0% CPU), serta menyediakan fallback query WMI mandiri jika tab baterai belum sempat dibuka.

## What Changes

- **Penyimpanan Metrik Terstruktur di `BatteryHealthTab`**: Menyimpan variabel instance `battery_health_pct`, `design_capacity`, `full_charge_capacity`, `wear_level_pct`, dan `cycle_count` langsung pada `BatteryHealthTab` di `main.py`.
- **Integrasi Pembacaan Siklus Pengisian (Cycle Count)**: Mengambil data riil `BatteryCycleCount` dari namespace WMI `root\wmi` dan menampilkannya pada UI tab aplikasi serta laporan PDF.
- **Agregasi Diagnosa Baterai Cerdas & Super Ringan**: Memperbarui `_aggregate_live_diagnostics()` di `report_generator.py` agar membaca langsung atribut instance `tab_battery` tanpa query berulang, dengan fallback pemindaian WMI mandiri bila instance belum tersedia.
- **Penyempurnaan Teks Laporan Baterai pada PDF**: Menampilkan persentase kesehatan riil, perbandingan kapasitas desain vs pengisian penuh, serta jumlah siklus pengisian baterai yang presisi.

## Capabilities

### Modified Capabilities
- `diagnostic-report-pdf`: Memperbarui requirement hasil pengujian Baterai pada tabel laporan PDF agar menyajikan persentase kesehatan riil (Health %), kapasitas aktual mWh, tingkat degradasi (Wear %), dan siklus pengisian (Cycle Count) yang akurat.

## Impact

- `main.py`: `BatteryHealthTab.update_battery_data()` menambahkan pembacaan `BatteryCycleCount()` dan mengekspos atribut numerik instan.
- `report_generator.py`: `_aggregate_live_diagnostics()` membaca atribut baterai terstruktur dan menyertakan fungsi helper mandiri `collect_battery_diagnostics()` sebagai fallback.
- `test_report_export_suite.py`: Menambahkan pengujian akurasi pelaporan metrik baterai (health %, mWh, cycle count) pada hasil dokumen PDF.
