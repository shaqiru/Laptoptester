# Proposal

## Why

Pengujian RAM yang ditulis sendiri di Windows user-mode (terutama proses Python non-admin) tidak dapat menyentuh memori kernel maupun area memori yang dipakai proses lain, serta alokasi besar rentan masuk ke kompresi memori atau pagefile sehingga berisiko memberi **hasil lolos palsu** (*false pass*) pada modul RAM yang sebenarnya rusak di alamat fisik lain. Sebagai gantinya, Windows sudah menyediakan **Windows Memory Diagnostic (`mdsched.exe`)** yang berjalan di luar OS (*pre-boot*) pada level fisik dan mencatat hasilnya ke Windows Event Log (`MemoryDiagnostics-Results`). Integrasi peluncuran `mdsched.exe` dan pembacaan hasil `MemoryDiagnostics-Results` ke dalam `crash_analyzer_feature.py` (khususnya saat bugcheck mengarah ke memori) memberikan alur uji RAM yang akurat secara teknis tanpa menambah beban atau hasil menyesatkan.

## What Changes

- Menambahkan pembacaan hasil Windows Memory Diagnostic dari Windows System Event Log (`ProviderName='Microsoft-Windows-MemoryDiagnostics-Results'`, Event ID `1201` / `1101` untuk lolos, `1202` / `1102` untuk error) di `crash_analyzer_feature.py`.
- Menampilkan ringkasan status hasil uji RAM terakhir (tanggal, hasil: Lolos / Terdeteksi Error / Belum Pernah Dijalankan / Tidak Terbaca) pada `CrashAnalyzerTab` serta menautkannya secara kontekstual saat hasil analisis crash mengarah ke kategori RAM / memori.
- Menyediakan aksi peluncuran `mdsched.exe` (Windows Memory Diagnostic) dari `CrashAnalyzerTab` dengan dialog konfirmasi dan penjelasan kepada teknisi bahwa pengujian berjalan pada saat restart berikutnya (*reboot-required*) dan hasilnya dapat dibaca kembali setelah masuk Windows.
- Memperbarui rekomendasi pada `BugCheckDatabase` yang mengarah ke kerusakan RAM/memori agar menyertakan arahan langsung untuk menjalankan `mdsched.exe` melalui tombol terintegrasi atau memeriksa hasil `MemoryDiagnostics-Results`.

## Capabilities

### New Capabilities

(Tidak ada capability baru; seluruh perilaku berada di bawah domain `crash-analyzer`.)

### Modified Capabilities

- `crash-analyzer`: Menambahkan kapabilitas pembacaan Event Log `MemoryDiagnostics-Results` dan peluncuran terkontrol `mdsched.exe` untuk verifikasi kesehatan RAM fisik saat analisis crash mengarah ke memori.

## Impact

- `FixNowDiagnostic-V5/crash_analyzer_feature.py`: Penambahan parser Event Log `MemoryDiagnostics-Results` di `MinidumpDecoder` (atau helper terkait), integrasi status & tombol peluncuran `mdsched.exe` di `CrashAnalyzerTab`, serta penyesuaian deteksi indikasi RAM pada hasil analisis bugcheck.
- `FixNowDiagnostic-V5/test_crash_analyzer_suite.py`: Penambahan unit test untuk parsing `MemoryDiagnostics-Results`, deteksi bugcheck kategori memori, dan guard konfirmasi peluncuran `mdsched.exe` (dengan mocking subprocess).
- Tidak ada dependensi eksternal baru; menggunakan utilitas bawaan Windows (`mdsched.exe` dan PowerShell `Get-WinEvent`).
