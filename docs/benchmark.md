# Benchmark CPU dan GPU

Dokumen untuk change `cpu-gpu-benchmark`: panduan teknisi di bagian pertama, catatan pengukuran dan keputusan teknis di bagian berikutnya.

## Panduan teknisi

### Menjalankan benchmark

Tab **Suhu & Thermal (CPU)** dan tab **GPU Stress** masing-masing punya tombol **Jalankan Benchmark**. Durasi (60 detik) dan beban (semua thread / shader tetap) tidak dapat diubah, sehingga hasilnya sebanding antar-laporan. Stress test bebas yang lama tetap ada untuk uji ketahanan dan tidak menghasilkan skor. Hanya satu uji berbeban penuh berjalan dalam satu waktu; pindah tab atau menutup aplikasi menghentikan benchmark (tercatat "Dihentikan manual").

Hasil benchmark hanya hidup selama aplikasi terbuka. Setelah uji selesai, hasilnya tampil di **kartu skor** pada tab (lihat bagian berikutnya) dan, di edisi teknisi, dapat dicetak ke **laporan PDF**. Tidak ada riwayat yang disimpan: cetak PDF "sebelum" lalu PDF "sesudah" servis, dan bandingkan keduanya. Edisi publik tidak punya PDF, jadi hasilnya hanya terbaca di kartu selama aplikasi terbuka.

### Kartu skor di layar

Kartu muncul di panel status tab, tepat di bawah banner status, di edisi teknisi dan publik, di tab CPU dan GPU. Isinya:

| Bagian | Arti |
|---|---|
| Awal | Skor burst (10 detik pertama) |
| Bertahan | Skor 20 detik terakhir |
| Turun | Penurunan dari Awal ke Bertahan, dalam persen |
| Baris status | Hasil dan durasi, misalnya "Selesai 60 dtk" atau "Dihentikan di detik 34" |
| Tombol **Detail** | Membuka suhu puncak, klok rata-rata, dan kondisi uji. Tertutup secara bawaan |

Cara membaca bagian yang kosong:

- **"-"** di sebuah kolom berarti datanya belum cukup untuk menghitung angka itu. Bukan nol. Uji "dibatasi" 20 detik, misalnya, hanya punya skor Awal; kolom Bertahan dan Turun tertulis "-".
- **"Belum ada skor"** muncul hanya bila tidak ada skor Awal maupun Bertahan, dengan satu baris alasan (misalnya "Dihentikan di detik 1").
- **"Tidak sebanding dengan uji penuh 60 detik"** muncul bila uji dibatasi, dihentikan suhu, atau dihentikan manual tetapi sudah ada skor. Angkanya tetap tampil, tetapi jangan dipakai untuk membandingkan dua laporan.
- Di tab CPU, kartu metrik **SKOR BENCHMARK** di baris atas tetap menjadi ringkasan satu angka: skor Bertahan, atau skor Awal bila skor Bertahan belum ada, atau "-" bila tidak ada skor sama sekali.

Kartu hanya mengubah tampilan di layar. Teks di PDF tidak berubah.

### Membaca skor

| Baris di PDF | Arti |
|---|---|
| Skor awal (burst) | Rata-rata unit kerja per detik pada 10 detik pertama (detik pertama dibuang sebagai pemanasan). Menunjukkan performa saat komponen masih dingin |
| Skor bertahan | Rata-rata 20 detik terakhir. Menunjukkan performa setelah panas menumpuk |
| Penurunan | Selisih burst dan bertahan dalam persen. Throttling besar berarti pendinginan lemah |
| Suhu puncak, klok rata-rata | Dari sensor; ditulis "tidak terbaca" bila sensor tidak ada, bukan nol |
| Kondisi uji | Durasi, jumlah thread (CPU), tingkat shader dan renderer (GPU), status daya, dan apakah suhu terpantau |

Setelah pembersihan atau penggantian pasta termal, yang biasanya membaik adalah **skor bertahan** dan **penurunan**, bukan skor burst.

Satuan skor ("poin") sengaja tidak punya arti baku: jangan membandingkan skor antar-model laptop. Bandingkan hanya dua laporan dari perangkat yang sama.

### Syarat dua laporan layak dibandingkan

Kondisi uji pada kedua PDF harus sama:

