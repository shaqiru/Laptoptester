# Spec Delta

## Purpose

Memberi teknisi skor performa CPU dan GPU yang nyata, berdurasi tetap, dan dapat dibandingkan antar-laporan PDF sehingga dampak pembersihan atau penggantian pasta termal dapat dibuktikan dengan angka.

## ADDED Requirements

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
