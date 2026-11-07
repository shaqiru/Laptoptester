"""Bangun paket rilis dari folder PyInstaller: ZIP portable, installer Inno Setup, dan SHA256SUMS.

    .venv\\Scripts\\python.exe tools\\make_release.py [--build] [--no-installer]

--build           jalankan PyInstaller (FixNowDiagnostics.spec) lebih dulu
--no-installer    lewati Inno Setup (hanya ZIP portable dan checksum)

Versi dibaca dari fixnow/__version__.py. Compiler Inno Setup (ISCC.exe) dicari lewat variabel lingkungan ISCC, PATH,
dan lokasi pemasangan bawaan; bila tidak ditemukan, installer dilewati dan perintah keluar dengan kode 2.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")


def read_version() -> str:
    ns: dict = {}
    with open(os.path.join(ROOT, "fixnow", "__version__.py"), encoding="utf-8") as fh:
        exec(fh.read(), ns)  # noqa: S102 (berkas milik proyek)
    return ns["__version__"]


EXE_NAMES = {"publik": "FixNowDiagnostics", "teknisi": "FixNowTeknisi"}


def release_dir(version: str, edition: str = "publik") -> str:
    return os.path.join(DIST, f"{EXE_NAMES[edition]}-{version}")


def zip_portable(folder: str, out_zip: str) -> str:
    """ZIP folder rilis dengan satu folder akar bernama sama, agar mengekstrak tidak menyebar berkas."""
    root_name = os.path.basename(folder.rstrip("\\/"))
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, _dirs, files in os.walk(folder):
            for name in sorted(files):
                full = os.path.join(dirpath, name)
                zf.write(full, os.path.join(root_name, os.path.relpath(full, folder)))
    return out_zip


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_checksums(paths: list[str], out_file: str) -> None:
    with open(out_file, "w", encoding="utf-8", newline="\n") as fh:
        for path in paths:
            fh.write(f"{sha256(path)}  {os.path.basename(path)}\n")


def find_iscc() -> str | None:
    candidates = [os.environ.get("ISCC"), shutil.which("ISCC")]
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            candidates.append(os.path.join(base, "Inno Setup 6", "ISCC.exe"))
            candidates.append(os.path.join(base, "Programs", "Inno Setup 6", "ISCC.exe"))
    return next((c for c in candidates if c and os.path.isfile(c)), None)


def build_installer(version: str, folder: str, edition: str = "publik") -> str | None:
    iscc = find_iscc()
    if not iscc:
        return None
    subprocess.run(
        [iscc, f"/DAppVersion={version}", f"/DEdition={edition}", f"/DSourceDir={folder}", f"/DOutputDir={DIST}", os.path.join(ROOT, "installer", "FixNowDiagnostics.iss")],
        check=True,
        cwd=ROOT,
    )
    return os.path.join(DIST, f"{EXE_NAMES[edition]}-{version}-setup.exe")


def main(argv: list[str]) -> int:
    version = read_version()
    edition = argv[argv.index("--edition") + 1] if "--edition" in argv else "publik"
    if edition not in EXE_NAMES:
        print(f"Edisi tidak dikenal: {edition} (pilih publik atau teknisi)")
        return 1
    folder = release_dir(version, edition)
    if "--build" in argv:
        env = dict(os.environ, FIXNOW_EDITION=edition)
        subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", "FixNowDiagnostics.spec"], check=True, cwd=ROOT, env=env)
    if not os.path.isdir(folder):
        print(f"Folder rilis tidak ada: {folder} (jalankan dengan --build)")
        return 1
    artifacts = [zip_portable(folder, os.path.join(DIST, f"{EXE_NAMES[edition]}-{version}-portable.zip"))]
    exit_code = 0
    if "--no-installer" not in argv:
        installer = build_installer(version, folder, edition)
        if installer:
            artifacts.append(installer)
        else:
            print("ISCC.exe (Inno Setup 6) tidak ditemukan; installer dilewati. Pasang Inno Setup atau set variabel ISCC.")
            exit_code = 2
    write_checksums(artifacts, os.path.join(DIST, "SHA256SUMS.txt" if edition == "publik" else f"SHA256SUMS-{edition}.txt"))
    for path in artifacts:
        print(f"{os.path.basename(path)}  {os.path.getsize(path) / 1e6:.1f} MB  sha256={sha256(path)[:16]}...")
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
