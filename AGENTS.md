# Agent Guidelines - FixNow Diagnostics (FixNowDiagnostic-V5)

Panduan resmi untuk seluruh AI Coding Assistant / Agent (Antigravity, Gemini, Claude, Cursor, Copilot, dll.) yang bekerja pada proyek ini.

---

## 1. Repositori Remote & Git Workflow

- **Remote URL Resmi**: `https://github.com/shaqiru/Laptoptester.git`
- **Branch Utama**: `main`
- **Remote Name**: `origin`
- **Aturan Push / Commit Online**:
  - Seluruh pekerjaan git dan commit online **WAJIB** diarahkan ke repositori `https://github.com/shaqiru/Laptoptester.git` pada branch `main`.
  - Pastikan git remote selalu terkonfigurasi ke URL di atas:
    ```bash
    git remote -v
    # origin  https://github.com/shaqiru/Laptoptester.git (fetch)
    # origin  https://github.com/shaqiru/Laptoptester.git (push)
    ```
  - Setelah commit, selalu dorong ke remote:
    ```bash
    git push origin main
    git push origin --tags
    ```

---

## 2. Struktur Proyek & Wilayah Kerja

- **Basis Kode Aktif**: Folder ini (`FixNowDiagnostic-V5/`) adalah basis kode modern v6.x (PySide6, modular, LGPL).
- **Folder Induk (`../`)**: Folder root `LaptopTester/` berisi riwayat monolitik lama (v1.0 s/d v4.6) untuk referensi sejarah saja. Jangan mengedit kode monolitik di folder induk kecuali diminta secara spesifik oleh pengguna. Semua fitur baru, pengujian, dan build dilakukan di dalam `FixNowDiagnostic-V5/`.

---

## 3. Standar Kualitas & Gate Sebelum Commit

Setiap perubahan kode **HARUS** memenuhi kriteria berikut sebelum di-commit dan di-push:

1. **Pengujian Otomatis (Pytest)**:
   ```bash
   .venv\Scripts\python.exe -m pytest
   ```
   Seluruh tes (430+ tes) harus berstatus **HIJAU / PASSED 100%**. Jangan commit jika ada tes yang gagal.
2. **Linting & Code Style**:
   ```bash
   .venv\Scripts\python.exe -m ruff check
   ```
   Semua pemeriksaan ruff harus bersih (`All checks passed!`).
3. **Pemeriksaan Mandiri (Self-Check)**:
   ```bash
   .venv\Scripts\python.exe main.py --self-check
   ```
   Harus mengembalikan output `OK` (exit code 0).
4. **Validasi OpenSpec**:
   Bila ada perubahan spec di `openspec/`:
   ```bash
   openspec validate --specs
   ```

---

## 4. Konvensi Versi & Rilis

- Versi aplikasi **hanya** didefinisikan di [`fixnow/__version__.py`](fixnow/__version__.py).
- Jangan menuliskan literal versi manual di file lain (judul jendela, laporan PDF, dll. membacanya dari `fixnow.__version__`).
- Rilis ditandai dengan Git Tag beranotasi: `git tag -a vX.Y.Z -m "Rilis vX.Y.Z: keterangan"`.
