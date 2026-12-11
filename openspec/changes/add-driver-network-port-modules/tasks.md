# Tasks

## 1. Navigasi untuk tiga tab baru

- [x] 1.1 Bungkus tombol navigasi modul di sidebar dengan `QScrollArea` vertikal (brand dan About Laptop di luar area gulir); verifikasi `test_window_sizes.py` dan `tools/layout_check.py` lulus pada 860x520 dan 1366x768 @125%
- [x] 1.2 Tambah tiga tab placeholder di indeks stack 13, 14, 15 dengan tombol di `nav_buttons` yang sejajar indeks, tetapi disisipkan di sidebar setelah Crash Analyzer dan sebelum Windows Update; verifikasi About Laptop tetap paling bawah dan indeks 11/12 tidak berubah
- [x] 1.3 Perbarui `test_qa_suite.py` dan `test_windows_update_feature.py` (jumlah tab 13 menjadi 16, navigasi bolak-balik semua indeks) dan tambahkan ikon nav untuk indeks 13-15; verifikasi `pytest test_qa_suite.py test_windows_update_feature.py test_ui_audit.py` lulus

## 2. Driver & Perangkat

- [x] 2.1 Buat `fixnow/core/devices.py` (tabel arti kode ConfigManager berbahasa Indonesia, pemetaan PNPClass ke kelas ringkasan, klasifikasi error/disabled/no_driver/ok, ringkasan per kelas) dengan uji unit `test_devices.py` untuk kode 22, 28, kode tak dikenal, kelas kosong, dan kelas campuran
- [x] 2.2 Ubah `scan_device_manager_health()` agar mengenumerasi `Win32_PnPEntity` sekali dan menambah kunci `devices` tanpa mengubah kunci lama; verifikasi `test_report_export_suite.py` dan `tools/parity_probe.py` baris webcam/audio tetap lulus
- [x] 2.3 Buat `driver_feature.py` (`DriverDeviceTab`): ringkasan per kelas, daftar bermasalah/nonaktif/tanpa driver dengan Hardware ID, state memakai `fixnow/ui/status`, snapshot dari SensorHub, tombol pindai ulang dengan worker yang dapat dibatalkan, `shutdown()`; verifikasi uji offscreen `test_driver_tab.py` (snapshot palsu dengan perangkat error dan tanpa perangkat error, pindai ulang dibatalkan saat shutdown kurang dari 2 detik)
- [x] 2.4 Tambah formatter baris PDF "Driver & Perangkat" (maksimal lima perangkat, sisanya jumlah, "Belum diuji" tanpa data) dan panggil dari `_aggregate_live_diagnostics`; verifikasi uji formatter dan `test_report_export_suite.py`

## 3. Jaringan

- [x] 3.1 Buat `fixnow/core/network.py` dengan fungsi kesimpulan murni (normal, tanpa internet, tanpa jaringan lokal, DNS bermasalah, router menolak ping), kategori sinyal, statistik latensi/jitter/paket hilang; verifikasi `test_network_logic.py` mencakup semua skenario spec `network-connectivity`
- [x] 3.2 Implementasikan pembaca WLAN API (`ctypes`, sinyal, pita, standar) dengan penanganan layanan WLAN mati; verifikasi uji dengan DLL tiruan dan cek manual di laptop pengembang bahwa nilai sinyal sesuai indikator Windows (selisih paling banyak 10 poin)
- [x] 3.3 Implementasikan probe ICMP (`IcmpSendEcho`), pencarian gateway (`GetBestRoute` dengan cadangan WMI), dan cek DNS berbatas waktu 3 detik, semuanya dapat dibatalkan; verifikasi uji pembatalan berhenti kurang dari 1,5 detik dan uji probe ke 127.0.0.1 berhasil
- [x] 3.4 Buat `network_feature.py` (`NetworkTab`): kartu adapter (memakai `get_network_adapters_fast`), kartu Wi-Fi, kartu Bluetooth (dari data `devices`), tombol uji koneksi dengan kemajuan, penghentian saat pindah tab dan `shutdown()`; verifikasi uji offscreen `test_network_tab.py` dengan pengukur tiruan
- [x] 3.5 Tambah formatter baris PDF "Jaringan" tanpa IP, MAC, atau SSID dan panggil dari `_aggregate_live_diagnostics`; verifikasi uji yang memastikan string IP/MAC/SSID tiruan tidak muncul di HTML laporan

## 4. Sesi Uji Port (logika dan event)

- [x] 4.1 Buat `fixnow/core/port_session.py`: daftar port berlabel, satu port aktif, status Belum diuji/Lulus/Gagal/Dilewati, baseline perangkat awal, atribusi kedatangan ke port aktif, ringkasan, batas 20 detik tanpa perangkat; verifikasi `test_port_session.py` mencakup skenario spec `port-testing`
- [ ] 4.2 Implementasikan pendaftaran `RegisterDeviceNotification` (USB device, monitor, volume) dan penanganan `nativeEvent` `WM_DEVICECHANGE` yang hanya aktif selama sesi, dengan pencabutan saat berhenti; verifikasi uji dengan pesan `WM_DEVICECHANGE` sintetis dan cek manual colok flashdisk terdeteksi dalam 3 detik

## 5. Detail Port: kecepatan USB, monitor, jack, card reader

