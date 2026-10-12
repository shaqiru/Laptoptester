# -*- mode: python ; coding: utf-8 -*-
# Build: python -m PyInstaller --clean --noconfirm FixNowDiagnostics.spec
# Hasil: dist\FixNowDiagnostics-<versi>\FixNowDiagnostics.exe (--onedir, tanpa UPX, tanpa ekstraksi ke %TEMP%)
from pathlib import Path

ROOT = Path(SPECPATH)

# Versi hanya dari fixnow/__version__.py (satu sumber).
_ns = {}
exec((ROOT / "fixnow" / "__version__.py").read_text(encoding="utf-8"), _ns)
VERSION = _ns["__version__"]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "app_icon.ico"), "."),
        (str(ROOT / "app_icon.png"), "."),
        (str(ROOT / "fixnow_cat_final.png"), "."),
        (str(ROOT / "_lhm_lib"), "_lhm_lib"),
        (str(ROOT / "Suara"), "Suara"),
        (str(ROOT / "licenses"), "licenses"),
    ],
    hiddenimports=[
        # Modul yang diimpor secara lazy; ditulis eksplisit agar PyInstaller tidak melewatkannya.
        "fixnow.core.selfcheck",
        "report_generator",
        "endurance_feature",
        "about_laptop_feature",
        "crash_analyzer_feature",
        "experimental_thermal",
        "pythoncom",
        "pywintypes",
        "win32pdh",
        "clr_loader",
        "pythonnet",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PyQt5", "tkinter"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FixNowDiagnostics",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # Berjalan tanpa hak Administrator (manifest asInvoker); fitur yang butuh admin menawarkan "Jalankan ulang".
    uac_admin=False,
    icon=[str(ROOT / "app_icon.ico")],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=f"FixNowDiagnostics-{VERSION}",
)
