"""Bandingkan dua folder tangkapan layar (nama berkas sama) dan laporkan persentase piksel yang berubah per tab.

    .venv\\Scripts\\python.exe tools\\compare_shots.py docs\\screenshots\\before docs\\screenshots\\after [--diff <folder>]

--diff menyimpan gambar selisih (piksel berubah ditandai magenta) agar perubahan visual mudah ditinjau.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402


def compare(before: str, after: str, diff_dir: str | None = None) -> list[tuple[str, float, tuple[int, int, int, int] | None]]:
    QGuiApplication.instance() or QGuiApplication(["compare_shots"])
    results = []
    for name in sorted(os.listdir(before)):
        if not name.endswith(".png") or not os.path.exists(os.path.join(after, name)):
            continue
        a = QImage(os.path.join(before, name)).convertToFormat(QImage.Format.Format_RGB32)
        b = QImage(os.path.join(after, name)).convertToFormat(QImage.Format.Format_RGB32)
        if a.size() != b.size():
            results.append((name, 100.0, None))
            continue
        changed, box = 0, None
        out = b.copy() if diff_dir else None
        mark = QColor(255, 0, 255).rgb()
        for y in range(a.height()):
            for x in range(a.width()):
                if a.pixel(x, y) != b.pixel(x, y):
                    changed += 1
                    box = (x, y, x, y) if box is None else (min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y))
                    if out is not None:
                        out.setPixel(x, y, mark)
        if out is not None and changed:
            os.makedirs(diff_dir, exist_ok=True)
            out.save(os.path.join(diff_dir, name))
        results.append((name, 100.0 * changed / (a.width() * a.height()), box))
    return results


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    diff = sys.argv[sys.argv.index("--diff") + 1] if "--diff" in sys.argv else None
    if diff:
        args = [a for a in args if a != diff]
    for name, pct, box in compare(args[0], args[1], diff):
        print(f"{name:20s} {pct:6.2f}% berubah  kotak={box}")
