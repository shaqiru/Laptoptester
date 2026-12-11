# Diagnostic Report PDF Specification

## Purpose

Menyediakan fungsionalitas pembuatan dan ekspor laporan diagnosa hardware laptop resmi ("LAPORAN LAPTOP") dalam format dokumen A4 PDF berlogo FIXNOW.id, menampilkan timestamp presisi jam:menit WIB, spesifikasi perangkat, hasil pengujian 2-kolom ringkas, lampiran bukti visual keyboard, serta deteksi otomatis jalur dan driver perangkat.

## Requirements

### Requirement: Header Branding dan Timestamp Presisi
Sistem SHALL menampilkan header resmi pada dokumen PDF dengan logo maskot kucing bulat berplang `FixNow.id`, judul dokumen "LAPORAN LAPTOP", alamat resmi FIXNOW.id Bandung, serta indikator waktu pengujian presisi format `DD Mmm YYYY • HH:MM WIB`.

#### Scenario: Header tercetak dengan benar
- **WHEN** teknisi mengekspor laporan diagnosa PDF
- **THEN** header menampilkan logo kucing berplang `FixNow.id`, judul "LAPORAN LAPTOP", dan timestamp jam pengujian saat ini (WIB) tanpa mencantumkan nomor audit atau nama pemeriksa.

### Requirement: Identitas Perangkat Tanpa Data Pribadi
Sistem SHALL mencantumkan identitas perangkat yang diuji hanya berupa merek, seri/model, nomor seri (S/N), prosesor, RAM terpasang, storage utama, sistem operasi, serta tipe display dan kode panel LCD aktif, dan TIDAK mencantumkan data pribadi pelanggan.

#### Scenario: Identitas spesifikasi laptop ditampilkan
- **WHEN** dokumen PDF digenerate
- **THEN** tabel spesifikasi menampilkan Merek, Model, S/N, CPU, RAM, Storage, OS, dan ringkasan Layar / Panel LCD secara rapi dalam card bersudut lengkung khas modern UI.

### Requirement: Tabel Pengujian Dua Kolom Ringkas
Sistem SHALL menampilkan tabel hasil diagnosa hardware laptop dalam 2 kolom bersih: Kolom Komponen dan Kolom Keterangan, tanpa kolom status terpisah dan tanpa pengelompokan kategori yang rumit, menyajikan data presisi untuk seluruh komponen termasuk kecepatan transfer storage serta kesehatan riil dan siklus baterai.

#### Scenario: Tampilan ringkas hasil pengujian
- **WHEN** hasil pemeriksaan komponen (Suhu/Thermal, Storage SSD beserta kecepatan Baca & Tulis, Baterai, Keyboard, LCD, Speaker, Webcam/Mic, Kestabilan OS) ditampilkan di PDF
- **THEN** tabel menyajikan nama Komponen di kolom kiri dan Keterangan temuan inti termasuk metrik kecepatan transfer storage (Read/Write MB/s) di kolom kanan.

#### Scenario: Pelaporan kondisi kesehatan dan siklus baterai akurat
- **WHEN** diagnosa baterai laptop internal diagregasi dan dicetak ke PDF
- **THEN** baris Baterai Internal menyajikan persentase kesehatan riil (Health %), kapasitas perbandingan (Full Charge / Design mWh), tingkat degradasi (Wear Level %), dan jumlah siklus pengisian (Cycle Count) yang bersumber dari pembacaan WMI aktual laptop tanpa menampilkan nilai default 100% atau 0 siklus jika baterai mengalami penurunan fungsi.

### Requirement: Keterangan Suhu Thermal dan Deteksi Throttling
Sistem SHALL menyajikan keterangan kondisi suhu prosesor (Idle dan Beban Puncak 100%) dan secara eksplisit menyatakan "Overheat & Penurunan Performa (Throttling)" apabila suhu puncak menyentuh batas kritis atau terjadi penurunan frekuensi kerja CPU.

#### Scenario: Suhu CPU mengalami overheat
- **WHEN** hasil pengujian suhu CPU mencapai suhu ekstrem (> 85°C) atau terjadi pelambatan clock CPU
- **THEN** kolom keterangan mencantumkan status "Overheat & Penurunan Performa (Throttling)" beserta suhu standar, suhu puncak, dan catatan pasta/kipas.

### Requirement: Bukti Visual Matriks Keyboard Rusak
Sistem SHALL secara otomatis menangkap gambar visual (screenshot snapshot) dari widget Keyboard & Touchpad Tester saat pencetakan atau pembuatan laporan PDF dijalankan, dan menyematkan gambar tersebut sebagai bukti fisik langsung pada dokumen PDF di bawah keterangan Keyboard, dengan keterangan tuts aktif normal (hijau) dan tuts yang tidak merespons/mati fisik (gelap).

#### Scenario: Ditemukan tombol keyboard yang tidak berfungsi
- **WHEN** teknisi melakukan pengujian keyboard dan mencetak laporan PDF
- **THEN** sistem secara otomatis mengambil tangkapan layar widget Keyboard Tester tanpa tombol tambahan, dan menyematkannya ke dalam dokumen PDF dengan keterangan bahwa tuts berwarna hijau bekerja normal serta tuts yang tetap gelap tidak merespons atau mati fisik.

