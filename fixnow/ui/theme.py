"""Token desain FixNow: satu-satunya tempat literal warna ``#RRGGBB`` berada.

Semua warna, ukuran font, spasi, dan radius sudut berasal dari sini. ``qss.py`` membangun stylesheet global dari
token, widget memakai properti ``variant``/``state`` (lihat ``widgets.set_state``), dan kode yang menggambar sendiri
(``QPainter``, HTML laporan) memakai ``T.<nama>``. Uji lint (``test_ui_lint.py``) menggagalkan literal warna di
luar berkas ini.
"""
from __future__ import annotations

from string import Template

# Warna mentah (swatch). Nama mengikuti skala Tailwind bila cocok; ``c_<hex>`` untuk warna lama tanpa padanan.
SWATCHES: dict[str, str] = {
    "amber_100": "#FEF3C7",
    "amber_200": "#FDE68A",
    "amber_300": "#FCD34D",
    "amber_50": "#FFFBEB",
    "amber_500": "#F59E0B",
    "amber_600": "#D97706",
    "amber_700": "#B45309",
    "amber_800": "#92400E",
    "amber_900": "#78350F",
    "blue_100": "#DBEAFE",
    "blue_200": "#BFDBFE",
    "blue_300": "#93C5FD",
    "blue_400": "#60A5FA",
    "blue_50": "#EFF6FF",
    "blue_500": "#3B82F6",
    "blue_600": "#2563EB",
    "blue_700": "#1D4ED8",
    "blue_800": "#1E40AF",
    "blue_900": "#1E3A8A",
    "c_000000": "#000000",
    "c_004bb0": "#004BB0",
    "c_0056c2": "#0056C2",
    "c_0059c6": "#0059C6",
    "c_007aff": "#007AFF",
    "c_0169e9": "#0169E9",
    "c_0a0d14": "#0A0D14",
    "c_0b132b": "#0B132B",
    "c_1c1c1e": "#1C1C1E",
    "c_25d366": "#25D366",
    "c_30d158": "#30D158",
    "c_48484a": "#48484A",
    "c_4a5568": "#4A5568",
    "c_5a6578": "#5A6578",
    "c_636366": "#636366",
    "c_8e8e93": "#8E8E93",
    "c_d1d1d6": "#D1D1D6",
    "c_d70015": "#D70015",
    "c_e5e5ea": "#E5E5EA",
    "c_e8fbf0": "#E8FBF0",
    "c_ebebeb": "#EBEBEB",
    "c_f2f2f7": "#F2F2F7",
    "c_f4f4f4": "#F4F4F4",
    "c_ff3b30": "#FF3B30",
    "c_ff453a": "#FF453A",
    "c_ffd8d8": "#FFD8D8",
    "c_ffe5e5": "#FFE5E5",
    "c_fff5f5": "#FFF5F5",
    "c_fff9f9": "#FFF9F9",
    "c_ffffff": "#FFFFFF",
    "cyan_200": "#A5F3FC",
    "cyan_50": "#ECFEFF",
    "cyan_600": "#0891B2",
    "emerald_100": "#D1FAE5",
    "emerald_200": "#A7F3D0",
    "emerald_300": "#6EE7B7",
    "emerald_400": "#34D399",
    "emerald_50": "#ECFDF5",
    "emerald_500": "#10B981",
    "emerald_600": "#059669",
    "emerald_700": "#047857",
    "emerald_800": "#065F46",
    "gray_600": "#4B5563",
    "green_100": "#DCFCE7",
    "green_200": "#BBF7D0",
    "green_300": "#86EFAC",
    "green_400": "#4ADE80",
    "green_50": "#F0FDF4",
    "green_500": "#22C55E",
    "green_600": "#16A34A",
    "green_700": "#15803D",
    "green_950": "#052E16",
    "orange_400": "#FB923C",
    "orange_500": "#F97316",
    "orange_600": "#EA580C",
    "orange_800": "#9A3412",
    "red_100": "#FEE2E2",
    "red_200": "#FECACA",
    "red_300": "#FCA5A5",
    "red_400": "#F87171",
    "red_50": "#FEF2F2",
    "red_500": "#EF4444",
    "red_600": "#DC2626",
    "red_700": "#B91C1C",
    "red_800": "#991B1B",
    "red_900": "#7F1D1D",
    "sky_400": "#38BDF8",
    "slate_100": "#F1F5F9",
    "slate_200": "#E2E8F0",
    "slate_300": "#CBD5E1",
    "slate_400": "#94A3B8",
    "slate_50": "#F8FAFC",
    "slate_500": "#64748B",
    "slate_600": "#475569",
    "slate_700": "#334155",
    "slate_800": "#1E293B",
    "slate_900": "#0F172A",
    "teal_300": "#5EEAD4",
    "teal_50": "#F0FDFA",
    "teal_500": "#14B8A6",
    "teal_600": "#0D9488",
    "teal_700": "#0F766E",
    "teal_800": "#115E59",
}

