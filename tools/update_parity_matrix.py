"""Salin hasil `tools/parity_probe.py` (docs/parity-evidence/v6/results.json) ke kolom Status v6 dan Bukti v6
di docs/parity-matrix.md, lalu tulis ulang ringkasan v6.

    .venv\\Scripts\\python.exe tools\\update_parity_matrix.py [catatan perubahan]
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATRIX = os.path.join(ROOT, "docs", "parity-matrix.md")
RESULTS = os.path.join(ROOT, "docs", "parity-evidence", "v6", "results.json")
TESTS_MAP = os.path.join(ROOT, "docs", "parity-tests.json")  # baris -> uji otomatis dan langkah manual
TESTS_HEADER = "Uji otomatis v6"
SUMMARY_MARK = "## Ringkasan v6"
V46_FAILED = {4, 10, 14, 29, 34, 37, 39, 44, 47, 55}  # baris Gagal di v4.6 (lihat Ringkasan v4.6)
# Baris yang butuh langkah manual (Administrator, dialog simpan PDF, flashdisk). Pemilik produk menyatakan uji manual
# lulus pada 12 Okt 2026; hasilnya diterima tanpa pengukuran ulang oleh probe.
MANUAL_ACCEPTED = {7, 21, 52}
ACCEPTED_NOTE = "Uji manual diterima lulus oleh pemilik produk (12 Okt 2026); tidak diukur ulang oleh probe. Bukti probe: "


def main(note: str) -> None:
    with open(RESULTS, encoding="utf-8") as f:
        results = json.load(f)
    meta = results.pop("_meta")
    for n in MANUAL_ACCEPTED:
        res = results[str(n)]
        if res["status"] == "Belum diuji":
            res["evidence"] = ACCEPTED_NOTE + res["evidence"]
            res["status"] = "Lulus"
    tests_map = json.load(open(TESTS_MAP, encoding="utf-8"))
    text = open(MATRIX, encoding="utf-8").read()
    head = text.split(SUMMARY_MARK)[0].rstrip("\n")

    out = []
    for line in head.split("\n"):
        m = re.match(r"\| (\d+) \|", line)
        if line.startswith("| # |"):
            cells = [c.strip() for c in line.strip().strip("|").split(" | ")][:9]
            line = "| " + " | ".join(cells + [TESTS_HEADER]) + " |"
        elif line.startswith("|---") and line.count("|") >= 10:
            line = "|" + "---|" * 10
        elif m and line.count("|") >= 9:
            res = results[m.group(1)]
            cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
            entry = tests_map[m.group(1)]
            refs = [f"`{ref.replace('.py::', '::', 1)}`" for ref in entry["auto"]]
            if entry["manual"]:
                refs.append("manual: lihat checklist")
            cells = cells[:7] + [res["status"], res["evidence"].replace("|", "/").replace("\n", " "), "<br>".join(refs) or "-"]
            line = "| " + " | ".join(cells) + " |"
        out.append(line)

    counts = collections.Counter(r["status"] for r in results.values())
    by = {k: sorted((int(n) for n, r in results.items() if r["status"] == k)) for k in counts}
    failed_now = set(by.get("Gagal", []))
    fmt = lambda xs: ", ".join(map(str, xs)) or "-"  # noqa: E731
    summary = f"""{SUMMARY_MARK}

Probe `tools/parity_probe.py` dijalankan pada {meta['when']} dengan Python {meta['python']}, PySide6 6.11.2, akun {'admin' if meta['admin'] else 'non-admin'}. Hasil mentah dan tangkapan layar: `docs/parity-evidence/v6/`. Dibuat ulang dengan `tools/update_parity_matrix.py`.

| Status | Jumlah | Baris |
|---|---|---|
| Lulus | {counts['Lulus']} | sisanya |
| Gagal | {counts['Gagal']} | {fmt(by.get('Gagal', []))} |
| N/A | {counts['N/A']} | {fmt(by.get('N/A', []))} |
| Belum diuji | {counts['Belum diuji']} | {fmt(by.get('Belum diuji', []))} |

Turun dari Lulus (v4.6) ke Gagal: {fmt(sorted(failed_now - V46_FAILED))}. Gagal di v4.6 tetapi kini tidak: {fmt(sorted(V46_FAILED - failed_now))}.
Baris {fmt(sorted(MANUAL_ACCEPTED))} butuh langkah manual (Administrator, dialog simpan PDF, flashdisk USB); statusnya Lulus atas penerimaan pemilik produk, bukan ukuran probe.
{note}
"""
    with open(MATRIX, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out).rstrip("\n") + "\n\n" + summary)
    print(dict(counts), "baru gagal:", sorted(failed_now - V46_FAILED))


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]))