- durasi 60 detik (bukan "dibatasi 20 detik" atau "dihentikan")
- status daya sama (charger terpasang di keduanya)
- jumlah thread dan, untuk GPU, tingkat shader dan renderer yang sama
- mode CPU "proses" (bukan "mode terbatas (thread)")
- tutup aplikasi lain sebelum menguji, dan beri jeda agar laptop kembali dingin

Bila ada baris "skor tidak sebanding dengan uji penuh 60 detik", jangan pakai hasil itu sebagai pembanding.

### Status akhir

| Status | Arti |
|---|---|
| Selesai | Berjalan penuh 60 detik |
| Dihentikan karena suhu | Penjaga suhu menghentikan uji; skor parsial dicetak beserta detik penghentian. Itu sendiri temuan: pendinginnya tidak mampu menahan beban |
| Dibatasi (suhu tidak terpantau) | Suhu die tidak terbaca (biasanya akun non-admin), jadi uji dibatasi 20 detik dengan peringatan |
| Dihentikan manual | Teknisi menekan Hentikan, pindah tab, atau menutup aplikasi |
| Gagal | Pekerja atau rendering OpenGL berhenti; aplikasi tetap hidup dan detailnya ada di log |

Baris benchmark yang belum dijalankan dicetak **Belum diuji**; GPU tanpa OpenGL memadai dicetak **Tidak tersedia** beserta alasannya.

### Proteksi suhu

Berlaku untuk benchmark dan stress test bebas, CPU dan GPU. Hanya suhu die yang valid yang dipakai; suhu ambient tidak pernah menghentikan uji.

- Suhu menyentuh 95°C: jendela 4 detik dibuka. Bila suhu kembali di bawah 95°C pada detik mana pun, jendela dibatalkan dan uji lanjut.
- Pada detik ke-4, uji berhenti bila median tiga pembacaan terakhir tidak lebih rendah dari suhu awal jendela (plateau atau naik). Penurunan nyata membuat uji lanjut; derau sensor sekitar ±1°C tidak membatalkan uji.
- 100°C atau lebih: uji berhenti seketika.

### Perangkat tanpa sensor suhu die

Bila benchmark berjalan "dibatasi", log aplikasi (folder log aplikasi, entri `Benchmark CPU/GPU dibatasi tanpa suhu die`) mencatat model CPU atau GPU, sumber sensor yang gagal, dan status Administrator. Kirim baris itu bersama model perangkat untuk ditindaklanjuti. Menjalankan aplikasi sebagai Administrator biasanya membuat suhu die terbaca.

### Contoh laporan

- [laporan-dengan-benchmark.pdf](benchmark-samples/laporan-dengan-benchmark.pdf): CPU selesai, GPU dibatasi (tanpa suhu die)
- [laporan-tanpa-benchmark.pdf](benchmark-samples/laporan-tanpa-benchmark.pdf): kedua baris "Belum diuji"
- Pratinjau PNG berada di folder yang sama.

---

## Pengukuran awal benchmark CPU (tugas 3.1)

Alat: `python tools/bench_spike.py 10 3` (3 ulangan, 10 detik setelah pemanasan 1,5 detik). Perangkat: laptop pengembangan, 12 thread logis, Windows 11, Python 3.14.

| Mode | Unit/detik (3 ulangan) | CPU total | Memori | Variasi |
|---|---|---|---|---|
| Proses pekerja (utama) | 1.472 / 1.466 / 1.473 | 100% | ~4 MB per proses, 51 MB total | 0,4% |
| Thread (cadangan) | 10.336 / 9.501 / 9.758 | 88-92% | di dalam proses aplikasi | 8,5% |

Keputusan:
- Mode proses dipakai sebagai jalur utama: memuat semua inti ~100%, variasi jauh di bawah target 3%, dan kecil di memori, jadi aman untuk laptop 4 GB.
- Mode thread hanya cadangan bila proses tidak dapat dijalankan. Unitnya berbeda (hash, bukan campuran integer/float/memori), variasinya melewati 3%, dan hasilnya selalu ditandai "mode terbatas (thread)" di kondisi uji.
- Pekerja tidak dijalankan lewat `multiprocessing` melainkan `<exe> --bench-worker <shm> <indeks>` (mode pengembangan: `python -m fixnow.core.bench_worker`). Alasan: pada build PyInstaller, `multiprocessing` spawn mengimpor ulang skrip utama sehingga seluruh aplikasi (Qt dan lainnya) ikut dimuat di tiap proses anak. Memori bersama (`SharedMemory`) menyimpan bendera berhenti, detak jantung induk, dan penghitung unit; pekerja berhenti sendiri bila induk tidak berdetak 10 detik, jadi tidak ada proses yatim bila aplikasi mati mendadak.
- Pekerja berjalan dengan prioritas di bawah normal agar antarmuka tetap responsif saat semua inti penuh.

