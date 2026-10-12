"""Lisensi pihak ketiga (tugas 8.3): daftar paket terbundel cocok dengan berkas lisensi, dan tanpa binding Qt berlisensi GPL."""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
LICENSES = os.path.join(ROOT, "licenses")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _norm(name):
    return name.lower().replace("_", "-")


def _third_party_rows():
    rows = {}
    for line in _read("licenses", "THIRD_PARTY.md").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0] not in ("Komponen", "---"):
            rows[_norm(cells[0])] = (cells[1], cells[2], re.findall(r"`([^`]+)`", cells[3]))
    return rows


def test_every_requirement_has_license_entry_with_same_version():
    rows = _third_party_rows()
    problems = []
    for line in _read("requirements.txt").splitlines():
        m = re.match(r"^([A-Za-z0-9_.\-]+)==([\w.]+)", line.strip())
        if not m:
            continue
        name, version = _norm(m.group(1)), m.group(2)
        if name not in rows:
            problems.append(f"{name}: tidak ada di THIRD_PARTY.md")
        elif rows[name][0] != version:
            problems.append(f"{name}: THIRD_PARTY.md {rows[name][0]}, requirements.txt {version}")
    assert not problems, "\n".join(problems)


def test_every_bundled_dotnet_library_has_matching_license_entry():
    rows = _third_party_rows()
    sources = _read("_lhm_lib", "SOURCES.md")
    found = list(re.finditer(r"^\| (\S+\.dll) \| (\S+) \| (\S+) \| (\S+) \|", sources, re.M))
    assert found, "SOURCES.md tidak memuat tabel DLL"
    problems = []
    for m in found:
        package, version, lic = _norm(m.group(2)), m.group(3), m.group(4)
        if package not in rows:
            problems.append(f"{m.group(2)}: tidak ada di THIRD_PARTY.md")
        elif rows[package][:2] != (version, lic):
            problems.append(f"{m.group(2)}: {rows[package][:2]} != {(version, lic)}")
    assert not problems, "\n".join(problems)


def test_every_referenced_license_file_exists():
    problems = []
    for name, (_, _, files) in _third_party_rows().items():
        if not files:
            problems.append(f"{name}: tanpa berkas lisensi")
        for f in files:
            path = os.path.join(LICENSES, f)
            if not os.path.isfile(path) or os.path.getsize(path) < 500:
                problems.append(f"{name}: {f} tidak ada atau terlalu kecil")
    assert not problems, "\n".join(problems)


def test_license_texts_are_the_real_licenses():
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in _read("licenses", "LGPL-3.0.txt")
    assert "GNU GENERAL PUBLIC LICENSE" in _read("licenses", "GPL-3.0.txt")
    assert "Mozilla Public License Version 2.0" in _read("licenses", "MPL-2.0.txt")
    assert "Apache License" in _read("licenses", "Apache-2.0.txt")


def test_no_pyqt6_in_dependencies_or_build():
    for name in ("requirements.txt", "requirements-dev.txt", "FixNowDiagnostics.spec"):
        text = _read(name).lower()
        assert "pyqt6" not in text.replace('excludes=["pyqt5"', ""), name
