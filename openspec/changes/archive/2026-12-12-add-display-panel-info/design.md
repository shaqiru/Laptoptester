# Design: Informasi Tipe Display dan Part Number Panel LCD

## Context

Tab **About Laptop** (`about_laptop_feature.py`) memakai pola dua tahap: `get_tier1_fast_specs()` (< 1 ms, Registry/SMBIOS/Win32) dan `get_tier2_deep_specs()` (berjalan di `SpecInspectionWorker` `QThread` untuk query WMI), lalu hasilnya disimpan sementara di `_GLOBAL_SPECS_CACHE` dan diringkas oleh `generate_clipboard_text()`. Sementara itu, laporan PDF (`report_generator.py`) membaca spesifikasi unit dari `SensorHub` (`DeviceInfoSource` memanggil `collect_system_specs()` di thread terpisah sehingga GUI tidak pernah memanggil WMI).

Saat ini informasi layar hanya berupa `get_primary_display_mode()` (resolusi layar utama via `EnumDisplaySettingsW`) yang ditempel di kartu GPU. Uji langsung di perangkat referensi (`LENOVO 82R7`) mengonfirmasi bahwa:
1. Registry `HKLM\SYSTEM\CurrentControlSet\Enum\DISPLAY\...\Device Parameters\EDID` menyimpan seluruh monitor yang pernah terhubung (termasuk monitor eksternal bekas), sedangkan WMI `root\wmi` (`WmiMonitorID`, `WmiMonitorConnectionParams`, `WmiMonitorBasicDisplayParams`) hanya mengembalikan monitor yang sedang aktif (`Active=True`).
2. Sebagian pabrikan OEM (misalnya Lenovo dengan `LEN9125` / `LEN140WUXGA`) menimpa descriptor EDID dengan ID OEM dan tidak menyimpan part number pabrikan panel maupun jumlah pin konektor di mana pun pada blok EDID, sedangkan laptop tanpa override OEM langsung menulis part number panel asli di descriptor `0xFE`/`0xFC`.

## Goals / Non-Goals

**Goals:**
- Memisahkan logika parsing EDID dan klasifikasi tipe display ke modul murni tanpa Qt (`fixnow/core/display.py`) agar dapat diuji unit secara penuh dengan fixture byte EDID nyata.
- Hanya melaporkan monitor yang sedang aktif, mengurutkan panel internal laptop di posisi pertama lalu monitor eksternal aktif.
- Menjaga tab **About Laptop** tetap instan (< 1 ms saat buka tab) dengan menjalankan pembacaan WMI `root\wmi` + Registry EDID pada worker latar belakang dan menyalurkan data ke PDF melalui `collect_system_specs()` di thread `SensorHub`.
- Mematuhi aturan UI FixNow: token warna QSS `$...` (tanpa literal `#RRGGBB`), tanpa em dash pada teks UI, satu aksi tombol `Salin` ringan dengan toast non-modal, serta 100% offline.

**Non-Goals:**
- Membangun kamus offline pemetaan ID OEM ke daftar kandidat part number kompatibel atau perkiraan 30-pin/40-pin.
- Menambahkan tombol pencarian ke situs eksternal (Panelook/Google) dari antarmuka aplikasi.
- Mengubah daftar kartu lain atau menambah tab navigasi baru.

## Decisions

### 1. Modul Parser EDID Murni di `fixnow/core/display.py`
- **Keputusan:** Buat modul `fixnow/core/display.py` berisi dataclass `DisplayPanelInfo`, fungsi murni `parse_edid(raw_bytes, instance_name=..., video_output_tech=..., active=True)` beserta kamus kecil kode PNP 3-huruf pabrikan panel umum (`BOE`, `AUO`, `CMN`, `LGD`, `SEC`, `SDC`, `SHP`, `IVO`, `LEN`, `DEL`, `HPQ`, `ACR`, `ASU`, `MSI`, dll.), dan fungsi pembaca Windows `read_active_displays(wmi_conn=None)`.
- **Alasan:** Memisahkan parsing biner EDID 128/256 byte dari WMI/Registry dan dari Qt membuat seluruh skenario (panel asli BOE/AUO/CMN/LGD, panel override OEM `LEN9125`, monitor eksternal HDMI/DP, byte korup/pendek) dapat diuji deterministik di `pytest` tanpa hardware.
- **Alternatif yang dipertimbangkan:** Menaruh parsing langsung di `about_laptop_feature.py` -> ditolak karena mencampur logic biner + WMI + UI dalam file 1.600+ baris yang sudah besar.

