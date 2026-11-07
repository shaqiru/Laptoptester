"""Beban benchmark GPU: fragment shader berat pada framebuffer luar layar beresolusi tetap.

Satu unit kerja = satu gambar quad layar penuh 1280x720 dengan shader beriterasi tetap (jumlah iterasi bergantung
tingkat: penuh atau ringan). Skor adalah unit per detik sehingga tidak bergantung ukuran jendela maupun VSync.
Kerja dikirim dalam batch pendek yang diakhiri `glFinish`; ukuran batch menyesuaikan diri (target ~50 ms) agar
tidak memicu reset driver Windows (TDR) pada iGPU lemah, tanpa mengubah definisi satu unit.

Menggambar quad memakai OpenGL fungsi tetap lewat `opengl32.dll` seperti kanvas 3D yang sudah ada; shader
GLSL 1.20 sehingga jalan di OpenGL 2.1 sampai profil kompatibilitas 4.x.
"""
import ctypes
import logging
import time
from typing import Optional

log = logging.getLogger("fixnow.core")

FBO_WIDTH = 1280
FBO_HEIGHT = 720
ITERATIONS = {"full": 384, "light": 96}
TARGET_BATCH_S = 0.05
MAX_BATCH = 4096
# Satu unit tingkat penuh yang lebih lambat dari ini berarti iGPU lemah; turun ke ringan agar jauh dari batas TDR (~2 detik).
DOWNGRADE_UNIT_S = 0.3

GL_QUADS = 0x0007

VERTEX_SHADER = """
#version 120
void main() {
    gl_Position = gl_Vertex;
}
"""

FRAGMENT_SHADER = """
#version 120
uniform float seed;
void main() {
    vec2 p = gl_FragCoord.xy * (1.0 / 720.0);
    float a = p.x * 6.0 + seed;
    float b = p.y * 6.0;
    float acc = 0.0;
    for (int i = 0; i < %(iterations)d; i++) {
        a = sin(b * 1.3 + a) + 0.001 * acc;
        b = cos(a * 0.7 + b) * 1.1;
        acc += a * b;
    }
    gl_FragColor = vec4(fract(acc), fract(acc * 0.5), fract(acc * 0.25), 1.0);
}
"""


def fragment_source(tier: str) -> str:
    return FRAGMENT_SHADER % {"iterations": ITERATIONS[tier]}


def _gl32():
    gl = ctypes.windll.opengl32
    gl.glBegin.argtypes = [ctypes.c_uint]
    gl.glEnd.argtypes = []
    gl.glVertex2f.argtypes = [ctypes.c_float, ctypes.c_float]
    gl.glViewport.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gl.glFinish.argtypes = []
    return gl


class GpuBenchRenderer:
    """Menjalankan batch kerja GPU. Semua metode dipanggil dengan konteks OpenGL aktif (paintGL atau konteks luar layar)."""

    def __init__(self, tier: str):
        if tier not in ITERATIONS:
            raise ValueError(f"tingkat GPU tidak dikenal: {tier!r}")
        self.tier = tier
        self._program = None
        self._fbo = None
        self._gl = None
        self._seed_loc = -1
        self._batch = 1
        self.units_done = 0
        self.last_batch_s = 0.0

    def setup(self) -> None:
        from PySide6.QtOpenGL import QOpenGLFramebufferObject, QOpenGLShader, QOpenGLShaderProgram
        self._gl = _gl32()
        program = QOpenGLShaderProgram()
        if not program.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, VERTEX_SHADER):
            raise RuntimeError(f"vertex shader gagal dikompilasi: {program.log()}")
        if not program.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fragment_source(self.tier)):
            raise RuntimeError(f"fragment shader gagal dikompilasi: {program.log()}")
        if not program.link():
            raise RuntimeError(f"shader gagal ditautkan: {program.log()}")
        fbo = QOpenGLFramebufferObject(FBO_WIDTH, FBO_HEIGHT)
        if not fbo.isValid():
            raise RuntimeError("framebuffer luar layar tidak valid")
        self._program, self._fbo = program, fbo
        self._seed_loc = program.uniformLocation("seed")

    def warm_up(self) -> bool:
        """Satu unit percobaan (kompilasi/alokasi). Bila terlalu lambat pada tingkat penuh, turun ke ringan. True bila turun."""
        t0 = time.perf_counter()
        self.run_batch()
        unit_s = time.perf_counter() - t0
        self._batch = 1
        self.units_done = 0
        if self.tier == "full" and unit_s > DOWNGRADE_UNIT_S:
            log.warning("Benchmark GPU: satu unit penuh %.0f ms, turun ke shader ringan", unit_s * 1000)
            self.tier = "light"
            self.release()
            self.setup()
            self.run_batch()
            self._batch = 1
            self.units_done = 0
            return True
        return False

    def _draw_quad(self) -> None:
        gl = self._gl
        gl.glBegin(GL_QUADS)
        gl.glVertex2f(-1.0, -1.0)
        gl.glVertex2f(1.0, -1.0)
        gl.glVertex2f(1.0, 1.0)
        gl.glVertex2f(-1.0, 1.0)
        gl.glEnd()

    def run_batch(self) -> int:
        """Kirim satu batch unit kerja dan tunggu GPU selesai. Mengembalikan jumlah unit yang diselesaikan."""
        gl = self._gl
        self._fbo.bind()
        gl.glViewport(0, 0, FBO_WIDTH, FBO_HEIGHT)
        self._program.bind()
        self._program.setUniformValue(self._seed_loc, float(self.units_done % 1000) * 0.001)
        n = self._batch
        t0 = time.perf_counter()
        for _ in range(n):
            self._draw_quad()
        gl.glFinish()
        dt = time.perf_counter() - t0
        self._program.release()
        self._fbo.release()

        self.units_done += n
        self.last_batch_s = dt
        if dt > 0:
            self._batch = max(1, min(MAX_BATCH, int(n * TARGET_BATCH_S / dt) or 1))
        return n

    def release(self) -> None:
        self._program = None
        self._fbo = None


def best_effort_tier_name(tier: Optional[str]) -> str:
    return {"full": "shader penuh", "light": "shader ringan"}.get(tier or "", "tidak tersedia")
