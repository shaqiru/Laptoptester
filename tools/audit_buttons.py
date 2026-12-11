"""Audit tombol per kartu: berapa tombol bergaya aksi utama (PrimaryBtn atau DangerBtn) di tiap kartu setiap tab.

    .venv\\Scripts\\python.exe tools\\audit_buttons.py

Keluaran per tab: kartu (QFrame kelas Card), teks tombolnya, dan kelasnya. Dipakai untuk audit tugas 6.4 dan oleh
test_ui_audit.py yang menjaga satu aksi utama per kartu.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
os.environ.setdefault("FIXNOW_DISABLE_BG_MONITOR", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

PRIMARY_CLASSES = ("PrimaryBtn", "DangerBtn")
TAB_SLUGS = ["keyboard", "speaker", "lcd", "webcam", "mic", "battery", "thermal", "gpu", "storage", "endurance", "crash", "winupdate", "about", "driver", "network", "ports"]


def card_of(widget):
    """Kartu terdekat (QFrame kelas Card) yang memuat widget, atau tab itu sendiri bila tidak ada kartu."""
    from PySide6.QtWidgets import QFrame

    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, QFrame) and parent.property("class") == "Card":
            return parent
        parent = parent.parentWidget()
    return None


def collect(window):
    """{slug: {card_key: [(teks, kelas)]}}; tombol tanpa kartu masuk ke kunci '(tab)'."""
    from PySide6.QtWidgets import QPushButton

    report = {}
    for index, slug in enumerate(TAB_SLUGS):
        page = window.stack.widget(index)
        cards = {}
        for btn in page.findChildren(QPushButton):
            card = card_of(btn)
            key = "(tab)" if card is None else f"kartu-{id(card) & 0xFFFF:04x}"
            cards.setdefault(key, []).append((btn.text().strip(), str(btn.property("class") or "")))
        report[slug] = cards
    return report


def main():
    from PySide6.QtWidgets import QApplication

    app = QApplication(["audit_buttons"])
    from fixnow.ui.qss import build_stylesheet
    import main as app_main

    app.setStyleSheet(build_stylesheet())
    window = app_main.MainWindow()
    window.show()
    for slug, cards in collect(window).items():
        for key, buttons in cards.items():
            primaries = [t for t, c in buttons if c in PRIMARY_CLASSES]
            flag = "  <-- lebih dari satu aksi utama" if len(primaries) > 1 else ""
            print(f"{slug:10s} {key:12s} utama={len(primaries)} {buttons}{flag}")
    window.close()
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