### 2. Korelasi WMI `root\wmi` Aktif + Registry EDID
- **Keputusan:**
  1. Query `WmiMonitorConnectionParams` (`Active == True`, `VideoOutputTechnology`), `WmiMonitorID`, dan `WmiMonitorBasicDisplayParams` dari namespace `root\wmi` (lewat `wmi_pool.connection("root\\wmi")` bila dipanggil dari `SensorHub`, atau koneksi yang diberikan).
  2. Cocokkan `InstanceName` (menghapus akhiran `_0`/`_N` dan menormalisasi uppercase/backslash) ke subkey `HKLM\SYSTEM\CurrentControlSet\Enum\DISPLAY\<Model>\<Instance>\Device Parameters\EDID`.
  3. Klasifikasi `is_internal`: `VideoOutputTechnology` bernilai internal (`0x80000000` / `-2147483648` `D3DKMDT_VOT_INTERNAL`, atau `11` DisplayPort embedded / eDP, atau `6` LVDS), dengan cadangan bila instance/PnP bertipe internal. Urutkan panel internal terlebih dahulu, lalu monitor eksternal aktif.
  4. Dari 128 byte pertama EDID: baca 3-huruf Manufacturer ID (byte 8-9 big-endian 5-bit packed ASCII), Product Code (byte 10-11 little-endian hex -> PNP ID 7 karakter seperti `LEN9125`), ukuran fisik (byte 21-22 cm, fallback ke `WmiMonitorBasicDisplayParams` bila perlu), video input & bit depth (byte 20: bit 7 digital, bit 6..4 color bit depth, bit 3..0 interface seperti eDP/DisplayPort/HDMI), Detailed Timing Descriptor utama (byte 54..71: resolusi native HxV & pixel clock -> Hz), serta descriptor string `0xFE` / `0xFC` (abaikan teks generik merek saja seperti `"LENOVO"`, `"Integrated Monitor"` untuk memilih model/part terbaik).
  5. Deteksi tanda OEM override (`is_oem_label`): bila 3-huruf vendor termasuk kode OEM laptop (`LEN`, `DEL`, `HPQ`, `ACR`, `ASU`, `MSI`, `TOS`, `SAM`) dan descriptor tidak berpola part panel umum (mis. `LEN140WUXGA`), tandai dengan label jujur `Kode OEM` alih-alih menyebutnya part number pabrik panel.
- **Alternatif yang dipertimbangkan:** Membaca semua subkey `Enum\DISPLAY` di Registry tanpa WMI -> ditolak karena ikut menampilkan monitor bekas yang sudah tidak terpasang. Membaca `WmiMonitorDescriptorMethods.WmiGetMonitorRawEEdidV1Block` -> kadang ditolak izin atau hanya blok 0 tanpa Registry, jadi Registry EDID untuk instance yang terkonfirmasi `Active=True` oleh WMI lebih andal dan sudah terbukti jalan di akun non-admin.

### 3. Penempatan UI di `AboutLaptopTab`, Clipboard, dan PDF
- **Keputusan UI (`about_laptop_feature.py`):**
  - Tambahkan kartu **LAYAR & PANEL LCD** pada `AboutLaptopTab` (diletakkan pada `content_layout` tepat di bawah `gpu_section_container` sebelum `grid_container`, dengan lebar penuh seperti kartu `JARINGAN`).
  - Saat ada lebih dari satu monitor aktif, tampilkan panel internal sebagai blok utama di kartu tersebut dengan badge `Internal (eDP)` (atau tipe sinyalnya) dan tombol `Salin` di baris ID/Model panel; monitor eksternal aktif ditampilkan di baris tambahan di dalam kartu yang sama dengan penanda `[Eksternal]`.
  - Isi `search_text` kartu dengan PNP ID, nama pabrikan panel, model/part EDID, ukuran, dan resolusi agar filter pencarian tetap berfungsi.
  - Perbarui `generate_clipboard_text(specs)` menambah seksi `LAYAR & PANEL LCD` berisi ringkasan seluruh display aktif.
- **Keputusan PDF (`report_generator.py`):**
  - Tambahkan field `display` pada `default_system_specs()` dan isi di `collect_system_specs()` lewat `read_active_displays()` (dengan fallback `get_primary_display_mode()` bila EDID tidak terbaca).
  - Tambahkan baris `Layar / Panel:` pada `.specs-table` di `generate_report_html()` (mis. `14.0" 1920x1200 @ 60Hz (LEN9125 / LEN140WUXGA)`) dan pertahankan ringkasan ringkas pada baris tabel `Panel Layar (LCD)` di `_aggregate_live_diagnostics` tanpa mengubah layout 1 halaman A4 dan tanpa menyertakan nomor seri monitor.

## Risks / Trade-offs

- **[Risk] WMI `root\wmi` lambat atau gagal di VM / Remote Desktop / driver VGA dasar** -> **Mitigation:** Bungkus `read_active_displays()` dengan penanganan exception yang log ke `fixnow.sensors` dan kembalikan daftar kosong sehingga UI dan PDF jatuh kembali ke `get_primary_display_mode()` atau `"-"` tanpa crash.
- **[Risk] `specs-table` PDF melebar atau meluber ke halaman 2 bila nama panel panjang** -> **Mitigation:** Format string `specs["display"]` ringkas (hanya panel internal/utama, potong teks berlebih secara aman, tetap dalam 1 baris atau 2 kolom yang seimbang di `.specs-table`).
- **[Risk] PyInstaller / self-check lupa membundel modul baru** -> **Mitigation:** `fixnow/core/selfcheck.py` sudah memindai seluruh `pkgutil.iter_modules` pada `fixnow.core`; tetap verifikasi lewat `main.py --self-check` dan `test_ui_lint.py` + `test_ui_audit.py`.