# Palet brand resmi FIXNOW.ID dan peran semantik. Warna di luar palet (#059669, #EF4444, #F59E0B) dipetakan ke
# token semantik di bawah; teks status dipilih agar berkontras >= 4.5:1 terhadap latarnya.
SEMANTIC: dict[str, str] = {
    # Brand
    "primary": "#0169E9",           # aksen interaktif, pill navigasi aktif, fokus
    "primary_hover": "#0059C6",
    "primary_pressed": "#004BB0",
    "surface": "#FFFFFF",           # kartu, input
    "canvas": "#F4F4F4",            # latar jendela dan sidebar
    "text": "#000000",
    "text_muted": "#5A6578",
    "nav_text": "#4A5568",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "gray_hover": "#EBEBEB",
    # Status
    "success": "#25D366",
    "success_text": "#047857",
    "success_bg": "#ECFDF5",
    "success_border": "#A7F3D0",
    "warning": "#D97706",
    "warning_text": "#B45309",
    "warning_bg": "#FFFBEB",
    "warning_border": "#FDE68A",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "danger_text": "#B91C1C",
    "danger_bg": "#FEF2F2",
    "danger_border": "#FECACA",
    "info": "#0169E9",
    "info_text": "#1D4ED8",
    "info_bg": "#EFF6FF",
    "info_border": "#BFDBFE",
    "idle": "#64748B",
    "idle_text": "#5A6578",
    "idle_bg": "#F8FAFC",
    "idle_border": "#E2E8F0",
}

# Tipografi, spasi, dan radius.
METRICS: dict[str, str] = {
    "font_family": "'Segoe UI', -apple-system, sans-serif",
    "font_2xs": "9px",
    "font_xs": "10px",
    "font_sm": "11px",
    "font_md": "12px",
    "font_lg": "13px",
    "font_xl": "14px",
    "font_2xl": "18px",
    "font_3xl": "26px",
    "space_1": "4px",
    "space_2": "8px",
    "space_3": "12px",
    "space_4": "16px",
    "space_6": "24px",
    "radius_sm": "4px",
    "radius": "6px",
    "radius_lg": "8px",
}

TOKENS: dict[str, str] = {**SWATCHES, **SEMANTIC, **METRICS}

STATES = ("success", "warning", "danger", "info", "idle")
STATE_ICONS = {"success": "\u2713", "warning": "\u26a0", "danger": "\u2715", "info": "\u24d8", "idle": "\u25cb"}
STATE_LABELS = {"success": "Baik", "warning": "Peringatan", "danger": "Bahaya", "info": "Info", "idle": "Siaga"}


class _Tokens:
    """Akses atribut ke token: ``T.primary`` memberi ``"#0169E9"``."""

    def __getattr__(self, name: str) -> str:
        try:
            return TOKENS[name]
        except KeyError:
            raise AttributeError(f"Token tidak dikenal: {name!r}") from None

    def __dir__(self):
        return sorted(TOKENS)


T = _Tokens()


def tq(template: str) -> str:
    """Ganti setiap ``$token`` pada ``template`` dengan nilainya; ``$`` yang tidak dikenal dibiarkan apa adanya."""
    return Template(template).safe_substitute(TOKENS)


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast_ratio(foreground: str, background: str) -> float:
    """Rasio kontras WCAG 2.x antara dua warna ``#RRGGBB``."""
    hi, lo = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)
