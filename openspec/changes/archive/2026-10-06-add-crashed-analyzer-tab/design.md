# Design: Crashed Analyzer Architecture

## Context

Aplikasi FixNow Diagnostics v3.1 Enterprise dibangun menggunakan Python dan PyQt6 dengan arsitektur navigasi vertikal di sidebar. Modul-modul besar dipisahkan secara terstruktur (seperti `storage_feature.py` dan `endurance_feature.py`) dan diintegrasikan ke dalam `MainWindow` di `main.py` menggunakan `QStackedWidget`.

## Goals / Non-Goals

**Goals:**
- Membuat modul independen `crash_analyzer_feature.py` yang mencakup parser minidump murni, database heuristik BugCheck, simulator crash, dan antarmuka UI `CrashAnalyzerTab`.
- Mengintegrasikan tab ke-11 pada sidebar navigasi `main.py` dengan ikon SVG Fluent yang konsisten.
- Parsing berkas minidump secara offline tanpa dependensi pihak ketiga yang berat (zero external dependencies).
- Menyediakan eksekusi simulasi crash instan tanpa hambatan dialog konfirmasi untuk efisiensi teknisi.

**Non-Goals:**
- Mengunduh Microsoft Symbol Server (PDBs) dari internet secara dinamis (aplikasi harus beroperasi 100% offline).
- Menyediakan tombol ekspor laporan terpisah pada tab ini (ekspor data akan disatukan dengan fitur ekspor global aplikasi).

## Decisions

### 1. Ekstraksi Modul Mandiri (`crash_analyzer_feature.py`)
- **Pilihan**: Membuat berkas baru `crash_analyzer_feature.py` dan mengimpor `CrashAnalyzerTab` ke `main.py`.
- **Rasional**: Mencegah membengkaknya `main.py` (yang saat ini sudah ~7.000 baris) dan mempermudah unit testing.
- **Alternatif yang Dipertimbangkan**: Menempatkan kode langsung di `main.py` (ditolak demi clean code).

### 2. Zero-Dependency Minidump & Event Log Engine
- **Pilihan**: Parsing biner header Minidump Windows (`MINIDUMP_HEADER`, signature `PAGE`/`MDMP`) langsung dengan modul bawan `struct`, dikombinasikan dengan pembacaan Event Log System (ID 1001 & 41) via PowerShell `Get-WinEvent`.
- **Rasional**: Menjaga ukuran executable PyInstaller tetap ramping, cepat, dan tidak memerlukan instalasi Windows Debugging SDK.
- **Alternatif yang Dipertimbangkan**: Memanggil utilitas eksternal seperti `dumpchk.exe` atau library pihak ketiga yang besar.

### 3. Simulasi Crash Instan (Crash Test)
- **Pilihan**: Menggunakan pemanggilan Native WinAPI (`ntdll.RtlAdjustPrivilege` + `ntdll.NtRaiseHardError`) atau penulisan registry Windows Keyboard Crash (`kbdhid`/`i8042prt`) untuk memicu BugCheck manual secara instan saat tombol ditekan.
- **Rasional**: Sesuai kebutuhan teknisi di lapangan yang memerlukan tes langsung tanpa dialog countdown/peringatan tambahan.

### 4. Database Heuristik BugCheck Bahasa Indonesia
- **Pilihan**: Menyematkan pemetaan komprehensif lebih dari 30 kode BSOD paling umum (WHEA, VIDEO_TDR, IRQL, DPC_WATCHDOG, KERNEL_SECURITY, dll.) serta pencocokan nama modul driver (`nvlddmkm.sys`, `rtwlanu.sys`, `iaStorA.sys`, `ntoskrnl.exe`, `amdkmdag.sys`).
- **Rasional**: Membantu teknisi segera mengetahui apakah kerusakan bersumber dari hardware (RAM/VRM/GPU) atau software driver.

## Risks / Trade-offs

- **[Risk] Pembacaan direktori `C:\Windows\Minidump` memerlukan hak akses Administrator**  
  → *Mitigation*: FixNow v3.1 sudah dikonfigurasi dengan flag `--uac-admin`. Pada level kode, jika permission error terjadi, UI menampilkan banner peringatan informatif untuk menjalankan aplikasi via *"Run as Administrator"*.
- **[Risk] Laptop mati seketika saat tombol Simulasi Crash ditekan**  
  → *Mitigation*: Hal ini memang perilaku yang diinginkan (*by design*) untuk menguji penulisan dump Windows sesuai arahan teknisi.