#### Scenario: Pengujian keyboard tanpa tombol rusak
- **WHEN** seluruh tuts yang diuji merespons dengan normal
- **THEN** dokumen PDF tetap menyertakan tangkapan layar visual keyboard yang memperlihatkan seluruh tuts telah berwarna hijau aktif sebagai bukti fisik kelayakan perangkat.

### Requirement: Deteksi Otomatis Jalur dan Driver Hardware
Sistem SHALL secara otomatis memindai status driver dan konektivitas perangkat keras di sistem operasi (WMI / Device Manager) untuk modul Audio Speaker, Mikrofon, dan Webcam, serta mencantumkan peringatan jalur terputus (seperti error Code 45 pada webcam) apabila perangkat tidak terdeteksi.

#### Scenario: Jalur kamera terputus atau driver bermasalah
- **WHEN** modul webcam internal laptop tidak terhubung akibat kabel fleksibel engsel terputus
- **THEN** sistem secara otomatis mendeteksi ketiadaan perangkat dan menuliskan keterangan "Kamera Tidak Terdeteksi (Code 45 / Jalur Fleksibel Terputus)" tanpa memerlukan input manual.

### Requirement: Tombol Aksi Cetak Laporan pada UI Aplikasi
Sistem SHALL menyediakan tombol akses cepat "Cetak Laporan Laptop (PDF)" pada Header Bar aplikasi (`TopSystemInfoBar`) dan di dalam tab `AboutLaptopTab`, yang memicu dialog konfirmasi ekspor dan langsung membuka file PDF yang dihasilkan.

#### Scenario: Teknisi menekan tombol cetak laporan
- **WHEN** teknisi mengklik tombol cetak laporan pada header bar atau tab About Laptop
- **THEN** dialog ekspor muncul, file PDF tersimpan di direktori lokal, dan aplikasi otomatis membuka dokumen PDF tersebut pada PDF viewer default Windows.

### Requirement: Bagian Hasil Benchmark CPU dan GPU
Sistem SHALL menampilkan baris benchmark CPU dan GPU pada tabel pengujian PDF yang memuat skor burst, skor bertahan, persentase penurunan, suhu puncak, kondisi uji (durasi, thread, charger, mode pemantauan suhu, tingkat GPU), dan status akhir.

#### Scenario: Benchmark sudah dijalankan
- **WHEN** teknisi mengekspor PDF setelah benchmark CPU dan GPU selesai
- **THEN** PDF memuat skor, kondisi uji, dan status akhir untuk keduanya sehingga dua PDF dapat dibandingkan manual.

#### Scenario: Uji dihentikan atau dibatasi
- **WHEN** benchmark dihentikan karena suhu, dihentikan manual, atau dibatasi tanpa sensor suhu
- **THEN** PDF mencetak skor parsial dengan penanda status dan durasi sebenarnya, dan kondisi "dibatasi" tertulis jelas.

### Requirement: Benchmark Belum Diuji
Sistem SHALL mencetak "Belum diuji" pada baris benchmark bila benchmark belum dijalankan pada sesi ini, dan SHALL tidak mencetak skor nol, skor tebakan, atau status hijau palsu.

#### Scenario: PDF diekspor tanpa benchmark
- **WHEN** teknisi mengekspor PDF tanpa pernah menjalankan benchmark
- **THEN** baris benchmark berisi "Belum diuji" dan tidak ada angka skor.

#### Scenario: GPU tidak mendukung benchmark
- **WHEN** benchmark GPU dinonaktifkan karena OpenGL tidak memadai
- **THEN** baris GPU berisi "Tidak tersedia" beserta alasan singkat, bukan "Belum diuji".

### Requirement: Informasi Tipe Display dan Kode Panel di Laporan PDF
Sistem SHALL menampilkan ringkasan tipe display (ukuran fisik, resolusi native beserta refresh rate, dan tipe koneksi) beserta PNP ID dan model atau part number EDID panel utama pada laporan PDF, atau fallback informatif bila data EDID tidak tersedia.

#### Scenario: Laporan PDF memuat informasi panel LCD aktif
- **WHEN** laporan PDF diekspor pada laptop dengan data EDID panel aktif terbaca
- **THEN** dokumen PDF mencantumkan ukuran, resolusi native, serta PNP ID dan model/part EDID panel utama (misalnya `14.0" 1920x1200 @ 60Hz • LEN9125 / LEN140WUXGA`) tanpa menyertakan nomor seri monitor eksternal maupun data pribadi

#### Scenario: Laporan PDF diekspor saat EDID tidak tersedia
- **WHEN** laporan PDF diekspor pada perangkat atau lingkungan uji yang tidak menyediakan data EDID
- **THEN** dokumen PDF tetap terbit tanpa error dengan menampilkan resolusi aktif atau keterangan fallback yang aman pada bagian layar

### Requirement: Baris Jaringan
Sistem SHALL mencetak baris "Jaringan" yang berisi status adapter Wi-Fi, Ethernet, dan Bluetooth, serta hasil uji koneksi terakhir (latensi, paket hilang, kesimpulan) bila uji sudah dijalankan.

#### Scenario: Uji koneksi belum dijalankan
- **WHEN** PDF diekspor tanpa uji koneksi pada sesi ini
- **THEN** baris Jaringan memuat status adapter dan menulis hasil uji koneksi sebagai "Belum diuji"

#### Scenario: Uji koneksi menemukan masalah
- **WHEN** uji koneksi terakhir menyimpulkan router tidak tersambung ke internet
- **THEN** baris Jaringan berstatus peringatan dan memuat kesimpulan tersebut
