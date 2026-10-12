# Tasks

## 1. Refactor CdmBenchmarkWorker Time-Bounded Engine

- [x] 1.1 Tambahkan parameter durasi `target_duration_s: float = 10.0` pada `CdmBenchmarkWorker.__init__` di `main.py` dan verifikasi inisialisasi default 10 detik berjalan baik.
- [x] 1.2 Implementasikan algoritma circular continuous I/O untuk `_run_seq_q8_read` dan `_run_seq_q8_write` berbasis loop waktu 10 detik dengan warm-up 0.5s dan verifikasi sinyal throughput live terpancar tiap 250-500 ms.
- [x] 1.3 Implementasikan algoritma circular continuous I/O untuk `_run_seq_read` dan `_run_seq_write` (Q1T1) berbasis loop waktu 10 detik dan verifikasi pembacaan/penulisan melingkar unbuffered berjalan tanpa error.
- [x] 1.4 Refactor `_run_rnd_q32_read` dan `_run_rnd_q32_write` dari batasan kuota tetap (4.000 ops) menjadi loop waktu 10 detik kontinu dan verifikasi metrik IOPS/throughput terhitung akurat.
- [x] 1.5 Refactor `_run_rnd_read` dan `_run_rnd_write` (Q1T1) menjadi loop waktu 10 detik kontinu dan verifikasi pembatalan via tombol Stop memutus thread secara instan (< 100 ms).

## 2. UI Live Telemetry Integration

- [x] 2.1 Hubungkan sinyal `test_update` dari worker ke slot pembaruan UI di `SQLDiskMarkWidget` sehingga nilai MB/s berkedip/ter-update secara live selama durasi 10 detik berjalan.
- [x] 2.2 Perbarui pesan progress text di bilah status bawah untuk menampilkan sisa waktu detik (misal: "Testing SEQ1M Q8T1 Read (Sisa 8s)...").

## 3. QA Testing & Verification

- [x] 3.1 Perbarui pengujian unit test di `test_qa_suite.py` untuk memvalidasi eksekusi time-bounded benchmark tanpa kebocoran memori atau handle Win32 menggantung.
- [x] 3.2 Jalankan suite pengujian `python test_qa_suite.py` dan pastikan seluruh test lulus 100% tanpa regresi.
