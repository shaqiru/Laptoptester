# Tasks

## 1. Pembacaan Event Log `MemoryDiagnostics-Results` & Klasifikasi BugCheck Memori

- [x] 1.1 Implementasikan metode pembacaan Windows System Event Log untuk provider `Microsoft-Windows-MemoryDiagnostics-Results` di `crash_analyzer_feature.py` (mengembalikan status terstandar `"passed"`, `"error_detected"`, `"not_run"`, `"unavailable"` beserta `timestamp`, `event_id`, dan `summary`), lalu verifikasi dengan unit test di `test_crash_analyzer_suite.py` menggunakan mock output `Get-WinEvent`.
- [x] 1.2 Tambahkan penanda `ram_related: bool` pada `BugCheckDatabase.analyze_crash()` di `crash_analyzer_feature.py` untuk kategori/kode bugcheck terkait RAM/memori serta perbarui teks saran agar menyebut Windows Memory Diagnostic (`mdsched.exe`), lalu verifikasi dengan unit test di `test_crash_analyzer_suite.py`.

## 2. Integrasi `mdsched.exe` & Tampilan Status di `CrashAnalyzerTab`

- [x] 2.1 Perbarui `CrashScanWorker` di `crash_analyzer_feature.py` agar ikut mengambil status `MemoryDiagnostics-Results` secara asinkron tanpa memblokir UI, dan verifikasi sinyal worker membawa data hasil diagnostik memori melalui unit test.
- [x] 2.2 Tambahkan tampilan status hasil uji RAM terakhir dan tombol aksi **"Uji RAM (mdsched.exe)"** dengan dialog konfirmasi reboot di `CrashAnalyzerTab` (`crash_analyzer_feature.py`), serta tampilkan konteks hasil `MemoryDiagnostics-Results` di panel detail rekomendasi saat insiden yang dipilih memiliki `ram_related=True`; verifikasi dialog konfirmasi, pembatalan, dan peluncuran `subprocess.Popen` via unit test di `test_crash_analyzer_suite.py`.

## 3. Verifikasi Kualitas & Gate Proyek

- [x] 3.1 Jalankan seluruh gate kualitas di `FixNowDiagnostic-V5/`: `.venv\Scripts\python.exe -m pytest`, `.venv\Scripts\python.exe -m ruff check`, `.venv\Scripts\python.exe main.py --self-check`, dan `openspec validate --specs` hingga seluruhnya lolos tanpa error.
