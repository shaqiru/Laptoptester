# Spec Delta

## ADDED Requirements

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
