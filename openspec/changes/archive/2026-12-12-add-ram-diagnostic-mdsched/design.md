# Design

## Context

`FixNowDiagnostic-V5/crash_analyzer_feature.py` saat ini sudah memiliki `MinidumpDecoder.read_event_log_crashes()` yang memanggil PowerShell `Get-WinEvent` untuk membaca Event ID `1001` dan `41` dari log `System`, `BugCheckDatabase` untuk mengklasifikasikan kode BSOD (termasuk kategori `"RAM / Manajemen Memori"` dan `"RAM / Driver Cache"`), serta `CrashAnalyzerTab` dengan `CrashScanWorker(QThread)` untuk pemindaian asinkron.

Lihat `proposal.md` untuk alasan teknis mengapa uji RAM tidak dibuat di user-mode Python.

## Goals / Non-Goals

**Goals:**
- Membaca hasil Windows Memory Diagnostic (`Microsoft-Windows-MemoryDiagnostics-Results`) dari System Event Log secara asinkron tanpa memblokir UI.
- Menyediakan tombol/aksi peluncuran `mdsched.exe` dengan dialog konfirmasi eksplisit di `CrashAnalyzerTab`.
- Mengaitkan hasil `MemoryDiagnostics-Results` secara kontekstual pada detail rekomendasi ketika bugcheck yang dipilih mengarah ke masalah RAM/memori.

**Non-Goals:**
- Tidak membuat stress test / alokasi memori user-mode Python sendiri.
- Tidak memaksa restart otomatis via `shutdown /r`; `mdsched.exe` sendiri yang menyediakan pilihan *"Restart now and check for problems"* atau *"Check for problems the next time I start my computer"* kepada teknisi.
- Tidak membuat tab sidebar baru; fitur diintegrasikan ke dalam tab **Crash Analyzer** yang sudah ada.

## Decisions

### 1. Sumber Data Hasil Uji RAM: `Get-WinEvent` pada `System` Log
- **Keputusan**: Menambahkan metode `read_memory_diagnostics_results(max_events: int = 5)` (atau terintegrasi di `MinidumpDecoder`) menggunakan pola PowerShell `-EncodedCommand` yang sama dengan `read_event_log_crashes()`, memfilter `LogName='System'` dan `ProviderName='Microsoft-Windows-MemoryDiagnostics-Results'`.
- **Rasional**: Event Log `System` untuk provider `Microsoft-Windows-MemoryDiagnostics-Results` (Event ID `1201`/`1101` untuk hasil lolos, `1202`/`1102` untuk error hardware, `1103`/`1104` untuk dibatalkan/tidak selesai, dan `2001` untuk data biner mentah yang dilewati bila ada event hasil) dapat dibaca tanpa modul Python eksternal tambahan dan konsisten dengan arsitektur `crash_analyzer_feature.py`.
- **Alternatif**: Menggunakan `win32evtlog` (`pywin32`), namun tidak semua environment/build menggunakan `pywin32` untuk parsing XML EventData modern, sedangkan `Get-WinEvent` + `ConvertTo-Json` sudah terbukti stabil di proyek ini.

### 2. Klasifikasi Status Hasil Uji RAM
- **Keputusan**: Mengembalikan struktur dict terstandar: `status` (`"passed"`, `"error_detected"`, `"not_run"`, `"unavailable"`), `timestamp`, `event_id`, `summary`, dan `raw_message`. Deteksi error memeriksa Event ID (`1102`/`1202` atau kata kunci `"detected hardware problems"` / `"error"` di `Message` vs `"no errors"` / `"tidak ada kesalahan"`, serta `1101`/`1201` untuk lolos).
- **Rasional**: Pesan Event Log Windows bisa berbahasa Inggris maupun Indonesia tergantung locale OS; memeriksa kombinasi Event ID dan pola kata kunci bilingual mencegah salah tafsir.

### 3. Peluncuran `mdsched.exe` dengan `subprocess.Popen` Non-Blocking
- **Keputusan**: Meluncurkan `mdsched.exe` (via `os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "mdsched.exe")` atau `"mdsched.exe"`) menggunakan `subprocess.Popen` setelah konfirmasi `QMessageBox`.
- **Rasional**: `mdsched.exe` adalah aplikasi GUI interaktif Windows yang bisa meminta elevasi UAC; `Popen` tidak membekukan event loop PySide6 dan tidak menunggu user menutup dialog Windows Memory Diagnostic.

### 4. Penandaan BugCheck Kategori Memori
- **Keputusan**: Menambahkan flag/penanda `ram_related: bool` pada output `BugCheckDatabase.analyze_crash()` (berdasarkan kategori yang mengandung `"RAM"` atau `"Memori"`, atau daftar kode BugCheck memori seperti `0x1A`, `0x50`, `0x4E`, `0x7F`, `0x109`, `0x12B`, dll.).
- **Rasional**: Memungkinkan `CrashAnalyzerTab` menampilkan banner/konteks hasil `MemoryDiagnostics-Results` dan tombol cepat *"Jalankan Uji RAM (mdsched.exe)"* tepat saat teknisi memeriksa BSOD yang dicurigai akibat RAM.

## Risks / Trade-offs

- **[Locale OS Berbeda] Pesan Event Log `MemoryDiagnostics-Results` menggunakan bahasa sistem Windows (EN/ID/lainnya)** → Mitigasi: Gunakan Event ID (`1201`/`1101` lolos, `1202`/`1102` error) dan `LevelDisplayName` / `Level` integer selain pencocokan teks EN/ID.
- **[UAC / Non-Admin] Peluncuran `mdsched.exe` dari proses non-admin memicu prompt UAC atau gagal jika dibatalkan** → Mitigasi: Tangani `OSError` / `PermissionError` dengan pesan ramah pada `QMessageBox.warning` agar aplikasi tidak crash.
- **[Timeout PowerShell] Query Event Log pada mesin lambat** → Mitigasi: Jalankan di dalam `CrashScanWorker` (thread latar belakang) dengan `timeout=8` dan fallback status `"unavailable"` jika gagal.
