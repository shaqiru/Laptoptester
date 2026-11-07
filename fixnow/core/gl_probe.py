"""Probe kemampuan OpenGL sebelum GPU Stress membuat kanvas 3D.

Laptop dengan iGPU lama atau tanpa driver grafis (hanya Microsoft Basic Display Adapter) tidak punya OpenGL
yang memadai; `QOpenGLWidget` di sana dapat gagal saat dirender. Probe membuat konteks di permukaan di luar
layar, membaca `GL_VERSION` dan `GL_RENDERER`, lalu memutuskan apakah GPU Stress boleh dijalankan.
"""
import logging
import re
from dataclasses import dataclass

log = logging.getLogger("fixnow.core")

GL_RENDERER = 0x1F01
GL_VERSION = 0x1F02
MIN_VERSION = (2, 0)
FULL_SHADER_VERSION = (3, 0)  # benchmark GPU: shader penuh dari OpenGL 3.0, shader ringan di OpenGL 2.x
# Renderer perangkat lunak bawaan Windows tanpa driver: OpenGL 1.1 yang tidak cukup untuk kanvas 3D.
UNSUPPORTED_RENDERERS = ("gdi generic", "microsoft basic render driver")

ADVICE = "Pasang atau perbarui driver grafis (dari situs produsen laptop atau GPU), lalu buka ulang aplikasi."


@dataclass(frozen=True)
class GlProbeResult:
    ok: bool
    reason: str = ""
    version: str = ""
    renderer: str = ""

    @property
    def tier(self) -> str:
        """Tingkat benchmark GPU: `full` (OpenGL 3.0+), `light` (OpenGL 2.x), atau `none` (tidak layak)."""
        if not self.ok:
            return "none"
        m = re.match(r"\s*(\d+)\.(\d+)", self.version or "")
        if not m:
            return "none"
        return "full" if (int(m.group(1)), int(m.group(2))) >= FULL_SHADER_VERSION else "light"

    def user_message(self) -> str:
        """Penjelasan untuk teknisi bila GPU Stress dinonaktifkan; kosong bila OpenGL memadai."""
        if self.ok:
            return ""
        return f"Uji grafis 3D tidak tersedia: {self.reason}. {ADVICE} Informasi GPU tetap ditampilkan."


def evaluate(version: str, renderer: str) -> GlProbeResult:
    """Putuskan kelayakan dari string `GL_VERSION` dan `GL_RENDERER`."""
    m = re.match(r"\s*(\d+)\.(\d+)", version or "")
    if not m:
        return GlProbeResult(False, "versi OpenGL tidak terbaca", version or "", renderer or "")
    major_minor = (int(m.group(1)), int(m.group(2)))
    if (renderer or "").strip().lower() in UNSUPPORTED_RENDERERS:
        return GlProbeResult(False, f"hanya renderer bawaan Windows ({renderer.strip()}), driver grafis belum terpasang", version, renderer)
    if major_minor < MIN_VERSION:
        return GlProbeResult(False, f"OpenGL {major_minor[0]}.{major_minor[1]} di bawah minimum {MIN_VERSION[0]}.{MIN_VERSION[1]}", version, renderer)
    return GlProbeResult(True, "", version, renderer)


def _read_strings():
    """Buat konteks di permukaan luar layar dan baca string OpenGL. Mengembalikan (versi, renderer) atau string alasan."""
    from PySide6.QtGui import QOffscreenSurface, QOpenGLContext

    surface = QOffscreenSurface()
    surface.create()
    ctx = QOpenGLContext()
    if not ctx.create():
        return "konteks OpenGL tidak dapat dibuat"
    if not ctx.makeCurrent(surface):
        return "konteks OpenGL tidak dapat diaktifkan"
    try:
        # Fungsi milik konteks Qt sendiri: ctypes ke opengl32.dll sistem keliru bila Qt memakai OpenGL software.
        funcs = ctx.functions()
        version = str(funcs.glGetString(GL_VERSION) or "")
        renderer = str(funcs.glGetString(GL_RENDERER) or "")
    finally:
        ctx.doneCurrent()
    return version, renderer


_cached = None


def probe_opengl(use_cache: bool = True) -> GlProbeResult:
    """Hasil probe untuk perangkat ini (dihitung sekali per proses). Tidak pernah melempar exception."""
    global _cached
    if use_cache and _cached is not None:
        return _cached
    try:
        res = _read_strings()
        if isinstance(res, str):
            result = GlProbeResult(False, res)
        else:
            result = evaluate(*res)
    except Exception as e:  # noqa: BLE001 - probe tidak boleh menjatuhkan aplikasi; alasannya dicatat
        log.warning("Probe OpenGL gagal", exc_info=True)
        result = GlProbeResult(False, f"probe OpenGL gagal ({type(e).__name__})")
    log.info("Probe OpenGL: ok=%s versi=%r renderer=%r %s", result.ok, result.version, result.renderer, result.reason)
    if use_cache:
        _cached = result
    return result


def reset_cache() -> None:
    global _cached
    _cached = None