## Pengukuran awal benchmark GPU (tugas 4.2)

Alat: `python tools/gpu_bench_spike.py 6 3` (3 ulangan, 6 detik, konteks OpenGL luar layar). Perangkat: laptop pengembangan, Intel Iris Xe Graphics, OpenGL 4.6.

| Tingkat | Iterasi shader | Unit/detik (3 ulangan) | Satu unit | Batch terlama | Variasi |
|---|---|---|---|---|---|
| Penuh | 384 | 230,4 / 229,1 / 232,6 | ~4,3 ms | 52 ms | 1,5% |
| Ringan | 96 | 900,7 / 891,6 / 906,4 | ~1,1 ms | 56 ms | 1,6% |

Keputusan:
- Konstanta: penuh = 384 iterasi, ringan = 96, FBO 1280x720, batch menyesuaikan diri ke ~50 ms. Variasi di bawah target 3% dan tidak ada batch mendekati 100 ms.
- Satu unit tingkat penuh di iGPU lemah (mis. generasi lama dengan OpenGL 3.1) bisa mencapai ratusan milidetik. Renderer menjalankan satu unit percobaan sebelum benchmark; bila lebih dari 300 ms, otomatis turun ke tingkat ringan dan hasil mencatat tingkat "ringan", sehingga jauh dari batas reset driver Windows (TDR, ~2 detik).
- Beban GPU 3D dari SensorHub diperiksa di tugas 4.3 saat benchmark berjalan di tab.

## Uji nyata di laptop pengembangan (tugas 4.3)

Benchmark GPU dijalankan penuh 60 detik lewat tab GPU Stress di jendela asli (Intel Iris Xe, OpenGL 4.6, tingkat penuh): status Selesai, burst ~201 dan bertahan ~217 unit/detik (iGPU menaikkan klok pelan-pelan di awal), beban 3D dari SensorHub 96-99% selama uji. Skor di dalam aplikasi lebih rendah dari uji luar layar (~230) karena siklus paint Qt.

## Uji build beku (tugas 3.5)

