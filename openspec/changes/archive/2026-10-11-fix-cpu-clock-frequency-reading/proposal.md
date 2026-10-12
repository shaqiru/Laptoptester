# Proposal: Fix CPU Clock Frequency Reading

## Why

Pada prosesor modern berarsitektur heterogen atau dengan Time Stamp Counter (TSC) yang terpisah dari base clock (seperti Intel Core Generasi ke-12 i5-1235U), aplikasi LaptopTester membaca Base Clock yang keliru (2.50 GHz dari Registry `~MHz`, padahal base clock resmi adalah 1.30 GHz). Akibatnya, kalkulasi frekuensi clock aktual CPU (`(Base_MHz * %_Performance) / 100`) terinflasi hingga 1.92x lipat (misal menampilkan 3.62 GHz saat Windows Task Manager menampilkan 1.89 GHz). Perubahan ini diperlukan agar telemetri frekuensi clock CPU dan indikator throttling akurat, konsisten, serta identik dengan Task Manager di seluruh generasi prosesor laptop dan komputer desktop.

## What Changes

- Mengganti prioritas penentuan Base Clock CPU (`base_mhz`) pada `DynamicCpuFrequencyReader`:
  - **Tier 1 (Utama)**: Menggunakan Windows Performance Data Helper (PDH) Counter `\Processor Information(_Total)\Processor Frequency` yang langsung mengembalikan frekuensi nominal dasar (Base Clock) resmi yang dipakai Task Manager.
  - **Tier 2 (Fallback Win32)**: Menggunakan Windows Power Management API murni (`CallNtPowerInformation` dengan struktur `PROCESSOR_POWER_INFORMATION.MaxMhz`) yang didukung sejak Windows XP.
  - **Tier 3 (Fallback WMI/psutil)**: Menggunakan WMI `Win32_Processor.MaxClockSpeed` atau `psutil.cpu_freq().max`.
  - **Tier 4 (Fallback Terakhir)**: Fallback Registry `HARDWARE\DESCRIPTION\System\CentralProcessor\0\~MHz` hanya jika semua sumber resmi di atas tidak tersedia.
- Menghapus aturan keliru `if self.base_mhz <= 1300.0:` yang sebelumnya memblokir pembacaan base clock prosesor ultra-low voltage / modern yang memang memiliki base clock $\le 1.30\text{ GHz}$.
- Memperbarui tampilan label sub-info di antarmuka thermal/stress monitor agar menampilkan informasi Base Clock yang valid dan dinamika perubahannya.
- Memastikan pembersihan query PDH (`CloseQuery`) dilakukan secara aman tanpa kebocoran handle memori.

## Capabilities

### New Capabilities
- `cpu-frequency-telemetry`: Menyediakan telemetri frekuensi clock CPU real-time yang akurat, dinamis, dan sinkron dengan Task Manager di seluruh generasi prosesor menggunakan hierarki multi-tier (PDH counter, Windows Power API, WMI, psutil, dan Registry fallback).

### Modified Capabilities
- `laptop-hardware-specifications`: Menyesuaikan pelaporan Base Clock CPU agar merefleksikan base clock nominal resmi hardware secara konsisten, bukan nilai estimasi TSC registry.

## Impact

- **Affected Code**: `main.py` (`DynamicCpuFrequencyReader`, `ThermalCpuStressTab._on_dynamic_tick`), modul hardware specs jika terkait (`about_laptop_feature.py`), dan suite pengujian QA (`test_qa_suite.py`).
- **APIs/Dependencies**: Windows Performance Data Helper (`win32pdh`), `ctypes` (`powrprof.dll`), WMI, dan `psutil`.
- **Breaking Changes**: Tidak ada breaking change terhadap antarmuka atau penyimpanan data.