- [x] 5.1 Spike `tools/usb_speed_spike.py`: cari hub induk dan nomor port via SetupAPI, baca kecepatan lewat IOCTL hub tanpa hak Administrator; catat hasil (berhasil/gagal, chipset) di `docs/compat-notes.md`
- [x] 5.2 Pindahkan pembaca kecepatan USB ke `fixnow/core/usb_speed.py` dengan jalan keluar "Kecepatan tidak terbaca" dan peringatan USB 3 di kecepatan 2.0; verifikasi uji dengan struktur IOCTL tiruan untuk Full/High/Super speed dan kegagalan
- [ ] 5.3 Deteksi monitor eksternal lewat `screenAdded` (nama dan resolusi) dan card reader lewat event volume removable (kapasitas); verifikasi uji dengan layar/volume tiruan dan cek manual HDMI serta kartu SD
- [ ] 5.4 Deteksi jack audio lewat enumerasi `waveOut` tiap 1 detik dengan konfirmasi manual nada uji (`FixNowSoundEngine`) setelah 10 detik; verifikasi uji dengan enumerator tiruan dan cek manual headset

## 6. Tab Uji Port dan laporan

- [x] 6.1 Buat `port_test_feature.py` (`PortTestTab`): daftar port dengan label yang dapat diubah dan ditambah, tombol mulai/uji port ini/Gagal/Lewati, petunjuk 20 detik, ringkasan; pemantauan berhenti saat pindah tab dan saat `shutdown()`; verifikasi uji offscreen `test_port_test_tab.py` dan `test_ui_audit.py` (satu aksi utama per kartu, tanpa em dash)
- [x] 6.2 Tambah formatter baris PDF "Port & Konektor" dan panggil dari `_aggregate_live_diagnostics`; verifikasi uji untuk sesi dengan port gagal, semua lulus, dan "Belum diuji"
- [x] 6.3 Sambungkan ketiga tab ke `MainWindow` (`switch_tab` menghentikan uji jaringan dan pemantauan port saat tab ditinggalkan; `closeEvent` memanggil `shutdown()` ketiganya); verifikasi `test_shutdown.py` diperluas untuk ketiga tab dan `main.py --self-check` keluar 0

## 7. Integrasi dan dokumentasi

- [x] 7.1 Perbarui README (tabel modul 12 menjadi 15) dan `docs/ui-changes.md` dengan tangkapan layar ketiga tab; verifikasi tautan dan jumlah modul sesuai aplikasi
- [x] 7.2 Jalankan `pytest`, `ruff check`, dan `main.py --self-check` pada edisi Teknisi dan Publik; semuanya harus lulus 100%
- [ ] 7.3 Uji manual di minimal satu laptop: perangkat error buatan (nonaktifkan satu perangkat), uji koneksi Wi-Fi, colok USB 2 dan USB 3, HDMI, headset, kartu SD; catat hasil di `docs/release-v6.5.0.md` dan ekspor satu PDF contoh

## 8. Daftar Wi-Fi di sekitar

- [x] 8.1 Tambah pembacaan daftar BSS dan `WlanScan` di `fixnow/core/wlan.py` (`read_nearby`): dikelompokkan per SSID, urut sinyal, jaringan tersembunyi, penolakan akses lokasi; verifikasi uji WLAN palsu dan pembacaan nyata yang cocok dengan daftar Wi-Fi Windows
- [x] 8.2 Tambah kartu "Wi-Fi di Sekitar" di tab Jaringan: bilah sinyal per jaringan, dBm, pita, penanda terhubung, tombol pindai yang nonaktif selama uji koneksi, panduan pembanding HP; verifikasi `test_network_tab.py`, `test_ui_audit.py`, dan `tools/layout_check.py` pada skala 100% dan 125%
- [x] 8.3 Pastikan SSID tidak masuk laporan PDF maupun log; verifikasi uji privasi diperluas

## 9. Penghapusan Driver & Perangkat dan Uji Port (v7.1.1)

Keduanya dihapus karena tidak terpakai. Anggota kelompok 2, 4, 5, dan 6 yang masih terbuka menjadi batal; grup 6.3 dan 7.1 di bawah berlaku untuk tab Jaringan saja.

- [x] 9.1 Hapus tab Driver & Perangkat dan Uji Port dari MainWindow (driver_feature.py, port_test_feature.py, tombol sidebar, ikon, switch_tab, closeEvent); Jaringan pindah ke indeks 13 dan TAB_COUNT menjadi 14; verifikasi 	est_nav_layout.py, 	est_qa_suite.py, dan 	est_shutdown.py
- [x] 9.2 Hapus logika khusus Uji Port (fixnow/core/port_session.py, port_probes.py, usb_speed.py, fixnow/ui/device_events.py, tools/usb_speed_spike.py) beserta ujinya; verifikasi main.py --self-check keluar 0
- [x] 9.3 Hapus baris laporan PDF "Driver & Perangkat" dan "Port & Konektor" beserta ringkasan per kelas di fixnow/core/devices.py; deteksi kamera di laporan dan status Bluetooth di tab Jaringan tetap memakai ead_pnp_devices; verifikasi 	est_report_export_suite.py dan 	est_network_logic.py
- [x] 9.4 Hapus spec delta device-driver-health dan port-testing, dua requirement laporan terkait, serta tangkapan layar kedua tab; perbarui README dan docs/ui-changes.md
- [x] 9.5 Jalankan pytest, uff check, dan main.py --self-check; semuanya lulus
## Workflow follow-up

- Arsipkan change setelah review pemilik produk dan rilis.
- Keputusan nomor versi (kandidat v6.5.0) ada di pemilik produk.
