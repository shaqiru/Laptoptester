# Tasks

## 1. Pembersihan Microcopy Redundan

- [x] 1.1 Hapus teks penjelas berlebih pada kartu cetak PDF di `about_laptop_feature.py` dan verifikasi tata letak kartu tetap seimbang
- [x] 1.2 Sederhanakan label instruksi kamera dan mikrofon di `main.py` agar tidak bernada tutorial dan verifikasi transisi status perangkat

## 2. Standardisasi Header Tab Flat & Borderless

- [x] 2.1 Konversi header `KeyboardTesterTab` dan `SpeakerTesterTab` menjadi tata letak borderless ramping (~32px) dan verifikasi fungsionalitas tombol reset/status
- [x] 2.2 Konversi header `LCDTesterTab`, `WebcamTesterTab`, dan `MicrophoneTesterTab` menjadi borderless ramping dan verifikasi keselarasan visual
- [x] 2.3 Konversi header `BatteryHealthTab`, `ThermalCpuStressTab`, dan `GpuStressTab` menjadi borderless ramping dan verifikasi keselarasan aksi di sisi kanan

## 3. Implementasi Status Badge Ringkas (Opsi 2)

- [x] 3.1 Implementasikan compact status badge pada modul CPU Thermal untuk status Standby, Running, dan Selesai, serta batasi banner besar hanya untuk peringatan darurat
- [x] 3.2 Implementasikan compact status badge pada modul GPU Stress Test untuk status Standby, Running, dan Selesai
- [x] 3.3 Pastikan kompatibilitas atribut widget pada instance tab agar tidak merusak pemanggilan metode dinamis

## 4. Verifikasi dan Pengujian Kualitas

- [x] 4.1 Jalankan seluruh suite pengujian otomatis `test_qa_suite.py` dan verifikasi 100% test lulus tanpa regresi
- [x] 4.2 Lakukan verifikasi manual sintaks dan aturan antislop (tidak ada karakter em dash, komentar dekoratif, atau dead controls)
