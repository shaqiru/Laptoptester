"""Ganti literal warna ``#RRGGBB`` di dalam string Python dengan token desain.

    python tools/tokenize_colors.py [--check] [berkas.py ...]

Tanpa argumen berkas, memindai ``main.py``, ``*_feature.py``, ``report_generator.py``, ``experimental_thermal.py``,
dan semua ``fixnow/**/*.py`` kecuali ``fixnow/ui/theme.py``. Setiap string yang memuat warna ditulis ulang menjadi
``tq("... $nama_token ...")`` (``fixnow.ui.theme.tq``), lengkap dengan impornya. Aman dijalankan berulang: string
yang sudah dibungkus ``tq`` dilewati. ``--check`` hanya melaporkan, tidak menulis.

Pemetaan warna ke token: token semantik lebih dulu, lalu swatch di ``theme.py``. Tiga warna di luar palet resmi
dipetakan ke token semantik; di dalam deklarasi CSS ``color:`` jadi varian ``*_text`` yang lolos kontras 4.5:1.
"""
from __future__ import annotations

import ast
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fixnow.ui.theme import SEMANTIC, SWATCHES  # noqa: E402

HEX = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b")
ALIASES = {  # hex -> (token untuk teks, token untuk isian/garis)
    "#059669": ("success_text", "success"),
    "#EF4444": ("danger_text", "danger"),
    "#F59E0B": ("warning_text", "warning"),
}
REVERSE: dict[str, str] = {}
for _name, _hex in list(SEMANTIC.items()) + list(SWATCHES.items()):
    REVERSE.setdefault(_hex.upper(), _name)
TEXT_CONTEXT = re.compile(r"(?<![-\w])color\s*:\s*[^;{}]*$")


def _normalize(hx: str) -> str:
    hx = hx.upper()
    return "#" + "".join(c * 2 for c in hx[1:]) if len(hx) == 4 else hx


def _name_for(hx: str, before: str) -> str:
    hx = _normalize(hx)
    if hx in ALIASES:
        text_token, fill_token = ALIASES[hx]
        return text_token if TEXT_CONTEXT.search(before[-80:]) else fill_token
    return REVERSE[hx]


def _targets() -> list[str]:
    files = [os.path.join(ROOT, "main.py"), os.path.join(ROOT, "report_generator.py"), os.path.join(ROOT, "experimental_thermal.py")]
    files += glob.glob(os.path.join(ROOT, "*_feature.py"))
    files += glob.glob(os.path.join(ROOT, "fixnow", "**", "*.py"), recursive=True)
    skip = os.path.join(ROOT, "fixnow", "ui", "theme.py")
    return sorted({f for f in files if os.path.exists(f) and os.path.abspath(f) != skip})


class _Finder(ast.NodeVisitor):
    def __init__(self):
        self.nodes: list[ast.expr] = []
        self.docstrings: set[int] = set()

    def visit_Module(self, node):
        self._mark_doc(node)
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self._mark_doc(node)
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef

    def _mark_doc(self, node):
        body = getattr(node, "body", [])
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            self.docstrings.add(id(body[0].value))

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id == "tq":
            return  # sudah dibungkus
        self.generic_visit(node)

    def visit_JoinedStr(self, node):
        self.nodes.append(node)  # seluruh f-string; anak Constant tidak dikunjungi

    def visit_Constant(self, node):
        if isinstance(node.value, str) and id(node) not in self.docstrings:
            self.nodes.append(node)


def _offsets(src: str) -> list[int]:
    starts, pos = [], 0
    for line in src.splitlines(keepends=True):
        starts.append(pos)
        pos += len(line)
    return starts


def _byte_to_char(line: str, col: int) -> int:
    return len(line.encode("utf-8")[:col].decode("utf-8", errors="ignore"))


def tokenize_source(src: str) -> tuple[str, int, list[str]]:
    """Kembalikan (sumber baru, jumlah string diubah, peringatan)."""
    tree = ast.parse(src)
    finder = _Finder()
    finder.visit(tree)
    lines = src.splitlines(keepends=True)
    starts = _offsets(src)
    warnings: list[str] = []
    edits: list[tuple[int, int, str]] = []
    for node in finder.nodes:
        a = starts[node.lineno - 1] + _byte_to_char(lines[node.lineno - 1], node.col_offset)
        b = starts[node.end_lineno - 1] + _byte_to_char(lines[node.end_lineno - 1], node.end_col_offset)
        seg = src[a:b]
        if not HEX.search(seg):
            continue
        if "$" in seg:
            warnings.append(f"baris {node.lineno}: string memuat '$', lewati")
            continue
        new_seg = HEX.sub(lambda m, seg=seg: "$" + _name_for(m.group(0), seg[:m.start()]), seg)
        edits.append((a, b, f"tq({new_seg})"))
    for a, b, text in sorted(edits, reverse=True):
        src = src[:a] + text + src[b:]
    if edits and not re.search(r"^from fixnow\.ui\.theme import .*\btq\b", src, re.M):
        src = _add_import(src)
    return src, len(edits), warnings


def _add_import(src: str) -> str:
    tree = ast.parse(src)
    last = 0
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            break
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            last = node.end_lineno
    lines = src.splitlines(keepends=True)
    newline = "\r\n" if "\r\n" in src else "\n"
    lines.insert(last, "from fixnow.ui.theme import tq" + newline)
    return "".join(lines)


def main(argv: list[str]) -> int:
    check = "--check" in argv
    files = [a for a in argv if not a.startswith("--")] or _targets()
    total = 0
    for path in files:
        with open(path, encoding="utf-8", newline="") as fh:
            src = fh.read()
        new, count, warns = tokenize_source(src)
        for w in warns:
            print(f"{os.path.relpath(path, ROOT)}: {w}")
        if count:
            total += count
            print(f"{os.path.relpath(path, ROOT)}: {count} string")
            if not check:
                with open(path, "w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
    print(f"Total: {total} string {'akan diubah' if check else 'diubah'}")
    return 1 if (check and total) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
