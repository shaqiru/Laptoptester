# Design: Multi-Tier Dynamic CPU Clock Frequency Reader

## Context

Lihat `proposal.md` untuk latar belakang permasalahan. Saat ini `DynamicCpuFrequencyReader` di `main.py` mengandalkan pembacaan `~MHz` dari registry `HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0`. Pada CPU modern (Intel Gen-12+ Alder Lake / Raptor Lake, AMD Zen 4/5), registry tersebut merefleksikan frekuensi TSC (Time Stamp Counter) bukan base clock resmi prosesor. Akibatnya, nilai dasar terdeteksi 2496 MHz padahal seharusnya 1300 MHz pada i5-1235U, melipatgandakan hasil pembacaan clock aktual hingga 3.62 GHz (dibandingkan 1.89 GHz di Task Manager).

## Goals / Non-Goals

**Goals:**
- Mengimplementasikan hierarki multi-tier perolehan nominal Base Clock CPU: PDH Counter $\rightarrow$ `CallNtPowerInformation` $\rightarrow$ WMI $\rightarrow$ `psutil` $\rightarrow$ Registry fallback.
- Menghapus batas semu `self.base_mhz <= 1300.0` agar CPU hemat daya (base clock 0.8 - 1.3 GHz) terbaca presisi.
- Memastikan performa query non-blocking (< 1ms saat running, inisialisasi cepat).
- Memastikan kompatibilitas universal: CPU jadul (Core 2 Duo, Gen 1-6) hingga CPU modern (Gen 12-14, Core Ultra, Ryzen 9000, ARM64).

**Non-Goals:**
- Mengubah arsitektur multithreading stress test loop hashing sha256.
- Menulis driver kernel pihak ketiga (seperti WinRing0) untuk membaca register MSR CPU secara langsung. Kita tetap menggunakan API resmi Windows NT tanpa perlu instalasi driver eksternal.

## Decisions

### Keputusan 1: Memprioritaskan PDH `Processor Frequency` Counter
- **Pilihan**: Mengambil Base Clock dari PDH counter `\Processor Information(_Total)\Processor Frequency` bersamaan dengan `\Processor Information(_Total)\% Processor Performance`.
- **Rasional**: Counter ini merupakan counter resmi yang dipakai Windows Performance Monitor dan Task Manager. Nilainya langsung merefleksikan frekuensi dasar resmi (misal 1300.0 MHz).
- **Alternatif**: Hanya menggunakan WMI `Win32_Processor.MaxClockSpeed` (ditolak karena WMI query lambat, memakan waktu puluhan hingga ratusan milidetik dan bisa membebani startup aplikasi).

### Keputusan 2: Windows Power Management API (`CallNtPowerInformation`) sebagai Tier 2
- **Pilihan**: Menggunakan `ctypes.windll.powrprof.CallNtPowerInformation(11, ...)` (`ProcessorInformation`) untuk membaca `PROCESSOR_POWER_INFORMATION.MaxMhz`.
- **Rasional**: Sangat cepat (< 0.01ms), tidak bergantung pada database performance counter Windows yang sewaktu-waktu bisa corrupt di mesin pengguna tertentu, dan didukung penuh sejak Windows XP hingga Windows 11.
- **Alternatif**: Mengandalkan `psutil.cpu_freq().max` saja (diterima sebagai Tier 3/pembungkus pelengkap).

### Keputusan 3: Penataan Ulang Inisialisasi & Fallback `base_mhz`
- **Pilihan**:
  1. Coba baca `\Processor Information(_Total)\Processor Frequency` via PDH.
  2. Jika $\le 200$ atau gagal, panggil `CallNtPowerInformation` (`MaxMhz`).
  3. Jika masih gagal, panggil `psutil.cpu_freq().max` / `Win32_Processor`.
  4. Fallback terakhir: Registry `~MHz`.
- **Rasional**: Memastikan jika PDH mati/corrupt, aplikasi tetap mendapatkan base clock akurat dari kernel tanpa distorsi registry.

## Risks / Trade-offs

- **[Risk] PDH Counter corrupt atau dinonaktifkan di registry Windows (Disable Performance Counters)**
  $\rightarrow$ *Mitigasi*: Otomatis fallback ke `CallNtPowerInformation` dan `psutil` yang langsung memanggil API kernel Windows tanpa melalui PDH subsystem.
- **[Risk] CPU multi-socket atau prosesor heterogen melaporkan base clock berbeda antar core**
  $\rightarrow$ *Mitigasi*: Gunakan counter instance `_Total` untuk agregasi konsisten seperti Task Manager, atau ambil nilai maksimum dari `PROCESSOR_POWER_INFORMATION` core 0 (P-Core utama).
