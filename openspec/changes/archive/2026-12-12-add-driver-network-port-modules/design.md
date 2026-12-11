# Design: Modul Cek Driver, Jaringan, dan Uji Port

## Context

Lihat proposal.md untuk alasan. Kondisi kode yang membentuk pendekatan:

- `report_generator.scan_device_manager_health()` sudah memindai `Win32_PnPEntity` dan mengumpulkan `pnp_errors` (string "Nama (Code N)"), tetapi mengenumerasi `Win32_PnPEntity` dua kali dan hasilnya tidak ditampilkan di mana pun. Fungsi ini dipanggil oleh `DeviceInfoSource` di SensorHub (thread sendiri, interval 5 menit, sekitar 9 detik per pemindaian) dan oleh `tools/parity_probe.py`.
- SensorHub tidak punya mekanisme pindai ulang sesuai permintaan.
- `about_laptop_feature.get_network_adapters_fast()` sudah memfilter adapter virtual dan sengaja tanpa IP/MAC.
- Navigasi: `nav_buttons[i]` harus sejajar dengan indeks `stack` (`switch_tab` memakai `enumerate`). Uji dan `tools/parity_probe.py` memakai indeks tetap (Windows Update 11, About Laptop 12, total 13). Spec `laptop-hardware-specifications` mewajibkan About Laptop di paling bawah sidebar.
- Sidebar (lebar 220) tidak dapat digulir; jendela minimum 860x520.
- Pola worker yang baru: pemindaian dapat dibatalkan lewat `threading.Event` dan `shutdown()` membatalkan lalu menunggu (perbaikan tab Storage, commit 205c9f8).
- Logika murni ditempatkan di `fixnow/core/` (contoh `benchmark.py` dengan `report_html()`), widget di `fixnow/ui/`, tab di `*_feature.py` akar repo.
- Teks UI tidak boleh memakai em dash (spec `fluent-light-ui`).
- Windows terlokalisasi: keluaran `netsh` dan `ping` berbahasa sesuai OS, sehingga tidak bisa diurai dengan andal.

## Goals / Non-Goals

**Goals:**
- Logika klasifikasi, kesimpulan jaringan, dan sesi uji port dapat diuji tanpa hardware dan tanpa Qt.
- Tidak ada panggilan yang memblokir thread GUI lebih dari 50 ms; semua worker dapat dibatalkan saat pindah tab atau keluar.
- Indeks tab lama tidak berubah.

**Non-Goals:**
- Pemindaian Device Manager real-time (cukup saat mulai, tiap 5 menit, dan saat diminta).
- Mengidentifikasi lokasi fisik port secara otomatis; label port diberikan teknisi.
- Mendukung Windows 32-bit atau versi di bawah kebutuhan minimum yang ada.

## Decisions

### D1. Indeks tab baru di belakang, urutan sidebar terpisah dari indeks
Tab baru mendapat indeks stack 13 (Driver & Perangkat), 14 (Jaringan), 15 (Uji Port). Tombolnya ditambahkan ke `nav_buttons` setelah About Laptop agar sejajar dengan indeks, tetapi disisipkan ke layout sidebar setelah "Crash Analyzer" dan sebelum "Windows Update". About Laptop tetap paling bawah.
*Alternatif*: menyisipkan di indeks 11 dan menggeser Windows Update/About. Ditolak karena mengubah indeks yang dipakai banyak uji, `switch_tab`, dan probe parity.

### D2. Daftar navigasi dapat digulir
Tombol navigasi modul (bukan brand dan bukan About Laptop) dibungkus `QScrollArea` vertikal tanpa bingkai, scrollbar hanya muncul bila perlu. Dengan 15 modul, tinggi jendela 520 tidak cukup untuk semua tombol.
*Alternatif*: mengelompokkan modul ke submenu. Ditolak karena mengubah pola navigasi yang sudah diuji dan didokumentasikan.

