# Rilis v6.1.0: benchmark CPU dan GPU

Versi minor di atas 6.0.0: fitur baru yang kompatibel ke belakang (tidak ada perubahan yang memutus perilaku lama).

## Yang baru

- Tombol **Jalankan Benchmark** di tab Suhu & Thermal (CPU) dan GPU Stress: 60 detik, semua thread, skor burst, skor bertahan, dan penurunan. Panduan di [benchmark.md](benchmark.md).
- Baris **Benchmark CPU** dan **Benchmark GPU** di laporan PDF ("Belum diuji" bila belum dijalankan).
- Proteksi suhu baru untuk benchmark dan stress test bebas: 95°C dengan jendela 4 detik, henti seketika di 100°C.
- Pekerja benchmark CPU berjalan sebagai proses terpisah (`--bench-worker`).

## Paket

| Hasil | Berkas |
|---|---|
| Folder build | `dist\FixNowDiagnostics-6.1.0\FixNowDiagnostics.exe` (`--onedir`, manifest `asInvoker`) |
| ZIP portable | `dist\FixNowDiagnostics-6.1.0-portable.zip`, 69,5 MB |
| SHA-256 ZIP | `495342f3d4857ca2bc65392127cec0df49497ac9065f447f9efcbd465d6a2c85` |
| Installer | Tidak dibangun di rilis ini (`--no-installer`) |

Rilis 6.0.0 di `dist\` tidak diubah. `SHA256SUMS.txt` kini hanya memuat 6.1.0; checksum 6.0.0 tercatat di [release-v6.0.0.md](release-v6.0.0.md).

## Verifikasi otomatis pada build ini

- `FixNowDiagnostics.exe --self-check`: `OK`, kode keluar 0.
- `FixNowDiagnostics.exe --bench-worker <shm tidak ada> 0`: kode keluar 3 tanpa membuka aplikasi.
- Suite `pytest` 354 tes lulus dan `ruff` bersih (pada kode yang sama sebelum kenaikan versi; tes versi dijalankan ulang setelahnya).

## Belum diuji

Klik tombol benchmark di GUI hasil build ini, mode "dibatasi" dengan sensor ambient asli, penghentian suhu di perangkat nyata, serta iGPU lama dan CPU AMD E1 / Intel generasi 1-3. Rinciannya di bagian akhir [benchmark.md](benchmark.md). Tag git `v6.1.0` belum dibuat.
