# Design: Streamline UI Headers and Copy

## Context

Lihat `proposal.md` untuk motivasi perubahan ini.
Aplikasi diagnostik FixNow saat ini menggunakan kontainer `QFrame` dengan class `"Card"` untuk setiap header tab. Karena class `.Card` memiliki styling `padding: 14px;`, dan di dalamnya terdapat layout margin bawaan, tinggi header mencapai ~60px. Selain itu, terdapat banner instruksi teks panjang yang memakan ruang vertikal dan bertindak seperti buku panduan, bukan alat kerja diagnostik profesional.

## Goals / Non-Goals

**Goals:**
- Merampingkan seluruh 8 header tab (Keyboard, Speaker, LCD, Webcam, Microphone, Battery, Thermal CPU, GPU) menjadi flat/borderless dengan tinggi ~32px-36px.
- Mengganti banner instruksi panjang di CPU & GPU Stress Test dengan status badge 1 baris yang ringkas (`[ ● Siap Diuji ]` / `[ ● Berjalan ]` / `[ ● Selesai ]`).
- Menghapus teks instruksi redundan pada kartu ekspor PDF di `about_laptop_feature.py` dan tab Kamera/Audio.
- Menjaga kepatuhan 100% terhadap aturan `/antislop` (Mode 1: During) dan memastikan semua unit test QA tetap lulus tanpa regresi.

**Non-Goals:**
- Mengubah arsitektur thread worker, background stress test CPU/GPU (OpenGL), maupun deteksi sensor hardware.
- Mengubah skema warna brand utama FixNow (tetap mengacu pada `fluent-light-ui` brand tokens).

## Decisions

### 1. Flat & Borderless Tab Header Layout
- **Keputusan:** Melepas `setProperty("class", "Card")` dari header tab dan menggunakan layout row langsung atau `QFrame` borderless (`background: transparent; border: none;`). Margin vertikal diatur menjadi `contentsMargins(0, 4, 0, 6)`.
- **Rasional:** Menghilangkan fenomena *card-in-a-card* dan memangkas tinggi header dari ~60px menjadi ~32px.
- **Alternatif yang Dipertimbangkan:** Mempertahankan kartu putih tetapi mengurangi padding (Opsi A). Ditolak karena kartu putih melayang di atas kanvas abu-abu sebelum kartu konten berikutnya masih terasa kaku dan berantakan.

### 2. Status Badge Ringkas untuk CPU & GPU Verdict (Opsi 2)
- **Keputusan:** Saat dalam kondisi siaga (*idle*), teks `"Pemantauan sensor aktif. Klik 'Mulai Stress Test'..."` digantikan dengan pill badge ringkas:
  - Standby: `● Siap Diuji` (teks abu/biru netral, dot hijau lembut)
  - Testing: `● Menguji Performa...` (latar biru lembut `#EFF6FF`, teks `#1D4ED8`)
  - Selesai / Lolos: `✓ Lolos Uji Stabilitas` (latar hijau lembut `#ECFDF5`, teks `#047857`)
  - Darurat (>95°C / Crash): Alert banner merah hanya dirender saat kondisi darurat terjadi.
- **Rasional:** Mengembalikan fungsi banner sebagai penyampai status riil, bukan instruksi penekan tombol.
- **Alternatif yang Dipertimbangkan:** Menghilangkan banner sama sekali (Opsi 1). Ditolak karena teknisi tetap memerlukan umpan balik visual apakah tes sedang berjalan atau sudah selesai.

### 3. Pembersihan Microcopy Redundan
- **Keputusan:** Menghapus `lbl_desc` pada kartu cetak PDF (`about_laptop_feature.py`) dan menyederhanakan info feed kamera/mikrofon.
- **Rasional:** Judul kartu dan tombol aksi sudah jelas mandiri (*self-explanatory*).

## Risks / Trade-offs

- **[Perubahan Object Reference di Test Suite]** → Pastikan widget seperti `stat_label`, `reset_btn`, dan `lbl_verdict_banner` tetap memiliki atribut yang sama di instance tab sehingga pengujian otomatis tidak mengalami `AttributeError`.
- **[Keterbacaan di Layar Kecil]** → Verifikasi tata letak pada resolusi minimum 1366x768 untuk memastikan elemen header sejajar rapi secara horizontal.
