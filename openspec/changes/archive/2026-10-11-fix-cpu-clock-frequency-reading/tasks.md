# Tasks

## 1. Implement Multi-Tier Base Clock Detection

- [x] 1.1 Implementasi pembacaan Base Clock dari PDH counter `\Processor Information(_Total)\Processor Frequency` di `DynamicCpuFrequencyReader.__init__` dan verifikasi nilai mengembalikan frekuensi resmi (misal 1300 MHz pada i5-1235U)
- [x] 1.2 Implementasi fallback Tier 2 menggunakan `ctypes` ke `CallNtPowerInformation` (`powrprof.dll`) membaca `PROCESSOR_POWER_INFORMATION.MaxMhz` dan verifikasi fungsi fallback mengembalikan nilai integer valid saat query PDH disimulasikan gagal
- [x] 1.3 Perbaiki fallback Tier 3 (WMI / psutil) serta hapus pembatasan semu `if self.base_mhz <= 1300.0` dan verifikasi base clock tidak lagi terdistorsi oleh registry TSC 2496 MHz

## 2. Dynamic Clock Speed Calculation & UI Integration

- [x] 2.1 Perbarui method `get_current_ghz()` dan pembersihan handle PDH di `DynamicCpuFrequencyReader` agar sinkron dengan Task Manager, lalu verifikasi perhitungannya menghasilkan clock speed ~1.89 GHz (bukan 3.62 GHz) saat idle/load normal
- [x] 2.2 Perbarui teks label kartu frekuensi clock di `ThermalCpuStressTab` (`sub_freq_info`) agar menampilkan `Base: <base_ghz> GHz | Turbo Dinamis` dengan nilai base clock resmi yang akurat
- [x] 2.3 Perbarui pengecekan komponen CPU di modul spesifikasi perangkat (`about_laptop_feature.py`) jika membaca base clock agar selaras dengan data nominal resmi

## 3. Verification & Diagnostic Regression Testing

- [x] 3.1 Jalankan skrip diagnostik mandiri untuk memverifikasi akurasi `DynamicCpuFrequencyReader` terhadap Task Manager dan verifikasi tidak terjadi crash saat diinisialisasi
- [x] 3.2 Jalankan unit test / QA suite (`test_qa_suite.py`) dan verifikasi seluruh pengujian lolos tanpa regresi
