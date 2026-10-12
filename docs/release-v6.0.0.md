# Rilis v6.0.0: hasil verifikasi

Diisi di laptop pengembangan (Lenovo IdeaPad Flex 5 14IAU7, Intel Core i5-1235U, Windows 11 build 26300, akun non-admin) pada 13 Okt 2026. Bagian yang butuh perangkat lain ditandai belum diuji; jangan dianggap lulus.

## Build

| | |
|---|---|
| Perintah | `.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm FixNowDiagnostics.spec` (atau `build_exe.bat`) |
| Hasil | `dist\FixNowDiagnostics-6.0.0\FixNowDiagnostics.exe`, mode `--onedir`, tanpa UPX, manifest `asInvoker` |
| Ukuran folder | 159,2 MB |
| ZIP portable | `FixNowDiagnostics-6.0.0-portable.zip`, 70,7 MB, SHA-256 `ac524bf9fdbdfe6aa3af4301b86e95cd0f7c2365137af33fc029dbf5d2bbf545` |
| `FixNowDiagnostics.exe --self-check` | Kode keluar 0. Semua modul terimpor, berkas data (ikon, `_lhm_lib`, `Suara`) ada, `SensorHub` aktif dengan sumber `cpu_freq`, `gpu`, `thermal` |
| Folder `licenses\` di dalam build | Ada (`THIRD_PARTY.md` dan teks lisensi) |
| Berkas `.sys`, `.inf`, `.cat` di dalam build | 0 |
| Microsoft Defender (`MpCmdRun -Scan -ScanType 3`, mesin 1.1.26080.3, tanda tangan 1.459.688.0) | Folder rilis dan ZIP: "found no threats" |
| Installer Inno Setup | **Ditunda atas keputusan pemilik produk (13 Okt 2026): rilis hanya ZIP portable.** Tidak dibangun: Inno Setup 6 tidak terpasang di laptop ini. Skrip `installer\FixNowDiagnostics.iss` dan `tools\make_release.py` siap; uji `test_release_tooling.py` memeriksa `MinVersion=10.0.17763` dan `ArchitecturesAllowed=x64compatible`. Pemindaian Defender atas installer dan uji tolak di Windows 7 atau 32-bit menunggu |

## Uji otomatis

| | |
|---|---|
| `pytest` | 241 lulus, 0 gagal |
| `ruff check` (`ruff.toml`: E, F, B, BLE001, S110) | Bersih |
| Probe parity (`tools\parity_probe.py`) | 59 Lulus, 2 N/A (dual GPU, HDD: perangkat tidak ada), 0 Gagal dari 61 baris |
| Peta baris ke uji | `docs\parity-tests.json`; `test_parity_matrix.py` memastikan tiap baris punya uji otomatis atau langkah manual |

## Matriks perangkat (design D9)

| # | Perangkat | Status | Catatan |
|---|---|---|---|
| 1 | Intel Core generasi 1-3 | Belum diuji | Perangkat tidak tersedia |
| 2 | Intel generasi 12+ hybrid | Lulus otomatis | Laptop ini (i5-1235U). Uji asap manual 12 modul pada build ini belum dilakukan; checklist: `docs\checklist-manual-2.2.md` |
| 3 | AMD E1 (Bobcat atau Jaguar) | Belum diuji | Perangkat tidak tersedia. Bukti instruction set: `docs\compat-notes.md` |
| 4 | AMD Ryzen | Belum diuji | Perangkat tidak tersedia |
| 5 | PC desktop tanpa baterai | Belum diuji | Tab Battery tanpa baterai diuji dengan sumber tiruan (`test_hub_injection.py`) |
| 6 | VM Windows 10 berbahasa non-Inggris | Belum diuji | Counter PDH memakai `AddEnglishCounter` (`test_pdh.py`) |
| 7 | Akun non-admin | Lulus | Seluruh uji, probe, dan build dijalankan dengan akun non-admin |
| 8 | Layar 1366x768 @125% | Lulus (emulasi) | `tools\layout_check.py` pada skala 100, 125, 150, dan 200%: tidak ada teks terpotong atau widget keluar jendela. Layar fisik belum diuji |

## Gerbang rilis

Belum terpenuhi. Yang menahan:

1. Perangkat 1, 3, 4, 5, 6 belum diuji (butuh perangkat atau VM).
2. Installer belum dibangun dan dipindai (butuh Inno Setup 6).
3. Kelompok 5 (struktur: protokol tab, lazy-loading, ekstraksi paket) belum selesai. `FixNowDiagnostics.spec` menyebut modul fitur lama di `hiddenimports`; setelah ekstraksi, daftar itu dan `fixnow\core\selfcheck.py` perlu mengikuti nama modul baru. `--self-check` akan menangkap modul yang terlewat.
4. Tag `v6.0.0` belum dibuat.
