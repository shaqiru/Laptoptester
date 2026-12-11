# Rilis v7.3.0: Diagnostik RAM (`mdsched.exe`) dan Info Tipe Display & Panel LCD (EDID)

Rilis fitur di atas v7.1.1 yang menggabungkan verifikasi RAM fisik melalui Windows Memory Diagnostic (`mdsched.exe`) pada tab **Crash Analyzer** serta inspeksi tipe display dan identitas panel LCD berbasis EDID pada tab **About Laptop** dan laporan PDF. Seluruh change OpenSpec aktif juga telah disinkronkan ke `openspec/specs/` dan diarsipkan.

## Perubahan sejak 7.1.1

- **Diagnostik RAM (`mdsched.exe`) di Crash Analyzer** (`crash_analyzer_feature.py`):
  - Membaca hasil `Microsoft-Windows-MemoryDiagnostics-Results` dari Windows System Event Log secara asinkron lewat `CrashScanWorker` (`1201`/`1101` lolos, `1102`/`1202` error hardware, `1103`/`1104` dibatalkan/tidak selesai, melewati event biner `2001`).
  - Menambahkan tombol **Uji RAM (mdsched.exe)** dengan dialog konfirmasi pre-boot reboot-required dan peluncuran non-blocking via `subprocess.Popen`.
  - Menandai BugCheck terkait RAM (`ram_related`) pada `BugCheckDatabase.analyze_crash()` serta menautkan konteks hasil uji RAM pada panel detail rekomendasi.
- **Informasi Tipe Display & Panel LCD (EDID)** (`fixnow/core/display.py`, `about_laptop_feature.py`, `report_generator.py`):
  - Modul murni `fixnow/core/display.py` mengurai byte EDID dan mengkorelasikan monitor `Active=True` dari WMI `root\wmi` (`WmiMonitorConnectionParams`, `WmiMonitorID`, `WmiMonitorBasicDisplayParams`) dengan Registry EDID, mengurutkan panel internal terlebih dahulu lalu eksternal, serta menandai kode OEM bila firmware menimpa descriptor panel.
  - Kartu baru **Layar & Panel LCD** di tab **About Laptop** lengkap dengan tombol **Salin** (notifikasi toast non-modal), integrasi ke kotak pencarian dan **Salin Spesifikasi**, serta fallback aman ke resolusi aktif bila EDID tidak tersedia.
  - Penyertaan ringkasan display & PNP ID/model panel pada tabel spesifikasi dan baris LCD di laporan PDF A4 (tanpa nomor seri monitor).
- **Perbaikan sebelum paket final**:
  - Tombol **Uji RAM (mdsched.exe)** kini meminta izin Administrator lewat UAC bila FixNow tidak berjalan sebagai Administrator (`mdsched.exe` ber-manifest `requireAdministrator`, sehingga peluncuran biasa selalu gagal dengan WinError 740). UAC yang ditolak tidak lagi memunculkan dialog error.
  - Hasil `MemoryDiagnostics-Results` ditentukan oleh Event ID resmi (`1101`/`1201` lolos, `1102`/`1202` error); teks pesan terlokalisasi dan `Level` 0 tidak lagi membuat hasil lolos terbaca sebagai error.
  - Rasio layar dihitung dari resolusi piksel lebih dahulu; ukuran cm EDID yang dibulatkan dipetakan ke rasio umum terdekat sehingga panel 13–14" 16:9 tidak lagi tampil `31:17` / `29:17`.
- **Sinkronisasi & Arsip OpenSpec**: seluruh change aktif (`add-ram-diagnostic-mdsched`, `add-display-panel-info`, `add-driver-network-port-modules`, `holistic-quality-uplift`, `fast-startup-beta-02`) disinkronkan ke spesifikasi utama (13 spec) dan dipindahkan ke `openspec/changes/archive/`.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-7.3.0\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-7.3.0-portable.zip` | 67,3 MB | `ac1c8a9400045fea97ef4a5e011cab88cae4c410bfb8971532d7f4ddfe2eb2c3` |
| Teknisi | `dist\FixNowTeknisi-7.3.0\FixNowTeknisi.exe` | `dist\FixNowTeknisi-7.3.0-portable.zip` | 68,5 MB | `7cc2eb632e146661f062c31c7e0780e4185cafadbdf6a768e322c9a3ca172bf4` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Installer tidak dibangun (`--no-installer`).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0 (`dist\FixNowDiagnostics-7.3.0\FixNowDiagnostics.exe --self-check` dan `dist\FixNowTeknisi-7.3.0\FixNowTeknisi.exe --self-check`).
- `pytest`: **579 lulus**, 0 gagal, 0 dilewati (termasuk `test_crash_analyzer_suite.py`, `test_display.py`, `test_report_export_suite.py`, `test_version.py`, `test_licenses.py`, `test_ui_audit.py`, `test_ui_lint.py`, `test_ui_theme.py`, dan `test_window_sizes.py` pada skala 1.0 dan 1.25 terhadap folder build `7.3.0`).
- `ruff check`: bersih (`All checks passed!`).
- `main.py --self-check` dari sumber: `OK`, kode keluar 0 pada edisi Publik dan Teknisi.
- `openspec validate --specs --strict`: 13/13 spec lulus tanpa error; `openspec list`: `No active changes found.`

## Belum diuji

- Klik tombol langsung di `.exe` hasil build (hanya `--self-check` yang dijalankan), pemindaian Microsoft Defender, dan installer Inno Setup 6.
- Skenario eksekusi nyata `mdsched.exe` melewati siklus restart pada perangkat dengan RAM bermasalah maupun monitor eksternal ganda secara fisik (diuji via mock WMI/EDID/Event Log).
