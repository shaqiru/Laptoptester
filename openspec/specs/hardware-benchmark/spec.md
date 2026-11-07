# hardware-benchmark Specification

## Purpose

Memberi teknisi skor performa CPU dan GPU yang nyata, berdurasi tetap, dan dapat dibandingkan antar-laporan PDF sehingga dampak pembersihan atau penggantian pasta termal dapat dibuktikan dengan angka.

## Requirements

### Requirement: Benchmark CPU Berdurasi Tetap
Sistem SHALL menyediakan tombol "Jalankan Benchmark" pada tab stress CPU yang menjalankan beban selama sekitar 60 detik pada seluruh thread logis, tanpa pilihan durasi atau jumlah thread. Stress test bebas yang ada SHALL tetap tersedia dan tidak berubah fungsinya.

#### Scenario: Teknisi menjalankan benchmark CPU
- **WHEN** teknisi menekan "Jalankan Benchmark" di tab CPU
- **THEN** beban berjalan sekitar 60 detik pada semua thread logis, kontrol durasi dan thread dikunci, dan hasil ditampilkan setelah selesai.

#### Scenario: Stress test bebas tetap tersedia
- **WHEN** teknisi memakai kontrol durasi dan thread yang sudah ada
- **THEN** stress test bebas berjalan seperti sebelumnya dan tidak menghasilkan skor benchmark.

### Requirement: Skor CPU Burst dan Bertahan
Sistem SHALL menghitung skor burst dari 10 detik pertama dan skor bertahan dari 20 detik terakhir benchmark CPU, serta persentase penurunan di antara keduanya, suhu puncak, dan klok rata-rata.

#### Scenario: Benchmark CPU selesai penuh
- **WHEN** benchmark CPU berjalan sampai akhir
- **THEN** hasil memuat skor burst, skor bertahan, persentase penurunan, suhu puncak, dan klok rata-rata.

#### Scenario: Suhu atau klok tidak terbaca
- **WHEN** suhu atau klok tidak tersedia selama benchmark
- **THEN** skor tetap dihitung dan nilai yang tidak terbaca ditandai "tidak terbaca", bukan nol.

### Requirement: Beban CPU Tidak Bergantung Instruksi Khusus
Sistem SHALL memakai beban CPU yang campuran (integer, floating point, memori) sehingga skor tidak bergantung pada ada atau tidaknya instruksi khusus seperti SHA-NI, dan benchmark SHALL dapat berjalan di prosesor Intel Core generasi 1 dan AMD E1 sampai prosesor terbaru.

#### Scenario: CPU lama tanpa instruksi hash khusus
- **WHEN** benchmark dijalankan pada CPU tanpa SHA-NI
- **THEN** benchmark selesai tanpa error dan menghasilkan skor.

### Requirement: Benchmark GPU Resolusi Tetap
Sistem SHALL menjalankan benchmark GPU dengan beban fragment shader berat pada framebuffer luar layar beresolusi tetap tanpa VSync, sehingga skor tidak berubah oleh ukuran jendela, dan skor SHALL berupa waktu untuk menyelesaikan pekerjaan tetap, bukan FPS.

#### Scenario: Jendela diubah ukurannya saat benchmark
- **WHEN** teknisi mengubah ukuran jendela aplikasi selama benchmark GPU
- **THEN** beban dan skor tidak terpengaruh.

#### Scenario: Benchmark GPU selesai
- **WHEN** benchmark GPU berjalan sekitar 60 detik sampai akhir
- **THEN** hasil memuat skor burst, skor bertahan, persentase penurunan, suhu puncak (bila terbaca), dan klok rata-rata (bila terbaca).

### Requirement: Tingkat Kemampuan GPU Otomatis
Sistem SHALL memilih tingkat benchmark GPU dari hasil probe OpenGL: shader penuh pada OpenGL 3.0 ke atas, shader ringan pada OpenGL 2.x, dan menonaktifkan benchmark dengan penjelasan bila OpenGL tidak memadai atau driver grafis belum terpasang.