### D3. Satu sumber data perangkat: `fixnow/core/devices.py`
Modul murni berisi tabel arti kode ConfigManager (bahasa Indonesia), pemetaan `PNPClass` ke kelas ringkasan (Audio, Kamera, Jaringan, Bluetooth, USB, Display, Penyimpanan, Input), dan fungsi klasifikasi (`error` / `disabled` (22, 29) / `no_driver` (28) / `ok`). Tidak adanya `Service` bukan tanda tanpa driver: pada laptop uji, banyak perangkat sehat (firmware, resource motherboard, ACPI Fan, HID) berkode 0 tanpa `Service`. Pembacaan WMI (`Win32_PnPEntity` sekali, kolom Name, PNPClass, ConfigManagerErrorCode, PNPDeviceID, HardwareID, Service, Status) dipindah ke satu fungsi yang dipakai `scan_device_manager_health()` (kunci lama tetap ada, ditambah kunci `devices`) sehingga SensorHub, PDF, tab Driver, dan status Bluetooth di tab Jaringan memakai data yang sama.
Tab Driver menampilkan snapshot SensorHub saat dibuka; tombol pindai ulang menjalankan worker sendiri (`QThread`, koneksi lewat `wmi_pool`) yang dapat dibatalkan.
*Alternatif*: menambah API "refresh" ke SensorHub. Ditolak untuk perubahan ini karena memengaruhi semua sumber dan loop hub.

### D4. Wi-Fi lewat WLAN API, ping lewat ICMP API, keduanya via `ctypes`
- Sinyal, pita, dan standar Wi-Fi: `wlanapi.dll` (`WlanOpenHandle`, `WlanEnumInterfaces`, `WlanQueryInterface` dengan `wlan_intf_opcode_current_connection` untuk `wlanSignalQuality`, `dot11PhyType`, dan BSSID). Pita diambil dari `ulChCenterFrequency` entri BSS yang cocok di `WlanGetNetworkBssList`, bukan dari nomor kanal, karena nomor kanal 6 GHz tumpang-tindih dengan 2,4/5 GHz. SSID tidak disimpan di hasil pembacaan sama sekali.
- Ping: `IcmpCreateFile` / `IcmpSendEcho` (iphlpapi), 10 probe per tujuan, jeda 200 ms, batas waktu 1 detik per probe. Pembatalan diperiksa di antara probe sehingga berhenti dalam kurang dari 1,2 detik.
- Gateway: `GetBestRoute` (IPv4) ke 1.1.1.1 untuk alamat hop berikutnya; bila gagal atau hop berikutnya 0.0.0.0, `Win32_NetworkAdapterConfiguration.DefaultIPGateway`.
- DNS: `socket.getaddrinfo` untuk satu domain tetap di thread terpisah dengan batas tunggu 3 detik.
- Kesimpulan uji (normal / tanpa internet / tanpa jaringan lokal / DNS bermasalah / router menolak ping) adalah fungsi murni di `fixnow/core/network.py` atas hasil pengukuran.
*Alternatif*: mengurai `netsh wlan show interfaces` dan `ping.exe`. Ditolak karena keluarannya terlokalisasi dan prosesnya lebih lambat serta sulit dibatalkan dengan rapi.

### D5. Deteksi colok berbasis event `WM_DEVICECHANGE`
Saat sesi uji port aktif, tab mendaftarkan `RegisterDeviceNotification` untuk antarmuka USB device, monitor, dan volume pada handle jendelanya, dan menerima `DBT_DEVICEARRIVAL` / `DBT_DEVICEREMOVECOMPLETE` lewat `nativeEvent`. Pendaftaran dicabut saat sesi berhenti, tab ditinggalkan, atau aplikasi ditutup. Saat sesi dimulai, ID instance perangkat yang sudah ada dicatat sebagai baseline; hanya kedatangan baru yang dihitung.
Hanya satu port yang berstatus "sedang diuji" pada satu waktu, dan setiap kedatangan dikaitkan ke port itu. Ini menyelesaikan ambiguitas card reader USB (kedatangan USB dan volume sekaligus).
*Alternatif*: WMI `__InstanceCreationEvent WITHIN 1` atau diff berkala `Win32_PnPEntity`. Ditolak karena polling WMI mahal (enumerasi PnP sekitar 9 detik pada mesin uji) dan lebih lambat dari target 3 detik.

### D6. Kecepatan USB: IOCTL hub, dengan jalan keluar yang jujur
Untuk perangkat USB yang datang, cari hub induk dan nomor port lewat SetupAPI (`CM_Get_Parent`, `DEVPKEY_Device_Address`), lalu `IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX_V2` (bendera kecepatan operasi USB 3.x) dan `IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX` (`Speed`: Low/Full/High/Super). Bila salah satu langkah gagal, tampilkan "Kecepatan tidak terbaca"; port tetap Lulus. Pekerjaan ini diawali spike (tugas 5.1) di laptop pengembang sebelum dipasang ke UI.
*Alternatif*: menebak dari nama controller (xHCI/EHCI). Ditolak karena xHCI melayani port USB 2 dan 3 sekaligus.

