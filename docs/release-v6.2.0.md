# Rilis v6.2.0: kartu skor benchmark dan dua edisi

Versi minor di atas 6.1.0: fitur baru yang kompatibel ke belakang.

## Yang baru

- **Kartu skor benchmark** di tab Suhu & Thermal (CPU) dan GPU Stress: Awal, Bertahan, dan Turun, baris status, detail yang dapat dilipat, "Belum ada skor" dan penanda "tidak sebanding" bila perlu. Panduan di [benchmark.md](benchmark.md). Change `benchmark-score-card` (diarsipkan).
- **Dua edisi dari satu kode**, masing-masing dalam folder dan berkas sendiri:
  - `FixNowDiagnostics` (publik): tanpa ekspor PDF, audio uji dari `Suara_NCS`.
  - `FixNowTeknisi` (teknisi): dengan ekspor PDF, audio uji dari `Suara`.
- Kartu metrik "SKOR BENCHMARK" di tab CPU menampilkan "-" saat tidak ada skor, bukan "0 poin".
- `tools/parity_probe.py` baris 41 diperbarui untuk penjaga suhu 6.1.0.

## Paket

| Edisi | Folder build | ZIP portable | Ukuran | SHA-256 |
|---|---|---|---|---|
| Publik | `dist\FixNowDiagnostics-6.2.0\FixNowDiagnostics.exe` | `dist\FixNowDiagnostics-6.2.0-portable.zip` | 69,5 MB | `9c36258814d6f38fefae3c2c6b51be1374ec5618cb734086b1370a216105961d` |
| Teknisi | `dist\FixNowTeknisi-6.2.0\FixNowTeknisi.exe` | `dist\FixNowTeknisi-6.2.0-portable.zip` | 70,7 MB | `deb34e919cecb0c61abfcef5764add2900a44ced97d44f611971334104a21484` |

Checksum ada di `dist\SHA256SUMS.txt` (publik) dan `dist\SHA256SUMS-teknisi.txt`. Rilis 6.0.0 dan 6.1.0 di `dist\` tidak diubah. Installer tidak dibangun: Inno Setup tidak terpasang di mesin ini (`--no-installer`).

## Verifikasi otomatis

- `--self-check` pada kedua `.exe`: `OK`, kode keluar 0. Folder audio hasil build sesuai edisi (`Suara_NCS` di publik, `Suara` di teknisi).
- `pytest`: 402 lulus. `ruff check`: bersih.
- Probe kesetaraan fitur: 59 Lulus, 2 N/A, 0 Gagal (`docs/parity-matrix.md`).
- Benchmark CPU sungguhan di tab dari kode sumber: selesai 60 detik, dihentikan di detik 1, dihentikan di detik 22 (lihat [benchmark.md](benchmark.md)).

## Belum diuji

- Klik tombol benchmark dan kartu skor di `.exe` hasil build (hanya `--self-check` dan uji dari kode sumber).
- Benchmark GPU sungguhan dan kartu skor GPU (hanya hasil tiruan), mode dibatasi dengan sensor ambient asli, penghentian suhu di perangkat nyata, iGPU lama dan CPU AMD E1 / Intel generasi 1-3.
- Pemindaian Microsoft Defender pada kedua build (dilakukan pada 6.0.0, belum pada 6.2.0).
- Matriks perangkat nyata dan installer.
- Tag git `v6.2.0` belum dibuat; perubahan 6.1.0, edisi, dan 6.2.0 belum di-commit.
