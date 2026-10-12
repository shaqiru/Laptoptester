# Proposal: Modern Windows 11 Fluent Light UI Refinement

## Why

Aplikasi diagnosa perangkat keras **FixNow Diagnostics v2.0 Enterprise** saat ini menggunakan antarmuka bergaya gelap/campuran (*mixed dark-slate*) yang belum sepenuhnya selaras dengan panduan identitas merek (*Brand Color Palette*) resmi FIXNOW.id serta standar antarmuka modern Windows 11.

Pembaruan ini bertujuan untuk merombak tampilan visual aplikasi secara menyeluruh ke gaya **Windows 11 Fluent UI (Light Mode)** yang bersih, profesional, dan nyaman digunakan teknisi di meja servis laptop, dengan berpedoman ketat pada panduan palet warna resmi FixNow:
- **Ocean Blue (`#0169E9`)**: Warna primer brand, aksen interaktif, dan status aktif.
- **Pure White (`#FFFFFF`)**: Permukaan kartu (*card surface*), input, dan kontainer utama.
- **Clover Green (`#25D366`)**: Indikator status kesehatan prima (GOOD), tombol WhatsApp hotline, dan konfirmasi sukses.
- **Jet Black (`#000000`)**: Tipografi utama berkontras tinggi dan judul tegas.
- **Chalk White (`#F4F4F4`)**: Latar kanvas aplikasi dan bilah navigasi samping.

## What Changes

1. **Global Stylesheet (QSS) Overhaul**:
   - Merombak total `MODERN_STYLE` di `main.py` agar menggunakan token warna resmi brand dan hierarki visual berbasis buku desain *Refactoring UI*.
   - Menggantikan latar gelap sidebar (`#0F172A`) dengan gaya **Fluent Navigation** berlatar Chalk White (`#F4F4F4`) dengan active pill indicator berbasis Ocean Blue (`#0169E9`).
2. **Surface Layering & Depth**:
   - Mengadopsi prinsip kedalaman visual modern tanpa bayangan kotor (*soft subtle layering*): Jendela berlatar `#F4F4F4`, kartu berlatar `#FFFFFF`, dengan border halus `1px rgba(0, 0, 0, 0.08)`.
3. **Penyempurnaan System Info Bar (`TopSystemInfoBar`)**:
   - Merancang ulang header global agar lebih ringkas, elegan, dan informatif menggunakan chip ringkasan spesifikasi hardware (Model, CPU, RAM, OS).
   - Menyelaraskan kartu kontak hotline FIXNOW.id dengan warna Clover Green (`#25D366`) yang khas dan profesional.
4. **Kartu Telemetri & Progress Gauges**:
   - Memperbarui kartu metrik di tab CPU/Thermal, GPU, Baterai, dan Storage agar angka metrik tampil tegas (Jet Black `#000000`) dengan bar telemetri ramping (*modern slim bar*) bergradasi status semantik.
5. **Kontrol Interaktif & Tombol (Actions)**:
   - Standarisasi tombol aksi utama (*Primary Button*) menggunakan Ocean Blue `#0169E9` dengan hover `#0059C6`.
   - Standarisasi tombol sekunder menggunakan Pure White `#FFFFFF` dengan outline halus.
   - Tombol penghentian darurat/Stop mempertahankan aksen merah tegas.

## Capabilities

### Modified Capabilities
- `desktop-ui-theme`: Menggantikan tema lama dengan Fluent Light UI terstandarisasi berbasis brand palette FixNow.

## Impact

- **Frontend / Styling**: Modifikasi pada konstanta QSS `MODERN_STYLE` dan beberapa penyesuaian inline stylesheet komponen di `main.py`.
- **Backend / Telemetri**: 0% perubahan pada logika sensor hardware, thread worker, maupun algoritma benchmark CrystalDiskMark sehingga keandalan fungsional dan kestabilan aplikasi 100% terjaga.
- **Testing**: Seluruh test case pada `test_qa_suite.py` harus tetap lulus 100%.