### D7. Video keluar dari Qt, jack audio dari winmm, card reader dari event volume
- Monitor: `QGuiApplication.screenAdded` memberi nama dan resolusi tanpa API tambahan; event `WM_DEVICECHANGE` monitor dipakai sebagai cadangan.
- Jack audio: enumerasi perangkat keluaran `waveOutGetNumDevs`/`waveOutGetDevCapsW` setiap 1 detik selama port audio diuji; endpoint baru berarti Lulus. Bila tidak ada perubahan dalam 10 detik, tampilkan konfirmasi manual dengan nada uji dari `FixNowSoundEngine` yang sudah ada.
- Card reader: `DBT_DEVTYP_VOLUME` memberi huruf drive; kapasitas dari `shutil.disk_usage`; hanya drive bertipe removable yang dihitung.
*Alternatif untuk jack*: Core Audio `IMMNotificationClient`. Ditolak karena butuh `comtypes` (dependensi baru) dan banyak codec gabungan tetap tidak melaporkan colok.

### D8. Hasil modul dibaca laporan lewat atribut tab dan formatter murni
Setiap tab menyimpan hasil terakhir di atribut (`device_report`, `network_result`, `port_session`) seperti `benchmark_result` pada tab CPU/GPU. Formatter murni di `fixnow/core/` menghasilkan HTML baris PDF, termasuk "Belum diuji", dan dipanggil dari `_aggregate_live_diagnostics`. Baris "Driver & Perangkat" memakai data `devices` dari snapshot hub bila tab belum memindai ulang.

### D9. Kedua edisi
Ketiga tab hanya membaca, jadi tampil di edisi Teknisi dan Publik tanpa percabangan. Edisi hanya memengaruhi tombol PDF yang sudah diatur `Edition.pdf_report`.

### D10. Daftar Wi-Fi di sekitar dari cache BSS, pemindaian atas permintaan

Daftar dibaca dari `WlanGetNetworkBssList` (yang sudah dipakai untuk pita), dikelompokkan per SSID dengan entri
terkuat: `uLinkQuality` (persen, sama dengan bilah Windows), `lRssi` (dBm), dan `ulChCenterFrequency` (pita). Cache
Windows dibaca segera saat tab dibuka; `WlanScan` dipicu sekali saat tab dibuka dan lewat tombol, lalu daftar dibaca
ulang setelah 4 detik (batas waktu pindaian driver menurut dokumentasi WLAN API). Pemindaian membuat adapter
berpindah kanal sesaat dan menaikkan latensi, jadi tidak dijalankan selama uji koneksi. Penolakan akses
(`ERROR_ACCESS_DENIED`, izin lokasi di Windows 11 24H2+) dijelaskan di layar. Penilaian antena tidak diotomasi: tanpa
pembanding, sinyal lemah tidak dapat dibedakan dari jarak ke router, jadi tab memberi panduan membandingkan dengan HP.
Alternatif `netsh wlan show networks mode=bssid` ditolak karena keluarannya mengikuti bahasa Windows.

## Risks / Trade-offs

- [IOCTL hub gagal di sebagian chipset atau butuh hak akses] → spike dulu; jalan keluar "Kecepatan tidak terbaca" sudah diatur spec; port tetap dapat dinilai.
- [Layanan WLAN AutoConfig mati atau PC tanpa Wi-Fi] → `WlanOpenHandle` gagal ditangani sebagai "Layanan WLAN tidak aktif" dengan state peringatan, bukan crash.
- [Router atau firewall memblokir ICMP] → kesimpulan memakai tujuan internet sebagai penentu; gateway yang diam tidak diberi state bahaya bila internet menjawab (lihat spec network-connectivity).
- [Pemindaian PnP lambat (sekitar 9 detik)] → enumerasi digabung menjadi satu kueri; tab menampilkan snapshot hub yang ada dan status "Memindai perangkat..." saat belum ada.
- [`nativeEvent` dan handle jendela berubah saat tab di-reparent ke `QScrollArea`] → pendaftaran memakai `winId()` jendela utama dan diperbarui saat sesi dimulai, bukan saat tab dibuat.
- [Perangkat hub internal atau perangkat lain muncul bersamaan saat colok] → hanya kedatangan pertama dengan kelas yang cocok dengan jenis port aktif yang dihitung; kedatangan lain dicatat di log saja.
- [Sidebar bergulir mengubah tata letak yang sudah diuji] → `tools/layout_check.py` dan `test_window_sizes.py` dijalankan pada 860x520 dan 1366x768 @125%.

## Migration Plan

Tidak ada migrasi data. Rollback dengan revert commit; indeks tab lama tetap sehingga revert tidak memengaruhi bagian lain.