Build `FixNowDiagnostics.spec` dibangun ke folder sementara (agar `dist\` rilis tidak tertimpa), lalu pekerja diuji langsung dari exe hasil build dengan `<exe> --bench-worker <shm> <indeks>`:

- 3 pekerja berjalan, penghitung unit naik (759 unit dalam ~7 detik), `healthy()` benar.
- Tidak ada jendela terlihat milik proses pekerja; `stop()` menghentikan semuanya, tidak ada proses tersisa.
- Argumen salah / shm tidak ada: kode keluar 3 dalam 0,4 detik tanpa membuka aplikasi (`main.py` menangani `--bench-worker` sebelum impor berat).
- Memori: ~48 MB per pekerja di build beku. Kode pekerja tidak mengimpor Qt, tetapi hook runtime PyInstaller memuat QtCore di tiap proses (di mode pengembangan hanya ~4 MB). Karena itu `start_runner` memeriksa RAM kosong: bila kurang dari jumlah pekerja x 50 MB x 1,5, benchmark memakai mode thread (ditandai "mode terbatas (thread)" di kondisi uji). Contoh: 12 pekerja butuh ~900 MB RAM kosong.
- Uji klik tombol benchmark di aplikasi hasil build tidak otomatis; dicakup di tugas 6.3.

## Uji manual lintas kondisi (tugas 6.3)

Perangkat: laptop pengembangan (Lenovo IdeaPad Flex 5 14IAU7, Intel Core i5-1235U 12 thread, Iris Xe, Windows 11), akun non-admin, charger terpasang. Diuji lewat `MainWindow` asli dengan SensorHub sungguhan (skrip uji di luar repo). Suhu CPU dari "Thermal Zone (TZS0)" terbaca tanpa admin dan bukan ambient, sehingga uji berjalan dalam mode pemantauan penuh.

| Kondisi | Hasil |
|---|---|
| Benchmark CPU penuh 60 detik, 12 pekerja | Selesai, durasi 60 dtk, mode proses, tanpa proses tersisa |
| Benchmark GPU penuh 60 detik (tab GPU Stress) | Selesai, beban 3D 96-99% (lihat bagian GPU di atas) |
| Berhenti manual (tombol Hentikan) di detik 8 | "Dihentikan manual", skor burst parsial, pekerja berhenti |
| Pindah tab saat berjalan (`switch_tab`) | Benchmark dihentikan, status "Dihentikan manual", tanpa proses tersisa |
| Menutup aplikasi saat berjalan | Dicakup `closeEvent` yang memanggil `stop_stress_test`; pekerja juga berhenti sendiri setelah 10 detik tanpa detak induk |

### Bug yang ditemukan lewat uji ini

Pada putaran pertama, benchmark CPU 60 detik di aplikasi berhenti "Gagal: pekerja benchmark berhenti tiba-tiba" di sekitar detik 30, padahal semua pekerja hidup. Spike 10 detik sebelumnya tidak menangkapnya. Penyebab: penghitung 64-bit dibaca dengan `struct`; saat pekerja menulis tepat pada kelipatan 256 (255 menjadi 256), induk sesaat membaca nilai "sobek" (0 atau 511), dan `healthy()` menganggap pekerja tanpa progres. Perbaikan: akses memori bersama lewat `memoryview` bertipe `Q` (satu operasi 8 byte sejajar) dan `healthy()` mengingat pekerja yang pernah terlihat berjalan. Hasil setelah perbaikan: 3 putaran x 65 detik dengan 12 pekerja sehat semua, dan benchmark di aplikasi Selesai 60 detik. Tes regresi ada di `test_bench_runner.py`.

### Belum teruji di perangkat nyata

- Mode "dibatasi" dengan sensor ambient asli (akun non-admin pada laptop tanpa suhu die): hanya diuji lewat snapshot sensor tiruan (`test_benchmark_cpu_tab.py`, `test_benchmark_gpu_tab.py`), karena laptop ini membaca suhu die tanpa admin.
- Penghentian suhu (plateau di 95°C atau 100°C): diuji lewat suhu tiruan; laptop ini tidak mencapai 95°C pada benchmark.
- iGPU lama (OpenGL 2.x atau 3.1) dan CPU AMD E1 / Intel generasi 1-3: tidak tersedia. Tingkat shader ringan dan penurunan otomatis diuji dengan waktu tiruan saja.
- Uji klik tombol benchmark di aplikasi hasil build beku (`.exe`): pekerja beku sudah diuji, tombol di GUI beku belum.

## Uji kartu skor di tab CPU (change `benchmark-score-card`)

Benchmark CPU sungguhan (12 pekerja, sensor nyata, platform Windows asli) di `ThermalCpuStressTab` yang dikemudikan lewat tombol "Jalankan Benchmark" dan "Hentikan". Berjalan dari kode sumber, bukan dari `.exe` hasil build.

| Skenario | Hasil kartu |
|---|---|
| Selesai penuh 60 detik | Awal 1.316, Bertahan 1.553, Turun 0,0%, "Selesai 60 dtk", tanpa penanda; kartu metrik "1,553 poin" |
| Dihentikan di detik 1 | "Belum ada skor", alasan "Dihentikan di detik 1" tampil satu kali; kartu metrik "-" |
| Dihentikan di detik 22 | Awal 1.522, Bertahan "-", Turun "-", "Dihentikan di detik 22", penanda "Tidak sebanding dengan uji penuh 60 detik"; kartu metrik "1,522 poin" (jatuh ke skor Awal) |

Tangkapan layar: `docs/screenshots/benchmark-score-card/real-cpu-selesai.png`, `real-cpu-detik1.png`, `real-cpu-tengah.png`.

Temuan uji: pada kasus detik 1, teks "Dihentikan di detik 1" awalnya tampil dua kali (baris status dan alasan). Diperbaiki dengan menyembunyikan alasan bila sama dengan baris status; tes widget disesuaikan.

Belum diuji: kartu di tab GPU dengan benchmark GPU sungguhan (hanya hasil GPU tiruan), mode dibatasi dengan sensor ambient asli, penghentian suhu di perangkat nyata, iGPU atau CPU lama, dan klik tombol di `.exe` hasil build. Catatan terpisah: label "Sisa: 00:59" tidak diatur ulang setelah benchmark dihentikan di detik 1 (perilaku lama, bukan dari change ini).
