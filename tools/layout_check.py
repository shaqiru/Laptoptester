"""Periksa tata letak pada layar 1366x768 (area kerja 1366x728 setelah taskbar) pada skala 100% dan 125%.

    .venv\\Scripts\\python.exe tools\\layout_check.py <skala> [--shots <folder>] [--json]

`skala` = faktor skala Windows (1.0, 1.25, 1.5, 2.0). Skrip menjalankan dirinya sendiri dengan QT_SCALE_FACTOR
karena faktor itu harus ada sebelum QApplication dibuat. Keluaran: daftar masalah per tab (teks label atau
tombol yang lebih lebar dari wadahnya, widget keluar dari jendela) dan, bila --shots, satu PNG per tab.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREEN = (1366, 768)
TASKBAR = 40  # px fisik

TAB_SLUGS = ["keyboard", "speaker", "lcd", "webcam", "mic", "battery", "thermal", "gpu", "storage", "endurance", "crash", "winupdate", "about", "driver", "network", "ports"]


def _inspect(app, win, tab_index):
    """Masalah tata letak pada tab yang sedang tampil."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractButton, QLabel

    issues = []
    stack = win.stack
    page = stack.widget(tab_index)
    for w in page.findChildren(QLabel) + page.findChildren(QAbstractButton):
        if not w.isVisibleTo(page) or not w.isVisible():
            continue
        text = w.text() if hasattr(w, "text") else ""
        if not text or "<" in text or (isinstance(w, QLabel) and (w.wordWrap() or w.pixmap() is not None and not w.pixmap().isNull() and not text)):
            continue
        if isinstance(w, QLabel) and w.textFormat() == Qt.TextFormat.RichText:
            continue
        need = max(w.fontMetrics().horizontalAdvance(line) for line in text.replace("&", "").split(chr(10)))
        have = w.contentsRect().width()
        if isinstance(w, QAbstractButton):
            have = w.width() - 16
        if need > have + 2:
            issues.append(f"teks terpotong ({need}px > {have}px): {text[:40]!r} [{type(w).__name__}]")
    return issues


def run_child(scale, shots_dir, as_json):
    from PySide6.QtWidgets import QApplication

    os.environ.setdefault("FIXNOW_DISABLE_BG_MONITOR", "1")
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
    sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    app = QApplication(["layout_check"])
    import main
    import time

    from fixnow.ui.qss import build_stylesheet

    app.setStyleSheet(build_stylesheet())
    win = main.MainWindow()
    work_w, work_h = SCREEN[0], SCREEN[1] - TASKBAR
    logical = (round(work_w / scale), round(work_h / scale))
    win.resize(*logical)
    win.show()

    def pump(sec):
        end = time.time() + sec
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    pump(1.5)
    result = {"scale": scale, "window": [win.width(), win.height()], "logical_target": list(logical), "tabs": {}, "chrome": []}

    # Bilah samping: semua tombol navigasi harus berada di dalam jendela
    for i, btn in enumerate(win.nav_buttons):
        bottom = btn.mapTo(win, btn.rect().bottomLeft()).y()
        if not btn.isVisible() or bottom > win.height():
            result["chrome"].append(f"tombol navigasi {i} ({btn.text().strip()}) di luar jendela (bawah={bottom}, tinggi={win.height()})")
    # Bilah atas: model dan dua tombol aksi tampil utuh
    bar = win.top_sys_bar
    for w in bar._fixed_widgets:
        right = w.mapTo(win, w.rect().bottomRight()).x()
        if not w.isVisible() or right > win.width():
            result["chrome"].append(f"bilah atas: {w.text()[:30]!r} terpotong (kanan={right}, lebar={win.width()})")

    for i, slug in enumerate(TAB_SLUGS):
        win.switch_tab(i)
        pump(1.2)
        result["tabs"][slug] = _inspect(app, win, i)
        if shots_dir:
            os.makedirs(shots_dir, exist_ok=True)
            win.grab().save(os.path.join(shots_dir, f"{i + 1:02d}-{slug}.png"))
    win.close()
    out = json.dumps(result, ensure_ascii=False)
    print("LAYOUT_JSON " + out if as_json else out)
    sys.stdout.flush()
    os._exit(0)


def run(scale, shots_dir=None):
    """Jalankan pemeriksaan di proses anak pada skala tertentu; kembalikan dict hasil."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(scale), FIXNOW_DISABLE_BG_MONITOR="1")
    cmd = [sys.executable, os.path.abspath(__file__), str(scale), "--json"] + (["--shots", shots_dir] if shots_dir else [])
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300, cwd=ROOT, encoding="utf-8")
    for line in proc.stdout.splitlines():
        if line.startswith("LAYOUT_JSON "):
            return json.loads(line[len("LAYOUT_JSON "):])
    raise RuntimeError(f"layout_check gagal (exit {proc.returncode}): {proc.stderr[-500:]}")


if __name__ == "__main__":
    args = sys.argv[1:]
    scale_arg = float(args[0])
    shots = args[args.index("--shots") + 1] if "--shots" in args else None
    if os.environ.get("QT_SCALE_FACTOR") is None:  # dipanggil langsung: jalankan lewat proses anak berskala
        res = run(scale_arg, shots)
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        run_child(scale_arg, shots, "--json" in args)
