"""Edisi aplikasi: `teknisi` (internal FixNow) atau `publik` (disebar luas). Satu kode, fitur dipilih di sini.

Urutan penentuan edisi:
1. Build PyInstaller: `fixnow/_edition.py` ditulis oleh FixNowDiagnostics.spec (dari variabel `FIXNOW_EDITION`).
2. Jalan dari sumber: variabel lingkungan `FIXNOW_EDITION` (hanya bila bukan exe hasil build).
3. Bawaan: `teknisi`.
"""
import os
import sys
from dataclasses import dataclass

TEKNISI = "teknisi"
PUBLIK = "publik"
EDITIONS = (TEKNISI, PUBLIK)


def _resolve() -> str:
    try:
        from fixnow import _edition  # dibuat saat build
        value = str(_edition.EDITION).lower()
    except ImportError:
        value = ""
    if value not in EDITIONS and not getattr(sys, "frozen", False):
        value = os.environ.get("FIXNOW_EDITION", "").strip().lower()
    return value if value in EDITIONS else TEKNISI


@dataclass(frozen=True)
class Edition:
    key: str
    app_name: str       # nama tampilan di judul jendela, About, laporan
    exe_name: str       # nama berkas exe dan folder rilis
    app_id_tag: str     # disisipkan ke AppUserModelID agar ikon taskbar kedua edisi tidak bercampur
    sound_dir: str      # folder audio uji speaker (relatif terhadap akar aplikasi)
    pdf_report: bool    # tombol dan dialog ekspor laporan PDF

    @property
    def is_teknisi(self) -> bool:
        return self.key == TEKNISI


_DEFINITIONS = {
    TEKNISI: Edition(TEKNISI, "FixNow Teknisi", "FixNowTeknisi", "teknisi", "Suara", True),
    PUBLIK: Edition(PUBLIK, "FixNow Diagnostics", "FixNowDiagnostics", "publik", "Suara_NCS", False),
}

CURRENT = _DEFINITIONS[_resolve()]
