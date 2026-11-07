# Spec Delta

## ADDED Requirements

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
