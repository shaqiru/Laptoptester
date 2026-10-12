"""Pembantu bersama untuk gaya berbasis properti: ``set_state``, ``set_badge``, ``set_class``."""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from .theme import STATE_ICONS, STATE_LABELS, STATES


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_state(widget: QWidget, state: str, variant: str | None = None, **props) -> None:
    """Pasang properti ``state`` (dan opsional ``variant`` serta properti dinamis lain) pada widget.

    Stylesheet global memilih aturan lewat ``[variant="..."][state="..."]``. Qt hanya mengevaluasi ulang selector
    setelah unpolish/polish, jadi keduanya dipanggil di sini; bila tidak ada yang berubah fungsi ini tidak
    melakukan apa pun, sehingga aman dipanggil dari timer 1 detik. Nilai ``None`` pada properti tambahan menghapusnya.
    """
    if state not in STATES:
        raise ValueError(f"State tidak dikenal: {state!r}")
    wanted = {"state": state, **props}
    if variant is not None:
        wanted["variant"] = variant
    changed = False
    for name, value in wanted.items():
        if widget.property(name) != value:
            widget.setProperty(name, value)
            changed = True
    if changed:
        _repolish(widget)


def set_class(widget: QWidget, name: str) -> None:
    """Ganti ``class`` QSS widget (mis. PrimaryBtn <-> DangerBtn)."""
    if widget.property("class") == name:
        return
    widget.setProperty("class", name)
    _repolish(widget)


def badge_text(state: str, text: str | None = None) -> str:
    """Teks badge dengan penanda non-warna: ikon diikuti label."""
    return f"{STATE_ICONS[state]} {text if text is not None else STATE_LABELS[state]}"


def set_badge(label: QLabel, state: str, text: str | None = None) -> None:
    """Jadikan ``label`` badge status: ikon + teks untuk ``state``, bergaya lewat properti."""
    label.setText(badge_text(state, text))
    set_state(label, state, variant="badge")
