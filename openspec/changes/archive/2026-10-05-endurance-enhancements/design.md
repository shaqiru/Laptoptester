# Design: Endurance Testing Enhancements

## Context
Fitur "TEST 24 JAM" telah terintegrasi di aplikasi, namun evaluasi teknis menemukan:
1. Suhu CPU menampilkan `-- °C` akibat salah nama method pada reader (`RobustThermalReader`).
2. Tombol Start dan Stop terpisah tanpa konfirmasi penghentian.
3. Saat window diminimize, sistem operasi menerapkan EcoQoS / throttling.
4. Belum ada kemampuan Pause / Resume.

## Goals / Non-Goals

**Goals:**
- Menampilkan suhu CPU secara konsisten dari sensor termal aktif (`read_temperature()`).
- Menggabungkan kontrol ke satu tombol utama dinamis: `[Start Test 24 Jam]` (Biru) <-> `[Stop Test]` (Merah), dengan dialog konfirmasi saat stop.
- Menyediakan tombol sekunder `[Pause Test]` <-> `[Resume Test]`.
- Memastikan timer dan workload berlanjut tanpa hambatan saat aplikasi diminimize atau saat teknisi membuka window aplikasi lain (anti-throttling via `ES_AWAYMODE_REQUIRED` dan `Qt.TimerType.PreciseTimer`).

**Non-Goals:**
- Mengubah arsitektur dasar kanvas 60 FPS atau format checkpoint JSON.

## Decisions

1. **Sinkronisasi Thermal Reader**:
   - Memanggil `_global_thermal_reader.read_temperature()` yang mengembalikan tuple `(temp, source)`.
   - Mengambil `temp` dan memperbarui label `val_cpu_temp` secara berkala (setiap 1-2 detik).

2. **Unified Action Button & Confirmation UX (`/antislop-ui`)**:
   - Satu tombol primer (`btn_action`):
     - Saat IDLE: Latar `#0169E9`, Teks "Start Test 24 Jam".
     - Saat RUNNING: Latar `#DC2626`, Teks "Stop Test".
   - Saat tombol Stop ditekan dalam status RUNNING, panggil `QMessageBox.question()` dengan tombol konfirmasi jelas:
     - `Yes` -> Eksekusi penghentian dan reset wake-lock.
     - `No` -> Batalkan dan biarkan tes tetap berjalan tanpa gangguan.

3. **Pause & Resume Workflow**:
   - Tombol sekunder (`btn_pause`):
     - Default IDLE: `setEnabled(False)`.
     - Saat RUNNING: `setEnabled(True)`, Teks "Pause Test" (Latar abu-abu sekunder).
     - Saat PAUSED: Teks "Resume Test" (Latar amber/biru), `sec_timer.stop()`, kanvas dijeda, checkpoint ditulis `PAUSED`.

4. **Background Execution Persistence saat Minimize**:
   - Tambahkan flag Windows `ES_AWAYMODE_REQUIRED = 0x00000040` pada `SetThreadExecutionState`.
   - Atur timer countdown menggunakan `Qt.TimerType.PreciseTimer` agar tidak terkena coarse-grain timer batching dari Windows saat window tidak aktif.
   - Pindahkan komputasi frame counter sintetis agar tetap maju secara periodik meskipun `paintEvent()` Qt ditunda oleh OS saat jendela terminimize.

## Risks / Trade-offs

- **[Windows 11 Power Throttling]** → Windows 11 terkadang menaruh proses yang diminimize ke EcoQoS.
  *Mitigasi*: Kombinasi `ES_AWAYMODE_REQUIRED` + `ES_CONTINUOUS` + `ES_SYSTEM_REQUIRED` memberitahu Windows Scheduler bahwa proses ini aktif melakukan maintenance/burn-in task.
