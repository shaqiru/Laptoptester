# Design

## Context

Pembaca suhu `RobustThermalReader.read_temperature()` ([fixnow/sensors/thermal.py](../../../fixnow/sensors/thermal.py)) mencoba lima tier berurutan: DTS dari LibreHardwareMonitor, PDH `Thermal Zone Information`, `MSAcpi` (admin), psutil, WMI perf counter. `ThermalSource` di [hub.py](../../../fixnow/sensors/hub.py) memanggilnya tiap detik dan hasilnya (`cpu_temp`, `cpu_temp_source`, `is_ambient_only`) dipakai tab Thermal, GPU, dan Endurance. Alasan perubahan ada di proposal.md - Why.

Kondisi yang membentuk pendekatan:

- LHM 0.9.6 tidak membawa driver. Suhu DTS per-core hanya tersedia bila PawnIO terpasang (docs/sensor-driver.md). PawnIO belum pernah diuji di perangkat ini.
- Perangkat Gen 6/7 yang dilaporkan membaca 24.9°C kemungkinan menerima 298 K konstan dari firmware (298 - 273.15 = 24.85). Ini belum dibuktikan dengan data dari perangkat itu.
- Penyebab "N/A" di Yoga Gen 12 belum diketahui: counter kosong atau nilai tersaring oleh `v > 200` dan rentang 10-125°C. Perlu data `Get-Counter` dan `MSAcpi_ThermalZoneTemperature` dari perangkat itu.
- Tampilan "N/A" muncul saat `read_temperature()` mengembalikan `None` ([main.py:2660](../../../main.py)), tanpa nilai tertahan.
- Syarat di change `holistic-quality-uplift`: tidak membundel atau memuat driver kernel yang diblokir.

## Goals / Non-Goals

**Goals:**
- Tidak ada angka suhu yang menyesatkan; indikator stabil dan penjelasannya bisa ditindaklanjuti.
- Memulihkan suhu die di Gen 6/7 dan Yoga Gen 12 lewat PawnIO bila pengguna memasangnya, dan lewat sumber non-driver bila data perangkat menunjukkan ada.
- Logika validasi bisa diuji tanpa perangkat keras (input sampel sintetis).

**Non-Goals:**
- Tidak mengembalikan WinRing0 atau LHM 0.9.4.
- Tidak membundel, memasang otomatis, atau memuat driver kernel.
- Tidak mengubah ambang proteksi suhu (spec `thermal-protection`).
- Tidak menulis ulang `UserModeThermalEngine` (jalur beta).

## Decisions

**D1. Validasi sensor dipisah dari pembacaan.** Fungsi murni menerima riwayat sampel per zona dan mengembalikan kelas: `die`, `ambient`, `konstan`, atau `tidak valid`. Alasan: logika ini penyebab bug dan harus diuji dengan data sintetis (298 K konstan, zona bergerak, nilai 0 sesaat). Alternatif: menambah kondisi di `read_temperature()`; ditolak karena sudah menumpuk lima tier dan sulit diuji.

**D2. Sensor konstan diperlakukan sebagai ambient, bukan suhu CPU.** Zona dianggap konstan bila rentang sampel ≤ 0,4°C pada jendela minimal 30 sampel (30 detik) dan nilainya di bawah ambang ambient. Sebelum jendela terisi, status "Menghubungkan sensor" ditampilkan, bukan angka. Alternatif: langsung menandai nilai < 35°C sebagai ambient seperti sekarang; ditolak karena tetap menampilkan angkanya.

**D3. Penahan nilai valid terakhir 5 detik di `ThermalSource`.** Hub sudah punya `STALE_AFTER_S = 5.0` dan penanda "data tertunda"; penahan memakai mekanisme yang sama sehingga tidak ada timer baru. Alternatif: menahan di tiap tab; ditolak karena menggandakan logika dan membuat tab tidak seragam.

**D4. Zona termal dipilih sekali dan dipertahankan.** Zona terpilih dipertahankan selama valid; pindah hanya bila zona itu tidak valid lagi atau muncul zona yang jelas lebih baik (bergerak dan sebelumnya konstan). Menghapus pemilihan ulang tiap tick lewat `moving_zones[0]`.

**D5. PawnIO opsional, dideteksi tanpa memuat driver.** Deteksi membaca keberadaan layanan/berkas PawnIO terpasang (read-only). Bila ada dan admin, LHM 0.9.6 dipakai seperti sekarang; bila tidak, banner "Butuh Administrator / pasang PawnIO" dengan tautan pawnio.eu. Alternatif: opsi (b) tanpa LHM dan opsi WinRing0; ditolak (lihat docs/sensor-driver.md dan syarat antivirus).

**D6. Sumber non-driver untuk Gen 6/7 dan Yoga ditentukan setelah ada data.** Kandidat: `MSAcpi` dengan admin, zona Intel DPTF. Tidak diimplementasikan sebelum data perangkat tersedia (lihat tugas 1). Bila data menunjukkan counter kosong tanpa jalur lain, hasilnya "Tidak tersedia" disertai PawnIO sebagai satu-satunya jalan.

**D7. Teks status satu sumber.** `fixnow/ui/status.py` menyediakan teks dan alasan "Tidak tersedia" yang dipakai tab Thermal, GPU, dan Endurance, menggantikan "N/A" dan teks per-tab.

## Risks / Trade-offs

- **[Data perangkat tidak tersedia]** Penyebab pasti di Yoga/Gen 6/7 belum terbukti → tugas pengumpulan data didahulukan; D6 tidak diimplementasikan sebelum itu. Tanpa data, sisa change tetap berguna (D1-D5).
- **[Jendela 30 detik menunda tampilan angka]** Pengguna melihat "Menghubungkan sensor" hingga 30 detik pada zona yang diragukan → hanya berlaku bila zona belum bergerak; zona yang jelas bergerak atau DTS langsung tampil.
- **[Laptop sehat dengan zona yang memang datar]** Suhu CPU nyata yang stabil di idle bisa dianggap konstan → ambang dibatasi hanya untuk nilai di bawah ambient (< 35°C); di atas itu angkanya tetap tampil.
- **[Regresi ke tier lama]** Mengubah pemilihan zona dapat mengubah sumber di laptop yang kini normal (mis. i5-1235U, TZS0) → tes pada data zona laptop pengembangan dan Yoga sebagai baseline.
- **[PawnIO belum teruji]** Klaim pemulihan suhu die belum diverifikasi → tugas verifikasi manual di satu perangkat Gen 6/7 sebelum change dianggap selesai.

## Migration Plan

Perubahan ada di dalam aplikasi, tanpa migrasi data. Rollback: kembalikan commit change ini; perilaku kembali ke V5 saat ini. `docs/sensor-driver.md` dikoreksi agar tidak lagi menyatakan tier berikutnya cukup di semua perangkat.

## Open Questions

- Isi counter `Thermal Zone Information` dan `MSAcpi` di Yoga Gen 12 dan laptop Gen 6/7 (menentukan D6).
- Apakah PawnIO memulihkan suhu die di Gen 6/7 (menentukan apakah D6 perlu selain D5).
