# Rilis v7.1.1: Pembersihan Tab Driver & Perangkat dan Uji Port

Rilis tambalan di atas 7.1.0. Menghapus modul **Driver & Perangkat** dan **Uji Port** karena tidak terpakai, sehingga total modul menjadi 14 dan ukuran paket berkurang. Tab **Jaringan** (termasuk kartu **Wi-Fi di Sekitar** dari v7.1.0) dipertahankan penuh.

## Perubahan sejak 7.1.0

- **Penghapusan tab Driver & Perangkat dan Uji Port**: modul `driver_feature.py`, `port_test_feature.py`, `fixnow/core/port_probes.py`, `fixnow/core/port_session.py`, `fixnow/core/usb_speed.py`, `fixnow/ui/device_events.py`, `tools/usb_speed_spike.py`, berkas uji terkait, serta tangkapan layarnya dihapus.
- **Navigasi & indeks tab**: total tab menjadi 14 (`TAB_NETWORK` pindah dari indeks 14 ke 13; indeks Windows Update 11 dan About Laptop 12 tetap tidak berubah).
- **Laporan PDF**: baris "Driver & Perangkat" dan "Port & Konektor" dihapus dari laporan PDF; baris "Jaringan" tetap ada (termasuk status Bluetooth dari `read_pnp_devices` di `fixnow/core/devices.py`).
- **Dokumentasi & spec**: `README.md`, `docs/ui-changes.md`, `docs/compat-notes.md`, dan change OpenSpec `add-driver-network-port-modules` diperbarui menyesuaikan penghapusan kedua tab.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-7.1.1\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-7.1.1-portable.zip` | 68,0 MB | `05e4c77df5c8181ab54b7b41aeac9791078a3d39112690c021db8f9c9a2b7005` |
| Teknisi | `dist\FixNowTeknisi-7.1.1\FixNowTeknisi.exe` | `dist\FixNowTeknisi-7.1.1-portable.zip` | 69,2 MB | `3d41878962b1af5fcbf7044cf730d29ce59c9772cfc45161a1c9d4d28c77bf48` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Installer tidak dibangun (`--no-installer`, `ISCC.exe` tidak terpasang).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0 (`Self-check lulus` di log). Folder audio sesuai edisi (`Suara_NCS` di publik, `Suara` di teknisi); `Win11UpdateBlocker.exe` hanya ada di build Teknisi.
- `pytest`: 560 lulus, 0 gagal, 0 dilewati (termasuk `test_licenses.py::test_built_release_has_no_gpl_only_qt_and_ships_licenses` terhadap folder build `7.1.1`).
- `ruff check`: bersih (`All checks passed!`).
- `main.py --self-check` dari sumber: kode keluar 0 pada edisi Teknisi dan Publik.
- `tools/layout_check.py` pada skala 1.0 dan 1.25: seluruh 14 tab dan `chrome` bersih tanpa isu tata letak.

## Belum diuji

- Klik tombol langsung di `.exe` hasil build (hanya `--self-check` yang dijalankan), pemindaian Microsoft Defender, dan installer Inno Setup 6.
- Skenario izin lokasi Windows 11 ditolak pada perangkat nyata (baru diuji via mock).
