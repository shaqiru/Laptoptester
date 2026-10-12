# Design: Modern Windows 11 Fluent Light UI with Brand Palette

## Context

Aplikasi Laptop Tester (FixNow Diagnostics v2.0 Enterprise) dikembangkan dengan PyQt6 pada Windows 10/11. Antarmuka saat ini menggunakan kombinasi sidebar hitam gelap dengan area konten abu-abu yang kontrasnya terlalu tajam. Desain ini akan diselaraskan dengan **Brand Color Palette resmi FixNow** dan estetika **Windows 11 Fluent Design (Light Mode)**. Lihat `proposal.md` untuk konteks dan motivasi.

## Goals / Non-Goals

**Goals:**
- Mengimplementasikan seluruh palet warna resmi FixNow (Ocean Blue, Pure White, Clover Green, Jet Black, Chalk White) ke dalam QSS (`MODERN_STYLE`).
- Menata antarmuka dengan prinsip *Refactoring UI*: permukaan berlapis (*surface layering*), de-emphasize borders, kontras teks terukur, dan spasi proporsional.
- Menjaga keterbacaan data hardware dari jarak pandang meja kerja teknisi (1-1.5 meter).
- Memastikan tidak ada regresi logika atau perlambatan rendering GUI (0ms GUI impact).

**Non-Goals:**
- Mengubah alur kerja pengujian (workflow) tombol maupun urutan tab diagnostik.
- Menambah library GUI eksternal pihak ketiga (seperti `qfluentwidgets` atau `PyQtDarkTheme`) guna menjaga binary portable PyInstaller tetap ramping dan minim dependensi native C/C++.

## Design Decisions

### 1. Pemetaan Token Palet Warna Brand

| Token Nama | Hex Code | RGB | Penerapan pada Antarmuka |
| :--- | :--- | :--- | :--- |
| **Ocean Blue** | `#0169E9` | `1, 105, 233` | Aksen tombol primer, border indikator tab aktif, progress bar aktif, highlight tombol |
| **Pure White** | `#FFFFFF` | `255, 255, 255` | Latar belakang Card komponen, background form/dropdown, teks tombol primer |
| **Clover Green** | `#25D366` | `37, 211, 102` | Status kesehatan prima (GOOD/Prime), WhatsApp Hotline badge, konfirmasi berhasil |
| **Jet Black** | `#000000` | `0, 0, 0` | Judul aplikasi, angka metrik utama, label bernilai tinggi |
| **Chalk White** | `#F4F4F4` | `244, 244, 244` | Latar belakang jendela (Canvas Window), background sidebar navigasi |
| *Slate Support 1* | `#5A6578` | `90, 101, 120` | Teks sekunder, deskripsi metrik, unit satuan |
| *Slate Support 2* | `#E2E8F0` | `226, 232, 240` | Garis tepi (*subtle border*) pada card dan divider |
| *Amber Warning* | `#D97706` | `217, 119, 6` | Status peringatan S.M.A.R.T dan temperatur hangat |
| *Crimson Danger* | `#DC2626` | `220, 38, 38` | Status kritis, tombol Stop benchmark, alarm bad sector |

### 2. Arsitektur Komponen Antarmuka

#### A. Sidebar Navigasi (Fluent Navigation View)
- **Background**: Chalk White (`#F4F4F4`).
- **Brand Header**:
  - Logo FixNow dipertahankan 28x28px dengan rendering tajam.
  - Judul: "FixNow Diagnostics" (`#000000`, 13px, font-weight: 800).
  - Subtitle: "HARDWARE SUITE" (`#0169E9`, 9px, font-weight: 700, letter-spacing: 0.8px).
- **Navigation Buttons**:
  - *Default State*: Latar transparan, teks `#4A5568`, ikon abu-abu, radius 6px.
  - *Hover State*: Background `#EBEBEB`, teks `#000000`.
  - *Active/Checked State*: Background `#FFFFFF`, teks `#0169E9` (tebal), border kiri 3px solid `#0169E9` (Fluent Pill Indicator).

#### B. Header Global (`TopSystemInfoBar`)
- **Background**: Pure White (`#FFFFFF`) dengan border bawah 1px `#E2E8F0`.
- **Informasi Outlet FIXNOW.id**:
  - Tag outlet: "SERVICE LAPTOP BANDUNG" (`#718096`, 10px, bold).
  - Alamat: "Jl. Cikutra No. 290 Bandung" (`#4A5568`, 11px).
  - WhatsApp Hotline Badge: Dilengkapi badge rounded berlatar `#E8FBF0` dengan teks & ikon Clover Green (`#25D366`) bertuliskan "WA: 0851-3950-6080".
- **Hardware Quick Chips**:
  - 4 chip ringkas berlatar `#F8FAFC` dengan border `#E2E8F0` menampilkan Model, CPU, RAM, dan OS.

#### C. Kartu Data Telemetri & Gauges (Card Pattern)
- Menggunakan class `QFrame.Card`:
  - `background-color: #FFFFFF;`
  - `border: 1px solid #E2E8F0;`
  - `border-radius: 8px;`
  - `padding: 14px;`
- Angka metrik (`QLabel.MetricValue`): 26px, Jet Black (`#000000`), font-weight 700.
- Label metrik (`QLabel.MetricLabel`): 11px, Slate Support (`#5A6578`), font-weight 600.
- Progress bar: Tinggi 5px, background track `#E2E8F0`, chunk dinamis sesuai status.

#### D. Tombol Aksi Terstandarisasi
- `PrimaryBtn`:
  - Background `#0169E9`, teks `#FFFFFF`, hover `#0059C6`, radius 6px, padding `7px 18px`.
- `SecondaryBtn`:
  - Background `#FFFFFF`, border `1px solid #CBD5E1`, teks `#000000`, hover `#F8FAFC`.
- `DangerBtn` / `StopBtn`:
  - Background `#DC2626`, teks `#FFFFFF`, hover `#B91C1C`.

## Risks / Trade-offs

- **[Risk] Kontras Teks pada Latar Terang** → **Mitigasi**: Seluruh teks utama menggunakan Jet Black (`#000000`) dan teks sekunder minimal rasio kontras 4.5:1 (WCAG AA).
- **[Risk] Inkonsistensi Inline Style di Widget Tertentu** → **Mitigasi**: Audit menyeluruh baris QSS inline pada tab-tab pengujian dan arahkan ke class global `MODERN_STYLE`.
- **[Risk] Regresi Fungsional saat Perubahan UI** → **Mitigasi**: Jalankan `python test_qa_suite.py` secara otomatis sebelum dan sesudah perubahan kode.
