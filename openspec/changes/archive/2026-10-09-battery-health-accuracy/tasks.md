# Tasks

## 1. Battery Health Tab Data Exposure

- [x] 1.1 Simpan atribut data numerik baterai terstruktur (`health_pct`, `design_capacity`, `full_charge_capacity`, `wear_level_pct`, `cycle_count`) dan tambahkan pembacaan `BatteryCycleCount` WMI di `BatteryHealthTab.update_battery_data()` pada `main.py`. Verifikasi atribut numerik tersimpan di instance class saat method dijalankan.
- [x] 1.2 Tambahkan card metric Siklus Pengisian (Cycle Count) pada antarmuka UI `BatteryHealthTab` di `main.py` sehingga teknisi dapat melihat siklus baterai secara visual di layar. Verifikasi tampilan label menampilkan jumlah siklus aktual laptop.

## 2. Report Generator Live Diagnostics Aggregation

- [x] 2.1 Buat helper fungsi mandiri `collect_battery_diagnostics()` di `report_generator.py` untuk membaca data WMI baterai secara langsung sebagai pengaman fallback jika tab UI belum aktif. Verifikasi fungsi mengembalikan dict metrik baterai yang valid.
- [x] 2.2 Perbarui `_aggregate_live_diagnostics()` di `report_generator.py` untuk mengutamakan pembacaan instan dari `tab_battery` dengan fallback `collect_battery_diagnostics()`, serta format deskripsi HTML baterai pada PDF dengan persentase riil, mWh, dan jumlah siklus. Verifikasi teks hasil diagnosa menyajikan persentase kesehatan riil dan siklus pengisian asli.

## 3. Testing & Verification

- [x] 3.1 Perbarui dan jalankan `test_report_export_suite.py` untuk memverifikasi keakuratan data baterai (bukan 100% dan bukan 0 siklus pada unit dengan degradasi), serta memastikan proses ekspor PDF berjalan normal.
- [x] 3.2 Lakukan verifikasi validasi OpenSpec CLI (`openspec validate battery-health-accuracy`) untuk memastikan konsistensi artefak spesifikasi.
