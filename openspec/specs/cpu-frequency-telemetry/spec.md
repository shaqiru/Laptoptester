# cpu-frequency-telemetry Specification

## Purpose
Menyediakan telemetri frekuensi clock CPU real-time yang akurat, dinamis, dan sinkron dengan Task Manager di seluruh generasi prosesor menggunakan hierarki multi-tier (PDH counter, Windows Power API, WMI, psutil, dan Registry fallback).

## Requirements

### Requirement: Multi-Tier Nominal Base Clock Detection
Sistem SHALL mendeteksi frekuensi dasar (nominal Base Clock) CPU menggunakan hierarki multi-tier dengan memprioritaskan counter PDH `\Processor Information(_Total)\Processor Frequency` atau `CallNtPowerInformation` sebelum beralih ke WMI, psutil, dan fallback Registry `~MHz`.

#### Scenario: Deteksi Base Clock pada prosesor arsitektur hybrid modern
- **WHEN** aplikasi diinisialisasi pada prosesor dengan arsitektur hybrid atau decoupled TSC (seperti Intel Gen-12 ke atas)
- **THEN** sistem memperoleh base clock resmi prosesor (misalnya 1.30 GHz untuk i5-1235U) dan mengabaikan frekuensi TSC registry yang terdistorsi

#### Scenario: Fallback bertingkat saat counter PDH tidak tersedia
- **WHEN** query PDH gagal atau mengembalikan nilai nol/tidak valid
- **THEN** sistem beralih secara berurutan ke `CallNtPowerInformation`, WMI `Win32_Processor.MaxClockSpeed`, `psutil.cpu_freq().max`, hingga fallback Registry tanpa menimbulkan crash

### Requirement: Task Manager Synchronized Dynamic Frequency Calculation
Sistem SHALL menghitung frekuensi clock aktual CPU secara real-time setiap detik menggunakan formula rasio performa prosesor terhadap frekuensi dasar resmi (`(Base_MHz * %_Performance) / 100 / 1000`) sehingga nilai GHz yang ditampilkan identik dengan Windows Task Manager.

#### Scenario: Pembacaan frekuensi real-time saat kondisi idle dan load
- **WHEN** beban prosesor berfluktuasi dari mode hemat daya idle hingga Turbo Boost aktif
- **THEN** frekuensi clock yang disajikan pada kartu KPI antarmuka termal bergeser secara dinamis sesuai frekuensi clock aktual di Task Manager

#### Scenario: Akurasi baseline throttling selama stress test
- **WHEN** pengujian CPU stress test dijalankan
- **THEN** baseline frekuensi dan persentase efisiensi performa dihitung berdasarkan frekuensi aktual yang valid untuk mendeteksi thermal throttling secara presisi
