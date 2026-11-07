# Rilis v6.4.0: tab Windows Update (Teknisi) dan pengaman sistem

Versi minor di atas 6.3.0.

## Yang baru

- **Tab Windows Update**, hanya di edisi Teknisi: jeda 35 hari, Mode 1 (jeda sampai 2077), Mode 2 (Total Lockdown), blokir driver otomatis, pembersih cache, dan pemulihan kondisi awal. Cadangan dan `riwayat.log` disimpan di `%ProgramData%\FixNow.id\Win11UpdateBlocker\`.
- Tool mandiri `Win11UpdateBlocker.exe` 1.3.0.0 ikut di bundle Teknisi (`_internal\tools\`). Asal-usul dan checksumnya ada di [tools/Win11UpdateBlocker.md](../tools/Win11UpdateBlocker.md).
- **Simulasi BSOD** hanya ada di edisi Teknisi dan meminta konfirmasi sebelum dijalankan.
- **Sensor suhu CPU**: pembaca langsung PawnIO (Intel DTS MSR / AMD SMN) yang modulnya dipilih menurut vendor CPU. Thread sensor tidak berhenti lagi bila satu iterasi gagal.

## Perbaikan

- Aksi Windows Update dibatalkan bila cadangan kondisi awal gagal disimpan.
- Kunci registri yang terproteksi (WaaSMedicSvc) tidak disentuh bila ACL aslinya tidak bisa dibaca. Kegagalan memulihkan ACL ditampilkan lewat dialog dan menandai aksi gagal.
- `ntsecuritycon.KEY_ALL_ACCESS` (atribut ini tidak ada) diganti `winreg.KEY_ALL_ACCESS`. Sebelumnya setiap perubahan WaaSMedicSvc melempar `AttributeError` dan UI tab bisa macet dalam keadaan nonaktif.
- Path pengembang yang ditulis langsung untuk tool mandiri dihapus.
- `test_experimental_thermal::test_01_driverless_isolation` kini memeriksa modul di proses terpisah sehingga tidak lagi bergantung urutan uji.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-6.4.0\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-6.4.0-portable.zip` | 69,4 MB | `7bf0eac71d17e53b45c07e6eba6179909e7f65f2920e4e3d2a6fe975ced48234` |
| Teknisi | `dist\FixNowTeknisi-6.4.0\FixNowTeknisi.exe` | `dist\FixNowTeknisi-6.4.0-portable.zip` | 70,7 MB | `ce4b4b7679a5400fc7a82a0a8401393ab79ec627d88667736e1de9b8160efebc` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Installer tidak dibangun (`--no-installer`).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0. Folder audio sesuai edisi (`Suara_NCS` di publik, `Suara` di teknisi).
- `Win11UpdateBlocker.exe` hanya ada di build Teknisi.
- `pytest`: 465 lulus, 1 dilewati (uji folder rilis, lulus setelah build: `test_licenses.py` 7 lulus). `ruff check`: bersih.

## Belum diuji

- Mode 1, Mode 2, dan pemulihan Windows Update di Windows sungguhan sebagai Administrator; jalur ACL WaaSMedicSvc baru diuji dengan tiruan.
- Pembaca langsung PawnIO di perangkat Intel dan AMD nyata.
- Klik tombol di `.exe` hasil build (hanya `--self-check`), pemindaian Microsoft Defender, dan installer.