#### Scenario: GPU OpenGL 3.0 ke atas
- **WHEN** probe melaporkan OpenGL 3.0 atau lebih tinggi
- **THEN** benchmark memakai shader penuh dan hasil mencatat tingkat "penuh".

#### Scenario: GPU OpenGL 2.x
- **WHEN** probe melaporkan OpenGL 2.x
- **THEN** benchmark memakai shader ringan dan hasil mencatat tingkat "ringan", yang skornya tidak sebanding dengan tingkat penuh.

#### Scenario: Tanpa OpenGL memadai
- **WHEN** probe melaporkan OpenGL di bawah 2.0 atau hanya renderer bawaan Windows
- **THEN** tombol benchmark GPU nonaktif dengan penjelasan, dan aplikasi tidak crash.

### Requirement: Benchmark Tanpa Sensor Suhu Die
Sistem SHALL tetap menjalankan benchmark ketika suhu die tidak terbaca (hanya sensor ambient), dengan batas waktu 20 detik dan peringatan yang terlihat, serta SHALL menulis ke log model CPU atau GPU, sensor yang gagal, dan status Administrator.

#### Scenario: Suhu die tidak terbaca
- **WHEN** teknisi menjalankan benchmark dan suhu die tidak terbaca
- **THEN** benchmark berhenti pada 20 detik, banner peringatan "suhu tidak terpantau" ditampilkan, dan hasil ditandai "dibatasi".

#### Scenario: Log untuk tindak lanjut perangkat
- **WHEN** benchmark berjalan tanpa suhu die
- **THEN** log memuat model CPU atau GPU, nama sensor yang gagal, dan apakah aplikasi berjalan sebagai Administrator.

### Requirement: Kondisi Uji Dicatat
Sistem SHALL mencatat kondisi uji setiap benchmark: durasi sebenarnya, jumlah thread, status charger, mode pemantauan suhu (penuh atau tidak terpantau), tingkat GPU dan nama renderer OpenGL yang dipakai bila ada, dan status akhir (selesai, dihentikan suhu, dibatasi, atau dihentikan manual).

#### Scenario: Benchmark dihentikan manual
- **WHEN** teknisi menghentikan benchmark sebelum selesai
- **THEN** skor parsial dicatat dengan status "dihentikan manual" dan durasi sebenarnya.

#### Scenario: Charger tidak terpasang
- **WHEN** benchmark berjalan pada laptop yang memakai baterai
- **THEN** kondisi uji mencatat "baterai" sehingga teknisi tahu hasil tidak sebanding dengan uji bercharger.

### Requirement: Kartu Skor Benchmark di Layar
Sistem SHALL menampilkan hasil benchmark CPU dan GPU di layar sebagai kartu skor berisi skor Awal (burst), skor Bertahan, dan Penurunan, ditambah satu baris status yang memuat hasil dan durasi uji. Kartu SHALL tampil di semua edisi aplikasi dan di dalam verdict card tab, tepat di bawah banner status.

#### Scenario: Benchmark CPU selesai penuh
- **WHEN** benchmark CPU berjalan 60 detik sampai akhir
- **THEN** kartu menampilkan angka Awal, Bertahan, dan Turun dalam persen, dengan baris status "Selesai 60 dtk".

#### Scenario: Benchmark GPU selesai penuh
- **WHEN** benchmark GPU berjalan 60 detik sampai akhir
- **THEN** tab GPU menampilkan kartu skor dengan susunan yang sama seperti tab CPU.

#### Scenario: Semua edisi
- **WHEN** aplikasi berjalan sebagai edisi teknisi atau edisi publik dan benchmark selesai
- **THEN** kartu skor tampil di kedua edisi dengan isi yang sama.

### Requirement: Detail Benchmark Dapat Dilipat
Sistem SHALL menempatkan suhu puncak, klok rata-rata, dan kondisi uji di bagian detail di bawah kartu skor. Bagian detail SHALL terlipat secara bawaan dan dapat dibuka serta ditutup pengguna tanpa memulai ulang uji.

