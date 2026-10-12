"""Integritas matriks parity (tugas 7.1): setiap baris merujuk ke uji otomatis yang ada atau ke langkah manual, dan tidak
ada baris Gagal."""
import ast
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
MATRIX = os.path.join(ROOT, "docs", "parity-matrix.md")
TESTS_MAP = os.path.join(ROOT, "docs", "parity-tests.json")


def _matrix_rows():
    rows = {}
    with open(MATRIX, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"\| (\d+) \|", line)
            if m and line.count("|") >= 9:
                rows[int(m.group(1))] = [c.strip() for c in line.strip().strip("|").split(" | ")]
    return rows


def _mapping():
    with open(TESTS_MAP, encoding="utf-8") as fh:
        return {int(k): v for k, v in json.load(fh).items()}


def _defined_names(path):
    """{'Kelas::metode', 'metode', 'fungsi'} yang ada di berkas uji (rujukan lama boleh tanpa nama kelas)."""
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    names = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            names.add(node.name)
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef):
                    names.add(f"{node.name}::{sub.name}")
                    names.add(sub.name)
    return names


def test_matrix_and_mapping_cover_the_same_61_rows():
    rows, mapping = _matrix_rows(), _mapping()
    assert sorted(rows) == sorted(mapping) == list(range(1, 62))


def test_every_referenced_test_exists():
    missing = []
    for number, entry in _mapping().items():
        for ref in entry["auto"]:
            file_part, _, name = ref.partition("::")
            path = os.path.join(ROOT, file_part)
            if not os.path.isfile(path):
                missing.append(f"baris {number}: {file_part} tidak ada")
            elif name not in _defined_names(path):
                missing.append(f"baris {number}: {ref} tidak ditemukan")
    assert not missing, "\n".join(missing)


def test_every_row_has_automated_test_or_manual_step():
    rows, mapping = _matrix_rows(), _mapping()
    problems = []
    for number, cells in rows.items():
        cara, entry = cells[3], mapping[number]
        if cara.startswith("Otomatis") and not entry["auto"]:
            problems.append(f"baris {number}: 'Otomatis' tanpa uji")
        if cara.startswith("Keduanya") and not (entry["auto"] and entry["manual"]):
            problems.append(f"baris {number}: 'Keduanya' butuh uji otomatis dan langkah manual")
        if cara.startswith("Manual") and not entry["manual"]:
            problems.append(f"baris {number}: 'Manual' tanpa langkah")
        if not entry["auto"] and not entry["manual"]:
            problems.append(f"baris {number}: tidak ada uji maupun langkah manual")
    assert not problems, "\n".join(problems)


def test_no_row_is_failing_in_v6():
    failing = [n for n, cells in _matrix_rows().items() if cells[7].startswith("Gagal") or cells[7] == "Belum diuji"]
    assert not failing, f"Baris belum hijau: {failing}"


def test_matrix_column_lists_the_automated_tests():
    rows, mapping = _matrix_rows(), _mapping()
    for number, cells in rows.items():
        if mapping[number]["auto"]:
            assert len(cells) >= 10 and "test_" in cells[9], number
