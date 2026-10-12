# Proposal: Endurance Testing Enhancements

## Why

Berdasarkan pengujian langsung di lapangan pada tab "TEST 24 JAM", ditemukan beberapa area yang memerlukan penyempurnaan: telemetri suhu CPU belum terbaca karena ketidakcocokan nama method reader, pemisahan tombol Start dan Stop berisiko membatalkan pengujian tanpa sengaja tanpa konfirmasi, aplikasi mengalami throttling/standby saat jendela diminimize ke taskbar, serta teknisi memerlukan fleksibilitas untuk menjeda (pause) dan melanjutkan (resume) pengujian tanpa mengulang hitungan dari awal.

Penyempurnaan ini memastikan pengujian 24 jam berjalan tangguh di latar belakang meskipun laptop digunakan multitasking atau diminimize, memberikan kontrol jeda (pause/resume), menyatukan tombol kontrol dengan dialog konfirmasi penghentian, serta menampilkan data suhu secara akurat.

## What Changes

- **Perbaikan Pembacaan Suhu**: Memperbaiki pemanggilan method pada `RobustThermalReader` dari `get_temperature()` ke `read_temperature()` sehingga nilai suhu real-time CPU langsung tampil.
- **Unified Action Button & Konfirmasi Stop**: Menyatukan tombol Start dan Stop menjadi satu tombol toggle dinamis (Biru "Start Test 24 Jam" saat idle, Merah "Stop Test" saat berjalan), dan memunculkan pop-up modal konfirmasi saat teknisi menekan Stop untuk mencegah penghentian tidak sengaja.
- **Fitur Pause & Resume**: Menambahkan tombol aksi sekunder "Pause Test" (berubah menjadi "Resume Test" saat jeda) yang membekukan countdown dan kanvas tanpa mereset progres waktu yang telah dicapai.
- **Anti-Throttling saat Minimize**: Memperkuat eksekusi latar belakang dengan Windows API execution state flags tambahan (`ES_AWAYMODE_REQUIRED`), memastikan timer internal (`Qt.TimerType.PreciseTimer`) tetap berdetak tanpa terpengaruh penghentian repainting kanvas Qt saat jendela diminimize.

## Capabilities

### New Capabilities
*(None)*

### Modified Capabilities
- `endurance-testing`: Memperbarui requirement kontrol sesi (penyatuan tombol start/stop, penambahan konfirmasi stop, penambahan pause/resume), kehandalan eksekusi background saat diminimize, dan integrasi telemetri suhu.

## Impact

- **UI & Controls**: Perubahan tombol kontrol pada `EnduranceTestTab` di `endurance_feature.py`.
- **Power & Execution**: Penambahan flag `ES_AWAYMODE_REQUIRED` pada `WakeLockManager`.
- **File System**: Checkpoint session menyimpan status `"PAUSED"`.
