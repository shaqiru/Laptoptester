"""Skrip rilis (tugas 8.4): batas platform di installer, ZIP portable, checksum."""
import importlib.util
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))


def _tool():
    spec = importlib.util.spec_from_file_location("make_release", os.path.join(ROOT, "tools", "make_release.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _iss():
    with open(os.path.join(ROOT, "installer", "FixNowDiagnostics.iss"), encoding="utf-8") as fh:
        return fh.read()


def test_installer_rejects_old_and_32bit_windows():
    iss = _iss()
    assert re.search(r"^MinVersion=10\.0\.17763$", iss, re.M)
    assert re.search(r"^ArchitecturesAllowed=x64compatible$", iss, re.M)
    assert re.search(r"^ArchitecturesInstallIn64BitMode=x64compatible$", iss, re.M)
    assert "WindowsVersionNotSupported=" in iss


def test_installer_takes_version_from_build_not_hardcoded():
    iss = _iss()
    assert "#error AppVersion" in iss and "AppVersion={#AppVersion}" in iss
    assert not re.search(r"^AppVersion=\d", iss, re.M)


def test_installer_needs_no_admin_because_app_is_asinvoker():
    iss = _iss()
    assert "PrivilegesRequired=lowest" in iss


def test_portable_zip_has_single_root_folder_and_all_files(tmp_path):
    tool = _tool()
    folder = tmp_path / "FixNowDiagnostics-9.9.9"
    (folder / "licenses").mkdir(parents=True)
    (folder / "FixNowDiagnostics.exe").write_bytes(b"MZ")
    (folder / "licenses" / "THIRD_PARTY.md").write_text("x")
    out = tool.zip_portable(str(folder), str(tmp_path / "out.zip"))
    with zipfile.ZipFile(out) as zf:
        names = sorted(zf.namelist())
    assert names == ["FixNowDiagnostics-9.9.9/FixNowDiagnostics.exe", "FixNowDiagnostics-9.9.9/licenses/THIRD_PARTY.md"]


def test_checksums_file_lists_sha256_per_artifact(tmp_path):
    tool = _tool()
    a = tmp_path / "a.zip"
    a.write_bytes(b"abc")
    out = tmp_path / "SHA256SUMS.txt"
    tool.write_checksums([str(a)], str(out))
    assert out.read_text().strip() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  a.zip"


def test_release_version_comes_from_version_module():
    from fixnow.__version__ import __version__

    assert _tool().read_version() == __version__
