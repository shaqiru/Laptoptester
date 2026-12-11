# -*- mode: python ; coding: utf-8 -*-
# Build: set FIXNOW_EDITION=publik|teknisi lalu python -m PyInstaller --clean --noconfirm FixNowDiagnostics.spec
# Hasil: dist\<ExeName>-<versi>\<ExeName>.exe (--onedir, tanpa UPX, tanpa ekstraksi ke %TEMP%)
#   publik  -> FixNowDiagnostics (bawaan, tanpa ekspor PDF, suara dari Suara_NCS)
#   teknisi -> FixNowTeknisi (ekspor PDF, suara dari Suara)
import os
from pathlib import Path

ROOT = Path(SPECPATH)
EDITION = os.environ.get("FIXNOW_EDITION", "publik").strip().lower()
if EDITION not in ("publik", "teknisi"):
    raise SystemExit(f"FIXNOW_EDITION harus 'publik' atau 'teknisi', bukan {EDITION!r}")
_ed = {"publik": ("FixNowDiagnostics", "Suara_NCS"), "teknisi": ("FixNowTeknisi", "Suara")}
EXE_NAME, SOUND_DIR = _ed[EDITION]
# Modul edisi dibuat saat build dan dihapus di akhir, agar jalan dari sumber tidak ikut terkunci ke satu edisi.
EDITION_FILE = ROOT / "fixnow" / "_edition.py"
EDITION_FILE.write_text(f'EDITION = "{EDITION}"\n', encoding="utf-8")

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
        (str(ROOT / SOUND_DIR), SOUND_DIR),
        (str(ROOT / "licenses"), "licenses"),
    ] + (
        # Tab Windows Update hanya ada di edisi Teknisi; tool mandirinya ikut hanya di sana.
        [(str(ROOT / "tools" / "Win11UpdateBlocker.exe"), "tools")] if EDITION == "teknisi" else []
    ),
    hiddenimports=[
        # Modul yang diimpor secara lazy; ditulis eksplisit agar PyInstaller tidak melewatkannya.
        "fixnow.core.selfcheck",
        "fixnow._edition",
        "report_generator",
        "endurance_feature",
        "about_laptop_feature",
        "crash_analyzer_feature",
        "windows_update_feature",
        "driver_feature",
        "network_feature",
        "port_test_feature",
        "fixnow.core.wlan",
        "fixnow.core.netprobe",
        "fixnow.core.usb_speed",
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
# Qt Virtual Keyboard hanya berlisensi GPL-3.0/komersial (bukan LGPL) dan tidak dipakai aplikasi: jangan dibundel.
_GPL_ONLY_QT = ("qt6virtualkeyboard", "qtvirtualkeyboardplugin")
a.binaries = [b for b in a.binaries if not any(t in b[0].lower() for t in _GPL_ONLY_QT)]
a.datas = [d for d in a.datas if not any(t in d[0].lower() for t in _GPL_ONLY_QT)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=EXE_NAME,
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
    name=f"{EXE_NAME}-{VERSION}",
)

EDITION_FILE.unlink(missing_ok=True)
