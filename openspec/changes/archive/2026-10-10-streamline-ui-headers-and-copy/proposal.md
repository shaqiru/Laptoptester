# Proposal: Streamline UI Headers and Copy

## Why

Aplikasi saat ini memiliki beberapa teks instruksi yang redundan (seperti *"Klik 'Mulai Stress Test' untuk menguji..."* dan *"Cetak lembar diagnosa fisik hardware..."*) yang bertindak layaknya manual tutorial di samping tombol aksi yang sudah jelas fungsinya. Selain itu, penggunaan kontainer `.Card` pada header bar 1 baris di setiap tab menyebabkan penumpukan padding dan margin vertikal yang sangat tebal (~60px), menghabiskan ruang vertikal berharga di layar laptop teknisi.

Perubahan ini diperlukan untuk merampingkan antarmuka, mengurangi beban kognitif (*cognitive load*), menghemat ruang vertikal, dan menyeragamkan seluruh header tab menggunakan gaya Flat/Borderless serta mengganti banner instruksi panjang menjadi status badge yang ringkas (Opsi 2).

## What Changes

- **Flat/Borderless Tab Headers**: Menyeragamkan seluruh header bar pada 8 modul pengujian (Keyboard, Speaker, LCD, Webcam, Mic, Baterai, CPU/Thermal, GPU) menjadi tata letak borderless/flat yang ringkas (~32px-36px tinggi) tanpa frame kartu putih tebal bertumpuk.
- **Compact Status Badges (Opsi 2)**: Menggantikan banner instruksi teks panjang pada modul CPU Thermal dan GPU Stress Test dengan status badge ringkas (misalnya `[ ● Siap Diuji ]`, `[ ● Berjalan ]`, `[ ● Lolos ]`). Alert kotak peringatan hanya akan muncul secara dinamis saat kondisi kritis terdeteksi (seperti overheating > 95°C atau throttling).
- **Pemangkasan Microcopy Redundan**: Menghapus deskripsi berlebih pada kartu cetak laporan PDF (`about_laptop_feature.py`) serta label instruksi di modul Kamera dan Mikrofon.
- **Kepatuhan Antislop & Craftsmanship**: Memastikan kode dan antarmuka bersih dari komentar dekoratif AI, teks em dash (`—`), dan microcopy template yang tidak diperlukan.

## Capabilities

### Modified Capabilities
- `fluent-light-ui`: Memperbarui spesifikasi tata letak header modul agar mengadopsi format borderless compact serta menambahkan standar status badge dinamis untuk modul pengujian hardware.

## Impact

- **Affected Code**:
  - `main.py`: Update header layout pada `KeyboardTesterTab`, `SpeakerTesterTab`, `LCDTesterTab`, `WebcamTesterTab`, `MicrophoneTesterTab`, `BatteryHealthTab`, `ThermalCpuStressTab`, `GpuStressTab`, serta penyesuaian `lbl_verdict_banner` dan styling QSS.
  - `about_laptop_feature.py`: Perampingan kartu export PDF dan penghapusan deskripsi redundan.
- **Dependencies & APIs**: Tidak ada dependensi baru atau perubahan fungsionalitas sensor hardware.
