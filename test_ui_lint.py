"""Lint desain (tugas 6.3): literal warna ``#RRGGBB`` hanya boleh ada di ``fixnow/ui/theme.py``; impor PyQt6 dilarang."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.abspath(__file__))


def _tool():
    spec = importlib.util.spec_from_file_location("tokenize_colors", os.path.join(ROOT, "tools", "tokenize_colors.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_hex_color_literals_outside_theme():
    tool = _tool()
    offenders = []
    for path in tool._targets():
        with open(path, encoding="utf-8") as fh:
            _, count, _ = tool.tokenize_source(fh.read())
        if count:
            offenders.append(f"{os.path.relpath(path, ROOT)}: {count} string memuat warna heksadesimal")
    assert not offenders, "Pakai token (tq/T) dari fixnow.ui.theme, jalankan tools/tokenize_colors.py:\n" + "\n".join(offenders)


def test_lint_catches_a_violation():
    tool = _tool()
    new, count, _ = tool.tokenize_source('label.setStyleSheet("color: #059669; background: #FFFFFF;")\n')
    assert count == 1 and "tq(" in new and "$success_text" in new and "$surface" in new
    assert "#" not in new


def test_unknown_color_is_reported_not_crashing():
    tool = _tool()
    try:
        tool.tokenize_source('x = "#123ABC"\n')
    except KeyError:
        return
    raise AssertionError("warna yang tidak ada di theme.py harus ditandai, bukan dibiarkan")
