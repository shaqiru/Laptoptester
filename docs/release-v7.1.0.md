# Rilis v7.1.0: Daftar Wi-Fi di Sekitar

Versi minor di atas 7.0.0. Menambah kartu **Wi-Fi di Sekitar** pada tab Jaringan untuk membantu pengecekan kondisi antena Wi-Fi laptop (tugas 8.1–8.3 di change OpenSpec `add-driver-network-port-modules`).

## Yang baru

- **Kartu Wi-Fi di Sekitar** pada tab **Jaringan** (edisi Publik dan Teknisi): membaca daftar BSS melalui Windows WLAN API (`WlanScan` dan `WlanGetNetworkBssList` di `fixnow/core/wlan.py`), dikelompokkan per SSID, dan diurutkan dari sinyal terkuat.
- **Informasi per jaringan**: bilah sinyal (hijau untuk ≥ 40%, oranye di bawah 40%), persentase kualitas sinyal, RSSI dalam dBm, pita frekuensi (2,4 / 5 / 6 GHz), kategori sinyal, dukungan jaringan tersembunyi, serta penanda **Terhubung** pada jaringan yang sedang dipakai.
- **Pemindaian otomatis & manual**: daftar dari cache Windows tampil saat tab dibuka lalu dipindai ulang otomatis; tombol **Pindai Ulang** dapat dipakai setelah laptop dipindahkan.
- **Panduan pembanding antena**: aplikasi tidak memberi vonis sepihak "antena rusak", melainkan menampilkan panduan untuk membandingkan jaringan yang sama di HP pada posisi yang sama.
- **Penanganan izin lokasi Windows 11**: bila akses daftar Wi-Fi ditolak oleh pengaturan privasi lokasi, kartu menjelaskan cara mengaktifkannya dan menampilkan tombol **Buka Pengaturan Lokasi**.

## Pengamanan & privasi

- Pemindaian Wi-Fi otomatis dihentikan dan tombol **Pindai Ulang** dinonaktifkan selama **Uji Koneksi** berjalan agar perpindahan kanal adapter saat pemindaian tidak merusak hasil ping/jitter.
- SSID jaringan di sekitar hanya ditampilkan di layar dan tidak masuk ke laporan PDF maupun berkas log.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-7.1.0\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-7.1.0-portable.zip` | 68,0 MB | `b6d1893c858eb377a2506adc8f3fc729ac47a78c6f099820cdba8bd8ac420570` |
| Teknisi | `dist\FixNowTeknisi-7.1.0\FixNowTeknisi.exe` | `dist\FixNowTeknisi-7.1.0-portable.zip` | 69,3 MB | `a5c250bd2abf31d9d38b47c4e9d87c9068645c2827f7c397f65165b4203baf29f6fbb` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Installer tidak dibangun (`--no-installer`, `ISCC.exe` tidak terpasang).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0 (`Self-check lulus` di log). Folder audio sesuai edisi (`Suara_NCS` di publik, `Suara` di teknisi); `Win11UpdateBlocker.exe` hanya ada di build Teknisi.
- `pytest`: 634 lulus, 0 gagal, 0 dilewati (termasuk `test_licenses.py::test_built_release_has_no_gpl_only_qt_and_ships_licenses` terhadap folder build `7.1.0`).
- `ruff check`: bersih (`All checks passed!`).
- `main.py --self-check` dari sumber: kode keluar 0 pada edisi Teknisi dan Publik.
- Tata letak kartu Wi-Fi di sekitar diperiksa dengan `tools/layout_check.py` pada skala 100% dan 125% serta tangkapan layar di `docs/screenshots/driver-network-port/network-nearby-100.png` dan `network-nearby-125.png`.

## Belum diuji

- Skenario izin lokasi Windows 11 ditolak pada perangkat nyata (baru diuji melalui mock; laptop pengembang tidak meminta izin lokasi).
- Daftar uji perangkat fisik yang masih terbuka dari `v7.0.0` (tugas 4.2, 5.3, 5.4, 7.3 di change `add-driver-network-port-modules`): colok flashdisk USB 3, monitor HDMI/USB-C, kartu SD, headset, perangkat error buatan di Device Manager, uji koneksi pada jaringan bermasalah, klik tombol langsung di `.exe` hasil build, pemindaian Microsoft Defender, dan installer.
