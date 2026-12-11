# app-runtime-lifecycle Specification

## Purpose

Menjamin aplikasi tetap responsif, hemat sumber daya, konsisten dalam membaca sensor, dan dapat didiagnosis saat bermasalah, di seluruh modul dan sepanjang siklus hidup proses.

## Requirements

### Requirement: Telemetri Tanpa Membekukan Antarmuka
Sistem SHALL menjalankan seluruh query hardware yang dapat memakan waktu lebih dari 16 ms (WMI/COM, PowerShell, pemindaian berkas) di luar thread antarmuka. Thread antarmuka SHALL hanya membaca nilai terakhir yang sudah tersedia.

#### Scenario: Pembaruan baterai berkala
- **WHEN** tab Battery Health menyegarkan kapasitas desain dan kapasitas penuh
- **THEN** tidak ada frame antarmuka yang tertahan lebih dari 50 ms akibat pembacaan tersebut

#### Scenario: Sensor lambat atau macet
- **WHEN** query WMI tidak kembali dalam 5 detik
- **THEN** antarmuka tetap responsif, nilai terakhir tetap tampil dengan penanda "data tertunda", dan kejadian dicatat di log

### Requirement: Satu Sumber Data Sensor
Sistem SHALL memakai satu instance pembaca untuk setiap jenis sensor (suhu CPU/GPU, frekuensi CPU, baterai) per proses, sehingga semua modul menampilkan nilai dan sumber sensor yang sama pada waktu yang sama.

#### Scenario: Konsistensi suhu antar modul
- **WHEN** tab Thermal dan tab TEST 24 JAM membaca suhu CPU pada detik yang sama
- **THEN** keduanya menampilkan nilai dan label sumber sensor yang identik

### Requirement: Aktivitas Tab Mengikuti Visibilitas
Tab yang tidak terlihat SHALL menghentikan polling periodik dan animasinya, kecuali tab yang sedang menjalankan pengujian panjang (stress, benchmark, TEST 24 JAM). Saat jendela diminimalkan, polling tampilan SHALL dihentikan sementara.

#### Scenario: Berpindah dari tab Thermal saat siaga
- **WHEN** pengguna berpindah dari tab Thermal yang tidak sedang stress test ke tab lain
- **THEN** pembaruan berkala tab Thermal berhenti dan berlanjut dalam 1 detik setelah tab dibuka kembali

#### Scenario: Pengujian panjang di latar
- **WHEN** TEST 24 JAM sedang berjalan dan pengguna membuka tab lain
- **THEN** pengujian dan pencatatan heartbeat tetap berjalan, hanya pembaruan tampilan countdown yang dijeda

### Requirement: Degradasi Anggun saat Hardware atau Sensor Tidak Ada
Setiap modul SHALL tetap terbuka tanpa crash ketika perangkat atau sensor yang dibutuhkannya tidak ada atau tidak dapat diakses (baterai, webcam, mikrofon, dGPU, sensor suhu, crash dump). Modul SHALL menampilkan pesan "Tidak tersedia di perangkat ini" beserta alasan singkat, dan bagian lain modul yang masih bisa dipakai tetap berfungsi.

#### Scenario: PC desktop tanpa baterai
- **WHEN** pengguna membuka tab Battery Health di PC tanpa baterai
- **THEN** tab menampilkan "Baterai tidak terdeteksi di perangkat ini" dan tidak ada error dialog atau crash

#### Scenario: Laptop tanpa webcam
- **WHEN** pengguna membuka tab Webcam Tester dan tidak ada kamera yang terdaftar
- **THEN** tab menampilkan "Kamera tidak terdeteksi" dan tombol Mulai dinonaktifkan

#### Scenario: Sensor suhu tidak terbaca
- **WHEN** semua tier pembacaan suhu CPU gagal
- **THEN** nilai suhu menampilkan "Tidak tersedia", stress test CPU tetap dapat dijalankan, dan putusan termal tidak dilaporkan sebagai lulus maupun gagal

### Requirement: Log Diagnostik Aplikasi
Sistem SHALL menulis log berlevel (INFO, WARNING, ERROR) ke berkas berotasi di folder data lokal aplikasi, dengan batas total ukuran 10 MB. Setiap kegagalan sensor atau worker yang ditangani SHALL tercatat setidaknya sekali beserta jenis error-nya.

#### Scenario: Sensor tidak tersedia
- **WHEN** pembaca suhu jatuh ke fallback karena driver tidak tersedia
- **THEN** log mencatat satu baris WARNING berisi tier yang gagal dan alasannya, tanpa mengulang baris yang sama tiap detik

#### Scenario: Teknisi membuka folder log
- **WHEN** teknisi memilih "Buka Folder Log" dari dialog About FixNow
- **THEN** Windows Explorer terbuka pada folder log aplikasi

### Requirement: Penanganan Error Tak Terduga
Sistem SHALL menangkap exception yang tidak tertangani di thread antarmuka maupun worker, mencatat traceback ke log, dan menampilkan pesan ringkas berbahasa Indonesia tanpa menutup aplikasi bila state masih aman.

#### Scenario: Exception di worker benchmark
- **WHEN** worker benchmark storage melempar exception tak terduga
- **THEN** pengujian dihentikan, berkas sementara dihapus, antarmuka menampilkan "Benchmark gagal, detail tersimpan di log", dan aplikasi tetap berjalan

### Requirement: Identitas Versi Tunggal
Sistem SHALL menampilkan nomor versi yang sama di judul jendela, footer sidebar, dialog About, metadata laporan PDF, dan nama berkas hasil build, yang seluruhnya berasal dari satu definisi versi.

#### Scenario: Rilis versi baru
- **WHEN** nomor versi dinaikkan di satu definisi versi lalu aplikasi di-build
- **THEN** semua lokasi tampilan dan nama executable menampilkan versi baru tanpa perubahan di tempat lain

### Requirement: Penutupan Aplikasi yang Bersih
Saat jendela ditutup, sistem SHALL menghentikan semua worker, timer, stream kamera/mikrofon, dan suara, menghapus berkas sementara benchmark, lalu keluar dalam waktu maksimal 3 detik.

#### Scenario: Menutup saat benchmark berjalan
- **WHEN** pengguna menutup jendela saat benchmark storage dan stress CPU berjalan
- **THEN** proses aplikasi berakhir dalam 3 detik dan tidak ada berkas `.fixnow_cdm_speedtest.tmp` yang tertinggal
