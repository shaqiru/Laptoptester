# Proposal

## Why

Pengujian kecepatan benchmark storage saat ini (SQLDiskMark / CDM) selesai terlalu cepat (0.2–0.4 detik pada drive NVMe modern) karena berbasis ukuran blok statis dan kuota operasi kecil. Pengujian kilat ini hanya menangkap lonjakan SLC-cache sesaat, bukan performa *sustained* sebenarnya. Diperlukan algoritma pengukuran berbasis waktu berkelanjutan (sustained 10 detik per sub-test) dan telemetri langsung (*live update*) agar hasil akurat, stabil, dan sebanding dengan pengujian industri seperti CrystalDiskMark.

## What Changes

- Mengubah algoritma eksekusi benchmark Sequential (SEQ1M Q8T1 & Q1T1) menjadi time-bounded continuous circular I/O selama 10 detik penuh per sub-test.
- Mengubah algoritma Random 4K (RND4K Q32T1 & Q1T1) dari kuota operasi statis (1.200/4.000 ops) menjadi continuous random seek berbasis waktu selama 10 detik penuh per sub-test.
- Menambahkan fase warm-up 0.5 detik pada awal tiap sub-test untuk menstabilkan buffer controller drive sebelum pencatatan metrik.
- Mengirimkan update throughput kecepatan secara berkala (tiap ~250–500 ms) ke antarmuka pengguna agar tabel metrik ter-update secara *live* selama pengujian berlangsung.
- Mengunci nilai throughput stabil/puncak (*peak sustained*) pada akhir jendela 10 detik untuk tiap sub-test.

## Capabilities

### New Capabilities
*(Tidak ada capability baru)*

### Modified Capabilities
- `storage-diagnostics`: Memperbarui requirement pengujian performa benchmark agar menggunakan algoritma sustained berbasis durasi waktu (10 detik per pass) dan telemetri throughput live.

## Impact

- Modul terdampak: `CdmBenchmarkWorker` dan `SQLDiskMarkWidget` di `main.py`.
- Tidak ada penambahan dependensi pihak ketiga baru (tetap menggunakan Win32 Kernel32 unbuffered direct I/O).
- File temporer `.fixnow_cdm_speedtest.tmp` tetap dibersihkan secara aman setelah pengujian selesai atau dibatalkan.
