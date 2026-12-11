# Tasks

## 1. Parser EDID dan Pembaca Monitor Aktif

- [x] 1.1 Buat `fixnow/core/display.py` berisi `DisplayPanelInfo`, pemetaan kode vendor panel 3-huruf (BOE, AUO, CMN, LGD, SEC/SDC, SHP, IVO, LEN, DEL, HPQ, dll.), fungsi murni `parse_edid()`, serta deteksi label OEM vs part number panel asli; verifikasi unit test di `test_display.py` lulus untuk fixture EDID panel asli (mis. BOE/AUO), override OEM (`LEN9125`/`LEN140WUXGA`), rasio/ukuran inci, resolusi native + Hz, bit depth, dan byte EDID korup/kosong
- [x] 1.2 Tambahkan `read_active_displays()` dan `format_display_summary()` di `fixnow/core/display.py` yang mengkorelasikan monitor `Active=True` dari WMI `root\wmi` (`WmiMonitorConnectionParams`, `WmiMonitorID`, `WmiMonitorBasicDisplayParams`) dengan `HKLM\SYSTEM\CurrentControlSet\Enum\DISPLAY\...\Device Parameters\EDID`, mengurutkan panel internal lebih dulu lalu eksternal, dan mengabaikan monitor bekas yang tidak aktif; verifikasi unit test dengan objek WMI dan pembaca Registry tiruan di `test_display.py` serta uji pembacaan baca-saja pada perangkat pengembang

## 2. Kartu Layar & Panel LCD di About Laptop dan Clipboard

- [x] 2.1 Sambungkan pembacaan `displays` ke `LaptopSpecCollector.get_tier2_deep_specs()` / `collect_all_specs()` di `about_laptop_feature.py` dengan fallback aman ke `get_primary_display_mode()` saat EDID tidak tersedia; verifikasi lewat `test_display.py` atau `test_parity_fixes.py` dengan `read_active_displays` tiruan dan kosong
- [x] 2.2 Tambahkan kartu **LAYAR & PANEL LCD** (dengan badge tipe internal/eksternal, tombol `Salin` yang memicu `show_toast`, dukungan `search_text`, tanpa em dash dan tanpa literal `#RRGGBB`) pada `AboutLaptopTab` serta perbarui `generate_clipboard_text()` untuk menyertakan seksi layar/panel LCD; verifikasi `pytest test_ui_audit.py test_ui_lint.py test_parity_fixes.py test_qa_suite.py` lulus

## 3. Integrasi Laporan PDF

- [x] 3.1 Tambahkan field `display` di `default_system_specs()` dan isi melalui `collect_system_specs()` di `report_generator.py` menggunakan `fixnow.core.display` (memakai `wmi_pool.connection("root\\wmi")` saat di thread `SensorHub`, tanpa nomor seri monitor dan dengan fallback `get_primary_display_mode()`); verifikasi uji di `test_report_export_suite.py` memastikan field `display` terisi dan fallback aman saat EDID kosong
- [x] 3.2 Perbarui `generate_report_html()` di `report_generator.py` untuk menampilkan ringkasan tipe display & PNP ID/model panel pada kartu spesifikasi (dan menjaga baris `Panel Layar (LCD)` tetap ringkas); verifikasi uji HTML laporan PDF di `test_report_export_suite.py` memuat ID/model panel saat tersedia serta lulus tanpa error saat EDID tidak tersedia

## 4. Verifikasi Integrasi Akhir

- [x] 4.1 Jalankan seluruh suite pengujian (`pytest`), linter (`ruff check`), pemeriksaan mandiri (`main.py --self-check` pada edisi Teknisi dan Publik), dan cek tata letak (`tools/layout_check.py` skala 100% dan 125% jika tersedia) di `FixNowDiagnostic-V5/`; verifikasi semuanya lulus bersih dan kartu baru pada `AboutLaptopTab` tidak terpotong

## Workflow follow-up

- Arsipkan change `add-display-panel-info` setelah implementasi diverifikasi dan disetujui pemilik produk, sehingga main specs `laptop-hardware-specifications` dan `diagnostic-report-pdf` terbarui.
