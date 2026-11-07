# Tasks

## 1. Data perangkat

- [ ] 1.1 Kumpulkan keluaran `Get-Counter '\Thermal Zone Information(*)\Temperature'` dan `Get-CimInstance -Namespace root/wmi MSAcpi_ThermalZoneTemperature` dari Yoga Gen 12 dan satu laptop Gen 6/7, masing-masing sebagai user biasa dan Administrator; simpan sebagai fixture di `docs/thermal-samples/` dan verifikasi berkas ada serta mencatat model CPU, hak akses, dan nilai mentah.
- [ ] 1.2 Tulis kesimpulan di `docs/compat-notes.md`: penyebab 24.9 dan N/A di tiap perangkat (counter kosong, konstan, atau tersaring filter), dan verifikasi catatan menjawab dua Open Questions di design.md.

## 2. Validasi sensor dan penahan nilai

- [x] 2.1 Tambah fungsi murni klasifikasi sampel zona (`die`/`ambient`/`konstan`/`tidak valid`) di `fixnow/sensors/thermal.py` sesuai D1-D2, dan verifikasi tes unit baru lulus untuk 298 K konstan, zona bergerak, nilai 0 sesaat, dan jendela belum penuh.
- [x] 2.2 Pertahankan zona terpilih antar pembacaan (D4) dan verifikasi tes menunjukkan nama sumber tidak berganti pada dua zona bergerak bergantian.
- [x] 2.3 Tambah penahan nilai valid terakhir 5 detik dengan penanda data tertunda di `ThermalSource` (D3), dan verifikasi tes: satu pembacaan kosong tidak mengubah nilai, kosong lebih dari 5 detik menghasilkan `None`.
- [x] 2.4 Jalankan tes sensor yang ada (`test_thermal_guard.py`, `test_admin_mode.py`, `test_experimental_thermal.py`, `test_sensor_driver.py`) dan verifikasi tidak ada regresi, termasuk pembacaan TZS0 di laptop pengembangan.

## 3. Tampilan jujur

- [x] 3.1 Tambah teks dan alasan "Tidak tersedia" tunggal di `fixnow/ui/status.py` (D7) serta pakai di tab Thermal ([main.py:2660](../../../main.py)), GPU (cadangan suhu SoC), dan Endurance; verifikasi tes UI bahwa ketiga tab menampilkan teks yang sama dan tidak menampilkan "N/A" atau 24.9 untuk sensor konstan.
- [x] 3.2 Pastikan benchmark dan proteksi suhu tetap memperlakukan sensor konstan sebagai ambient (tidak menghentikan uji, mode "dibatasi"); verifikasi `test_benchmark_cpu_tab.py` dan `test_thermal_guard.py` lulus.

## 4. PawnIO

- [x] 4.1 Tambah deteksi PawnIO read-only tanpa memuat driver (D5) dan verifikasi tes dengan deteksi ditiru: terpasang, tidak terpasang, dan error baca.
- [x] 4.2 Tampilkan banner "Butuh Administrator / pasang PawnIO" dengan tautan pawnio.eu bila suhu die tidak tersedia, dan verifikasi `test_admin_mode.py` mencakup kasus dengan dan tanpa PawnIO.
- [ ] 4.3 Verifikasi manual di satu laptop Gen 6/7 dan Yoga Gen 12 dengan PawnIO terpasang dan aplikasi sebagai Administrator: suhu die tampil dengan sumber "Hardware DTS"; catat hasil di `docs/sensor-driver.md`.

## 5. Sumber non-driver (bersyarat)

- [ ] 5.1 Hanya bila tugas 1.2 menemukan jalur non-driver yang bekerja (mis. `MSAcpi` dengan admin atau zona DPTF): tambahkan sebagai tier sebelum "Tidak tersedia" dan verifikasi tes terhadap fixture tugas 1.1. Bila tidak ada, catat keputusan "tidak ada jalur" di `docs/compat-notes.md`.

## 6. Dokumen dan integrasi

- [x] 6.1 Koreksi klaim "tier berikutnya tetap bekerja" di `docs/sensor-driver.md` dengan temuan Gen 6/7 dan Yoga, dan verifikasi dokumen menyebut batasnya.
- [x] 6.2 Jalankan seluruh rangkaian tes proyek dan `openspec validate fix-cpu-temp-without-winring0`, lalu verifikasi tidak ada kegagalan.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
