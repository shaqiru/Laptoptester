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


# Modul Qt yang tidak tersedia di bawah LGPL (hanya GPL/komersial); membundelnya melanggar klaim LGPL di THIRD_PARTY.md.
GPL_ONLY_QT = ("virtualkeyboard", "charts", "datavisualization", "quick3d", "lottie", "httpserver", "wayland")


def _release_dirs():
    ns = {}
    exec(_read("fixnow", "__version__.py"), ns)
    dist = os.path.join(ROOT, "dist")
    names = [f"{n}-{ns['__version__']}" for n in ("FixNowDiagnostics", "FixNowTeknisi")]
    return [os.path.join(dist, n) for n in names if os.path.isdir(os.path.join(dist, n))]


def test_spec_filters_gpl_only_qt_modules():
    spec = _read("FixNowDiagnostics.spec").lower()
    assert "virtualkeyboard" in spec and "_gpl_only_qt" in spec


def test_built_release_has_no_gpl_only_qt_and_ships_licenses():
    dirs = _release_dirs()
    if not dirs:
        import pytest
        pytest.skip("belum ada folder rilis di dist\\")
    problems = []
    for folder in dirs:
        files = [os.path.join(dp, f) for dp, _d, fs in os.walk(folder) for f in fs]
        for path in files:
            low = os.path.basename(path).lower()
            if any(t in low for t in GPL_ONLY_QT) and (low.startswith("qt") or "qt" in low):
                problems.append(os.path.relpath(path, folder))
        if not any(p.endswith(os.path.join("licenses", "THIRD_PARTY.md")) for p in files):
            problems.append(f"{os.path.basename(folder)}: licenses\THIRD_PARTY.md tidak ikut")
        names = {os.path.basename(p).lower() for p in files}
        rows = _third_party_rows()
        if any(n.startswith("avcodec") for n in names) and not any(k.startswith("ffmpeg") for k in rows):
            problems.append("FFmpeg dibundel tetapi tidak tercatat di THIRD_PARTY.md")
        if any(n.startswith("libssl") for n in names) and not any(k.startswith("openssl") for k in rows):
            problems.append("OpenSSL dibundel tetapi tidak tercatat di THIRD_PARTY.md")
        if any(n.startswith("_cffi_backend") for n in names) and "cffi" not in rows:
            problems.append("cffi dibundel tetapi tidak tercatat di THIRD_PARTY.md")
        if os.path.isdir(os.path.join(folder, "_internal", "setuptools")) and "setuptools" not in rows:
            problems.append("setuptools dibundel tetapi tidak tercatat di THIRD_PARTY.md")
    assert not problems, "\n".join(problems)
