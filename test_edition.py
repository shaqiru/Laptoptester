"""Edisi Teknisi dan Publik: fitur, folder suara, dan nama build."""
import importlib
import os
import sys

import pytest


@pytest.fixture(autouse=True)
def _restore_edition():
    yield
    os.environ.pop("FIXNOW_EDITION", None)
    import fixnow.edition as mod
    importlib.reload(mod)


def _load(monkeypatch, edition):
    monkeypatch.setenv("FIXNOW_EDITION", edition)
    sys.modules.pop("fixnow._edition", None)
    import fixnow.edition as mod
    return importlib.reload(mod).CURRENT


def test_teknisi_has_pdf_and_own_sounds(monkeypatch):
    ed = _load(monkeypatch, "teknisi")
    assert ed.is_teknisi and ed.pdf_report and ed.sound_dir == "Suara"
    assert ed.exe_name == "FixNowTeknisi"


def test_publik_has_no_pdf_and_uses_ncs(monkeypatch):
    ed = _load(monkeypatch, "publik")
    assert not ed.pdf_report and ed.sound_dir == "Suara_NCS"
    assert ed.exe_name == "FixNowDiagnostics"


def test_unknown_edition_falls_back_to_teknisi(monkeypatch):
    assert _load(monkeypatch, "abc").key == "teknisi"


def test_sound_folders_exist():
    root = os.path.dirname(os.path.abspath(__file__))
    for name in ("Suara", "Suara_NCS"):
        assert os.path.isdir(os.path.join(root, name))