#### Scenario: Detail terlipat secara bawaan
- **WHEN** hasil benchmark baru tampil
- **THEN** hanya kartu skor yang terlihat dan detail tertutup.

#### Scenario: Pengguna membuka detail
- **WHEN** pengguna membuka bagian detail
- **THEN** suhu puncak, klok rata-rata, dan kondisi uji tampil, dengan nilai yang tidak terbaca ditulis "tidak terbaca", bukan nol.

### Requirement: Kartu Skor Saat Skor Tidak Ada
Sistem SHALL menampilkan "Belum ada skor" beserta satu baris alasan di kartu ketika benchmark tidak menghasilkan satu pun skor. Bagian skor yang datanya kurang SHALL ditulis "-". Kartu SHALL NOT menampilkan angka nol sebagai pengganti skor, dan frasa "data tidak cukup" SHALL tidak diulang di tiap kolom.

#### Scenario: Dihentikan sebelum data cukup
- **WHEN** benchmark dihentikan di detik 1
- **THEN** kartu menampilkan "Belum ada skor" dan alasan "Dihentikan di detik 1", tanpa angka di kolom Awal, Bertahan, dan Turun.

#### Scenario: Benchmark gagal
- **WHEN** benchmark berakhir dengan status gagal
- **THEN** kartu menampilkan "Belum ada skor" dan alasan kegagalan.

#### Scenario: Hanya sebagian skor tersedia
- **WHEN** benchmark menghasilkan skor Awal tetapi tidak cukup data untuk skor Bertahan
- **THEN** kolom Awal menampilkan angka, kolom Bertahan dan Turun menampilkan "-", dan kartu tidak menulis "Belum ada skor".

### Requirement: Penanda Skor Tidak Sebanding
Sistem SHALL menambahkan penanda "tidak sebanding dengan uji penuh 60 detik" pada kartu skor ketika uji dibatasi, dihentikan karena suhu, atau dihentikan manual setelah ada skor. Skor yang ada SHALL tetap ditampilkan bersama penanda itu.

#### Scenario: Uji dibatasi 20 detik
- **WHEN** suhu die tidak terbaca sehingga benchmark dibatasi 20 detik
- **THEN** kartu menampilkan skor Awal, kolom yang tidak dapat dihitung bertanda "-", baris status "Dibatasi 20 dtk", dan penanda tidak sebanding.

#### Scenario: Dihentikan setelah data cukup
- **WHEN** benchmark dihentikan manual di detik 34 setelah skor Awal dan Bertahan dapat dihitung
- **THEN** kartu menampilkan kedua skor, baris status "Dihentikan di detik 34", dan penanda tidak sebanding.

### Requirement: Kartu Metrik Skor Tanpa Nol Palsu
Sistem SHALL menampilkan "-" pada kartu metrik "SKOR BENCHMARK" di tab CPU ketika benchmark tidak menghasilkan skor, bukan "0 poin". Kartu metrik SHALL tetap dipertahankan sebagai ringkasan satu angka di samping kartu skor.

#### Scenario: Tidak ada skor
- **WHEN** benchmark CPU berakhir tanpa skor Awal maupun Bertahan
- **THEN** kartu metrik menampilkan "-" dan label status, tidak "0 poin".

#### Scenario: Ada skor
- **WHEN** benchmark CPU menghasilkan skor Bertahan
- **THEN** kartu metrik menampilkan skor Bertahan sebagai ringkasan satu angka.

### Requirement: Tampilan Layar Terpisah dari Laporan PDF
Sistem SHALL menghasilkan teks kartu skor di layar dari jalur yang terpisah dari teks keterangan benchmark di laporan PDF, sehingga perubahan tampilan layar tidak mengubah isi PDF.

#### Scenario: PDF tidak berubah
- **WHEN** laporan PDF dicetak setelah kartu skor ditambahkan, dengan hasil benchmark yang sama
- **THEN** sel keterangan Benchmark CPU dan Benchmark GPU di PDF identik dengan sebelum perubahan.
