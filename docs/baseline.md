# Baseline v4.6

Suite uji warisan v4.6 dijalankan tanpa perubahan lewat `pytest` di `FixNowDiagnostic-V5\`.

Lingkungan: Windows 11 x64, Python 3.14.7, PyQt6 6.11.0 (Qt 6.11.2), pytest 9.1.1, pytest-qt 4.5.0, QPA offscreen.

| Suite | Jumlah tes |
|---|---|
| `test_crash_analyzer_suite.py` | 6 |
| `test_endurance_suite.py` | 7 |
| `test_experimental_thermal.py` | 6 |
| `test_qa_suite.py` | 15 |
| `test_report_export_suite.py` | 6 |
| **Total** | **40 lulus, 0 gagal** |

Menjalankan:

```bash
.venv\Scripts\python.exe -m pytest
```

Mulai dari sini, tidak ada tugas yang boleh mengurangi jumlah ini atau membuat salah satu tes ini gagal.
