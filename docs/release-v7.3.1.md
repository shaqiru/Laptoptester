# Rilis v7.3.1: Perbaikan Ikon Aplikasi & Taskbar Windows

Rilis perbaikan patch di atas v7.3.0 untuk memastikan ikon aplikasi tampil konsisten di Taskbar Windows 10/11 (baik pada edisi Publik maupun Teknisi serta saat dijalankan dari kode sumber).

## Perubahan sejak 7.3.0

- **Pengaturan Ikon Native Windows** (`fixnow/ui/win_icon.py`, `main.py`):
  - Qt6 mencari resource ikon bernama string `"IDI_ICON1"` saat mendaftarkan class window Win32, sedangkan PyInstaller menyematkan ikon `.exe` pada integer resource ID `1`, sehingga `GCLP_HICON` dan `GCLP_HICONSM` jatuh ke ikon generik `IDI_APPLICATION`.
  - Menambahkan `apply_window_taskbar_icon()` yang membuat `HWND` sebelum `window.show()`, memuat `HICON` dari `app_icon.ico` (dengan fallback ke resource ID `1` saat frozen), menimpa `GCLP_HICON` dan `GCLP_HICONSM` via `SetClassLongPtrW`, mengirim `WM_SETICON` (`ICON_BIG` dan `ICON_SMALL`), serta mengisi properti `PKEY_AppUserModel_ID` dan `PKEY_AppUserModel_RelaunchIconResource` lewat `SHGetPropertyStoreForWindow`.
  - Memusatkan penetapan `AppUserModelID` proses pada `apply_process_app_id()` di `fixnow/ui/win_icon.py`.
- **Pengujian** (`test_win_icon.py`):
  - Menguji variasi `AppUserModelID` per edisi, fallback aman pada platform `offscreen`, decoding `LoadImageW` untuk ukuran 16x16 dan 32x32, serta verifikasi langsung `GCLP_HICON`, `GCLP_HICONSM`, `WM_GETICON`, dan `IPropertyStore` pada proses Qt platform `windows`.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-7.3.1\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-7.3.1-portable.zip` | 68,0 MB | `dfbdf6b6863a72f15c25fef15bd051c657c69bf433665ad878c898bb3e2a64a9` |
| Teknisi | `dist\FixNowTeknisi-7.3.1\FixNowTeknisi.exe` | `dist\FixNowTeknisi-7.3.1-portable.zip` | 69,3 MB | `7d021dab22e0ff850af20705a006dd02408a2532d8a19fd1d1e437aa38258dc4` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Installer tidak dibangun (`--no-installer`).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0 (`dist\FixNowDiagnostics-7.3.1\FixNowDiagnostics.exe --self-check` dan `dist\FixNowTeknisi-7.3.1\FixNowTeknisi.exe --self-check`).
- Uji live `FixNowTeknisi.exe` `7.3.1`: `GCLP_HICON` dan `WM_GETICON` mengarah ke `HICON` FixNow (438 piksel biru pada ukuran 48x48), `PKEY_AppUserModel_ID` dan `PKEY_AppUserModel_RelaunchIconResource` terpasang.
- `pytest`: **583 lulus**, 0 gagal.
- `ruff check`: bersih (`All checks passed!`).
- `main.py --self-check`: `OK`, kode keluar 0.
