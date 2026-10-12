@echo off
rem Build FixNow Diagnostics (--onedir) dari spec; versi dibaca dari fixnow\__version__.py
.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm FixNowDiagnostics.spec
