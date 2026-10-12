# Tasks: Modern Windows 11 Fluent Light UI Implementation

## Phase 1: Foundation & Token Setup
- [x] 1.1 Definisikan token warna resmi brand (Ocean Blue, Pure White, Clover Green, Jet Black, Chalk White) sebagai konstanta warna di `main.py`.
- [x] 1.2 Perbarui konstanta stylesheet global `MODERN_STYLE` agar menerapkan warna kanvas `#F4F4F4`, kartu `#FFFFFF`, border halus `#E2E8F0`, dan tipografi Segoe UI.
- [x] 1.3 Perbarui definisi class CSS dasar: `QFrame.Card`, `QLabel.CardTitle`, `QLabel.MetricValue`, `QLabel.MetricLabel`, `QPushButton.PrimaryBtn`, `QPushButton.SecondaryBtn`.

## Phase 2: Navigation & Header Overhaul
- [x] 2.1 Perbarui styling `SidebarFrame` dan brand header (Judul Jet Black `#000000`, subtitle Ocean Blue `#0169E9`).
- [x] 2.2 Terapkan gaya **Fluent Nav Pill** pada tombol navigasi di sidebar (hover `#EBEBEB`, active background `#FFFFFF` + border-left 3px solid `#0169E9`).
- [x] 2.3 Perbarui `TopSystemInfoBar` dengan chip spesifikasi berlatar putih bersih dan hotline FIXNOW.id beraksen Clover Green (`#25D366`).

## Phase 3: Telemetry Cards & Component Refinement
- [x] 3.1 Perbarui kartu metrik CPU & Thermal (`ThermalCpuStressTab`): Card putih, teks metrik Jet Black, progress bar modern.
- [x] 3.2 Perbarui kartu metrik GPU (`GpuStressTesterTab`): Selaraskan layout card dengan standar Fluent Light.
- [x] 3.3 Perbarui gauge kartu Baterai (`BatteryHealthTab`): Terapkan status warna Clover Green (`#25D366`) saat baterai sehat (>= 80%).
- [x] 3.4 Perbarui tabel dan toolbar `StorageDiagnosticTab` & `CrystalDiskMarkWidget`: Tombol hijau All CDM diselaraskan dengan Clover Green `#25D366` dan tombol Run dengan Ocean Blue `#0169E9`.

## Phase 4: Diagnostic Modules Styling
- [x] 4.1 Perbarui tuts `KeyboardTesterTab` agar bergaya keycaps keyboard fisik modern (Pure White `#FFFFFF`, border `#E2E8F0`, active state menyala Ocean Blue `#0169E9`).
- [x] 4.2 Perbarui antarmuka `SpeakerTesterTab` dan `MicrophoneTesterTab` dengan indikator audio VU-meter berlatar terang.
- [x] 4.3 Tambahkan perbaikan celah kestabilan `tab_storage.stop_benchmark()` pada `MainWindow.closeEvent()`.

## Phase 5: Verification & Quality Assurance
- [x] 5.1 Jalankan `python test_qa_suite.py` untuk memverifikasi seluruh 11 unit test lulus 100%.
- [x] 5.2 Jalankan aplikasi dalam mode live GUI untuk memverifikasi visual kontras, tata letak, dan responsivitas.
