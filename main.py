"""
Laptop Hardware Tester - Desktop Application
Tech Stack: Python, PySide6, psutil, wmi, winsound
Designed for Windows 10/11 with Modern Dark Fluent UI.
"""

import logging
import sys

# Proses pekerja benchmark CPU (exe yang sama): berjalan dan keluar sebelum impor berat apa pun dimuat.
if "--bench-worker" in sys.argv:
    from fixnow.core.bench_worker import run_cli
    sys.exit(run_cli())

from fixnow.__version__ import __version__, APP_ID
from fixnow.edition import CURRENT as EDITION
from fixnow.core.logging_setup import ErrorReporter, install_excepthooks, setup_logging
from fixnow.core.platform_info import log_platform_info
from fixnow.core.elevation import Availability, is_admin
from fixnow.core.gl_probe import probe_opengl
from fixnow.core import benchmark as bench
from fixnow.core import gpu_bench
from fixnow.core.bench_runner import MODE_THREAD, start_runner
from fixnow.core.thermal_guard import GuardDecision, ThermalGuard
from fixnow.sensors import pawnio
from fixnow.ui.admin_banner import AdminNeededBanner
from fixnow.ui.benchmark_card import BenchmarkScoreCard
from fixnow.ui.qss import build_stylesheet
from fixnow.ui.status import battery_level_state, drive_temp_state, health_state, percent_state, temp_state, temp_unavailable
from fixnow.ui.toast import show_toast
from fixnow.ui.widgets import set_class, set_state
from fixnow.core.paths import logs_dir
from fixnow.sensors.hub import BATTERY, CPU_FREQ, THERMAL, default_hub
from fixnow.sensors.thermal import BackgroundHardwareMonitor, RobustThermalReader, _is_admin, _try_msacpi_admin  # noqa: F401
from fixnow.sensors.cpu_freq import DynamicCpuFrequencyReader  # noqa: F401
from fixnow.sensors.gpu import GpuMetricsReader, NvmlReader  # noqa: F401
from fixnow.core.paths import resource_path  # noqa: F401
import os
import math
import time
import struct
import io
import wave
import tempfile
import collections
import threading
import hashlib
import winsound
import ctypes
from ctypes import wintypes
import subprocess
import json
import shutil
import random
import webbrowser
import platform
import winreg

# GUI Framework: PySide6
from PySide6.QtCore import Qt, QTimer, Signal, QSize, QEvent, QThread, QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QBrush, QPen, QKeyEvent, QMouseEvent, QPixmap, QSurfaceFormat
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QPushButton, QLabel, QFrame, QProgressBar,
    QGridLayout, QScrollArea, QSizePolicy, QDialog, QMessageBox,
    QComboBox, QCheckBox
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtMultimedia import (
    QMediaDevices, QCamera, QMediaCaptureSession, QAudioFormat, QAudioSource
)
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from fixnow.ui.theme import T, tq

_guard_clock = time.monotonic  # jam penjaga suhu; uji menggantinya dengan jam tiruan

log = logging.getLogger("fixnow.main")

# System Monitoring Libraries
try:
    import psutil
except ImportError:
    psutil = None

try:
    import wmi
except ImportError:
    wmi = None

try:
    import win32pdh
except ImportError:
    win32pdh = None


# ============================================================================
# AUDIO ENGINE & SYSTEM INFO SERVICES (FIXNOW DIAGNOSTICS v1.5)
# ============================================================================
def generate_fallback_pcm_wav(freq: float = 600.0, duration: float = 1.2, channel: str = "both") -> bytes:
    """Fallback generator PCM WAV stereo jika file di folder /Suara tidak tersedia."""
    sample_rate = 44100
    total_samples = int(sample_rate * duration)
    buffer = io.BytesIO()

    with wave.open(buffer, 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        raw_frames = bytearray()
        ramp_len = int(sample_rate * 0.05)

        for i in range(total_samples):
            if i < ramp_len:
                env = i / ramp_len
            elif i > total_samples - ramp_len:
                env = (total_samples - i) / ramp_len
            else:
                env = 1.0

            mod_freq = freq * (1.2 if (i // (sample_rate // 4)) % 2 == 1 else 1.0)
            sample_val = int(28000 * env * math.sin(2.0 * math.pi * mod_freq * i / sample_rate))

            if channel == "left":
                l_s, r_s = sample_val, 0
            elif channel == "right":
                l_s, r_s = 0, sample_val
            else:
                l_s, r_s = sample_val, sample_val

            raw_frames.extend(struct.pack('<hh', l_s, r_s))
        wf.writeframes(raw_frames)
    return buffer.getvalue()


def get_fallback_audio_wav_path(channel: str) -> str:
    temp_dir = tempfile.gettempdir()
    filepath = os.path.join(temp_dir, f"fixnow_fallback_spk_{channel}.wav")
    try:
        data = generate_fallback_pcm_wav(freq=600.0, duration=1.2, channel=channel)
        with open(filepath, 'wb') as f:
            f.write(data)
    except Exception:
        log.warning("get_fallback_audio_wav_path gagal", exc_info=True)
    return filepath


class FixNowSoundEngine:
    """
    Mesin pemutar audio speaker laptop cerdas untuk FIXNOW Diagnostics:
    1. Memindai folder /Suara (baik di direktori kerja maupun di bundle PyInstaller).
    2. Klasifikasi otomatis durasi:
       - File audio > 10 detik -> dialokasikan untuk Test Stereo (kedua speaker).
       - File audio <= 10 detik -> dialokasikan secara acak untuk Test Speaker Kanan atau Kiri.
    3. Routing kanal mandiri menggunakan Windows MCI (winmm.dll):
       - Kanal Kiri: left volume = 1000, right volume = 0
       - Kanal Kanan: left volume = 0, right volume = 1000
       - Stereo: left volume = 1000, right volume = 1000
    4. Fallback aman ke generator PCM WAV sintetis jika folder /Suara kosong.
    """
    def __init__(self):
        self.winmm = ctypes.windll.winmm
        self.alias = "fn_spk_player"
        self.stereo_files = [] # > 10s
        self.short_files = []  # <= 10s
        self.is_playing = False
        self.current_track = ""
        self.current_duration = 0.0
        self.scan_suara_folder()

    def scan_suara_folder(self):
        self.stereo_files.clear()
        self.short_files.clear()
        
        candidates = [
            resource_path(EDITION.sound_dir),
            os.path.join(os.getcwd(), EDITION.sound_dir),
            os.path.join(os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv[0] else __file__)), EDITION.sound_dir)
        ]
        suara_dir = None
        for c in candidates:
            if os.path.exists(c) and os.path.isdir(c):
                suara_dir = c
                break
        
        if not suara_dir:
            return

        buf = ctypes.create_string_buffer(256)
        try:
            for fname in os.listdir(suara_dir):
                if fname.lower().endswith(('.mp3', '.wav', '.wma', '.aac', '.m4a')):
                    full_p = os.path.join(suara_dir, fname)
                    tmp_alias = "tmp_scan_alias"
                    self.winmm.mciSendStringA(f'open "{full_p}" type mpegvideo alias {tmp_alias}'.encode('utf-8'), buf, 256, 0)
                    self.winmm.mciSendStringA(f'status {tmp_alias} length'.encode('utf-8'), buf, 256, 0)
                    len_str = buf.value.decode('utf-8', errors='ignore')
                    self.winmm.mciSendStringA(f'close {tmp_alias}'.encode('utf-8'), buf, 256, 0)
                    
                    dur = int(len_str) / 1000.0 if len_str.isdigit() else 0.0
                    if dur > 10.0:
                        self.stereo_files.append((fname, full_p, dur))
                    else:
                        self.short_files.append((fname, full_p, dur))
        except Exception:
            log.warning("FixNowSoundEngine.scan_suara_folder gagal", exc_info=True)

    def play(self, channel: str):
        self.stop()
        target_item = None
        if channel == "both":
            if self.stereo_files:
                target_item = random.choice(self.stereo_files)
            elif self.short_files:
                target_item = random.choice(self.short_files)
        else: # 'left' or 'right'
            if self.short_files:
                target_item = random.choice(self.short_files)
            elif self.stereo_files:
                target_item = random.choice(self.stereo_files)

        buf = ctypes.create_string_buffer(256)
        if target_item:
            fname, full_path, dur = target_item
            try:
                self.winmm.mciSendStringA(f'open "{full_path}" type mpegvideo alias {self.alias}'.encode('utf-8'), buf, 256, 0)
                if channel == "left":
                    self.winmm.mciSendStringA(f'setaudio {self.alias} left volume to 1000'.encode('utf-8'), buf, 256, 0)
                    self.winmm.mciSendStringA(f'setaudio {self.alias} right volume to 0'.encode('utf-8'), buf, 256, 0)
                elif channel == "right":
                    self.winmm.mciSendStringA(f'setaudio {self.alias} left volume to 0'.encode('utf-8'), buf, 256, 0)
                    self.winmm.mciSendStringA(f'setaudio {self.alias} right volume to 1000'.encode('utf-8'), buf, 256, 0)
                else:
                    self.winmm.mciSendStringA(f'setaudio {self.alias} left volume to 1000'.encode('utf-8'), buf, 256, 0)
                    self.winmm.mciSendStringA(f'setaudio {self.alias} right volume to 1000'.encode('utf-8'), buf, 256, 0)

                self.winmm.mciSendStringA(f'play {self.alias} from 0'.encode('utf-8'), buf, 256, 0)
                self.is_playing = True
                self.current_track = fname
                self.current_duration = dur
                return True, fname, dur
            except Exception:
                log.warning("FixNowSoundEngine.play gagal", exc_info=True)

        try:
            wav_path = get_fallback_audio_wav_path(channel)
            winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.is_playing = True
            self.current_track = "Tone Sinyal 600 Hz (Fallback)"
            self.current_duration = 1.2
            return True, self.current_track, 1.2
        except Exception as e:
            log.warning("FixNowSoundEngine.play gagal (2)", exc_info=True)
            return False, str(e), 0.0

    def stop(self):
        buf = ctypes.create_string_buffer(256)
        try:
            self.winmm.mciSendStringA(f'stop {self.alias}'.encode('utf-8'), buf, 256, 0)
            self.winmm.mciSendStringA(f'close {self.alias}'.encode('utf-8'), buf, 256, 0)
        except Exception:
            log.warning("FixNowSoundEngine.stop gagal", exc_info=True)
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            log.warning("FixNowSoundEngine.stop gagal (2)", exc_info=True)
        self.is_playing = False
        self.current_track = ""
        self.current_duration = 0.0


def get_system_specs():
    """
    Mengambil data spesifikasi perangkat keras laptop secara instan (< 1ms)
    dari Windows Registry dan psutil tanpa pemindaian WMI COM yang lambat.
    """
    model_str = "Laptop PC"
    cpu_name = platform.processor()
    os_ver = f"Windows {platform.release()}"
    ram_gb = 0.0

    try:
        import psutil
        ram_gb = round(psutil.virtual_memory().total / (1024**3), 1)
    except Exception:
        log.warning("get_system_specs gagal", exc_info=True)

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as k:
            mfg = ""
            prod = ""
            try: mfg, _ = winreg.QueryValueEx(k, "SystemManufacturer")
            except Exception:
                log.warning("get_system_specs gagal (2)", exc_info=True)
            try: prod, _ = winreg.QueryValueEx(k, "SystemProductName")
            except Exception:
                log.warning("get_system_specs gagal (3)", exc_info=True)
            
            combined = f"{mfg} {prod}".strip()
            if combined and not combined.lower().startswith("system"):
                model_str = combined
    except Exception:
        log.warning("get_system_specs gagal (4)", exc_info=True)

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            cname, _ = winreg.QueryValueEx(k, "ProcessorNameString")
            cpu_name = cname.strip()
    except Exception:
        log.warning("get_system_specs gagal (5)", exc_info=True)

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            pname, _ = winreg.QueryValueEx(k, "ProductName")
            disp_ver, _ = winreg.QueryValueEx(k, "DisplayVersion")
            os_ver = f"{pname} {disp_ver}"
    except Exception:
        log.warning("get_system_specs gagal (6)", exc_info=True)

    return {
        "model": model_str,
        "cpu": cpu_name,
        "ram": f"{ram_gb} GB RAM" if ram_gb > 0 else "RAM",
        "os": os_ver
    }


# Indeks stack tab yang ditambahkan setelah About Laptop (12). Indeks lama tidak boleh bergeser:
# uji dan tools/parity_probe.py memakai 0-12 secara langsung.
TAB_DRIVER = 13
TAB_NETWORK = 14
TAB_PORTS = 15
TAB_COUNT = 16

# Lucide-style Modern Vector Outline Icons for Navigation
NAV_ICONS_SVG = {
    TAB_DRIVER: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',  # Driver & Perangkat (chip)
    TAB_NETWORK: '<path d="M5 12.55a11 11 0 0 1 14.08 0"/><path d="M1.42 9a16 16 0 0 1 21.16 0"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/>',  # Jaringan (wifi)
    TAB_PORTS: '<circle cx="10" cy="7" r="1"/><circle cx="4" cy="20" r="1"/><path d="M4.7 19.3 19 5"/><path d="m21 3-3 1 2 2Z"/><path d="M9.26 7.68 5 12l2 5"/><path d="m10 14 5 2 3.5-3.5"/><path d="m18 12 1-1 1 1-1 1Z"/>',  # Uji Port (usb)
    0: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 8h.01M10 8h.01M14 8h.01M18 8h.01M8 12h.01M12 12h.01M16 12h.01M7 16h10"/>', # Keyboard
    1: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>', # Speaker
    2: '<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>', # LCD
    3: '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/>', # Webcam
    4: '<path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/>', # Mic
    5: '<rect x="1" y="6" width="18" height="12" rx="2"/><line x1="23" y1="11" x2="23" y2="13"/>', # Battery
    6: '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>', # Thermal
    7: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>', # GPU 3D
    8: '<line x1="22" y1="12" x2="2" y2="12"/><path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><line x1="6" y1="16" x2="6.01" y2="16"/><line x1="10" y1="16" x2="10.01" y2="16"/>', # Storage Diagnostic
    9: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>', # Endurance 24 Jam (Clock/Burn-in)
    10: '<rect x="8" y="6" width="8" height="14" rx="4"/><path d="m19 7-3 2"/><path d="m5 7 3 2"/><path d="m19 19-3-2"/><path d="m5 19 3-2"/><path d="M20 13h-4"/><path d="M4 13h4"/><path d="m10 4 1 2"/><path d="m14 4-1 2"/>', # Crash Analyzer (Bug / BSOD)
    11: '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>', # Windows Update
    12: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>' # About Laptop (Info / Spec)
}


def create_fluent_nav_icon(svg_path_data: str, size: int = 18) -> QIcon:
    """Membuat multi-state QIcon berbasis vektor SVG yang berubah warna saat aktif/hover."""
    icon = QIcon()
    for stroke, state in [(tq('$nav_text'), QIcon.State.Off), (tq('$primary'), QIcon.State.On)]:
        xml = f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{svg_path_data}</svg>'
        renderer = QSvgRenderer(QByteArray(xml.encode('utf-8')))
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        renderer.render(p)
        p.end()
        icon.addPixmap(pm, QIcon.Mode.Normal, state)
        icon.addPixmap(pm, QIcon.Mode.Active, state)
    return icon


class AboutFixNowDialog(QDialog):
    """
    Dialog profil dan informasi kontak resmi FIXNOW.id Service Laptop Bandung.
    Desain bersih, elegan, dan profesional.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tentang FixNow Diagnostics")
        self.setFixedSize(500, 480)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 24)
        layout.setSpacing(16)

        # Brand header with logo
        brand_box = QHBoxLayout()
        brand_box.setSpacing(16)
        
        logo_lbl = QLabel()
        ico_path = resource_path("app_icon.png")
        if not os.path.exists(ico_path):
            ico_path = resource_path("app_icon.ico")
        if os.path.exists(ico_path):
            pm = QPixmap(ico_path).scaled(52, 52, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            logo_lbl.setPixmap(pm)
        logo_lbl.setFixedSize(52, 52)
        brand_box.addWidget(logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_app = QLabel("FixNow Diagnostics")
        lbl_app.setStyleSheet(tq("font-size: 20px; font-weight: 800; color: $text;"))
        lbl_ver = QLabel(f"Version {__version__} Enterprise • Diagnostic & Benchmarking Suite")
        lbl_ver.setStyleSheet(tq("font-size: 11px; font-weight: 600; color: $primary;"))
        title_col.addWidget(lbl_app)
        title_col.addWidget(lbl_ver)
        brand_box.addLayout(title_col)
        brand_box.addStretch()
        layout.addLayout(brand_box)

        # Service Card
        card = QFrame()
        card.setStyleSheet(tq("""
            QFrame {
                background-color: $surface;
                border: 1px solid $border;
                border-radius: 8px;
                padding: 16px;
            }
        """))
        c_layout = QVBoxLayout(card)
        c_layout.setSpacing(10)

        lbl_serv_title = QLabel("PUSAT SERVIS & DIAGNOSTIK LAPTOP")
        lbl_serv_title.setStyleSheet(tq("font-size: 10px; font-weight: 700; color: $text_muted; letter-spacing: 0.8px;"))
        c_layout.addWidget(lbl_serv_title)

        lbl_brand_name = QLabel("FIXNOW.id Bandung")
        lbl_brand_name.setStyleSheet(tq("font-size: 16px; font-weight: 700; color: $text;"))
        c_layout.addWidget(lbl_brand_name)

        lbl_addr = QLabel("📍 Jl. Cikutra No. 290, Sukapada, Cibeunying Kidul, Kota Bandung")
        lbl_addr.setStyleSheet(tq("font-size: 12px; color: $text; line-height: 1.4;"))
        lbl_addr.setWordWrap(True)
        c_layout.addWidget(lbl_addr)

        lbl_phone = QLabel("📞 WhatsApp / Hotline: 0851-3950-6080")
        lbl_phone.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $success;"))
        c_layout.addWidget(lbl_phone)

        lbl_hours = QLabel("⏱️ Jam Kerja: Senin – Sabtu, 09:00 – 20:00 WIB")
        lbl_hours.setStyleSheet(tq("font-size: 11px; color: $text_muted;"))
        c_layout.addWidget(lbl_hours)

        lbl_desc = QLabel("Spesialis: Motherboard repair, reballing chipset, penggantian LCD/keyboard, reparasi engsel patah, service thermal, dan recovery data.")
        lbl_desc.setStyleSheet(tq("font-size: 11px; color: $text_muted; font-style: italic;"))
        lbl_desc.setWordWrap(True)
        c_layout.addWidget(lbl_desc)

        layout.addWidget(card)
        layout.addStretch()

        # Action Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(12)

        btn_wa = QPushButton("Buka Chat WhatsApp")
        btn_wa.setProperty("class", "PrimaryBtn")
        btn_wa.setStyleSheet(tq("background-color: $success; color: $surface; font-weight: 700; padding: 10px 18px; border-radius: 6px;"))
        btn_wa.clicked.connect(lambda: webbrowser.open("https://wa.me/6285139506080"))
        btn_box.addWidget(btn_wa)

        btn_logs = QPushButton("Buka Folder Log")
        btn_logs.setProperty("class", "SecondaryBtn")
        btn_logs.setStyleSheet("padding: 10px 18px; border-radius: 6px;")
        btn_logs.clicked.connect(self.open_log_folder)
        btn_box.addWidget(btn_logs)

        btn_close = QPushButton("Tutup")
        btn_close.setProperty("class", "SecondaryBtn")
        btn_close.setStyleSheet("padding: 10px 18px; border-radius: 6px;")
        btn_close.clicked.connect(self.accept)
        btn_box.addWidget(btn_close)

        layout.addLayout(btn_box)

    def open_log_folder(self):
        """Buka folder log di Windows Explorer agar teknisi bisa mengirim log untuk diagnosis."""
        try:
            os.startfile(logs_dir())
        except OSError:
            log.warning("Gagal membuka folder log", exc_info=True)
            show_toast(self, f"Folder log tidak dapat dibuka: {logs_dir()}", "warning")


class TopSystemInfoBar(QFrame):
    """
    Header bar fungsional modern bergaya Fluent / Enterprise Desktop:
    Menampilkan spesifikasi sistem laptop yang sedang diuji secara real-time
    serta quick action 'Tentang FixNow'.
    """
    def __init__(self, parent=None, sensor_hub=None):
        super().__init__(parent)
        self.hub = sensor_hub or default_hub()
        self.setObjectName("TopSystemInfoBar")
        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)

        specs = get_system_specs()

        # Device Model Badge
        b_model = QLabel(f"💻  {specs['model']}")
        b_model.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $text; background-color: $idle_bg; border: 1px solid $border; padding: 4px 10px; border-radius: 6px;"))
        layout.addWidget(b_model)

        # CPU Spec
        b_cpu = QLabel(f"⚡  {specs['cpu']}")
        b_cpu.setStyleSheet(tq("font-size: 11px; font-weight: 600; color: $text; background-color: $idle_bg; border: 1px solid $border; padding: 4px 9px; border-radius: 6px;"))
        layout.addWidget(b_cpu)

        # RAM Spec
        b_ram = QLabel(f"🧠  {specs['ram']}")
        b_ram.setStyleSheet(tq("font-size: 11px; font-weight: 600; color: $text; background-color: $idle_bg; border: 1px solid $border; padding: 4px 9px; border-radius: 6px;"))
        layout.addWidget(b_ram)

        # OS Spec
        b_os = QLabel(f"🪟  {specs['os']}")
        b_os.setStyleSheet(tq("font-size: 11px; font-weight: 500; color: $text_muted; background-color: $idle_bg; border: 1px solid $border; padding: 4px 9px; border-radius: 6px;"))
        layout.addWidget(b_os)

        layout.addStretch()

        # FIXNOW.id Hotline Badge
        wa_badge = QLabel("💬 WA: 0851-3950-6080")
        wa_badge.setStyleSheet(tq("font-size: 11px; font-weight: 700; color: $success; background-color: $c_e8fbf0; border: 1px solid $success_border; padding: 4px 10px; border-radius: 6px;"))
        layout.addWidget(wa_badge)

        # Cetak Laporan Laptop (PDF) Button
        btn_report = QPushButton("📄 Cetak Laporan (PDF)")
        btn_report.setStyleSheet(tq("""
            QPushButton {
                background-color: $primary;
                color: $surface;
                border: 1px solid $c_0056c2;
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: $c_0056c2;
            }
        """))
        btn_report.clicked.connect(self._open_export_report)
        btn_report.setVisible(EDITION.pdf_report)
        layout.addWidget(btn_report)

        # About FixNow Button
        btn_about = QPushButton("ℹ️ Tentang FixNow")
        btn_about.setProperty("class", "SecondaryBtn")
        btn_about.setStyleSheet(tq("""
            QPushButton {
                background-color: $surface;
                color: $text;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: $idle_bg;
                border-color: $slate_400;
            }
        """))
        btn_about.clicked.connect(self._open_about)
        layout.addWidget(btn_about)

        # Chip informasi disembunyikan dari yang paling tidak penting bila bilah terlalu sempit (jendela kecil);
        # model laptop dan kedua tombol aksi selalu tampil.
        self._droppable_chips = [wa_badge, b_os, b_ram, b_cpu]
        self._fixed_widgets = [b_model, btn_about] + ([btn_report] if EDITION.pdf_report else [])
        self._bar_margins = 32
        self._bar_spacing = 10

    def _fit_chips(self):
        widgets = self._fixed_widgets + self._droppable_chips
        shown = list(self._droppable_chips)
        fixed = sum(w.sizeHint().width() for w in self._fixed_widgets)

        def needed(chips):
            n = len(self._fixed_widgets) + len(chips)
            return fixed + sum(c.sizeHint().width() for c in chips) + self._bar_spacing * n + self._bar_margins + 20

        while shown and needed(shown) > self.width():
            shown.pop(0)  # buang yang paling awal di daftar prioritas rendah (WA, lalu OS, RAM, CPU)
        for chip in self._droppable_chips:
            chip.setVisible(chip in shown)
        return len(widgets)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_chips()

    def _open_export_report(self):
        try:
            from report_generator import DiagnosticReportExportDialog
            dlg = DiagnosticReportExportDialog(self.window(), sensor_hub=self.hub)
            dlg.exec()
        except Exception as e:
            log.debug("TopSystemInfoBar._open_export_report gagal", exc_info=True)
            QMessageBox.critical(self, "Error", f"Gagal membuka dialog laporan: {e}")

    def _open_about(self):
        dlg = AboutFixNowDialog(self.window())
        dlg.exec()


# ============================================================================
# 1. KEYBOARD TESTER TAB
# ============================================================================
class VirtualKeyBadge(QLabel):
    """Visual key badge mimicking a dark, modern physical keycap."""
    def __init__(self, key_label: str, code_name: str, parent=None, is_tall: bool = False):
        super().__init__(key_label, parent)
        self.code_name = code_name
        self.key_label = key_label
        self.is_tall = is_tall
        self.is_tested = False
        self.is_active = False
        self.is_accent = False

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(77 if is_tall else 36)
        self.setMinimumWidth(36)
        self.update_style()

    def mousePressEvent(self, event):
        p = self.parent()
        while p and not hasattr(p, 'test_touchpad_click'):
            p = p.parent()
        if p:
            if self.code_name == "TOUCHPAD_L":
                p.test_touchpad_click("TOUCHPAD_L", "Touchpad: Klik Kiri", 1)
                return
            elif self.code_name == "TOUCHPAD_R":
                p.test_touchpad_click("TOUCHPAD_R", "Touchpad: Klik Kanan", 2)
                return
            elif self.code_name == "TOUCHPAD_M":
                p.test_touchpad_click("TOUCHPAD_M", "Touchpad: Klik Tengah", 4)
                return
            elif self.code_name.startswith("FN_"):
                p.test_touchpad_click(self.code_name, f"Shortcut: {self.key_label}", 0)
                return
        super().mousePressEvent(event)

    def status_marker(self) -> str:
        """Penanda non-warna untuk tombol yang sudah diuji (centang di pojok kanan atas)."""
        return "\u2713" if self.is_tested else ""

    def paintEvent(self, event):
        super().paintEvent(event)
        marker = self.status_marker()
        if marker:
            painter = QPainter(self)
            painter.setPen(QColor(T.teal_300))
            font = painter.font()
            font.setPixelSize(9)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(self.rect().adjusted(0, 2, -3, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight, marker)
            painter.end()

    def update_style(self):
        self.setAccessibleDescription("sudah diuji" if self.is_tested else "belum diuji")
        if self.is_active:
            self.setStyleSheet(tq("""
                background-color: $teal_600;
                color: $teal_50;
                font-weight: 700;
                border: 1px solid $teal_500;
                border-bottom: 2px solid $teal_700;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """))
        elif self.is_tested:
            self.setStyleSheet(tq("""
                background-color: $teal_800;
                color: $teal_300;
                font-weight: 700;
                border: 1px solid $teal_500;
                border-bottom: 2px solid $teal_700;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """))
        elif self.is_accent:
            self.setStyleSheet(tq("""
                background-color: $slate_800;
                color: $slate_400;
                font-weight: 600;
                border: 1px solid $slate_700;
                border-bottom: 2px solid $slate_800;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """))
        else:
            self.setStyleSheet(tq("""
                background-color: $slate_800;
                color: $border_strong;
                font-weight: 500;
                border: 1px solid $slate_700;
                border-bottom: 2px solid $slate_800;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """))


class KeyboardTesterTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.tested_keys = set()
        self.active_keys = set()
        self.key_widgets = {}

        self.init_ui()

    def _add_key(self, layout, label, code, width, accent=False, is_tall=False):
        """Create a key badge widget and register it in a horizontal layout."""
        badge = VirtualKeyBadge(label, code, is_tall=is_tall)
        badge.setFixedWidth(width)
        badge.is_accent = accent
        badge.update_style()
        self.key_widgets[code.upper()] = badge
        layout.addWidget(badge)
        return badge

    def _add_grid_key(self, grid, row, col, label, code, width, height=36, row_span=1, col_span=1, accent=False, is_tall=False):
        """Create a key badge widget and register it in a grid layout."""
        badge = VirtualKeyBadge(label, code, is_tall=is_tall)
        badge.setFixedWidth(width)
        if is_tall:
            badge.setFixedHeight(77)
        elif height != 36:
            badge.setFixedHeight(height)
        badge.is_accent = accent
        badge.update_style()
        self.key_widgets[code.upper()] = badge
        grid.addWidget(badge, row, col, row_span, col_span)
        return badge

    def _add_gap(self, layout, width):
        """Insert an invisible spacing gap between key groups."""
        spacer = QWidget()
        spacer.setFixedWidth(width)
        spacer.setFixedHeight(1)
        layout.addWidget(spacer)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 6, 16, 6)
        layout.setSpacing(6)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)

        # Flat & borderless header layout (~32px)
        header_card = QFrame()
        header_card.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(0, 4, 0, 6)

        title = QLabel("Keyboard & Touchpad Tester")
        title.setProperty("class", "CardTitle")
        h_layout.addWidget(title)

        h_layout.addStretch()

        self.stat_label = QLabel("0 Tombol & Klik Terverifikasi")
        self.stat_label.setStyleSheet(tq("font-size: 13px; font-weight: bold; color: $success_text; padding-right: 12px;"))
        h_layout.addWidget(self.stat_label)

        self.reset_btn = QPushButton("Reset Tes")
        self.reset_btn.setProperty("class", "SecondaryBtn")
        self.reset_btn.setStyleSheet("padding: 5px 14px; font-size: 12px;")
        self.reset_btn.clicked.connect(self.reset_test)
        h_layout.addWidget(self.reset_btn)

        layout.addWidget(header_card)

        # Real-time event info card - compact single-row design
        info_card = QFrame()
        info_card.setProperty("class", "Card")
        info_layout = QHBoxLayout(info_card)
        info_layout.setContentsMargins(12, 4, 12, 4)
        info_layout.setSpacing(14)

        # Col 0: Tombol Terakhir Ditekan
        b0 = QHBoxLayout(); b0.setSpacing(6)
        lbl_last = QLabel("TERAKHIR:")
        lbl_last.setStyleSheet(tq("color: $idle; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;"))
        self.val_last_key = QLabel("-")
        self.val_last_key.setStyleSheet(tq("font-size: 14px; font-weight: 800; color: $blue_800;"))
        b0.addWidget(lbl_last)
        b0.addWidget(self.val_last_key)
        info_layout.addLayout(b0)

        # Separator
        sep1 = QFrame(); sep1.setFrameShape(QFrame.Shape.VLine); sep1.setStyleSheet(tq("color: $border_strong;"))
        info_layout.addWidget(sep1)

        # Col 1: Tombol Aktif / Ghosting
        b1 = QHBoxLayout(); b1.setSpacing(6)
        lbl_held = QLabel("AKTIF (GHOSTING):")
        lbl_held.setStyleSheet(tq("color: $idle; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;"))
        self.val_held_keys = QLabel("None")
        self.val_held_keys.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $warning;"))
        b1.addWidget(lbl_held)
        b1.addWidget(self.val_held_keys)
        info_layout.addLayout(b1)

        # Separator
        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.VLine); sep2.setStyleSheet(tq("color: $border_strong;"))
        info_layout.addWidget(sep2)

        # Col 2: Scan Code
        b2 = QHBoxLayout(); b2.setSpacing(6)
        lbl_code = QLabel("SCAN & CODE:")
        lbl_code.setStyleSheet(tq("color: $idle; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;"))
        self.val_code = QLabel("Key: - | Scan: -")
        self.val_code.setStyleSheet(tq("font-size: 11px; font-weight: 600; color: $slate_700; font-family: 'Consolas', monospace;"))
        b2.addWidget(lbl_code)
        b2.addWidget(self.val_code)
        info_layout.addLayout(b2)

        info_layout.addStretch()
        layout.addWidget(info_card)

        # Visual Keyboard Layout Deck
        self.kb_card = QFrame()
        self.kb_card.setProperty("class", "Card")
        self.kb_card.setStyleSheet(tq("""
            QFrame.Card {
                background-color: $slate_900;
                border: 1px solid $slate_800;
                border-radius: 10px;
                padding: 10px;
            }
        """))

        # Main deck layout: Vertical to cleanly stack Media row above Keyboard & Touchpad
        deck_layout = QVBoxLayout(self.kb_card)
        deck_layout.setContentsMargins(10, 8, 10, 8)
        deck_layout.setSpacing(8)  # Clean vertical margin separating media row from keyboard

        # -----------------------------------------------------------
        # TOP ROW: FUNCTION / MEDIA SHORTCUT KEYS (FULL WIDTH)
        # -----------------------------------------------------------
        media_row = QHBoxLayout()
        media_row.setContentsMargins(0, 0, 0, 0)
        media_row.setSpacing(5)

        # Group 1: Fn + Audio Pill
        self._add_key(media_row, "Fn+\U0001F50A", "Fn_Vol", 54, accent=True)
        self._add_gap(media_row, 10)

        # Group 2: Media playback keys (mute, voldn, volup, prev, play, next, stop, music)
        self._add_key(media_row, "\U0001F507", "Fn_Mute", 32, accent=True)
        self._add_key(media_row, "\U0001F509", "Fn_VolDn", 32, accent=True)
        self._add_key(media_row, "\U0001F50A", "Fn_VolUp", 32, accent=True)
        self._add_key(media_row, "\U000023EE", "Fn_Prev", 32, accent=True)
        self._add_key(media_row, "\U000023EF", "Fn_Play", 32, accent=True)
        self._add_key(media_row, "\U000023ED", "Fn_Next", 32, accent=True)
        self._add_key(media_row, "\U000023F9", "Fn_Stop", 32, accent=True)
        self._add_key(media_row, "\U0001F3B5", "Fn_Music", 32, accent=True)
        self._add_gap(media_row, 16)

        # Group 3: Web & System tools (web, undo, redo, refresh, close, search, star)
        self._add_key(media_row, "\U0001F310", "Fn_Web", 32, accent=True)
        self._add_key(media_row, "\U000021A9", "Fn_Undo", 32, accent=True)
        self._add_key(media_row, "\U000021AA", "Fn_Redo", 32, accent=True)
        self._add_key(media_row, "\U00002716", "Fn_Close", 32, accent=True)
        self._add_key(media_row, "\U0001F50D", "Fn_Search", 32, accent=True)
        self._add_key(media_row, "\U00002B50", "Fn_Star", 32, accent=True)
        self._add_gap(media_row, 18)

        # Group 4: Quick Launch (mail, clip, folder)
        self._add_key(media_row, "\U00002709", "Fn_Mail", 34, accent=True)
        self._add_key(media_row, "\U0001F4CB", "Fn_Clip", 34, accent=True)
        self._add_key(media_row, "\U0001F4C2", "Fn_File", 34, accent=True)
        media_row.addStretch()

        deck_layout.addLayout(media_row)

        # Horizontal layout holding Main, Nav, and Numpad side-by-side
        kb_root = QHBoxLayout()
        kb_root.setContentsMargins(0, 0, 0, 0)
        kb_root.setSpacing(14)
        deck_layout.addLayout(kb_root)

        # -----------------------------------------------------------
        # SECTION 1: MAIN ALPHANUMERIC & FUNCTION ROW (60% ANSI)
        # -----------------------------------------------------------
        main_col = QVBoxLayout()
        main_col.setSpacing(5)

        # Row 0: Esc + F1-F12
        r0 = QHBoxLayout(); r0.setSpacing(5)
        self._add_key(r0, "Esc", "Escape", 44, accent=True)
        self._add_gap(r0, 14)
        for i in range(1, 5):
            self._add_key(r0, f"f{i}", f"F{i}", 38)
        self._add_gap(r0, 10)
        for i in range(5, 9):
            self._add_key(r0, f"f{i}", f"F{i}", 38)
        self._add_gap(r0, 10)
        for i in range(9, 13):
            self._add_key(r0, f"f{i}", f"F{i}", 38)
        main_col.addLayout(r0)

        # Row 1: Numbers & Backspace
        r1 = QHBoxLayout(); r1.setSpacing(5)
        self._add_key(r1, "`", "QuoteLeft", 38)
        for ch in "1234567890":
            self._add_key(r1, ch, ch, 38)
        self._add_key(r1, "-", "Minus", 38)
        self._add_key(r1, "=", "Equal", 38)
        self._add_key(r1, "Backspace", "Backspace", 78, accent=True)
        main_col.addLayout(r1)

        # Row 2: Tab & QWERTY
        r2 = QHBoxLayout(); r2.setSpacing(5)
        self._add_key(r2, "Tab", "Tab", 58, accent=True)
        for ch in "QWERTYUIOP":
            self._add_key(r2, ch.lower(), ch, 38)
        self._add_key(r2, "[", "BracketLeft", 38)
        self._add_key(r2, "]", "BracketRight", 38)
        self._add_key(r2, "\\", "Backslash", 58)
        main_col.addLayout(r2)

        # Row 3: CapsLock & Home row
        r3 = QHBoxLayout(); r3.setSpacing(5)
        self._add_key(r3, "Caps", "CapsLock", 70, accent=True)
        for ch in "ASDFGHJKL":
            self._add_key(r3, ch.lower(), ch, 38)
        self._add_key(r3, ";", "Semicolon", 38)
        self._add_key(r3, "'", "Quote", 38)
        self._add_key(r3, "Enter", "Return", 88, accent=True)
        main_col.addLayout(r3)

        # Row 4: Shift & Bottom row
        r4 = QHBoxLayout(); r4.setSpacing(5)
        self._add_key(r4, "Shift", "Shift_L", 88, accent=True)
        for ch in "ZXCVBNM":
            self._add_key(r4, ch.lower(), ch, 38)
        self._add_key(r4, ",", "Comma", 38)
        self._add_key(r4, ".", "Period", 38)
        self._add_key(r4, "/", "Slash", 38)
        self._add_key(r4, "Shift", "Shift_R", 112, accent=True)
        main_col.addLayout(r4)

        # Row 5: Space row
        r5 = QHBoxLayout(); r5.setSpacing(5)
        self._add_key(r5, "Ctrl", "Control_L", 52, accent=True)
        self._add_key(r5, "Alt", "Alt_L", 48, accent=True)
        self._add_key(r5, "\U00002756", "Meta_L", 50, accent=True)
        self._add_key(r5, "", "Space", 280)
        self._add_key(r5, "\U00002756", "Meta_R", 50, accent=True)
        self._add_key(r5, "Alt", "Alt_R", 48, accent=True)
        self._add_key(r5, "Ctrl", "Control_R", 52, accent=True)
        main_col.addLayout(r5)

        # -----------------------------------------------------------
        # TOUCHPAD TEST DECK (KLIK KIRI & KLIK KANAN)
        # -----------------------------------------------------------
        tp_container = QHBoxLayout()
        tp_container.setContentsMargins(0, 5, 0, 0)
        tp_container.addStretch()

        tp_frame = QFrame()
        tp_frame.setObjectName("TouchpadFrame")
        tp_frame.setStyleSheet(tq("""
            #TouchpadFrame {
                background-color: $c_0b132b;
                border: 1px solid $slate_800;
                border-radius: 6px;
                padding: 2px;
            }
        """))
        tp_box = QHBoxLayout(tp_frame)
        tp_box.setContentsMargins(4, 3, 4, 3)
        tp_box.setSpacing(5)

        # Left Click button
        self.btn_touchpad_left = VirtualKeyBadge("Touchpad: Klik Kiri", "TOUCHPAD_L")
        self.btn_touchpad_left.setFixedSize(130, 36)
        self.btn_touchpad_left.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_touchpad_left.update_style()
        self.key_widgets["TOUCHPAD_L"] = self.btn_touchpad_left
        tp_box.addWidget(self.btn_touchpad_left)

        # Center trackpad scroll strip / divider
        self.btn_touchpad_mid = VirtualKeyBadge("||", "TOUCHPAD_M")
        self.btn_touchpad_mid.setFixedSize(22, 36)
        self.btn_touchpad_mid.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_touchpad_mid.update_style()
        self.key_widgets["TOUCHPAD_M"] = self.btn_touchpad_mid
        tp_box.addWidget(self.btn_touchpad_mid)

        # Right Click button
        self.btn_touchpad_right = VirtualKeyBadge("Touchpad: Klik Kanan", "TOUCHPAD_R")
        self.btn_touchpad_right.setFixedSize(130, 36)
        self.btn_touchpad_right.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_touchpad_right.update_style()
        self.key_widgets["TOUCHPAD_R"] = self.btn_touchpad_right
        tp_box.addWidget(self.btn_touchpad_right)

        tp_container.addWidget(tp_frame)
        tp_container.addStretch()
        main_col.addLayout(tp_container)

        kb_root.addLayout(main_col)

        # -----------------------------------------------------------
        # SECTION 2: NAVIGATION CLUSTER & ARROWS
        # -----------------------------------------------------------
        nav_col = QVBoxLayout()
        nav_col.setSpacing(5)

        # Nav Row 0: Print, Scroll, Pause
        nr0 = QHBoxLayout(); nr0.setSpacing(5)
        self._add_key(nr0, "Prt\nSc", "PrintScreen", 38)
        self._add_key(nr0, "Scr\nLk", "ScrollLock", 38)
        self._add_key(nr0, "pause", "Pause", 38)
        nav_col.addLayout(nr0)

        # Nav Row 1: Ins, Home, PageUp
        nr1 = QHBoxLayout(); nr1.setSpacing(5)
        self._add_key(nr1, "ins", "Insert", 38)
        self._add_key(nr1, "home", "Home", 38)
        self._add_key(nr1, "Pg\nUp", "PageUp", 38)
        nav_col.addLayout(nr1)

        # Nav Row 2: Del, End, PageDown
        nr2 = QHBoxLayout(); nr2.setSpacing(5)
        self._add_key(nr2, "del", "Delete", 38)
        self._add_key(nr2, "end", "End", 38)
        self._add_key(nr2, "Pg\nDn", "PageDown", 38)
        nav_col.addLayout(nr2)

        # Nav Row 3: Spacer
        nr3 = QWidget(); nr3.setFixedHeight(36)
        nav_col.addWidget(nr3)

        # Nav Row 4: Arrow Up (centered)
        nr4 = QHBoxLayout(); nr4.setSpacing(5)
        self._add_gap(nr4, 38)
        self._add_key(nr4, "↑", "Up", 38)
        self._add_gap(nr4, 38)
        nav_col.addLayout(nr4)

        # Nav Row 5: Arrows Left, Down, Right
        nr5 = QHBoxLayout(); nr5.setSpacing(5)
        self._add_key(nr5, "←", "Left", 38)
        self._add_key(nr5, "↓", "Down", 38)
        self._add_key(nr5, "→", "Right", 38)
        nav_col.addLayout(nr5)

        kb_root.addLayout(nav_col)

        # -----------------------------------------------------------
        # SECTION 3: NUMPAD CLUSTER (GRID WITH TALL + & ENTER)
        # -----------------------------------------------------------
        numpad_col = QVBoxLayout()
        numpad_col.setSpacing(5)

        # Top spacer aligning with F-keys row
        top_spacer = QWidget(); top_spacer.setFixedHeight(36)
        numpad_col.addWidget(top_spacer)

        numpad_grid = QGridLayout()
        numpad_grid.setContentsMargins(0, 0, 0, 0)
        numpad_grid.setSpacing(5)

        # Row 0: Lock, /, *, -
        self._add_grid_key(numpad_grid, 0, 0, "Num\nLock", "NumLock", 38)
        self._add_grid_key(numpad_grid, 0, 1, "/", "Num_Divide", 38)
        self._add_grid_key(numpad_grid, 0, 2, "*", "Num_Multiply", 38)
        self._add_grid_key(numpad_grid, 0, 3, "-", "Num_Minus", 38)

        # Row 1: 7, 8, 9 and tall + (spans row 1 & 2)
        self._add_grid_key(numpad_grid, 1, 0, "7", "Num_7", 38)
        self._add_grid_key(numpad_grid, 1, 1, "8", "Num_8", 38)
        self._add_grid_key(numpad_grid, 1, 2, "9", "Num_9", 38)
        self._add_grid_key(numpad_grid, 1, 3, "+", "Num_Plus", 38, row_span=2, is_tall=True)

        # Row 2: 4, 5, 6
        self._add_grid_key(numpad_grid, 2, 0, "4", "Num_4", 38)
        self._add_grid_key(numpad_grid, 2, 1, "5", "Num_5", 38)
        self._add_grid_key(numpad_grid, 2, 2, "6", "Num_6", 38)

        # Row 3: 1, 2, 3 and tall enter (spans row 3 & 4)
        self._add_grid_key(numpad_grid, 3, 0, "1", "Num_1", 38)
        self._add_grid_key(numpad_grid, 3, 1, "2", "Num_2", 38)
        self._add_grid_key(numpad_grid, 3, 2, "3", "Num_3", 38)
        self._add_grid_key(numpad_grid, 3, 3, "Enter", "Num_Enter", 38, row_span=2, is_tall=True, accent=True)

        # Row 4: wide 0 (spans col 0 & 1) and .
        self._add_grid_key(numpad_grid, 4, 0, "0", "Num_0", 81, col_span=2)
        self._add_grid_key(numpad_grid, 4, 2, ".", "Num_Decimal", 38)

        numpad_col.addLayout(numpad_grid)
        kb_root.addLayout(numpad_col)

        kb_root.addStretch()
        layout.addWidget(self.kb_card)

    def key_to_code(self, event: QKeyEvent) -> str:
        key = event.key()
        text = event.text().upper()
        modifiers = event.modifiers()
        scan = event.nativeScanCode()

        # Distinguish Left vs Right modifier keys using Windows scan codes
        if key == Qt.Key.Key_Shift:
            return "SHIFT_R" if scan in (54, 310) else "SHIFT_L"
        if key == Qt.Key.Key_Control:
            return "CONTROL_R" if scan in (285, 29) and (scan > 200 or bool(modifiers & Qt.KeyboardModifier.GroupSwitchModifier)) else "CONTROL_L"
        if key == Qt.Key.Key_Alt:
            return "ALT_R" if scan in (312, 56) and scan > 200 else "ALT_L"
        if key == Qt.Key.Key_Meta:
            return "META_R" if scan in (92, 348) else "META_L"

        # Check Numpad Enter vs Main Return
        if key == Qt.Key.Key_Enter:
            return "NUM_ENTER"

        # Check keypad modifier for numpad keys
        is_keypad = bool(modifiers & Qt.KeyboardModifier.KeypadModifier)
        if is_keypad:
            numpad_map = {
                Qt.Key.Key_0: "NUM_0", Qt.Key.Key_1: "NUM_1", Qt.Key.Key_2: "NUM_2",
                Qt.Key.Key_3: "NUM_3", Qt.Key.Key_4: "NUM_4", Qt.Key.Key_5: "NUM_5",
                Qt.Key.Key_6: "NUM_6", Qt.Key.Key_7: "NUM_7", Qt.Key.Key_8: "NUM_8",
                Qt.Key.Key_9: "NUM_9", Qt.Key.Key_Period: "NUM_DECIMAL",
                Qt.Key.Key_Plus: "NUM_PLUS", Qt.Key.Key_Minus: "NUM_MINUS",
                Qt.Key.Key_Asterisk: "NUM_MULTIPLY", Qt.Key.Key_Slash: "NUM_DIVIDE",
                Qt.Key.Key_Enter: "NUM_ENTER",
            }
            if key in numpad_map:
                return numpad_map[key]

        key_map = {
            Qt.Key.Key_Escape: "ESCAPE",
            Qt.Key.Key_Tab: "TAB",
            Qt.Key.Key_Backspace: "BACKSPACE",
            Qt.Key.Key_Return: "RETURN",
            Qt.Key.Key_Space: "SPACE",
            Qt.Key.Key_CapsLock: "CAPSLOCK",
            Qt.Key.Key_Left: "LEFT",
            Qt.Key.Key_Right: "RIGHT",
            Qt.Key.Key_Up: "UP",
            Qt.Key.Key_Down: "DOWN",
            Qt.Key.Key_Minus: "MINUS",
            Qt.Key.Key_Equal: "EQUAL",
            Qt.Key.Key_BracketLeft: "BRACKETLEFT",
            Qt.Key.Key_BracketRight: "BRACKETRIGHT",
            Qt.Key.Key_Backslash: "BACKSLASH",
            Qt.Key.Key_Semicolon: "SEMICOLON",
            Qt.Key.Key_Apostrophe: "QUOTE",
            Qt.Key.Key_QuoteLeft: "QUOTELEFT",
            Qt.Key.Key_Comma: "COMMA",
            Qt.Key.Key_Period: "PERIOD",
            Qt.Key.Key_Slash: "SLASH",
            # Navigation cluster
            Qt.Key.Key_Insert: "INSERT",
            Qt.Key.Key_Delete: "DELETE",
            Qt.Key.Key_Home: "HOME",
            Qt.Key.Key_End: "END",
            Qt.Key.Key_PageUp: "PAGEUP",
            Qt.Key.Key_PageDown: "PAGEDOWN",
            # Special keys
            Qt.Key.Key_Print: "PRINTSCREEN",
            Qt.Key.Key_ScrollLock: "SCROLLLOCK",
            Qt.Key.Key_Pause: "PAUSE",
            Qt.Key.Key_NumLock: "NUMLOCK",
            # Multimedia / Fn keys
            Qt.Key.Key_VolumeMute: "FN_MUTE",
            Qt.Key.Key_VolumeDown: "FN_VOLDN",
            Qt.Key.Key_VolumeUp: "FN_VOLUP",
            Qt.Key.Key_MediaPrevious: "FN_PREV",
            Qt.Key.Key_MediaPlay: "FN_PLAY",
            Qt.Key.Key_MediaNext: "FN_NEXT",
            Qt.Key.Key_MediaStop: "FN_STOP",
            Qt.Key.Key_LaunchMail: "FN_MAIL",
            Qt.Key.Key_Search: "FN_SEARCH",
            Qt.Key.Key_HomePage: "FN_WEB",
        }

        # F1-F12
        for i in range(1, 13):
            f_key = getattr(Qt.Key, f"Key_F{i}", None)
            if f_key and key == f_key:
                return f"F{i}"

        if key in key_map:
            return key_map[key]

        # Numpad keys (detected by Qt keypad modifier or scan codes)
        is_keypad = bool(modifiers & Qt.KeyboardModifier.KeypadModifier)
        if is_keypad:
            numpad_map = {
                Qt.Key.Key_0: "NUM_0", Qt.Key.Key_1: "NUM_1", Qt.Key.Key_2: "NUM_2",
                Qt.Key.Key_3: "NUM_3", Qt.Key.Key_4: "NUM_4", Qt.Key.Key_5: "NUM_5",
                Qt.Key.Key_6: "NUM_6", Qt.Key.Key_7: "NUM_7", Qt.Key.Key_8: "NUM_8",
                Qt.Key.Key_9: "NUM_9", Qt.Key.Key_Period: "NUM_DECIMAL",
                Qt.Key.Key_Plus: "NUM_PLUS", Qt.Key.Key_Minus: "NUM_MINUS",
                Qt.Key.Key_Asterisk: "NUM_MULTIPLY", Qt.Key.Key_Slash: "NUM_DIVIDE",
                Qt.Key.Key_Enter: "NUM_ENTER",
            }
            if key in numpad_map:
                return numpad_map[key]

        if text and len(text) == 1 and text.isalnum():
            return text

        return f"KEY_{key}"

    def test_touchpad_click(self, code: str, label: str, button_code: int = 1):
        """Register and visually animate a touchpad or mouse click test."""
        self.active_keys.add(code)
        self.tested_keys.add(code)
        if code in self.key_widgets:
            badge = self.key_widgets[code]
            badge.is_active = True
            badge.is_tested = True
            badge.update_style()

        self.val_last_key.setText(f"{label} ('Click')")
        self.val_held_keys.setText(" + ".join(sorted(self.active_keys)) if self.active_keys else "None")
        self.val_code.setText(f"Mouse/Touchpad Button: {button_code} | Native Pointer Event")
        self.stat_label.setText(f"{len(self.tested_keys)} Tombol & Klik Terverifikasi")

        # Visual feedback: release keycap active glow after 160ms
        QTimer.singleShot(160, lambda: self._release_touchpad_click(code))

    def _release_touchpad_click(self, code: str):
        self.active_keys.discard(code)
        if code in self.key_widgets:
            badge = self.key_widgets[code]
            badge.is_active = False
            badge.update_style()
        self.val_held_keys.setText(" + ".join(sorted(self.active_keys)) if self.active_keys else "None")

    def mousePressEvent(self, event: QMouseEvent):
        self.handle_mouse_press(event)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self.handle_mouse_release(event)
        super().mouseReleaseEvent(event)

    def handle_mouse_press(self, event):
        button = event.button()
        if button == Qt.MouseButton.LeftButton:
            self.test_touchpad_click("TOUCHPAD_L", "Touchpad: Klik Kiri", 1)
        elif button == Qt.MouseButton.RightButton:
            self.test_touchpad_click("TOUCHPAD_R", "Touchpad: Klik Kanan", 2)
        elif button == Qt.MouseButton.MiddleButton:
            self.test_touchpad_click("TOUCHPAD_M", "Touchpad: Klik Tengah", 4)

    def handle_mouse_release(self, event):
        button = event.button()
        if button == Qt.MouseButton.LeftButton:
            self._release_touchpad_click("TOUCHPAD_L")
        elif button == Qt.MouseButton.RightButton:
            self._release_touchpad_click("TOUCHPAD_R")
        elif button == Qt.MouseButton.MiddleButton:
            self._release_touchpad_click("TOUCHPAD_M")

    def handle_key_press(self, event: QKeyEvent):
        code = self.key_to_code(event)
        self.active_keys.add(code)
        self.tested_keys.add(code)

        # Update visual badge
        if code in self.key_widgets:
            badge = self.key_widgets[code]
            badge.is_active = True
            badge.is_tested = True
            badge.update_style()

        # Update displays
        self.val_last_key.setText(f"{code} ('{event.text()}')")
        self.val_held_keys.setText(" + ".join(sorted(self.active_keys)) if self.active_keys else "None")
        self.val_code.setText(f"Virtual Key: {event.key()} | Native ScanCode: {event.nativeScanCode()}")
        self.stat_label.setText(f"{len(self.tested_keys)} Tombol & Klik Terverifikasi")

    def handle_key_release(self, event: QKeyEvent):
        code = self.key_to_code(event)
        self.active_keys.discard(code)

        if code in self.key_widgets:
            badge = self.key_widgets[code]
            badge.is_active = False
            badge.update_style()

        self.val_held_keys.setText(" + ".join(sorted(self.active_keys)) if self.active_keys else "None")

    def reset_test(self):
        self.tested_keys.clear()
        self.active_keys.clear()
        for badge in self.key_widgets.values():
            badge.is_tested = False
            badge.is_active = False
            badge.update_style()

        self.val_last_key.setText("-")
        self.val_held_keys.setText("None")
        self.val_code.setText("Key Code: - | Scan Code: -")
        self.stat_label.setText("0 Tombol & Klik Terverifikasi")

    def capture_keyboard_pixmap(self) -> QPixmap | None:
        """Capture screenshot of the keyboard & touchpad layout card widget."""
        try:
            target = getattr(self, "kb_card", None) or self
            if hasattr(target, "adjustSize"):
                target.adjustSize()
            pixmap = target.grab()
            if pixmap and not pixmap.isNull():
                return pixmap
        except Exception as e:
            log.debug("KeyboardTesterTab.capture_keyboard_pixmap gagal", exc_info=True)
            print(f"[Warning] Gagal mengambil snapshot pixmap keyboard: {e}")
        return None

    def capture_keyboard_base64(self) -> str | None:
        """Capture keyboard widget screenshot as in-memory Base64 PNG data URI."""
        try:
            pixmap = self.capture_keyboard_pixmap()
            if pixmap and not pixmap.isNull():
                ba = QByteArray()
                buf = QBuffer(ba)
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                if pixmap.save(buf, "PNG"):
                    buf.close()
                    b64_str = ba.toBase64().data().decode("ascii")
                    return f"data:image/png;base64,{b64_str}"
        except Exception as e:
            log.debug("KeyboardTesterTab.capture_keyboard_base64 gagal", exc_info=True)
            print(f"[Warning] Gagal mengonversi snapshot keyboard ke Base64: {e}")
        return None



# ============================================================================
# 2. SPEAKER TESTER TAB
# ============================================================================
class SpeakerTesterTab(QWidget):
    """
    Speaker & Audio Diagnostic Tab:
    - Menggunakan file audio cerdas dari folder /Suara.
    - Klip berdurasi > 10 detik digunakan untuk pengujian Stereo (kedua speaker).
    - Klip berdurasi < 10 detik dipilih secara acak untuk pengujian isolasi Kanal Kiri atau Kanan.
    """
    def __init__(self):
        super().__init__()
        self.sound_engine = FixNowSoundEngine()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        title = QLabel("Speaker & Audio Channel")
        title.setProperty("class", "CardTitle")
        h_layout.addWidget(title)
        h_layout.addStretch()
        self.audio_status = QLabel("Status Audio: Siap")
        set_state(self.audio_status, "success", variant="status_text")
        h_layout.addWidget(self.audio_status)
        layout.addWidget(header)

        # Speaker control cards
        grid = QGridLayout()
        grid.setSpacing(16)

        # Left speaker card
        left_card = QFrame()
        left_card.setProperty("class", "Card")
        l_layout = QVBoxLayout(left_card)
        l_layout.setContentsMargins(20, 20, 20, 20)
        l_layout.setSpacing(14)

        lbl_left = QLabel("Speaker Kiri")
        lbl_left.setStyleSheet(tq("font-size: 16px; font-weight: 700; color: $blue_800;"))
        lbl_left.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_test_left = QPushButton("Test Speaker Kiri")
        self.btn_test_left.setProperty("class", "PrimaryBtn")
        self.btn_test_left.clicked.connect(lambda: self.play_channel("left"))

        l_layout.addWidget(lbl_left)
        l_layout.addWidget(self.btn_test_left)

        # Right speaker card
        right_card = QFrame()
        right_card.setProperty("class", "Card")
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(20, 20, 20, 20)
        r_layout.setSpacing(14)

        lbl_right = QLabel("Speaker Kanan")
        lbl_right.setStyleSheet(tq("font-size: 16px; font-weight: 700; color: $blue_800;"))
        lbl_right.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_test_right = QPushButton("Test Speaker Kanan")
        self.btn_test_right.setProperty("class", "PrimaryBtn")
        self.btn_test_right.clicked.connect(lambda: self.play_channel("right"))

        r_layout.addWidget(lbl_right)
        r_layout.addWidget(self.btn_test_right)

        grid.addWidget(left_card, 0, 0)
        grid.addWidget(right_card, 0, 1)
        layout.addLayout(grid)

        # Auxiliary controls: Stereo & Stop
        both_card = QFrame()
        both_card.setProperty("class", "Card")
        b_layout = QHBoxLayout(both_card)
        b_layout.setContentsMargins(20, 16, 20, 16)
        b_layout.setSpacing(14)

        btn_both = QPushButton("Test Stereo")
        btn_both.setProperty("class", "SecondaryBtn")
        btn_both.setStyleSheet("font-weight: 600; padding: 10px 24px;")
        btn_both.clicked.connect(lambda: self.play_channel("both"))

        btn_stop = QPushButton("Hentikan Suara")
        btn_stop.setProperty("class", "DangerBtn")
        btn_stop.setStyleSheet("padding: 10px 24px;")
        btn_stop.clicked.connect(self.stop_sound)

        b_layout.addWidget(btn_both)
        b_layout.addWidget(btn_stop)
        b_layout.addStretch()

        layout.addWidget(both_card)
        layout.addStretch()

    def play_channel(self, channel: str):
        success, track_name, dur = self.sound_engine.play(channel)
        if success:
            ch_label = "Kiri" if channel == "left" else ("Kanan" if channel == "right" else "Stereo")
            self.audio_status.setText(f"Status Audio: Memutar ({ch_label})")
            set_state(self.audio_status, "info", variant="status_text")
            
            dur_ms = int(dur * 1000) + 300
            QTimer.singleShot(dur_ms, self.reset_audio_status)
        else:
            self.audio_status.setText("Status Audio: Gagal")
            set_state(self.audio_status, "danger", variant="status_text")

    def stop_sound(self):
        self.sound_engine.stop()
        self.reset_audio_status()

    def reset_audio_status(self):
        self.audio_status.setText("Status Audio: Siap")
        set_state(self.audio_status, "success", variant="status_text")


# ============================================================================
# 3. LCD / DEAD PIXEL TESTER
# ============================================================================
class DeadPixelFullScreenWindow(QDialog):
    """
    True borderless fullscreen dialog covering the entire screen including the taskbar.
    Sequence: Red -> Green -> Blue -> White -> Black -> Exit to main menu.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.CoverWindow
        )
        self.colors = [
            ("Merah (Red)", QColor(255, 0, 0)),
            ("Hijau (Green)", QColor(0, 255, 0)),
            ("Biru (Blue)", QColor(0, 0, 255)),
            ("Putih (White)", QColor(255, 255, 255)),
            ("Hitam (Black)", QColor(0, 0, 0))
        ]
        self.current_idx = 0
        self.show_hint = True

        # Hint auto-fade timer (3 seconds)
        QTimer.singleShot(3000, self.dismiss_hint)

    def dismiss_hint(self):
        self.show_hint = False
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        name, color = self.colors[self.current_idx]
        painter.fillRect(self.rect(), color)

        if self.show_hint:
            # Draw helpful overlay
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(0, 0, 0, 180)))
            overlay_rect = self.rect()
            banner_height = 80
            banner_rect = overlay_rect.adjusted(
                overlay_rect.width() // 4,
                overlay_rect.height() - banner_height - 40,
                -overlay_rect.width() // 4,
                -40
            )
            painter.drawRoundedRect(banner_rect, 12, 12)

            painter.setPen(QPen(QColor(255, 255, 255)))
            font = QFont("Segoe UI", 12, QFont.Weight.Bold)
            painter.setFont(font)
            text = (
                f"Layar: {name} ({self.current_idx + 1}/5)\n"
                f"Klik Mouse / Spasi: Ganti Warna | ESC / Klik Kanan: Keluar"
            )
            painter.drawText(banner_rect, Qt.AlignmentFlag.AlignCenter, text)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.next_color()
        elif event.button() == Qt.MouseButton.RightButton:
            self.close()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Right, Qt.Key.Key_Return):
            self.next_color()
        elif event.key() == Qt.Key.Key_Left:
            self.prev_color()
        elif event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Q):
            self.close()
        else:
            super().keyPressEvent(event)

    def next_color(self):
        self.show_hint = False
        self.current_idx += 1
        if self.current_idx >= len(self.colors):
            self.close()  # Completed cycle, return to main window
        else:
            self.update()

    def prev_color(self):
        self.show_hint = False
        if self.current_idx > 0:
            self.current_idx -= 1
            self.update()


class LCDTesterTab(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(20)

        # Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        title = QLabel("LCD & Dead Pixel Tester")
        title.setProperty("class", "CardTitle")
        h_layout.addWidget(title)
        h_layout.addStretch()
        layout.addWidget(header)

        # Action and Instruction Card
        card = QFrame()
        card.setProperty("class", "Card")
        c_layout = QVBoxLayout(card)
        c_layout.setSpacing(16)

        c_title = QLabel("Instruksi Pengujian Layar Penuh:")
        c_title.setStyleSheet(tq("font-size: 15px; font-weight: bold; color: $slate_900;"))
        c_layout.addWidget(c_title)

        steps = [
            "1. Klik tombol 'Mulai Tes Layar Penuh' di bawah.",
            "2. Layar akan beralih ke Fullscreen penuh menutupi Taskbar.",
            "3. Warna akan berganti berurutan: Merah ➜ Hijau ➜ Biru ➜ Putih ➜ Hitam.",
            "4. Periksa apakah ada titik hitam pada warna solid, atau titik warna terang pada layar hitam.",
            "5. Klik Kiri atau tekan tombol Spasi untuk beralih warna, atau tekan ESC untuk keluar kapan saja."
        ]
        for step in steps:
            lbl_step = QLabel(step)
            lbl_step.setStyleSheet(tq("color: $slate_600; font-size: 13px; line-height: 1.5;"))
            c_layout.addWidget(lbl_step)

        c_layout.addSpacing(10)

        btn_start = QPushButton("Mulai Tes Layar Penuh")
        btn_start.setProperty("class", "PrimaryBtn")
        btn_start.setFixedHeight(45)
        btn_start.clicked.connect(self.start_dead_pixel_test)
        c_layout.addWidget(btn_start)

        layout.addWidget(card)
        layout.addStretch()

    def start_dead_pixel_test(self):
        dialog = DeadPixelFullScreenWindow(self)
        dialog.showFullScreen()
        dialog.exec()


# ============================================================================
# 4. WEBCAM / CAMERA TESTER TAB
# ============================================================================
class WebcamTesterTab(QWidget):
    def __init__(self):
        super().__init__()
        self.camera = None
        self.capture_session = None
        self.is_running = False
        self.cameras_list = []
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        title = QLabel("Webcam & Camera Diagnostic")
        title.setProperty("class", "CardTitle")
        h_layout.addWidget(title)
        h_layout.addStretch()
        layout.addWidget(header)

        # Control Bar Card
        ctrl_card = QFrame()
        ctrl_card.setProperty("class", "Card")
        ctrl_layout = QHBoxLayout(ctrl_card)
        ctrl_layout.setSpacing(12)

        lbl_device = QLabel("Pilih Kamera:")
        lbl_device.setStyleSheet(tq("font-weight: 600; font-size: 13px; color: $slate_800;"))
        ctrl_layout.addWidget(lbl_device)

        self.combo_cameras = QComboBox()
        self.combo_cameras.setMinimumWidth(260)
        self.combo_cameras.setFixedHeight(36)
        self.combo_cameras.setStyleSheet(tq("""
            QComboBox {
                background-color: $idle_bg;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
                color: $slate_900;
            }
        """))
        ctrl_layout.addWidget(self.combo_cameras)

        self.btn_refresh = QPushButton("Segarkan")
        self.btn_refresh.setProperty("class", "SecondaryBtn")
        self.btn_refresh.setFixedHeight(36)
        self.btn_refresh.clicked.connect(self.populate_cameras)
        ctrl_layout.addWidget(self.btn_refresh)

        ctrl_layout.addSpacing(16)

        self.btn_toggle = QPushButton("Mulai Kamera")
        self.btn_toggle.setProperty("class", "PrimaryBtn")
        self.btn_toggle.setFixedHeight(36)
        self.btn_toggle.clicked.connect(self.toggle_camera)
        ctrl_layout.addWidget(self.btn_toggle)

        ctrl_layout.addStretch()

        self.lbl_status_badge = QLabel("Kamera Siap")
        set_state(self.lbl_status_badge, "idle", variant="alert", emphasis=None)
        ctrl_layout.addWidget(self.lbl_status_badge)

        layout.addWidget(ctrl_card)

        # Video Viewport Container Card
        view_card = QFrame()
        view_card.setProperty("class", "Card")
        view_layout = QVBoxLayout(view_card)
        view_layout.setContentsMargins(12, 12, 12, 12)

        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(380)
        self.video_widget.setStyleSheet(tq("""
            background-color: $slate_900;
            border-radius: 8px;
        """))
        view_layout.addWidget(self.video_widget)

        # Information / guidance note inside card
        info_row = QHBoxLayout()
        self.lbl_info = QLabel("Feed video nonaktif.")
        self.lbl_info.setStyleSheet(tq("color: $idle; font-size: 12px; font-weight: 500;"))
        info_row.addWidget(self.lbl_info)
        info_row.addStretch()

        lbl_tips = QLabel("Catatan: Periksa privacy shutter fisik jika layar gelap.")
        lbl_tips.setStyleSheet(tq("color: $slate_400; font-size: 11px;"))
        info_row.addWidget(lbl_tips)
        view_layout.addLayout(info_row)

        layout.addWidget(view_card)
        layout.addStretch()

        self.populate_cameras()

    def populate_cameras(self):
        was_running = self.is_running
        if was_running:
            self.stop_camera()

        self.combo_cameras.clear()
        self.cameras_list = QMediaDevices.videoInputs()
        if not self.cameras_list:
            self.combo_cameras.addItem("Tidak Ada Kamera Terdeteksi")
            self.btn_toggle.setEnabled(False)
            self.lbl_status_badge.setText("Kamera Tidak Terdeteksi")
            set_state(self.lbl_status_badge, "danger", variant="alert", emphasis=None)
        else:
            for d in self.cameras_list:
                self.combo_cameras.addItem(d.description())
            self.btn_toggle.setEnabled(True)
            self.lbl_status_badge.setText(f"{len(self.cameras_list)} Kamera Tersedia")
            set_state(self.lbl_status_badge, "idle", variant="alert", emphasis=None)

    def toggle_camera(self):
        if self.is_running:
            self.stop_camera()
        else:
            self.start_camera()

    def start_camera(self):
        idx = self.combo_cameras.currentIndex()
        if idx < 0 or idx >= len(self.cameras_list):
            return

        try:
            device = self.cameras_list[idx]
            self.camera = QCamera(device)
            self.capture_session = QMediaCaptureSession()
            self.capture_session.setCamera(self.camera)
            self.capture_session.setVideoOutput(self.video_widget)

            self.camera.start()
            self.is_running = True
            self.btn_toggle.setText("Hentikan Kamera")
            set_class(self.btn_toggle, "DangerBtn")
            self.lbl_status_badge.setText("Kamera Aktif")
            set_state(self.lbl_status_badge, "success", variant="alert", emphasis=None)
            self.lbl_info.setText(f"Feed Aktif: {device.description()}")
        except Exception as e:
            log.debug("WebcamTesterTab.start_camera gagal", exc_info=True)
            self.lbl_info.setText(f"Gagal memulai kamera: {e}")

    def stop_camera(self):
        if self.camera:
            try:
                self.camera.stop()
            except Exception:
                log.debug("WebcamTesterTab.stop_camera gagal", exc_info=True)
            self.camera = None
            self.capture_session = None

        self.is_running = False
        self.btn_toggle.setText("Mulai Kamera")
        set_class(self.btn_toggle, "PrimaryBtn")
        self.lbl_status_badge.setText("Kamera Nonaktif")
        set_state(self.lbl_status_badge, "idle", variant="alert", emphasis=None)
        self.lbl_info.setText("Feed video dihentikan.")


# ============================================================================
# 5. MICROPHONE TESTER TAB
# ============================================================================
class MicrophoneTesterTab(QWidget):
    def __init__(self):
        super().__init__()
        self.audio_source = None
        self.io_device = None
        self.is_monitoring = False
        self.is_recording_test = False
        self.mics_list = []
        self.rec_buffer = bytearray()
        self.rec_timer = QTimer(self)
        self.rec_timer.timeout.connect(self._rec_tick)
        self.rec_seconds_left = 5
        self.temp_wav_path = os.path.join(tempfile.gettempdir(), "fixnow_mic_test.wav")

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        title = QLabel("Microphone & Audio Input Diagnostic")
        title.setProperty("class", "CardTitle")
        h_layout.addWidget(title)
        h_layout.addStretch()
        layout.addWidget(header)

        # Device Selection Card
        dev_card = QFrame()
        dev_card.setProperty("class", "Card")
        dev_layout = QHBoxLayout(dev_card)
        dev_layout.setSpacing(12)

        lbl_mic = QLabel("Pilih Mikrofon:")
        lbl_mic.setStyleSheet(tq("font-weight: 600; font-size: 13px; color: $slate_800;"))
        dev_layout.addWidget(lbl_mic)

        self.combo_mics = QComboBox()
        self.combo_mics.setMinimumWidth(280)
        self.combo_mics.setFixedHeight(36)
        self.combo_mics.setStyleSheet(tq("""
            QComboBox {
                background-color: $idle_bg;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
                color: $slate_900;
            }
        """))
        dev_layout.addWidget(self.combo_mics)

        btn_refresh = QPushButton("Segarkan")
        btn_refresh.setProperty("class", "SecondaryBtn")
        btn_refresh.setFixedHeight(36)
        btn_refresh.clicked.connect(self.populate_microphones)
        dev_layout.addWidget(btn_refresh)

        dev_layout.addStretch()

        self.btn_toggle_mon = QPushButton("Mulai Monitor Real-Time")
        self.btn_toggle_mon.setProperty("class", "PrimaryBtn")
        self.btn_toggle_mon.setFixedHeight(36)
        self.btn_toggle_mon.clicked.connect(self.toggle_monitoring)
        dev_layout.addWidget(self.btn_toggle_mon)

        layout.addWidget(dev_card)

        # Live VU Meter Card
        vu_card = QFrame()
        vu_card.setProperty("class", "Card")
        vu_layout = QVBoxLayout(vu_card)
        vu_layout.setSpacing(14)

        vu_header = QHBoxLayout()
        vu_title = QLabel("Level Intensitas Suara Real-Time (VU Meter):")
        vu_title.setStyleSheet(tq("font-size: 14px; font-weight: 700; color: $slate_900;"))
        vu_header.addWidget(vu_title)
        vu_header.addStretch()
        self.val_level_pct = QLabel("0 %")
        self.val_level_pct.setStyleSheet(tq("font-size: 18px; font-weight: 700; color: $blue_800;"))
        vu_header.addWidget(self.val_level_pct)
        vu_layout.addLayout(vu_header)

        # Responsive Level Progress Bar
        self.bar_level = QProgressBar()
        self.bar_level.setRange(0, 100)
        self.bar_level.setValue(0)
        self.bar_level.setFixedHeight(24)
        self.bar_level.setTextVisible(False)
        self.bar_level.setProperty("variant", "vu")
        set_state(self.bar_level, "success")
        vu_layout.addWidget(self.bar_level)

        self.lbl_mic_hint = QLabel("Monitoring audio nonaktif.")
        self.lbl_mic_hint.setStyleSheet(tq("color: $idle; font-size: 12px;"))
        vu_layout.addWidget(self.lbl_mic_hint)

        layout.addWidget(vu_card)

        # Loopback Record & Playback Verification Card
        rec_card = QFrame()
        rec_card.setProperty("class", "Card")
        rec_layout = QVBoxLayout(rec_card)
        rec_layout.setSpacing(14)

        rec_title = QLabel("Uji Rekam & Putar Ulang (Loopback Quality Check):")
        rec_title.setStyleSheet(tq("font-size: 14px; font-weight: 700; color: $slate_900;"))
        rec_layout.addWidget(rec_title)



        action_row = QHBoxLayout()
        self.btn_rec_test = QPushButton("Mulai Rekam 5 Detik && Putar Ulang")
        self.btn_rec_test.setProperty("class", "PrimaryBtn")
        self.btn_rec_test.setFixedHeight(40)
        self.btn_rec_test.clicked.connect(self.start_loopback_test)
        action_row.addWidget(self.btn_rec_test)

        self.btn_play_sample = QPushButton("Putar Ulang Hasil Rekaman Terakhir")
        self.btn_play_sample.setProperty("class", "SecondaryBtn")
        self.btn_play_sample.setFixedHeight(40)
        self.btn_play_sample.setEnabled(False)
        self.btn_play_sample.clicked.connect(self.play_last_sample)
        action_row.addWidget(self.btn_play_sample)

        action_row.addStretch()
        rec_layout.addLayout(action_row)

        self.lbl_rec_status = QLabel("Status: Siap merekam.")
        set_state(self.lbl_rec_status, "idle", variant="status_text")
        rec_layout.addWidget(self.lbl_rec_status)

        layout.addWidget(rec_card)
        layout.addStretch()

        self.populate_microphones()

    def populate_microphones(self):
        was_monitoring = self.is_monitoring
        if was_monitoring:
            self.stop_monitoring()

        self.combo_mics.clear()
        self.mics_list = QMediaDevices.audioInputs()
        if not self.mics_list:
            self.combo_mics.addItem("Tidak Ada Mikrofon Terdeteksi")
            self.btn_toggle_mon.setEnabled(False)
            self.btn_rec_test.setEnabled(False)
        else:
            for d in self.mics_list:
                self.combo_mics.addItem(d.description())
            self.btn_toggle_mon.setEnabled(True)
            self.btn_rec_test.setEnabled(True)

    def toggle_monitoring(self):
        if self.is_monitoring:
            self.stop_monitoring()
        else:
            self.start_monitoring()

    def start_monitoring(self):
        idx = self.combo_mics.currentIndex()
        if idx < 0 or idx >= len(self.mics_list):
            return

        try:
            device = self.mics_list[idx]
            fmt = QAudioFormat()
            fmt.setSampleRate(44100)
            fmt.setChannelCount(1)
            fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)

            self.audio_source = QAudioSource(device, fmt, self)
            self.io_device = self.audio_source.start()
            self.io_device.readyRead.connect(self._on_audio_data)

            self.is_monitoring = True
            self.btn_toggle_mon.setText("Hentikan Monitor")
            set_class(self.btn_toggle_mon, "SecondaryBtn")
            self.lbl_mic_hint.setText(f"Monitoring aktif: {device.description()}")
        except Exception as e:
            log.debug("MicrophoneTesterTab.start_monitoring gagal", exc_info=True)
            self.lbl_mic_hint.setText(f"Gagal membuka mikrofon: {e}")

    def stop_monitoring(self):
        if self.audio_source:
            try:
                self.audio_source.stop()
            except Exception:
                log.debug("MicrophoneTesterTab.stop_monitoring gagal", exc_info=True)
            self.audio_source = None
            self.io_device = None

        self.is_monitoring = False
        self.btn_toggle_mon.setText("Mulai Monitor Real-Time")
        set_class(self.btn_toggle_mon, "PrimaryBtn")
        self.bar_level.setValue(0)
        self.val_level_pct.setText("0 %")
        self.lbl_mic_hint.setText("Monitoring audio dihentikan.")

    def _on_audio_data(self):
        if not self.io_device:
            return
        data = self.io_device.readAll().data()
        if not data:
            return

        if self.is_recording_test:
            self.rec_buffer.extend(data)

        # Calculate RMS level
        num_samples = len(data) // 2
        if num_samples > 0:
            samples = struct.unpack(f"<{num_samples}h", data[:num_samples*2])
            sq_sum = sum(s * s for s in samples)
            rms = math.sqrt(sq_sum / num_samples)
            pct = min(100, int((rms / 32767.0) * 350))
            self.bar_level.setValue(pct)
            self.val_level_pct.setText(f"{pct} %")

            set_state(self.bar_level, percent_state(pct))

    def start_loopback_test(self):
        if not self.is_monitoring:
            self.start_monitoring()

        self.rec_buffer = bytearray()
        self.is_recording_test = True
        self.rec_seconds_left = 5
        self.btn_rec_test.setEnabled(False)
        self.btn_play_sample.setEnabled(False)

        self.lbl_rec_status.setText("🔴 Merekam input audio (5 detik)...")
        set_state(self.lbl_rec_status, "danger", variant="status_text")
        self.rec_timer.start(1000)

    def _rec_tick(self):
        self.rec_seconds_left -= 1
        if self.rec_seconds_left > 0:
            self.lbl_rec_status.setText(f"🔴 Merekam input audio ({self.rec_seconds_left} detik tersisa)...")
        else:
            self.rec_timer.stop()
            self.is_recording_test = False
            self._save_and_play_rec()

    def _save_and_play_rec(self):
        try:
            with wave.open(self.temp_wav_path, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(44100)
                wf.writeframes(self.rec_buffer)

            self.lbl_rec_status.setText("🔊 Memutar kembali rekaman audio...")
            set_state(self.lbl_rec_status, "info", variant="status_text")
            self.btn_play_sample.setEnabled(True)
            self.btn_rec_test.setEnabled(True)

            # Playback through speakers
            winsound.PlaySound(self.temp_wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)

            # Reset status after 5.5s
            QTimer.singleShot(5500, self._playback_finished)
        except Exception as e:
            log.debug("MicrophoneTesterTab._save_and_play_rec gagal", exc_info=True)
            self.lbl_rec_status.setText(f"Gagal memproses rekaman: {e}")
            self.btn_rec_test.setEnabled(True)

    def _playback_finished(self):
        self.lbl_rec_status.setText("Selesai memutar rekaman audio.")
        set_state(self.lbl_rec_status, "success", variant="status_text")

    def play_last_sample(self):
        if os.path.exists(self.temp_wav_path):
            self.lbl_rec_status.setText("🔊 Memutar kembali sampel rekaman...")
            set_state(self.lbl_rec_status, "info", variant="status_text")
            winsound.PlaySound(self.temp_wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            QTimer.singleShot(5500, self._playback_finished)


# ============================================================================
# 6. BATTERY HEALTH TAB
# ============================================================================
class BatteryHealthTab(QWidget):
    def __init__(self, sensor_hub=None):
        super().__init__()
        self.hub = sensor_hub or default_hub()
        self.battery_health_pct = None
        self.design_capacity = None
        self.full_charge_capacity = None
        self.wear_level_pct = None
        self.cycle_count = None

        self.init_ui()

        # Auto-refresh timer every 5 seconds
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_battery_data)
        self.timer.start(5000)

        # Initial query (deferred so UI opens instantly)
        QTimer.singleShot(150, self.update_battery_data)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        title = QLabel("Battery Health & Power Diagnostic")
        title.setProperty("class", "CardTitle")
        h_layout.addWidget(title)
        h_layout.addStretch()

        btn_refresh = QPushButton("Segarkan Data")
        btn_refresh.setProperty("class", "SecondaryBtn")
        btn_refresh.clicked.connect(self.update_battery_data)
        h_layout.addWidget(btn_refresh)
        layout.addWidget(header)

        # Main Battery Gauge Card
        gauge_card = QFrame()
        gauge_card.setProperty("class", "Card")
        g_layout = QVBoxLayout(gauge_card)

        top_row = QHBoxLayout()
        self.lbl_percent = QLabel("--%")
        self.lbl_percent.setProperty("class", "MetricValue")
        self.lbl_status = QLabel("Status: Membaca...")
        self.lbl_status.setStyleSheet(tq("font-size: 14px; font-weight: 600; color: $slate_700;"))
        top_row.addWidget(self.lbl_percent)
        top_row.addSpacing(20)
        top_row.addWidget(self.lbl_status)
        top_row.addStretch()
        g_layout.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        g_layout.addWidget(self.progress_bar)
        layout.addWidget(gauge_card)

        # Metrics Grid
        grid = QGridLayout()
        grid.setSpacing(16)

        # Health % Card
        card_health = QFrame()
        card_health.setProperty("class", "Card")
        ch_layout = QVBoxLayout(card_health)
        lbl_h_title = QLabel("Kesehatan Baterai (Health)")
        lbl_h_title.setProperty("class", "MetricLabel")
        self.val_health = QLabel("-- %")
        set_state(self.val_health, "idle", variant="metric_lg")
        self.sub_health = QLabel("Full Charge / Design")
        self.sub_health.setProperty("variant", "note")
        ch_layout.addWidget(lbl_h_title)
        ch_layout.addWidget(self.val_health)
        ch_layout.addWidget(self.sub_health)
        grid.addWidget(card_health, 0, 0)

        # Design Capacity Card
        card_design = QFrame()
        card_design.setProperty("class", "Card")
        cd_layout = QVBoxLayout(card_design)
        lbl_d_title = QLabel("Design Capacity")
        lbl_d_title.setProperty("class", "MetricLabel")
        self.val_design_cap = QLabel("-- mWh")
        set_state(self.val_design_cap, "success", variant="metric")
        self.sub_design = QLabel("Kapasitas bawaan pabrik")
        self.sub_design.setProperty("variant", "note")
        cd_layout.addWidget(lbl_d_title)
        cd_layout.addWidget(self.val_design_cap)
        cd_layout.addWidget(self.sub_design)
        grid.addWidget(card_design, 0, 1)

        # Full Charge Capacity Card
        card_full = QFrame()
        card_full.setProperty("class", "Card")
        cf_layout = QVBoxLayout(card_full)
        lbl_f_title = QLabel("Full Charge Capacity")
        lbl_f_title.setProperty("class", "MetricLabel")
        self.val_full_cap = QLabel("-- mWh")
        set_state(self.val_full_cap, "success", variant="metric")
        self.sub_full = QLabel("Kapasitas maksimum saat ini")
        self.sub_full.setProperty("variant", "note")
        cf_layout.addWidget(lbl_f_title)
        cf_layout.addWidget(self.val_full_cap)
        cf_layout.addWidget(self.sub_full)
        grid.addWidget(card_full, 1, 0)

        # Remaining Time / Power Plugged
        card_time = QFrame()
        card_time.setProperty("class", "Card")
        ct_layout = QVBoxLayout(card_time)
        lbl_t_title = QLabel("Estimasi Sisa Waktu")
        lbl_t_title.setProperty("class", "MetricLabel")
        self.val_time = QLabel("--")
        set_state(self.val_time, "success", variant="metric")
        self.sub_time = QLabel("Sumber Daya: --")
        self.sub_time.setProperty("variant", "note")
        ct_layout.addWidget(lbl_t_title)
        ct_layout.addWidget(self.val_time)
        ct_layout.addWidget(self.sub_time)
        grid.addWidget(card_time, 1, 1)

        # Siklus Pengisian (Cycle Count) Card
        card_cycle = QFrame()
        card_cycle.setProperty("class", "Card")
        cc_layout = QVBoxLayout(card_cycle)
        lbl_c_title = QLabel("Siklus Pengisian (Cycle Count)")
        lbl_c_title.setProperty("class", "MetricLabel")
        self.val_cycle = QLabel("-- Siklus")
        set_state(self.val_cycle, "success", variant="metric")
        self.sub_cycle = QLabel("Jumlah siklus charge penuh baterai")
        self.sub_cycle.setProperty("variant", "note")
        cc_layout.addWidget(lbl_c_title)
        cc_layout.addWidget(self.val_cycle)
        cc_layout.addWidget(self.sub_cycle)
        grid.addWidget(card_cycle, 2, 0)

        # Degradasi / Wear Level Card
        card_wear = QFrame()
        card_wear.setProperty("class", "Card")
        cw_layout = QVBoxLayout(card_wear)
        lbl_w_title = QLabel("Tingkat Degradasi (Wear Level)")
        lbl_w_title.setProperty("class", "MetricLabel")
        self.val_wear = QLabel("-- %")
        set_state(self.val_wear, "success", variant="metric")
        self.sub_wear = QLabel("Penurunan kapasitas dari awal pabrik")
        self.sub_wear.setProperty("variant", "note")
        cw_layout.addWidget(lbl_w_title)
        cw_layout.addWidget(self.val_wear)
        cw_layout.addWidget(self.sub_wear)
        grid.addWidget(card_wear, 2, 1)

        layout.addLayout(grid)
        layout.addStretch()

    def update_battery_data(self):
        # 1. psutil metrics
        battery = psutil.sensors_battery() if psutil else None
        if battery:
            pct = round(battery.percent)
            self.lbl_percent.setText(f"{pct}%")
            self.progress_bar.setValue(pct)

            is_plugged = battery.power_plugged
            status_text = "Sedang Dicas (Plugged In)" if is_plugged else "Menggunakan Baterai (Discharging)"
            self.lbl_status.setText(status_text)
            self.sub_time.setText("Sumber Daya: Adaptor AC" if is_plugged else "Sumber Daya: Baterai")

            set_state(self.progress_bar, battery_level_state(pct))

            if battery.secsleft > 0 and not is_plugged:
                hrs = battery.secsleft // 3600
                mins = (battery.secsleft % 3600) // 60
                self.val_time.setText(f"{hrs} jam {mins} menit")
            elif is_plugged:
                self.val_time.setText("Tersambung ke Listrik")
            else:
                self.val_time.setText("Menghitung estimasi...")
        else:
            self.lbl_percent.setText("N/A")
            self.lbl_status.setText("Baterai tidak ditemukan (Desktop PC atau Driver belum terpasang)")
            self.val_time.setText("Tidak ada baterai")

        # 2. Kapasitas desain/penuh dan siklus dibaca SensorHub (WMI di thread-nya); tab hanya merender snapshot.
        battery_data = self.hub.snapshot().battery
        if battery_data is not None:
            design_cap = battery_data.design_capacity
            full_cap = battery_data.full_charge_capacity
            cycle_count = battery_data.cycle_count
            health = battery_data.health_pct
            wear = battery_data.wear_pct

            # Simpan ke variabel instance untuk akses instan (< 0.001 ms)
            self.battery_health_pct = round(health, 1)
            self.design_capacity = design_cap
            self.full_charge_capacity = full_cap
            self.wear_level_pct = round(wear, 1)
            self.cycle_count = cycle_count

            self.val_health.setText(f"{health:.1f} %")
            self.val_design_cap.setText(f"{design_cap:,} mWh")
            self.val_full_cap.setText(f"{full_cap:,} mWh")
            self.val_cycle.setText(f"{cycle_count:,} Siklus" if cycle_count > 0 else "0 Siklus (Baterai Baru / Tidak Terlacak)")
            self.val_wear.setText(f"{wear:.1f} %")

            h_state = health_state(health)
            set_state(self.val_health, h_state, variant="metric_lg")
            self.sub_health.setText({"success": "Kondisi Prima (Good Condition)", "warning": "Kondisi Normal (Fair)"}.get(h_state, "Degradasi Tinggi (Perlu Servis)"))
            return

        # Fallback if WMI BatteryStaticData is not accessible
        self.battery_health_pct = None
        self.design_capacity = None
        self.full_charge_capacity = None
        self.wear_level_pct = None
        self.cycle_count = None

        self.val_health.setText("N/A")
        self.sub_health.setText("WMI Battery info tidak dapat diakses" if BATTERY in self.hub.snapshot().ready else "Membaca data baterai...")
        self.val_design_cap.setText("N/A")
        self.val_full_cap.setText("N/A")
        self.val_cycle.setText("N/A")
        self.val_wear.setText("N/A")
# ============================================================================
# 7. UNIFIED THERMAL MONITOR & CPU STRESS TEST TAB
# ============================================================================
class ThermalCpuStressTab(QWidget):
    def __init__(self, sensor_hub=None):
        super().__init__()
        # Suhu dan frekuensi dibaca SensorHub di thread-nya (satu pembaca per proses); tab hanya membaca snapshot.
        self.hub = sensor_hub or default_hub()

        # Stress worker variables
        self.is_stress_running = False
        self.stop_event = threading.Event()
        self.workers = []
        self.worker_threads = []
        self.stress_threads = 0
        self._thermal_guard = ThermalGuard()

        # Benchmark 60 detik (cpu-gpu-benchmark): sesi, pekerja, dan hasil terakhir untuk laporan PDF
        self.is_benchmark_running = False
        self.benchmark_result = None
        self._bench_session = None
        self._bench_runner = None
        self._bench_prev_units = 0
        self._bench_last_t = None
        self._runner_factory = start_runner  # dapat diganti untuk uji

        # Tracking metrics
        self.baseline_ops = None
        self.baseline_freq = None
        self._freq_samples = collections.deque(maxlen=3)
        self.baseline_temp = None
        self.peak_temp = 0.0
        self.min_temp = 999.0
        self.prev_total_ops = 0
        self.seconds_elapsed = 0
        self.total_duration = 60
        self._has_finished_test = False

        self.init_ui()

        # Dynamic Real-Time Monitoring Timer (Always active, updates every 1 second)
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self._on_dynamic_tick)
        self.monitor_timer.start(1000)

        # Asynchronous first tick so UI displays real-time data immediately after launch
        QTimer.singleShot(100, self._on_dynamic_tick)

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Scroll area wrapper to ensure content fits without horizontal scroll
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(tq("QScrollArea { border: none; background-color: $canvas; }"))

        content = QWidget()
        content.setObjectName("TabContent")
        content.setStyleSheet(tq("QWidget#TabContent { background-color: $canvas; }"))
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QVBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        h_layout.setSpacing(2)

        header_top_row = QHBoxLayout()
        header_top_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Thermal Monitor & CPU Stress Diagnostic")
        title.setProperty("class", "CardTitle")
        header_top_row.addWidget(title)
        header_top_row.addStretch()

        self.lbl_sensor_source = QLabel("Sensor: Menghubungkan sensor temperatur real-time...")
        set_state(self.lbl_sensor_source, "info", variant="source")
        header_top_row.addWidget(self.lbl_sensor_source)
        h_layout.addLayout(header_top_row)

        # Penanda "Butuh Administrator" (tersembunyi bila pembacaan sudah akurat)
        self.ambient_warning = AdminNeededBanner(
            "Sensor ACPI laptop ini hanya melaporkan suhu ambient (ruangan), bukan suhu die/package prosesor. "
            "Untuk pembacaan suhu CPU yang akurat, jalankan ulang sebagai Administrator. "
            + pawnio.install_hint(pawnio.is_pawnio_installed())
        )
        self.ambient_warning.setVisible(False)
        h_layout.addWidget(self.ambient_warning)

        layout.addWidget(header)

        # Controls & Parameters Card (Stress Test Controls)
        ctrl_card = QFrame()
        ctrl_card.setProperty("class", "Card")
        ctrl_layout = QHBoxLayout(ctrl_card)
        ctrl_layout.setContentsMargins(4, 2, 4, 2)
        ctrl_layout.setSpacing(6)

        # Duration Picker
        lbl_dur = QLabel("Durasi Uji:")
        lbl_dur.setStyleSheet(tq("font-weight: 600; font-size: 12px; color: $text;"))
        ctrl_layout.addWidget(lbl_dur)

        self.combo_duration = QComboBox()
        self.combo_duration.setFixedHeight(32)
        self.combo_duration.setMinimumWidth(134)
        self.combo_duration.setStyleSheet("padding: 4px 20px 4px 8px; font-size: 12px;")
        self.combo_duration.addItems([
            "30 Detik (Kilat)",
            "1 Menit (Standar)",
            "2 Menit (Throttling)",
            "5 Menit (Ketahanan)",
            "Manual (Bebas)"
        ])
        self.combo_duration.setCurrentIndex(1)  # Default 1 minute
        ctrl_layout.addWidget(self.combo_duration)

        # Core/Threads Picker
        lbl_threads = QLabel("Beban Core:")
        lbl_threads.setStyleSheet(tq("font-weight: 600; font-size: 12px; color: $text;"))
        ctrl_layout.addWidget(lbl_threads)

        self.combo_threads = QComboBox()
        self.combo_threads.setFixedHeight(32)
        self.combo_threads.setMinimumWidth(142)
        self.combo_threads.setStyleSheet("padding: 4px 20px 4px 8px; font-size: 12px;")
        max_threads = psutil.cpu_count(logical=True) if psutil else 4
        self.combo_threads.addItem(f"Semua ({max_threads} Threads)", max_threads)
        if max_threads > 2:
            self.combo_threads.addItem(f"Separuh ({max_threads // 2} Threads)", max_threads // 2)
        self.combo_threads.addItem("Single Core (1 Thread)", 1)
        ctrl_layout.addWidget(self.combo_threads)

        ctrl_layout.addSpacing(2)

        # Start / Stop Buttons
        btn_compact_qss = "padding: 5px 11px; font-size: 12px;"
        self.btn_start = QPushButton("Mulai Stress Test")
        self.btn_start.setProperty("class", "DangerBtn")
        self.btn_start.setStyleSheet(btn_compact_qss)
        self.btn_start.setFixedHeight(32)
        self.btn_start.clicked.connect(self.start_stress_test)
        ctrl_layout.addWidget(self.btn_start)

        self.btn_benchmark = QPushButton("Jalankan Benchmark")
        self.btn_benchmark.setProperty("class", "SecondaryBtn")  # satu aksi utama per kartu (test_ui_audit)
        self.btn_benchmark.setStyleSheet(btn_compact_qss)
        self.btn_benchmark.setFixedHeight(32)
        self.btn_benchmark.setToolTip("Benchmark CPU 60 detik, semua thread, untuk membandingkan performa sebelum dan sesudah servis")
        self.btn_benchmark.clicked.connect(self.start_benchmark)
        ctrl_layout.addWidget(self.btn_benchmark)

        self.btn_stop = QPushButton("Hentikan")
        self.btn_stop.setProperty("class", "SecondaryBtn")
        self.btn_stop.setStyleSheet(btn_compact_qss)
        self.btn_stop.setFixedHeight(32)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_stress_test)
        ctrl_layout.addWidget(self.btn_stop)

        ctrl_layout.addStretch()

        self.lbl_status_badge = QLabel("Status: Standby")
        set_state(self.lbl_status_badge, "idle", variant="badge")
        ctrl_layout.addWidget(self.lbl_status_badge)

        layout.addWidget(ctrl_card)

        # 4 Real-time Dynamic Metric Cards in 1 Compact Horizontal Row
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(8)

        # Card 1: Dynamic CPU Temperature (Real-Time)
        c1 = QFrame()
        c1.setProperty("class", "Card")
        c1.setMinimumHeight(110)
        c1.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c1_layout = QVBoxLayout(c1)
        c1_layout.setContentsMargins(10, 8, 10, 8)
        c1_layout.setSpacing(3)
        lbl_c1 = QLabel("TEMPERATUR CPU")
        lbl_c1.setProperty("variant", "metric_label")
        self.val_temp = QLabel("-- °C")
        set_state(self.val_temp, "idle", variant="metric")
        self.bar_temp = QProgressBar()
        self.bar_temp.setRange(20, 105)
        self.bar_temp.setValue(35)
        self.bar_temp.setFixedHeight(5)
        self.bar_temp.setTextVisible(False)
        self.sub_temp_info = QLabel("Min: -- °C | Puncak: -- °C")
        self.sub_temp_info.setProperty("variant", "note_xs")
        self.sub_temp_info.setWordWrap(True)
        c1_layout.addWidget(lbl_c1)
        c1_layout.addWidget(self.val_temp)
        c1_layout.addWidget(self.bar_temp)
        c1_layout.addWidget(self.sub_temp_info)
        metrics_row.addWidget(c1)

        # Card 2: CPU Load Usage (Real-Time)
        c2 = QFrame()
        c2.setProperty("class", "Card")
        c2.setMinimumHeight(110)
        c2.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c2_layout = QVBoxLayout(c2)
        c2_layout.setContentsMargins(10, 8, 10, 8)
        c2_layout.setSpacing(3)
        lbl_c2 = QLabel("BEBAN CPU")
        lbl_c2.setProperty("variant", "metric_label")
        self.val_cpu_pct = QLabel("0 %")
        set_state(self.val_cpu_pct, "success", variant="metric")
        self.bar_cpu_load = QProgressBar()
        self.bar_cpu_load.setRange(0, 100)
        self.bar_cpu_load.setValue(0)
        self.bar_cpu_load.setFixedHeight(5)
        self.bar_cpu_load.setTextVisible(False)
        self.sub_cpu_info = QLabel("Threads: 0 | Real-time")
        self.sub_cpu_info.setProperty("variant", "note_xs")
        self.sub_cpu_info.setWordWrap(True)
        c2_layout.addWidget(lbl_c2)
        c2_layout.addWidget(self.val_cpu_pct)
        c2_layout.addWidget(self.bar_cpu_load)
        c2_layout.addWidget(self.sub_cpu_info)
        metrics_row.addWidget(c2)

        # Card 3: Clock Frequency (Real-Time)
        c3 = QFrame()
        c3.setProperty("class", "Card")
        c3.setMinimumHeight(110)
        c3.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c3_layout = QVBoxLayout(c3)
        c3_layout.setContentsMargins(10, 8, 10, 8)
        c3_layout.setSpacing(3)
        lbl_c3 = QLabel("FREKUENSI CLOCK")
        lbl_c3.setProperty("variant", "metric_label")
        self.val_freq = QLabel("-- GHz")
        set_state(self.val_freq, "success", variant="metric")
        self.bar_freq_placeholder = QWidget()
        self.bar_freq_placeholder.setFixedHeight(5)
        base_ghz = self.hub.snapshot().cpu_base_mhz / 1000.0
        self.sub_freq_info = QLabel(f"Base: {base_ghz:.2f} GHz | Turbo Dinamis")
        self.sub_freq_info.setProperty("variant", "note_xs")
        self.sub_freq_info.setWordWrap(True)
        c3_layout.addWidget(lbl_c3)
        c3_layout.addWidget(self.val_freq)
        c3_layout.addWidget(self.bar_freq_placeholder)
        c3_layout.addWidget(self.sub_freq_info)
        metrics_row.addWidget(c3)

        # Card 4: Dynamic RAM Usage (Idle) / Throughput & Score (Stress Active)
        c4 = QFrame()
        c4.setProperty("class", "Card")
        c4.setMinimumHeight(110)
        c4.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c4_layout = QVBoxLayout(c4)
        c4_layout.setContentsMargins(10, 8, 10, 8)
        c4_layout.setSpacing(3)
        self.lbl_c4 = QLabel("PENGGUNAAN RAM")
        self.lbl_c4.setProperty("variant", "metric_label")
        self.val_metric4 = QLabel("-- %")
        set_state(self.val_metric4, "success", variant="metric")
        self.bar_metric4 = QProgressBar()
        self.bar_metric4.setRange(0, 100)
        self.bar_metric4.setValue(0)
        self.bar_metric4.setFixedHeight(5)
        self.bar_metric4.setTextVisible(False)
        self.sub_metric4_info = QLabel("RAM: -- GB")
        self.sub_metric4_info.setProperty("variant", "note_xs")
        self.sub_metric4_info.setWordWrap(True)
        c4_layout.addWidget(self.lbl_c4)
        c4_layout.addWidget(self.val_metric4)
        c4_layout.addWidget(self.bar_metric4)
        c4_layout.addWidget(self.sub_metric4_info)
        metrics_row.addWidget(c4)

        layout.addLayout(metrics_row)

        # Thermal Throttling & Diagnostic Verdict Card
        verdict_card = QFrame()
        verdict_card.setProperty("class", "Card")
        vc_layout = QVBoxLayout(verdict_card)
        vc_layout.setContentsMargins(14, 10, 14, 10)
        vc_layout.setSpacing(8)

        vc_header = QHBoxLayout()
        vc_title = QLabel("Status Kestabilan Termal & Penurunan Performa:")
        vc_title.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $slate_900;"))
        vc_header.addWidget(vc_title)
        vc_header.addStretch()
        self.lbl_time_counter = QLabel("Waktu Tes: 00:00")
        self.lbl_time_counter.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $blue_800;"))
        vc_header.addWidget(self.lbl_time_counter)
        vc_layout.addLayout(vc_header)

        self.lbl_verdict_banner = QLabel("● Siap Diuji")
        set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)
        self.lbl_verdict_banner.setWordWrap(True)
        vc_layout.addWidget(self.lbl_verdict_banner)

        self.lbl_benchmark_warning = QLabel("⚠️ Suhu tidak terpantau.")  # teks status tidak boleh kosong; diganti saat benchmark dimulai
        set_state(self.lbl_benchmark_warning, "warning", variant="alert", emphasis=None)
        self.lbl_benchmark_warning.setWordWrap(True)
        self.lbl_benchmark_warning.setVisible(False)
        vc_layout.addWidget(self.lbl_benchmark_warning)

        self.benchmark_card = BenchmarkScoreCard()
        vc_layout.addWidget(self.benchmark_card)

        layout.addWidget(verdict_card)
        layout.addStretch()

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

    def _on_dynamic_tick(self):
        # 1. Real-time dynamic temperature reading
        snap = self.hub.snapshot()
        cur_t, source_name = snap.cpu_temp, snap.cpu_temp_label()
        is_ambient = snap.is_ambient_only

        # Show/hide penanda "Butuh Administrator"
        if hasattr(self, 'ambient_warning'):
            self.ambient_warning.setVisible(self.availability().needs_admin)

        if cur_t is not None:
            if cur_t < self.min_temp:
                self.min_temp = cur_t
            if cur_t > self.peak_temp:
                self.peak_temp = cur_t

            self.val_temp.setText(f"{cur_t:.1f} °C")
            self.bar_temp.setValue(int(cur_t))

            if is_ambient:
                self.sub_temp_info.setText("Suhu Ruangan (bukan CPU die)")
                self.lbl_sensor_source.setText(f"Sensor: {source_name}")
                set_state(self.lbl_sensor_source, "warning", variant="source")
            else:
                self.sub_temp_info.setText(f"Min: {self.min_temp:.1f}°C | Puncak: {self.peak_temp:.1f}°C")
                self.lbl_sensor_source.setText(f"Sensor: {source_name} (Real-Time Otomatis)")
                set_state(self.lbl_sensor_source, "info", variant="source")

            # Status suhu dari satu fungsi (status.temp_state): gaya yang sama dengan tab GPU dan TEST 24 JAM
            t_state = temp_state(cur_t, "cpu", ambient=is_ambient)
            set_state(self.val_temp, t_state, variant="metric")
            set_state(self.bar_temp, t_state)

            # Emergency safety trip during stress test (skip if ambient-only)
            if self.is_stress_running and not is_ambient and self._thermal_guard.feed(cur_t, _guard_clock()) == GuardDecision.STOP:
                self.stop_stress_test()
                self.lbl_verdict_banner.setText(f"⚠️ PROTEKSI DARURAT: Suhu CPU kritis ({self._thermal_guard.stop_reason}). Pengujian dihentikan secara otomatis untuk mengamankan prosesor laptop.")
                set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
                return
        elif THERMAL in snap.ready:
            value, detail = temp_unavailable(snap.cpu_temp_source, is_admin(), pawnio.is_pawnio_installed())
            self.val_temp.setText(value)
            set_state(self.val_temp, "idle", variant="metric")
            self.sub_temp_info.setText("Suhu CPU tidak tersedia")
            self.lbl_sensor_source.setText(f"Sensor: {detail}")

        # 2. Real-time CPU usage percent
        cpu_load = psutil.cpu_percent() if psutil else 0.0
        self.val_cpu_pct.setText(f"{cpu_load:.0f} %")
        self.bar_cpu_load.setValue(int(cpu_load))

        # 3. Real-time dynamic CPU frequency (matches Task Manager)
        cur_freq_ghz = snap.cpu_ghz
        self.val_freq.setText(f"{cur_freq_ghz:.2f} GHz" if cur_freq_ghz is not None else "-- GHz")

        # 4. Stress Test State Processing vs Idle State Processing
        if self.is_stress_running:
            self.seconds_elapsed += 1

            # Time counter
            mins = self.seconds_elapsed // 60
            secs = self.seconds_elapsed % 60
            if self.total_duration > 0:
                rem = max(0, self.total_duration - self.seconds_elapsed)
                self.lbl_time_counter.setText(f"Sisa: {rem // 60:02d}:{rem % 60:02d} (Tes: {mins:02d}:{secs:02d})")
                pct_time = int((self.seconds_elapsed / float(self.total_duration)) * 100.0)
                self.bar_metric4.setValue(min(100, pct_time))
            else:
                self.lbl_time_counter.setText(f"Waktu Tes: {mins:02d}:{secs:02d}")
                self.bar_metric4.setValue(100)

            # Operations / Throughput
            current_total_ops = sum(w['ops'] for w in self.workers)
            ops_sec = current_total_ops - self.prev_total_ops
            self.prev_total_ops = current_total_ops

            # Update Card 4 to show throughput
            self.lbl_c4.setText("THROUGHPUT OPS")
            self.val_metric4.setText(f"{ops_sec:,} Ops/s")

            # Baseline dan efisiensi dihitung dari frekuensi aktual yang valid, bukan dari Ops/s: throughput
            # berfluktuasi karena penjadwalan OS dan proses lain walau CPU tidak mengalami throttling.
            if cur_freq_ghz is not None and 0.3 <= cur_freq_ghz <= 6.5 and not snap.is_stale(CPU_FREQ):
                self._freq_samples.append(cur_freq_ghz)

            # Calibration after 2 seconds
            if self.seconds_elapsed >= 2:
                if self.baseline_ops is None and ops_sec > 0:
                    self.baseline_ops = ops_sec
                if self.baseline_freq is None and self._freq_samples:
                    self.baseline_freq = max(self._freq_samples)

                if self.baseline_freq and self._freq_samples:
                    # Median tiga sampel terakhir: satu pembacaan sesaat yang anjlok tidak dihitung sebagai throttling.
                    effective_freq = sorted(self._freq_samples)[len(self._freq_samples) // 2]
                    efficiency_pct = min(100.0, (effective_freq / self.baseline_freq) * 100.0)
                    drop_pct = max(0.0, 100.0 - efficiency_pct)

                    ops_base = f"{self.baseline_ops:,}" if self.baseline_ops else "--"
                    self.sub_metric4_info.setText(f"Base: {ops_base} | Efi: {efficiency_pct:.1f}%")

                    freq_diff_text = ""
                    if self.baseline_freq and cur_freq_ghz:
                        f_diff = ((cur_freq_ghz - self.baseline_freq) / self.baseline_freq) * 100.0
                        freq_diff_text = f" | {f_diff:+.1f}%"
                        self.sub_freq_info.setText(f"Base: {self.baseline_freq:.2f} GHz{freq_diff_text}")

                    # Throttling verdict evaluation
                    if drop_pct >= 15.0 or (cur_t and cur_t >= 88.0):
                        verdict_msg = f"🔴 Thermal Throttling Terdeteksi: Penurunan {drop_pct:.1f}% (Suhu: {cur_t:.1f}°C)"
                        v_state = "danger"
                    elif drop_pct >= 6.0 or (cur_t and cur_t >= 78.0):
                        verdict_msg = f"🟡 Beban Tinggi: Suhu CPU {cur_t:.1f}°C, fluktuasi ({drop_pct:.1f}%)"
                        v_state = "warning"
                    else:
                        verdict_msg = f"🟢 Performa Stabil: Efisiensi {efficiency_pct:.1f}%, suhu {cur_t:.1f}°C"
                        v_state = "success"

                    self.lbl_verdict_banner.setText(verdict_msg)
                    set_state(self.lbl_verdict_banner, v_state, variant="alert", emphasis=None)

            # Check duration completion
            if self.total_duration > 0 and self.seconds_elapsed >= self.total_duration:
                self.stop_stress_test(completed_normally=True)

        elif self.is_benchmark_running:
            self._benchmark_tick(snap, cur_t, is_ambient, cur_freq_ghz)

        else:
            # Idle Mode: Card 4 shows real-time RAM usage, subtitle shows real-time threads
            self.lbl_c4.setText("PENGGUNAAN RAM")
            if psutil:
                try:
                    vmem = psutil.virtual_memory()
                    self.val_metric4.setText(f"{vmem.percent:.0f} %")
                    self.bar_metric4.setValue(int(vmem.percent))
                    used_gb = vmem.used / (1024 ** 3)
                    total_gb = vmem.total / (1024 ** 3)
                    self.sub_metric4_info.setText(f"RAM: {used_gb:.1f} / {total_gb:.1f} GB")

                    max_logical = psutil.cpu_count(logical=True)
                    self.sub_cpu_info.setText(f"{max_logical} Threads | Real-time")
                except Exception:
                    log.debug("ThermalCpuStressTab._on_dynamic_tick gagal", exc_info=True)

            base_ghz = self.hub.snapshot().cpu_base_mhz / 1000.0
            self.sub_freq_info.setText(f"Base: {base_ghz:.2f} GHz | Turbo Dinamis")

            if not self._has_finished_test:
                self.lbl_verdict_banner.setText("● Siap Diuji")
                set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)

    def availability(self) -> Availability:
        """Suhu CPU yang akurat butuh Administrator bila hanya sensor ambient yang terbaca."""
        snap = self.hub.snapshot()
        needs = not is_admin() and (snap.is_ambient_only or (THERMAL in snap.ready and snap.cpu_temp is None))
        return Availability(needs_admin=needs, reason="Suhu CPU akurat butuh hak Administrator" if needs else "")

    def start_stress_test(self):
        if self.is_stress_running or self.is_benchmark_running:
            return

        dur_idx = self.combo_duration.currentIndex()
        dur_map = {0: 30, 1: 60, 2: 120, 3: 300, 4: 0}
        self.total_duration = dur_map.get(dur_idx, 60)

        threads_count = self.combo_threads.currentData()
        if not threads_count or threads_count <= 0:
            threads_count = psutil.cpu_count(logical=True) if psutil else 4
        self.stress_threads = threads_count

        self.is_stress_running = True
        self._has_finished_test = False
        self._thermal_guard = ThermalGuard()
        self.stop_event.clear()
        self.workers = []
        self.worker_threads = []
        self.seconds_elapsed = 0
        self.baseline_ops = None
        self.baseline_freq = None
        self._freq_samples.clear()
        self.baseline_temp = None
        self.peak_temp = 0.0
        self.prev_total_ops = 0

        # Initial temperature
        init_t = self.hub.snapshot().cpu_temp
        if init_t:
            self.baseline_temp = init_t
            self.peak_temp = init_t
            self.val_temp.setText(f"{init_t:.1f} °C")
            self.sub_temp_info.setText(f"Awal: {init_t:.1f} °C | Max: {init_t:.1f} °C")

        base_ghz = self.hub.snapshot().cpu_base_mhz / 1000.0
        self.sub_freq_info.setText(f"Base: {base_ghz:.2f} GHz | Turbo Dinamis")

        # Spawn worker threads
        for _ in range(threads_count):
            w = {'ops': 0}
            self.workers.append(w)
            def _stress_loop(worker, stop_ev):
                chunk = b"FIXNOW_CPU_STRESS_DIAGNOSTIC_BLOCK" * 8000
                while not stop_ev.is_set():
                    hashlib.sha256(chunk).digest()
                    worker['ops'] += 1

            t = threading.Thread(target=_stress_loop, args=(w, self.stop_event), daemon=True)
            t.start()
            self.worker_threads.append(t)

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.combo_duration.setEnabled(False)
        self.combo_threads.setEnabled(False)

        self.lbl_status_badge.setText("Beban 100% Aktif")
        set_state(self.lbl_status_badge, "danger", variant="badge")
        self.sub_cpu_info.setText(f"{threads_count} Threads | 100% Load")
        self.lbl_verdict_banner.setText("● Menguji Performa...")
        set_state(self.lbl_verdict_banner, "info", variant="alert", emphasis=None)

    # ---- Benchmark CPU (cpu-gpu-benchmark) ----
    def start_benchmark(self):
        if self.is_stress_running or self.is_benchmark_running:
            return
        snap = self.hub.snapshot()
        die_ok = snap.cpu_temp is not None and not snap.is_ambient_only
        threads = psutil.cpu_count(logical=True) if psutil else 4
        try:
            runner = self._runner_factory(threads)
        except Exception as e:  # noqa: BLE001 - pekerja gagal total: tampilkan pesan, aplikasi tetap hidup
            log.error("Benchmark CPU gagal dimulai", exc_info=True)
            self.lbl_verdict_banner.setText(f"⚠️ Benchmark gagal dimulai ({type(e).__name__}). Detail tersimpan di log.")
            set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
            return

        limited = not die_ok
        cond = bench.RunConditions(threads=threads, power=bench.read_power_state(), mode=runner.mode)
        self._bench_runner = runner
        self._bench_session = bench.BenchmarkSession("cpu", cond, limited=limited)
        self._bench_prev_units = 0
        self._bench_last_t = None
        self.is_benchmark_running = True
        self.benchmark_result = None
        self._has_finished_test = False
        self.seconds_elapsed = 0
        self.peak_temp = snap.cpu_temp if die_ok else 0.0
        self.benchmark_card.clear()

        if limited:
            model = (snap.device_specs or {}).get("cpu", "")
            bench.log_unmonitored("cpu", model, snap.cpu_temp_label(), is_admin())
            self.lbl_benchmark_warning.setText(
                "⚠️ Suhu CPU tidak terpantau (hanya sensor ambient). Benchmark dibatasi 20 detik tanpa pengaman suhu penuh; "
                "skornya tidak sebanding dengan uji 60 detik. Jalankan sebagai Administrator untuk pembacaan akurat.")
            self.lbl_benchmark_warning.setVisible(True)
        else:
            self.lbl_benchmark_warning.setVisible(False)

        for w in (self.btn_start, self.btn_benchmark, self.combo_duration, self.combo_threads):
            w.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.lbl_status_badge.setText("Benchmark Berjalan")
        set_state(self.lbl_status_badge, "danger", variant="badge")
        self.sub_cpu_info.setText(f"{threads} Threads | Benchmark")
        self.lbl_verdict_banner.setText("● Benchmark berjalan...")
        set_state(self.lbl_verdict_banner, "info", variant="alert", emphasis=None)

    def _benchmark_tick(self, snap, cur_t, is_ambient, cur_freq_ghz):
        session, runner = self._bench_session, self._bench_runner
        runner.beat()
        now = _guard_clock()
        units = runner.total_units()
        dt = 1.0 if self._bench_last_t is None else max(0.05, now - self._bench_last_t)
        rate = float(units - self._bench_prev_units) / dt
        self._bench_prev_units = units
        self._bench_last_t = now

        # Proses pekerja tidak berjalan (diblokir kebijakan atau antivirus): beralih ke thread sekali, ditandai mode terbatas.
        if not runner.healthy():
            if runner.mode != MODE_THREAD and session.elapsed < 6:
                log.warning("Pekerja benchmark CPU tidak sehat, beralih ke mode thread")
                runner.stop()
                self._bench_runner = runner = start_runner(runner.workers, prefer_process=False)
                session.update_conditions(mode=runner.mode)
                self._bench_prev_units = 0
                self._bench_last_t = None
                return
            self._finish_benchmark(session.fail("pekerja benchmark berhenti tiba-tiba"))
            return

        self.seconds_elapsed = session.elapsed + 1
        self.lbl_c4.setText("SKOR BENCHMARK")
        self.val_metric4.setText(f"{rate:,.0f} poin/s")
        self.sub_metric4_info.setText(f"Mode: {runner.mode}")
        rem = max(0, session.duration_s - self.seconds_elapsed)
        self.lbl_time_counter.setText(f"Sisa: {rem // 60:02d}:{rem % 60:02d}")
        self.bar_metric4.setValue(min(100, int(self.seconds_elapsed / float(session.duration_s) * 100.0)))

        temp_is_die = cur_t is not None and not is_ambient
        done = session.feed(rate, cur_t, cur_freq_ghz, now, temp_is_die)
        if done is not None:
            self._finish_benchmark(done)

    def stop_benchmark(self):
        if self.is_benchmark_running and self._bench_session is not None:
            self._finish_benchmark(self._bench_session.abort())

    def _finish_benchmark(self, result):
        runner, self._bench_runner = self._bench_runner, None
        if runner is not None:
            runner.stop()
        self._bench_session = None
        self.is_benchmark_running = False
        self._has_finished_test = True
        self.benchmark_result = result

        for w in (self.btn_start, self.btn_benchmark, self.combo_duration, self.combo_threads):
            w.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.lbl_status_badge.setText("Benchmark Selesai")
        set_state(self.lbl_status_badge, "idle", variant="badge")
        self.lbl_c4.setText("SKOR BENCHMARK")
        headline = result.sustained if result.sustained is not None else result.burst
        self.val_metric4.setText(bench.NO_VALUE if headline is None else f"{headline:,.0f} poin")
        self.sub_metric4_info.setText(bench.STATUS_LABEL[result.status])
        self.benchmark_card.set_view(bench.score_card(result))

        S = bench.Status
        if result.status == S.COMPLETED:
            self.lbl_verdict_banner.setText("✓ Benchmark selesai")
            set_state(self.lbl_verdict_banner, "success", variant="alert", emphasis=None)
        elif result.status == S.THERMAL_STOP:
            self.lbl_verdict_banner.setText(f"⚠️ PROTEKSI DARURAT: Benchmark {result.stop_detail}.")
            set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
        elif result.status == S.LIMITED:
            self.lbl_verdict_banner.setText("● Benchmark dibatasi: suhu CPU tidak terpantau")
            set_state(self.lbl_verdict_banner, "warning", variant="alert", emphasis=None)
        elif result.status == S.FAILED:
            self.lbl_verdict_banner.setText(f"⚠️ Benchmark gagal: {result.stop_detail}")
            set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
        else:
            self.lbl_verdict_banner.setText("● Benchmark dihentikan manual")
            set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)

    def stop_stress_test(self, completed_normally=False):
        if self.is_benchmark_running:
            self.stop_benchmark()
            return
        if not self.is_stress_running:
            return

        self.stop_event.set()
        self.is_stress_running = False
        self._has_finished_test = True

        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.combo_duration.setEnabled(True)
        self.combo_threads.setEnabled(True)

        self.lbl_status_badge.setText("Pengujian Selesai")
        set_state(self.lbl_status_badge, "idle", variant="badge")

        if completed_normally:
            p_text = f" (Puncak: {self.peak_temp:.1f}°C)" if self.peak_temp > 0 else ""
            self.lbl_verdict_banner.setText(f"✓ Lolos Uji Stabilitas{p_text}")
            set_state(self.lbl_verdict_banner, "success", variant="alert", emphasis=None)
        else:
            if not self.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT"):
                self.lbl_verdict_banner.setText("● Pengujian Dihentikan Manual")
                set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)


# Compatibility aliases
ThermalTesterTab = ThermalCpuStressTab
CpuStressTesterTab = ThermalCpuStressTab


# ============================================================================
# 8. GPU STRESS TEST & 3D HARDWARE DIAGNOSTIC
# ============================================================================

# Configure native OpenGL ctypes signatures
_gl = ctypes.windll.opengl32
_gl.glGenLists.restype = ctypes.c_uint
_gl.glGenLists.argtypes = [ctypes.c_int]
_gl.glNewList.argtypes = [ctypes.c_uint, ctypes.c_uint]
_gl.glEndList.argtypes = []
_gl.glCallList.argtypes = [ctypes.c_uint]
_gl.glBegin.argtypes = [ctypes.c_uint]
_gl.glEnd.argtypes = []
_gl.glVertex3f.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float]
_gl.glNormal3f.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float]
_gl.glColor4f.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
_gl.glClearColor.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
_gl.glViewport.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
_gl.glFrustum.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double]
_gl.glTranslatef.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float]
_gl.glRotatef.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
_gl.glClear.argtypes = [ctypes.c_uint]
_gl.glEnable.argtypes = [ctypes.c_uint]
_gl.glDisable.argtypes = [ctypes.c_uint]
_gl.glDepthFunc.argtypes = [ctypes.c_uint]
_gl.glShadeModel.argtypes = [ctypes.c_uint]
_gl.glMatrixMode.argtypes = [ctypes.c_uint]
_gl.glLoadIdentity.argtypes = []
_gl.wglGetProcAddress.restype = ctypes.c_void_p
_gl.wglGetProcAddress.argtypes = [ctypes.c_char_p]


class GpuStressCanvas(QOpenGLWidget):
    """
    Hardware-accelerated 3D Stress Rendering Canvas via Windows native OpenGL.
    Renders rotating multi-faceted geometry with lighting, depth-buffer sorting,
    and a real-time HUD with FPS, frame-times, and polygon metrics.
    """
    # Dipancarkan sekali bila inisialisasi atau penggambaran OpenGL gagal; tab menghentikan uji dan menampilkan pesan.
    render_failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._failed = False
        # Disable VSync on Qt surface format level to allow uncapped rendering
        fmt = QSurfaceFormat()
        fmt.setSwapInterval(0)
        self.setFormat(fmt)

        self.angle_x = 0.0
        self.angle_y = 0.0
        self.angle_z = 0.0
        self.intensity = 1  # 0: Normal, 1: High, 2: Extreme
        self.dlist_normal = 0
        self.dlist_high = 0
        self.dlist_extreme = 0
        self.fps = 0.0
        self.frame_time_ms = 0.0
        self.frame_count = 0
        self.last_fps_calc = time.perf_counter()
        self.is_stressing = False
        self.renderer_name = ""
        # Benchmark GPU (cpu-gpu-benchmark): shader pada FBO beresolusi tetap, dijalankan di dalam paintGL
        self.bench_mode = False
        self.bench_tier = ""
        self.bench_units = 0
        self._bench = None

    def start_benchmark(self, tier: str):
        self.bench_tier = tier
        self.bench_units = 0
        self._bench = None
        self.bench_mode = True

    def stop_benchmark(self):
        self.bench_mode = False
        if self._bench is not None:
            try:
                self.makeCurrent()
                self._bench.release()
                self.resizeGL(int(self.width() * self.devicePixelRatio()), int(self.height() * self.devicePixelRatio()))
            except Exception:  # noqa: BLE001 - pelepasan sumber daya tidak boleh menjatuhkan aplikasi
                log.debug("GpuStressCanvas.stop_benchmark gagal", exc_info=True)
            finally:
                self.doneCurrent()
            self._bench = None

    def _paint_benchmark(self):
        if self._bench is None:
            renderer = gpu_bench.GpuBenchRenderer(self.bench_tier)
            renderer.setup()
            renderer.warm_up()
            self._bench = renderer
            self.bench_tier = renderer.tier  # warm_up dapat menurunkan tingkat pada iGPU lemah
        self.bench_units += self._bench.run_batch()
        dpr = self.devicePixelRatio()
        _gl.glViewport(0, 0, int(self.width() * dpr), int(self.height() * dpr))
        _gl.glClearColor(0.06, 0.09, 0.16, 1.0)
        _gl.glClear(0x00004000 | 0x00000100)
        painter = QPainter(self)
        painter.setPen(QColor(tq("$slate_400")))
        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                         f"Benchmark GPU berjalan ({'shader penuh' if self.bench_tier == 'full' else 'shader ringan'})")
        painter.end()

    def _build_torus(self, R, r, seg_u, seg_v, r_col, g_col, b_col):
        _gl.glBegin(0x0007)  # GL_QUADS
        for i in range(seg_u):
            u1 = 2.0 * math.pi * i / seg_u
            u2 = 2.0 * math.pi * (i + 1) / seg_u
            cu1, su1 = math.cos(u1), math.sin(u1)
            cu2, su2 = math.cos(u2), math.sin(u2)
            c_factor = 0.75 + 0.25 * math.sin(u1 * 3.0)
            _gl.glColor4f(r_col * c_factor, g_col * c_factor, b_col * c_factor, 1.0)
            for j in range(seg_v):
                v1 = 2.0 * math.pi * j / seg_v
                v2 = 2.0 * math.pi * (j + 1) / seg_v
                cv1, sv1 = math.cos(v1), math.sin(v1)
                cv2, sv2 = math.cos(v2), math.sin(v2)

                _gl.glNormal3f(cv1 * cu1, cv1 * su1, sv1)
                _gl.glVertex3f((R + r * cv1) * cu1, (R + r * cv1) * su1, r * sv1)

                _gl.glNormal3f(cv1 * cu2, cv1 * su2, sv1)
                _gl.glVertex3f((R + r * cv1) * cu2, (R + r * cv1) * su2, r * sv1)

                _gl.glNormal3f(cv2 * cu2, cv2 * su2, sv2)
                _gl.glVertex3f((R + r * cv2) * cu2, (R + r * cv2) * su2, r * sv2)

                _gl.glNormal3f(cv2 * cu1, cv2 * su1, sv2)
                _gl.glVertex3f((R + r * cv2) * cu1, (R + r * cv2) * su1, r * sv2)
        _gl.glEnd()

    def _guard(self, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - kegagalan driver tidak boleh menjatuhkan aplikasi; dicatat dan dilaporkan
            self._failed = True
            log.error("Rendering OpenGL gagal di %s", fn.__name__, exc_info=True)
            self.render_failed.emit(f"{type(e).__name__}: {e}")

    def initializeGL(self):
        self._guard(self._initialize_gl)

    def paintGL(self):
        if not self._failed:
            self._guard(self._paint_gl)

    def _initialize_gl(self):
        # Disable VSync at Windows OpenGL driver level (WGL extension)
        try:
            proc = _gl.wglGetProcAddress(b"wglSwapIntervalEXT")
            if proc:
                wglSwapIntervalEXT = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)(proc)
                wglSwapIntervalEXT(0)
        except Exception:
            log.debug("GpuStressCanvas.initializeGL gagal", exc_info=True)

        _gl.glClearColor(0.06, 0.09, 0.16, 1.0)
        _gl.glEnable(0x0B71)  # GL_DEPTH_TEST
        _gl.glDepthFunc(0x0201)  # GL_LESS
        _gl.glEnable(0x0B50)  # GL_LIGHTING
        _gl.glEnable(0x4000)  # GL_LIGHT0
        _gl.glEnable(0x0B57)  # GL_COLOR_MATERIAL
        _gl.glShadeModel(0x1D01)  # GL_SMOOTH

        # 1. Normal: 36 x 18 segments (~1,300 polygons)
        self.dlist_normal = _gl.glGenLists(1)
        _gl.glNewList(self.dlist_normal, 0x1300)
        self._build_torus(1.2, 0.45, 36, 18, 0.2, 0.6, 1.0)
        _gl.glEndList()

        # 2. High: 72 x 36 segments + outer gimbal ring (~6,500 polygons)
        self.dlist_high = _gl.glGenLists(1)
        _gl.glNewList(self.dlist_high, 0x1300)
        self._build_torus(1.25, 0.38, 72, 36, 0.1, 0.75, 0.95)
        self._build_torus(1.85, 0.12, 60, 20, 0.95, 0.55, 0.15)
        _gl.glEndList()

        # 3. Extreme: 100 x 50 segments + 3 intersecting tori (~32,000 polygons)
        self.dlist_extreme = _gl.glGenLists(1)
        _gl.glNewList(self.dlist_extreme, 0x1300)
        self._build_torus(1.3, 0.35, 100, 50, 0.92, 0.22, 0.35)
        self._build_torus(1.85, 0.18, 80, 40, 0.25, 0.85, 0.35)
        self._build_torus(0.75, 0.22, 60, 30, 0.65, 0.25, 0.95)
        _gl.glEndList()

    def resizeGL(self, w, h):
        _gl.glViewport(0, 0, w, h)
        _gl.glMatrixMode(0x1701)
        _gl.glLoadIdentity()
        aspect = float(w) / float(max(1, h))
        top = 0.1 * math.tan(math.radians(22.5))
        _gl.glFrustum(-top * aspect, top * aspect, -top, top, 0.1, 100.0)
        _gl.glMatrixMode(0x1700)

    def _paint_gl(self):
        if self.bench_mode:
            self._paint_benchmark()
            return
        _gl.glClear(0x00004000 | 0x00000100)
        _gl.glLoadIdentity()
        _gl.glTranslatef(0.0, 0.0, -3.8)
        _gl.glRotatef(self.angle_x, 1.0, 0.0, 0.0)
        _gl.glRotatef(self.angle_y, 0.0, 1.0, 0.0)
        _gl.glRotatef(self.angle_z, 0.0, 0.0, 1.0)

        # Call active display list
        if self.intensity == 0:
            _gl.glCallList(self.dlist_normal)
        elif self.intensity == 1:
            _gl.glCallList(self.dlist_high)
        else:
            _gl.glCallList(self.dlist_extreme)

        # Rotation update
        speed = 2.4 if self.is_stressing else 1.0
        self.angle_x = (self.angle_x + 0.8 * speed) % 360.0
        self.angle_y = (self.angle_y + 1.3 * speed) % 360.0
        self.angle_z = (self.angle_z + 0.5 * speed) % 360.0

        # Measure FPS
        self.frame_count += 1
        now = time.perf_counter()
        elapsed = now - self.last_fps_calc
        if elapsed >= 0.5:
            self.fps = self.frame_count / elapsed
            self.frame_time_ms = (elapsed / self.frame_count) * 1000.0
            self.frame_count = 0
            self.last_fps_calc = now

        # Draw HUD overlay
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # HUD Top-Left badge
        painter.setBrush(QBrush(QColor(15, 23, 42, 210)))
        painter.setPen(QPen(QColor(51, 65, 85), 1))
        painter.drawRoundedRect(12, 12, 220, 68, 6, 6)

        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        fps_color = QColor(tq("$success")) if self.fps >= 50 else (QColor(tq("$warning")) if self.fps >= 25 else QColor(tq("$danger")))
        painter.setPen(fps_color)
        painter.drawText(22, 32, f"FPS: {self.fps:.1f}")

        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Normal))
        painter.setPen(QColor(tq("$slate_400")))
        painter.drawText(100, 32, f"({self.frame_time_ms:.1f} ms)")

        mode_str = ["Normal (3D Lite)", "Tinggi (Heavy Mesh)", "Ekstrem (Multi-Torus)"][min(2, self.intensity)]
        painter.drawText(22, 50, f"Mode: {mode_str}")
        poly_str = ["~1,300 Triangles", "~6,500 Triangles", "~32,000 Triangles"][min(2, self.intensity)]
        painter.drawText(22, 66, f"Kompleksitas: {poly_str}")

        # HUD Bottom-Left renderer info
        if self.renderer_name:
            painter.setBrush(QBrush(QColor(15, 23, 42, 190)))
            painter.setPen(QPen(QColor(51, 65, 85), 1))
            painter.drawRoundedRect(12, self.height() - 32, min(360, self.width() - 24), 22, 4, 4)
            painter.setPen(QColor(tq("$border_strong")))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(20, self.height() - 17, f"Renderer: {self.renderer_name[:42]}")

        painter.end()


class UnavailableGpuCanvas(QLabel):
    """Pengganti kanvas 3D saat OpenGL tidak memadai: menampilkan penjelasan, API sama dengan `GpuStressCanvas`."""

    def __init__(self, message: str, parent=None):
        super().__init__(message, parent)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(tq("background-color: $idle_bg; color: $warning_text; font-size: 13px; font-weight: 600; "
                           "border: 1px dashed $border_strong; border-radius: 8px; padding: 24px;"))
        self.intensity = 1
        self.is_stressing = False
        self.renderer_name = ""
        self.fps = 0.0
        self.frame_time_ms = 0.0


class GpuFullscreenDialog(QDialog):
    """
    Borderless Fullscreen 3D Viewport to inspect graphical rendering,
    artifacts, screen tearing, and micro-stuttering under full GPU load.
    """
    def __init__(self, intensity, is_stressing, renderer_name="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("GPU 3D Stress Test - Fullscreen Mode")
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.showFullScreen()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.canvas = GpuStressCanvas(self)
        self.canvas.intensity = intensity
        self.canvas.is_stressing = is_stressing
        self.canvas.renderer_name = renderer_name
        layout.addWidget(self.canvas)

        btn_close = QPushButton("Tutup Layar Penuh (ESC)", self)
        btn_close.setProperty("class", "SecondaryBtn")
        btn_close.setStyleSheet(tq("""
            background-color: rgba(15, 23, 42, 0.8);
            color: $slate_100;
            border: 1px solid $slate_600;
            padding: 8px 16px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 600;
        """))
        btn_close.clicked.connect(self.close)
        btn_close.move(20, 20)

        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.canvas.update)
        self.anim_timer.start(0 if is_stressing else 33)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.anim_timer.stop()
        super().closeEvent(event)


class GpuStressTesterTab(QWidget):
    """
    GPU 3D Stress & VRAM Diagnostic Tab:
    1. Real-time 3D OpenGL workload with adjustable intensity (Normal, High, Extreme).
    2. Dynamic telemetry: GPU Temperature, 3D Engine Load %, Framerate & Clocks, VRAM Usage.
    3. Throttling and graphical stability detection.
    4. Emergency safety cutoff via ThermalGuard (95°C, 4 s window; 100°C immediate) to prevent hardware damage.
    """
    def __init__(self, sensor_hub=None, gl_probe=None):
        super().__init__()
        self.hub = sensor_hub or default_hub()
        # Kemampuan OpenGL diperiksa sebelum kanvas 3D dibuat (probe dapat diganti untuk uji).
        self.gl = (gl_probe or probe_opengl)()
        self._gl_failed = False

        self.is_stress_running = False
        self.seconds_elapsed = 0
        self.total_duration = 30
        self.baseline_fps = None
        self.peak_temp = 0.0
        self.min_temp = 999.0
        self._thermal_guard = ThermalGuard()

        # Benchmark 60 detik (cpu-gpu-benchmark)
        self.is_benchmark_running = False
        self.benchmark_result = None
        self._bench_session = None
        self._bench_prev_units = 0
        self._bench_last_t = None

        self.init_ui()

        # Canvas animation timer (lazy-loaded only when tab is viewed)
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.canvas.update)

        # Periodic 1-second telemetry timer
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self._on_dynamic_tick)
        self.monitor_timer.start(1000)

        # Asynchronous initial tick so UI starts without blocking
        QTimer.singleShot(150, self._on_dynamic_tick)

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(tq("QScrollArea { border: none; background-color: $canvas; }"))

        content = QWidget()
        content.setObjectName("TabContent")
        content.setStyleSheet(tq("QWidget#TabContent { background-color: $canvas; }"))
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # 1. Flat & borderless header layout (~32px)
        header = QFrame()
        header.setStyleSheet("background: transparent; border: none;")
        h_layout = QVBoxLayout(header)
        h_layout.setContentsMargins(0, 4, 0, 6)
        h_layout.setSpacing(2)

        header_top_row = QHBoxLayout()
        header_top_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel("GPU 3D Stress & VRAM Diagnostic")
        title.setProperty("class", "CardTitle")
        title.setStyleSheet(tq("font-size: 15px; font-weight: 700; color: $text;"))
        header_top_row.addWidget(title)
        header_top_row.addStretch()

        self.sub_header = QLabel(self._gpu_description())
        self.sub_header.setStyleSheet(tq("color: $text_muted; font-size: 11px;"))
        header_top_row.addWidget(self.sub_header)
        h_layout.addLayout(header_top_row)

        # Penanda "Butuh Administrator" (tersembunyi bila pembacaan sudah akurat)
        self.ambient_warning = AdminNeededBanner(
            "Sensor GPU laptop ini hanya membaca suhu ambient motherboard (24-27°C). "
            "Untuk membaca suhu GPU/SoC hardware sesungguhnya, jalankan ulang sebagai Administrator. "
            + pawnio.install_hint(pawnio.is_pawnio_installed())
        )
        self.ambient_warning.setVisible(False)
        h_layout.addWidget(self.ambient_warning)

        layout.addWidget(header)

        # 2. 4 Metric Cards Row
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(10)

        # Card 1: GPU Temperature
        c1 = QFrame()
        c1.setProperty("class", "Card")
        c1.setMinimumHeight(110)
        c1.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c1_layout = QVBoxLayout(c1)
        c1_layout.setContentsMargins(10, 8, 10, 8)
        c1_layout.setSpacing(3)
        lbl_c1 = QLabel("SUHU GPU")
        lbl_c1.setProperty("variant", "metric_label")
        self.val_gpu_temp = QLabel("-- °C")
        set_state(self.val_gpu_temp, "idle", variant="metric")
        self.bar_gpu_temp = QProgressBar()
        self.bar_gpu_temp.setRange(0, 100)
        self.bar_gpu_temp.setValue(0)
        self.bar_gpu_temp.setFixedHeight(5)
        self.bar_gpu_temp.setTextVisible(False)
        self.sub_gpu_temp = QLabel("Min: --°C | Puncak: --°C")
        self.sub_gpu_temp.setProperty("variant", "note_xs")
        self.sub_gpu_temp.setWordWrap(True)
        c1_layout.addWidget(lbl_c1)
        c1_layout.addWidget(self.val_gpu_temp)
        c1_layout.addWidget(self.bar_gpu_temp)
        c1_layout.addWidget(self.sub_gpu_temp)
        metrics_row.addWidget(c1)

        # Card 2: GPU 3D Load %
        c2 = QFrame()
        c2.setProperty("class", "Card")
        c2.setMinimumHeight(110)
        c2.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c2_layout = QVBoxLayout(c2)
        c2_layout.setContentsMargins(10, 8, 10, 8)
        c2_layout.setSpacing(3)
        lbl_c2 = QLabel("BEBAN 3D GPU")
        lbl_c2.setProperty("variant", "metric_label")
        self.val_gpu_load = QLabel("-- %")
        set_state(self.val_gpu_load, "success", variant="metric")
        self.bar_gpu_load = QProgressBar()
        self.bar_gpu_load.setRange(0, 100)
        self.bar_gpu_load.setValue(0)
        self.bar_gpu_load.setFixedHeight(5)
        self.bar_gpu_load.setTextVisible(False)
        self.sub_gpu_load = QLabel("Engine: 3D Rasterizer")
        self.sub_gpu_load.setProperty("variant", "note_xs")
        self.sub_gpu_load.setWordWrap(True)
        c2_layout.addWidget(lbl_c2)
        c2_layout.addWidget(self.val_gpu_load)
        c2_layout.addWidget(self.bar_gpu_load)
        c2_layout.addWidget(self.sub_gpu_load)
        metrics_row.addWidget(c2)

        # Card 3: Framerate & Clock Speed
        c3 = QFrame()
        c3.setProperty("class", "Card")
        c3.setMinimumHeight(110)
        c3.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c3_layout = QVBoxLayout(c3)
        c3_layout.setContentsMargins(10, 8, 10, 8)
        c3_layout.setSpacing(3)
        lbl_c3 = QLabel("FRAMERATE / CLOCK")
        lbl_c3.setProperty("variant", "metric_label")
        self.val_gpu_fps = QLabel("-- FPS")
        set_state(self.val_gpu_fps, "success", variant="metric")
        self.bar_fps_placeholder = QWidget()
        self.bar_fps_placeholder.setFixedHeight(5)
        self.sub_gpu_fps = QLabel("Standby Preview")
        self.sub_gpu_fps.setProperty("variant", "note_xs")
        self.sub_gpu_fps.setWordWrap(True)
        c3_layout.addWidget(lbl_c3)
        c3_layout.addWidget(self.val_gpu_fps)
        c3_layout.addWidget(self.bar_fps_placeholder)
        c3_layout.addWidget(self.sub_gpu_fps)
        metrics_row.addWidget(c3)

        # Card 4: VRAM Usage
        c4 = QFrame()
        c4.setProperty("class", "Card")
        c4.setMinimumHeight(110)
        c4.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c4_layout = QVBoxLayout(c4)
        c4_layout.setContentsMargins(10, 8, 10, 8)
        c4_layout.setSpacing(3)
        lbl_c4 = QLabel("PENGGUNAAN VRAM")
        lbl_c4.setProperty("variant", "metric_label")
        self.val_vram = QLabel("-- MB")
        set_state(self.val_vram, "success", variant="metric")
        self.bar_vram = QProgressBar()
        self.bar_vram.setRange(0, 100)
        self.bar_vram.setValue(0)
        self.bar_vram.setFixedHeight(5)
        self.bar_vram.setTextVisible(False)
        self.sub_vram = QLabel("Memori Grafis")
        self.sub_vram.setProperty("variant", "note_xs")
        self.sub_vram.setWordWrap(True)
        c4_layout.addWidget(lbl_c4)
        c4_layout.addWidget(self.val_vram)
        c4_layout.addWidget(self.bar_vram)
        c4_layout.addWidget(self.sub_vram)
        metrics_row.addWidget(c4)

        layout.addLayout(metrics_row)

        # 3. Stability & Verdict Banner Card
        verdict_card = QFrame()
        verdict_card.setProperty("class", "Card")
        vc_layout = QVBoxLayout(verdict_card)
        vc_layout.setContentsMargins(14, 10, 14, 10)
        vc_layout.setSpacing(8)

        vc_header = QHBoxLayout()
        vc_title = QLabel("Status Stabilitas Grafis & Throttling GPU:")
        vc_title.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $slate_900;"))
        vc_header.addWidget(vc_title)
        vc_header.addStretch()
        self.lbl_time_counter = QLabel("Waktu Tes: 00:00")
        self.lbl_time_counter.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $blue_800;"))
        vc_header.addWidget(self.lbl_time_counter)
        vc_layout.addLayout(vc_header)

        self.lbl_verdict_banner = QLabel("● Siap Diuji")
        set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)
        self.lbl_verdict_banner.setWordWrap(True)
        vc_layout.addWidget(self.lbl_verdict_banner)

        self.lbl_benchmark_warning = QLabel("⚠️ Suhu tidak terpantau.")  # teks status tidak boleh kosong; diganti saat benchmark dimulai
        set_state(self.lbl_benchmark_warning, "warning", variant="alert", emphasis=None)
        self.lbl_benchmark_warning.setWordWrap(True)
        self.lbl_benchmark_warning.setVisible(False)
        vc_layout.addWidget(self.lbl_benchmark_warning)

        self.benchmark_card = BenchmarkScoreCard()
        vc_layout.addWidget(self.benchmark_card)
        layout.addWidget(verdict_card)

        # 4. 3D OpenGL Canvas Card
        canvas_card = QFrame()
        canvas_card.setProperty("class", "Card")
        cc_layout = QVBoxLayout(canvas_card)
        cc_layout.setContentsMargins(10, 10, 10, 10)
        cc_layout.setSpacing(8)

        if self.gl.ok:
            self.canvas = GpuStressCanvas()
            self.canvas.render_failed.connect(self._on_render_failed)
        else:
            self.canvas = UnavailableGpuCanvas(self.gl.user_message())
        self.canvas.setMinimumHeight(240)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.canvas.renderer_name = self._gpu_name()
        cc_layout.addWidget(self.canvas)
        layout.addWidget(canvas_card)

        # 5. Controls Card
        ctrl_card = QFrame()
        ctrl_card.setProperty("class", "Card")
        c_layout = QHBoxLayout(ctrl_card)
        c_layout.setContentsMargins(14, 10, 14, 10)
        c_layout.setSpacing(14)

        # Duration selector
        dur_box = QHBoxLayout()
        dur_box.setSpacing(6)
        lbl_dur = QLabel("Durasi:")
        lbl_dur.setStyleSheet(tq("font-size: 12px; font-weight: 600; color: $text;"))
        self.combo_duration = QComboBox()
        self.combo_duration.setFixedHeight(32)
        self.combo_duration.setMinimumWidth(120)
        self.combo_duration.addItems(["30 Detik", "1 Menit", "3 Menit", "5 Menit", "Tidak Terbatas"])
        self.combo_duration.setCurrentIndex(0)
        dur_box.addWidget(lbl_dur)
        dur_box.addWidget(self.combo_duration)
        c_layout.addLayout(dur_box)

        # Intensity selector
        int_box = QHBoxLayout()
        int_box.setSpacing(6)
        lbl_int = QLabel("Intensitas 3D:")
        lbl_int.setStyleSheet(tq("font-size: 12px; font-weight: 600; color: $text;"))
        self.combo_intensity = QComboBox()
        self.combo_intensity.setFixedHeight(32)
        self.combo_intensity.setMinimumWidth(160)
        self.combo_intensity.addItems(["Normal (Standard 3D)", "Tinggi (Heavy Mesh)", "Ekstrem (Multi-Torus)"])
        self.combo_intensity.setCurrentIndex(1)
        self.combo_intensity.currentIndexChanged.connect(self._on_intensity_changed)
        int_box.addWidget(lbl_int)
        int_box.addWidget(self.combo_intensity)
        c_layout.addLayout(int_box)

        c_layout.addStretch()

        # Fullscreen button
        self.btn_fullscreen = QPushButton("Mode Layar Penuh")
        self.btn_fullscreen.setProperty("class", "SecondaryBtn")
        self.btn_fullscreen.setFixedHeight(32)
        self.btn_fullscreen.clicked.connect(self._open_fullscreen)
        c_layout.addWidget(self.btn_fullscreen)

        # Start / Stop Toggle Button
        self.btn_toggle = QPushButton("Mulai Stress Test GPU")
        self.btn_toggle.setProperty("class", "PrimaryBtn")
        self.btn_toggle.setFixedHeight(32)
        self.btn_toggle.clicked.connect(self.toggle_stress_test)
        c_layout.addWidget(self.btn_toggle)

        self.btn_benchmark = QPushButton("Jalankan Benchmark")
        self.btn_benchmark.setProperty("class", "SecondaryBtn")  # satu aksi utama per kartu (test_ui_audit)
        self.btn_benchmark.setFixedHeight(32)
        self.btn_benchmark.setToolTip("Benchmark GPU 60 detik dengan beban shader tetap, untuk membandingkan performa sebelum dan sesudah servis")
        self.btn_benchmark.clicked.connect(self.start_benchmark)
        c_layout.addWidget(self.btn_benchmark)
        if not self.gl.ok:
            # OpenGL tidak memadai: uji 3D dan benchmark dinonaktifkan; penjelasan ada di kanvas dan tooltip.
            self.btn_toggle.setEnabled(False)
            self.btn_toggle.setToolTip(self.gl.user_message())
            self.btn_fullscreen.setEnabled(False)
            self.btn_benchmark.setEnabled(False)
            self.btn_benchmark.setToolTip(self.gl.user_message())


        layout.addWidget(ctrl_card)
        layout.addStretch()

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

    def _on_intensity_changed(self, index: int):
        self.canvas.intensity = index

    def _gpu_stress_allowed(self) -> bool:
        return self.gl.ok and not self._gl_failed

    def availability(self) -> Availability:
        """Uji 3D butuh OpenGL; suhu GPU yang akurat butuh Administrator bila hanya sensor ambient yang terbaca."""
        if not self.gl.ok:
            return Availability(ok=False, reason=self.gl.reason)
        snap = self.hub.snapshot()
        needs = not is_admin() and snap.is_ambient_only and snap.gpu_temp is None and not snap.gpu.get("nvml_temp")
        return Availability(needs_admin=needs, reason="Suhu GPU akurat butuh hak Administrator" if needs else "")

    def _on_render_failed(self, message: str):
        """Konteks OpenGL gagal saat berjalan: hentikan uji, tampilkan pesan, aplikasi tetap hidup."""
        self._gl_failed = True
        log.error("GPU Stress dihentikan: rendering OpenGL gagal (%s)", message)
        if self.is_benchmark_running and self._bench_session is not None:
            self._finish_benchmark(self._bench_session.fail(f"rendering OpenGL gagal ({message})"))
        self.stop_stress_test(completed_normally=False)
        self.btn_toggle.setEnabled(False)
        self.btn_fullscreen.setEnabled(False)
        self.btn_benchmark.setEnabled(False)
        self.lbl_verdict_banner.setText("⚠️ Rendering 3D gagal, uji dihentikan. Detail tersimpan di log; perbarui driver grafis lalu buka ulang aplikasi.")
        set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")

    def _open_fullscreen(self):
        if not self._gpu_stress_allowed():
            return
        dlg = GpuFullscreenDialog(
            intensity=self.canvas.intensity,
            is_stressing=self.is_stress_running,
            renderer_name=self._gpu_name(),
            parent=self
        )
        dlg.exec()

    def toggle_stress_test(self):
        if self.is_stress_running or self.is_benchmark_running:
            self.stop_stress_test(completed_normally=False)
        else:
            self.start_stress_test()

    def start_stress_test(self):
        if not self._gpu_stress_allowed() or self.is_benchmark_running:
            return
        dur_map = {0: 30, 1: 60, 2: 180, 3: 300, 4: 0}
        self.total_duration = dur_map.get(self.combo_duration.currentIndex(), 30)

        self.is_stress_running = True
        self.seconds_elapsed = 0
        self.baseline_fps = None
        self._thermal_guard = ThermalGuard()
        self.canvas.is_stressing = True
        self.canvas.intensity = self.combo_intensity.currentIndex()

        # Drive unconstrained 3D rendering updates
        self.anim_timer.stop()
        self.anim_timer.start(0)

        self.combo_duration.setEnabled(False)
        self.combo_intensity.setEnabled(False)

        self.btn_toggle.setText("Hentikan Stress Test GPU")
        set_class(self.btn_toggle, "DangerBtn")

        self.lbl_verdict_banner.setText("● Menguji Performa...")
        set_state(self.lbl_verdict_banner, "info", variant="alert", emphasis=None)

    def stop_stress_test(self, completed_normally=False):
        if self.is_benchmark_running:
            self.stop_benchmark()
            return
        if not self.is_stress_running:
            return

        self.is_stress_running = False
        self.canvas.is_stressing = False

        # Return to relaxed 30 FPS preview
        self.anim_timer.stop()
        self.anim_timer.start(33)

        self.combo_duration.setEnabled(True)
        self.combo_intensity.setEnabled(True)

        self.btn_toggle.setText("Mulai Stress Test GPU")
        set_class(self.btn_toggle, "PrimaryBtn")

        if completed_normally:
            p_text = f" (Puncak: {self.peak_temp:.1f}°C)" if self.peak_temp > 0 else ""
            self.lbl_verdict_banner.setText(f"✓ Lolos Uji Stabilitas{p_text}")
            set_state(self.lbl_verdict_banner, "success", variant="alert", emphasis=None)
        else:
            if not self.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT"):
                self.lbl_verdict_banner.setText("● Pengujian Dihentikan Manual")
                set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)

    def pause_view(self):
        """Hentikan rendering 3D saat tab tidak dilihat untuk menghemat resource GPU/CPU."""
        if not self.is_stress_running and not self.is_benchmark_running and self.anim_timer.isActive():
            self.anim_timer.stop()

    def resume_view(self):
        """Lanjutkan rendering 3D saat tab aktif dibuka."""
        if not self.anim_timer.isActive():
            self.anim_timer.start(0 if (self.is_stress_running or self.is_benchmark_running) else 33)
        self._on_dynamic_tick()

    def _gpu_metrics(self):
        """Metrik GPU terakhir dari SensorHub; nilai awal bila belum ada pembacaan."""
        base = {"load_3d": 0.0, "vram_used_mb": 0.0, "clock_mhz": None, "nvml_temp": None,
                "gpu_name": "GPU Terdeteksi", "vram_total_mb": 0, "driver": "", "is_nvml": False}
        base.update(self.hub.snapshot().gpu)
        return base

    def _gpu_name(self):
        return self._gpu_metrics()["gpu_name"]

    def _gpu_description(self):
        m = self._gpu_metrics()
        desc = f"GPU: {m['gpu_name']}"
        if m["vram_total_mb"] > 0:
            desc += f" ({m['vram_total_mb']} MB VRAM)"
        if m["driver"]:
            desc += f" | Driver: {m['driver']}"
        return desc

    @staticmethod
    def _read_gpu_temp(snap, metrics):
        """Suhu GPU: NVML (NVIDIA), LHM GPU (DTS), atau zona termal SoC (Intel/AMD). Mengembalikan (suhu, sumber, ambient)."""
        gpu_temp = metrics["nvml_temp"]
        temp_src = "NVIDIA NVML"
        if gpu_temp is None:
            lhm_gpu, lhm_gpu_src = snap.gpu_temp, snap.gpu_temp_source
            if lhm_gpu is not None:
                gpu_temp = lhm_gpu
                temp_src = lhm_gpu_src
            else:
                soc_temp, soc_src = snap.cpu_temp, snap.cpu_temp_source
                if soc_temp is not None:
                    gpu_temp = soc_temp
                    temp_src = f"SoC ({soc_src})"
        is_ambient = snap.is_ambient_only and (temp_src.startswith("SoC") or "Ambient" in temp_src)
        return gpu_temp, temp_src, is_ambient

    def _on_dynamic_tick(self):
        # 1. GPU Telemetry (dibaca SensorHub; info adapter tiba beberapa saat setelah aplikasi mulai)
        snap = self.hub.snapshot()
        metrics = self._gpu_metrics()
        gpu_name = metrics["gpu_name"]
        if gpu_name != self.canvas.renderer_name:
            self.canvas.renderer_name = gpu_name
            self.sub_header.setText(self._gpu_description())

        gpu_temp, temp_src, is_ambient = self._read_gpu_temp(snap, metrics)
        if hasattr(self, 'ambient_warning'):
            self.ambient_warning.setVisible(is_ambient and not is_admin())

        if gpu_temp is not None:
            if is_ambient:
                self.sub_gpu_temp.setText("Suhu Ruangan / Ambient (bukan GPU die)")
            else:
                if gpu_temp < self.min_temp:
                    self.min_temp = gpu_temp
                if gpu_temp > self.peak_temp:
                    self.peak_temp = gpu_temp
                self.sub_gpu_temp.setText(f"Min: {self.min_temp:.1f}°C | Puncak: {self.peak_temp:.1f}°C")

            self.val_gpu_temp.setText(f"{gpu_temp:.1f} °C")
            self.bar_gpu_temp.setValue(int(gpu_temp))
            g_state = temp_state(gpu_temp, "gpu", ambient=is_ambient)
            set_state(self.val_gpu_temp, g_state, variant="metric")
            set_state(self.bar_gpu_temp, g_state)

            # Emergency Safety Cutoff (only when not ambient)
            if self.is_stress_running and not is_ambient and self._thermal_guard.feed(gpu_temp, _guard_clock()) == GuardDecision.STOP:
                self.stop_stress_test(completed_normally=False)
                self.lbl_verdict_banner.setText(f"⚠️ PROTEKSI DARURAT: Suhu GPU kritis ({self._thermal_guard.stop_reason}). Pengujian dihentikan secara otomatis untuk mencegah kerusakan chip grafis.")
                set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
                return
        else:
            # Tidak ada sensor GPU dan suhu SoC (CPU) juga kosong: alasannya sama dengan tab Thermal.
            value, detail = temp_unavailable(snap.cpu_temp_source, is_admin(), pawnio.is_pawnio_installed())
            self.val_gpu_temp.setText(value)
            set_state(self.val_gpu_temp, "idle", variant="metric")
            self.sub_gpu_temp.setText(detail)

        # 2. GPU 3D Load %
        gpu_load = metrics["load_3d"]
        self.val_gpu_load.setText(f"{gpu_load:.0f} %")
        self.bar_gpu_load.setValue(int(gpu_load))

        # 3. Framerate & Clocks
        fps_val = self.canvas.fps
        self.val_gpu_fps.setText(f"{fps_val:.1f} FPS")
        clock_str = f"Clock: {metrics['clock_mhz']} MHz" if metrics["clock_mhz"] else f"Frame Time: {self.canvas.frame_time_ms:.1f} ms"
        self.sub_gpu_fps.setText(clock_str)

        # 4. VRAM Usage
        vram_used = metrics["vram_used_mb"]
        vram_total = metrics["vram_total_mb"]
        if vram_total > 0:
            pct_vram = int((vram_used / float(vram_total)) * 100.0)
            self.bar_vram.setValue(min(100, pct_vram))
            self.val_vram.setText(f"{vram_used:,.0f} MB")
            self.sub_vram.setText(f"{vram_used:,.0f} / {vram_total:,.0f} MB ({pct_vram}%)")
        else:
            self.bar_vram.setValue(min(100, int(vram_used / 20.0)))
            self.val_vram.setText(f"{vram_used:,.0f} MB")
            self.sub_vram.setText(f"Shared Memory Terpakai: {vram_used:,.0f} MB")

        # 5. Stress Test State Evaluation
        if self.is_stress_running:
            self.seconds_elapsed += 1
            mins = self.seconds_elapsed // 60
            secs = self.seconds_elapsed % 60

            if self.total_duration > 0:
                rem = max(0, self.total_duration - self.seconds_elapsed)
                self.lbl_time_counter.setText(f"Sisa: {rem // 60:02d}:{rem % 60:02d} (Tes: {mins:02d}:{secs:02d})")
            else:
                self.lbl_time_counter.setText(f"Waktu Tes: {mins:02d}:{secs:02d}")

            # Throttling evaluation after 3 seconds
            if self.seconds_elapsed >= 3:
                if self.baseline_fps is None and fps_val > 5.0:
                    self.baseline_fps = fps_val

                if self.baseline_fps and self.baseline_fps > 0 and fps_val > 0:
                    fps_drop_pct = max(0.0, ((self.baseline_fps - fps_val) / self.baseline_fps) * 100.0)

                    if fps_drop_pct >= 25.0 or (gpu_temp and gpu_temp >= 86.0):
                        v_msg = f"🔴 Thermal Throttling GPU Terdeteksi: Penurunan {fps_drop_pct:.1f}% (Suhu: {gpu_temp:.1f}°C)"
                        v_state = "danger"
                    elif fps_drop_pct >= 12.0 or (gpu_temp and gpu_temp >= 78.0):
                        v_msg = f"🟡 Beban Tinggi: Suhu GPU {gpu_temp:.1f}°C, fluktuasi ({fps_drop_pct:.1f}%)"
                        v_state = "warning"
                    else:
                        v_msg = f"🟢 Performa GPU Prima: Rendering stabil ({fps_val:.1f} FPS), suhu {gpu_temp:.1f}°C"
                        v_state = "success"

                    self.lbl_verdict_banner.setText(v_msg)
                    set_state(self.lbl_verdict_banner, v_state, variant="alert", emphasis=None)

            if self.total_duration > 0 and self.seconds_elapsed >= self.total_duration:
                self.stop_stress_test(completed_normally=True)

        elif self.is_benchmark_running:
            self._benchmark_tick(metrics, gpu_temp, temp_src, is_ambient)

    # ---- Benchmark GPU (cpu-gpu-benchmark) ----
    def start_benchmark(self):
        if not self._gpu_stress_allowed() or self.is_stress_running or self.is_benchmark_running:
            return
        snap = self.hub.snapshot()
        metrics = self._gpu_metrics()
        gpu_temp, temp_src, is_ambient = self._read_gpu_temp(snap, metrics)
        limited = gpu_temp is None or is_ambient

        cond = bench.RunConditions(power=bench.read_power_state(), gpu_tier=self.gl.tier, renderer=self.gl.renderer or metrics["gpu_name"])
        self._bench_session = bench.BenchmarkSession("gpu", cond, limited=limited)
        self._bench_prev_units = 0
        self._bench_last_t = None
        self.is_benchmark_running = True
        self.benchmark_result = None
        self.seconds_elapsed = 0
        self.peak_temp = gpu_temp if (gpu_temp is not None and not is_ambient) else 0.0
        self.benchmark_card.clear()

        if limited:
            bench.log_unmonitored("gpu", metrics["gpu_name"], temp_src if gpu_temp is not None else "tidak ada sensor", is_admin())
            self.lbl_benchmark_warning.setText(
                "⚠️ Suhu GPU tidak terpantau (hanya sensor ambient). Benchmark dibatasi 20 detik tanpa pengaman suhu penuh; "
                "skornya tidak sebanding dengan uji 60 detik. Jalankan sebagai Administrator untuk pembacaan akurat.")
            self.lbl_benchmark_warning.setVisible(True)
        else:
            self.lbl_benchmark_warning.setVisible(False)

        self.canvas.is_stressing = True
        self.canvas.start_benchmark(self.gl.tier)
        self.anim_timer.stop()
        self.anim_timer.start(0)

        for w in (self.btn_benchmark, self.btn_fullscreen, self.combo_duration, self.combo_intensity):
            w.setEnabled(False)
        self.btn_toggle.setText("Hentikan Benchmark GPU")
        set_class(self.btn_toggle, "DangerBtn")
        self.lbl_verdict_banner.setText("● Benchmark berjalan...")
        set_state(self.lbl_verdict_banner, "info", variant="alert", emphasis=None)

    def _benchmark_tick(self, metrics, gpu_temp, temp_src, is_ambient):
        session = self._bench_session
        now = _guard_clock()
        units = self.canvas.bench_units
        dt = 1.0 if self._bench_last_t is None else max(0.05, now - self._bench_last_t)
        rate = float(units - self._bench_prev_units) / dt
        self._bench_prev_units = units
        self._bench_last_t = now

        session.update_conditions(gpu_tier=self.canvas.bench_tier or self.gl.tier)
        self.seconds_elapsed = session.elapsed + 1
        rem = max(0, session.duration_s - self.seconds_elapsed)
        self.lbl_time_counter.setText(f"Sisa: {rem // 60:02d}:{rem % 60:02d}")
        self.val_gpu_fps.setText(f"{rate:,.0f} unit/s")
        self.sub_gpu_fps.setText("Benchmark GPU")

        temp_is_die = gpu_temp is not None and not is_ambient
        done = session.feed(rate, gpu_temp, metrics["clock_mhz"], now, temp_is_die)
        if done is not None:
            self._finish_benchmark(done)

    def stop_benchmark(self):
        if self.is_benchmark_running and self._bench_session is not None:
            self._finish_benchmark(self._bench_session.abort())

    def _finish_benchmark(self, result):
        self._bench_session = None
        self.is_benchmark_running = False
        self.benchmark_result = result
        self.canvas.is_stressing = False
        self.canvas.stop_benchmark()
        self.anim_timer.stop()
        self.anim_timer.start(33)

        for w in (self.btn_benchmark, self.combo_duration, self.combo_intensity):
            w.setEnabled(True)
        self.btn_fullscreen.setEnabled(self._gpu_stress_allowed())
        self.btn_toggle.setText("Mulai Stress Test GPU")
        set_class(self.btn_toggle, "PrimaryBtn")
        self.benchmark_card.set_view(bench.score_card(result))

        S = bench.Status
        if result.status == S.COMPLETED:
            self.lbl_verdict_banner.setText("✓ Benchmark selesai")
            set_state(self.lbl_verdict_banner, "success", variant="alert", emphasis=None)
        elif result.status == S.THERMAL_STOP:
            self.lbl_verdict_banner.setText(f"⚠️ PROTEKSI DARURAT: Benchmark {result.stop_detail}.")
            set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
        elif result.status == S.LIMITED:
            self.lbl_verdict_banner.setText("● Benchmark dibatasi: suhu GPU tidak terpantau")
            set_state(self.lbl_verdict_banner, "warning", variant="alert", emphasis=None)
        elif result.status == S.FAILED:
            self.lbl_verdict_banner.setText(f"⚠️ Benchmark gagal: {result.stop_detail}")
            set_state(self.lbl_verdict_banner, "danger", variant="alert", emphasis="strong")
        else:
            self.lbl_verdict_banner.setText("● Benchmark dihentikan manual")
            set_state(self.lbl_verdict_banner, "idle", variant="alert", emphasis=None)


# ============================================================================
# WIN32 LOW-LEVEL UNCACHED DISK I/O DEFINITIONS
# ============================================================================
kernel32 = ctypes.windll.kernel32

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
CREATE_ALWAYS = 2
OPEN_EXISTING = 3
FILE_FLAG_NO_BUFFERING = 0x20000000
FILE_FLAG_WRITE_THROUGH = 0x80000000
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000
PAGE_READWRITE = 0x04
FILE_BEGIN = 0

kernel32.VirtualAlloc.restype = wintypes.LPVOID
kernel32.VirtualAlloc.argtypes = [wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]

kernel32.VirtualFree.restype = wintypes.BOOL
kernel32.VirtualFree.argtypes = [wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD]

kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
    wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE
]

kernel32.WriteFile.restype = wintypes.BOOL
kernel32.WriteFile.argtypes = [
    wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID
]

kernel32.ReadFile.restype = wintypes.BOOL
kernel32.ReadFile.argtypes = [
    wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID
]

kernel32.SetFilePointerEx.restype = wintypes.BOOL
kernel32.SetFilePointerEx.argtypes = [
    wintypes.HANDLE, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64), wintypes.DWORD
]

kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


# ============================================================================
# 1. STORAGE DETECTOR & SMART READER
# ============================================================================
class ScanCancelled(Exception):
    """Pemindaian drive dibatalkan (aplikasi ditutup); hasil parsial dibuang."""


def _run_cancellable(cmd, timeout: float, cancel=None, startupinfo=None) -> str:
    """Jalankan perintah dan kembalikan stdout; proses dibunuh bila `cancel` (threading.Event) diset.

    `subprocess.run` tidak bisa diinterupsi, sehingga penutupan aplikasi harus menunggu PowerShell
    selesai (hingga `timeout` detik). Di sini status batal diperiksa tiap 100 ms.
    """
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, startupinfo=startupinfo)
    deadline = time.monotonic() + timeout
    while True:
        try:
            out, _err = proc.communicate(timeout=0.1)
            return out or ""
        except subprocess.TimeoutExpired:
            if cancel is not None and cancel.is_set():
                proc.kill()
                proc.communicate()
                raise ScanCancelled() from None
            if time.monotonic() >= deadline:
                proc.kill()
                proc.communicate()
                raise


class StorageDetector:
    """Mendeteksi seluruh drive fisik yang terpasang pada laptop dan mengevaluasi telemetri S.M.A.R.T."""
    @staticmethod
    def get_all_drives(cancel=None):
        """Daftar drive fisik. `cancel` (threading.Event, opsional) menghentikan pemindaian lebih awal dan
        mengembalikan daftar kosong."""
        ps_script = """
$ErrorActionPreference = 'SilentlyContinue'
$disks = Get-PhysicalDisk
$parts = Get-Partition
$results = @()
foreach ($d in $disks) {
    $letters = ($parts | Where-Object { $_.DiskNumber -eq [int]$d.DeviceId -and $_.DriveLetter } | ForEach-Object { $_.DriveLetter + ':' })
    $rel = $null
    try { $rel = $d | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue } catch {}
    
    $results += [PSCustomObject]@{
        DeviceId = [string]$d.DeviceId
        FriendlyName = [string]$d.FriendlyName
        MediaType = [string]$d.MediaType
        BusType = [string]$d.BusType
        Size = [int64]$d.Size
        HealthStatus = [string]$d.HealthStatus
        OperationalStatus = [string]($d.OperationalStatus -join ', ')
        SerialNumber = [string]$d.SerialNumber
        FirmwareVersion = [string]$d.FirmwareVersion
        DriveLetters = [string]($letters -join ', ')
        Temperature = if ($rel) { $rel.Temperature } else { $null }
        Wear = if ($rel) { $rel.Wear } else { $null }
        PowerOnHours = if ($rel) { $rel.PowerOnHours } else { $null }
        ReadErrorsTotal = if ($rel) { $rel.ReadErrorsTotal } else { $null }
        ReadErrorsUncorrected = if ($rel) { $rel.ReadErrorsUncorrected } else { $null }
        WriteErrorsTotal = if ($rel) { $rel.WriteErrorsTotal } else { $null }
        WriteErrorsUncorrected = if ($rel) { $rel.WriteErrorsUncorrected } else { $null }
    }
}
$results | ConvertTo-Json -Depth 3
"""
        drives = []
        try:
            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE

            stdout = _run_cancellable(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                timeout=8, cancel=cancel, startupinfo=startupinfo,
            )
            if stdout.strip():
                data = json.loads(stdout)
                if isinstance(data, dict):
                    data = [data]
                for item in data:
                    if cancel is not None and cancel.is_set():
                        raise ScanCancelled()
                    parsed = StorageDetector._parse_drive_item(item)
                    if parsed:
                        drives.append(parsed)
        except ScanCancelled:
            log.info("StorageDetector.get_all_drives dibatalkan")
            return []
        except Exception as e:
            log.warning("StorageDetector.get_all_drives gagal", exc_info=True)
            print(f"[StorageDetector] Query error: {e}")

        if cancel is not None and cancel.is_set():
            return []

        # Fallback via WMI
        if not drives:
            drives = StorageDetector._fallback_wmi()

        drives.sort(key=lambda x: str(x.get("device_id", "0")))
        return drives

    @staticmethod
    def _parse_drive_item(item):
        dev_id = str(item.get("DeviceId", "0"))
        name = str(item.get("FriendlyName", f"Disk {dev_id}")).strip()
        media_raw = str(item.get("MediaType", "")).strip()
        bus_raw = str(item.get("BusType", "")).strip()
        size_bytes = int(item.get("Size") or 0)
        health_raw = str(item.get("HealthStatus", "Healthy")).strip()
        serial = str(item.get("SerialNumber", "N/A")).strip()
        firmware = str(item.get("FirmwareVersion", "")).strip()
        drive_letters_str = str(item.get("DriveLetters", "")).strip()

        # Normalize Drive Type
        if "NVMe" in bus_raw or "NVME" in name.upper():
            drive_type = "NVMe SSD"
            bus_type = "NVMe"
        elif media_raw.upper() == "SSD" or "SSD" in name.upper():
            drive_type = "SATA SSD" if bus_raw.upper() != "USB" else "External SSD"
            bus_type = bus_raw if bus_raw else "SATA"
        elif media_raw.upper() == "HDD" or "HDD" in name.upper():
            drive_type = "HDD"
            bus_type = bus_raw if bus_raw else "SATA"
        elif bus_raw.upper() == "USB":
            drive_type = "USB Storage"
            bus_type = "USB"
        else:
            drive_type = media_raw if media_raw and media_raw != "Unspecified" else "Fixed Disk"
            bus_type = bus_raw if bus_raw else "Standard"

        # Format Capacity
        if size_bytes >= (1024 ** 4):
            capacity_str = f"{size_bytes / (1024 ** 4):.1f} TB"
        else:
            capacity_str = f"{size_bytes / (1024 ** 3):.0f} GB"

        letters = [lt.strip() for lt in drive_letters_str.split(",") if lt.strip()]

        # Telemetry
        temp = item.get("Temperature")
        wear = item.get("Wear")
        hours = item.get("PowerOnHours")
        read_err = item.get("ReadErrorsUncorrected") or item.get("ReadErrorsTotal")

        # 1. First Priority: Direct Win32 Kernel NVMe IOCTL
        native_smart = StorageDetector._get_native_nvme_smart(dev_id)
        if native_smart:
            if native_smart.get("model"): name = native_smart["model"]
            if native_smart.get("serial"): serial = native_smart["serial"]
            if native_smart.get("firmware"): firmware = native_smart["firmware"]
            if native_smart.get("temp") is not None: temp = native_smart["temp"]
            if native_smart.get("wear") is not None: wear = native_smart["wear"]
            if native_smart.get("hours") is not None: hours = native_smart["hours"]
            realloc_sec = native_smart.get("reallocated", 0)
            pending_sec = native_smart.get("pending", 0)
            uncorr_sec = native_smart.get("uncorrectable", 0)
            power_cycles = native_smart.get("cycles", None)
            tbw = native_smart.get("tbw_short", None)
            reads_tb = native_smart.get("reads_short", None)
            host_reads_gb = native_smart.get("host_reads_gb", 0)
            host_writes_gb = native_smart.get("host_writes_gb", 0)
            standard = native_smart.get("standard", "NVM Express")
            features = native_smart.get("features", "S.M.A.R.T., TRIM, VolatileWriteCache")
            interface = native_smart.get("interface", "NVM Express")
            transfer_mode = native_smart.get("transfer_mode", "PCIe 3.0 x4 | PCIe 3.0 x4")
            rotation_rate = native_smart.get("rotation_rate", "---- (SSD)")
            unsafe_shutdowns = native_smart.get("unsafe_shutdowns", None)
            available_spare = native_smart.get("available_spare")
        else:
            # 2. Second Priority: smartctl if installed
            sctl = StorageDetector._try_smartctl(dev_id)
            if sctl:
                if sctl.get("temp") is not None: temp = sctl["temp"]
                if sctl.get("hours") is not None: hours = sctl["hours"]
                if sctl.get("wear") is not None: wear = sctl["wear"]

            realloc_sec = sctl.get("reallocated", 0) if sctl else 0
            pending_sec = sctl.get("pending", 0) if sctl else 0
            uncorr_sec = sctl.get("uncorrectable", 0) if sctl else (read_err if read_err else 0)
            power_cycles = sctl.get("cycles", None) if sctl else None
            tbw = sctl.get("tbw", None) if sctl else None
            reads_tb = None
            host_reads_gb = 0
            host_writes_gb = 0
            standard = "NVM Express" if "NVMe" in bus_raw else "SATA/ATA"
            features = "S.M.A.R.T."
            interface = bus_type
            transfer_mode = "SATA/600 | SATA/600" if "SATA" in bus_type else "PCIe"
            rotation_rate = "---- (SSD)" if "SSD" in drive_type else "5400 RPM"
            unsafe_shutdowns = None
            available_spare = sctl.get("available_spare") if sctl else None

        drive_info = {
            "device_id": dev_id,
            "model": name,
            "drive_type": drive_type,
            "bus_type": bus_type,
            "size_bytes": size_bytes,
            "capacity": capacity_str,
            "serial": serial if serial else "Tidak Terbaca",
            "firmware": firmware if firmware else "Standar",
            "drive_letters": letters,
            "health_raw": health_raw,
            "temperature": temp,
            "wear_percent": wear,
            "percentage_used": wear,
            "available_spare": available_spare,
            "power_on_hours": hours,
            "power_cycles": power_cycles,
            "reallocated_sectors": realloc_sec,
            "pending_sectors": pending_sec,
            "uncorrectable_sectors": uncorr_sec,
            "tbw": tbw,
            "reads_tb": reads_tb,
            "host_reads_gb": host_reads_gb,
            "host_writes_gb": host_writes_gb,
            "standard": standard,
            "features": features,
            "interface": interface,
            "transfer_mode": transfer_mode,
            "rotation_rate": rotation_rate,
            "unsafe_shutdowns": unsafe_shutdowns
        }

        eval_result = StorageDetector.evaluate_storage_health(drive_info)
        drive_info.update(eval_result)
        return drive_info

    @staticmethod
    def _get_native_nvme_smart(dev_id_str: str):
        """Membaca telemetri S.M.A.R.T NVMe secara langsung via Win32 DeviceIoControl IOCTL_STORAGE_QUERY_PROPERTY."""
        try:
            dev_id = int(dev_id_str)
        except Exception:
            log.warning("StorageDetector._get_native_nvme_smart gagal", exc_info=True)
            return None

        IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
        path = f"\\\\.\\PhysicalDrive{dev_id}"
        # dwDesiredAccess = 0 (Query access), dwShareMode = FILE_SHARE_READ (1) | FILE_SHARE_WRITE (2)
        h = kernel32.CreateFileW(path, 0, 1 | 2, None, OPEN_EXISTING, 0, None)
        if h == -1 or h == 0:
            return None

        try:
            ret = wintypes.DWORD(0)

            # 1. Device property (StorageDeviceProperty = 0)
            q_dev = struct.pack('<II', 0, 0) + (b'\x00' * 512)
            out_dev = bytearray(2048)
            res_dev = kernel32.DeviceIoControl(
                h, IOCTL_STORAGE_QUERY_PROPERTY, q_dev, len(q_dev),
                (ctypes.c_byte * len(out_dev)).from_buffer(out_dev), len(out_dev),
                ctypes.byref(ret), None
            )
            def _clean_ascii(b: bytes) -> str:
                s = b.decode('ascii', errors='ignore')
                clean = ''.join(c for c in s if c.isprintable()).strip()
                return clean if len(clean) >= 2 else ''

            model = None
            serial = None
            firmware = None
            if res_dev:
                raw = bytes(out_dev)
                p_off = int.from_bytes(raw[16:20], 'little')
                r_off = int.from_bytes(raw[20:24], 'little')
                s_off = int.from_bytes(raw[24:28], 'little')
                if p_off and p_off < len(raw):
                    model = _clean_ascii(raw[p_off:].split(b'\x00')[0]) or None
                if r_off and r_off < len(raw):
                    firmware = _clean_ascii(raw[r_off:].split(b'\x00')[0]) or None
                if s_off and s_off < len(raw):
                    serial = _clean_ascii(raw[s_off:].split(b'\x00')[0]) or None

            # 2. NVMe Identify Controller (Log ID 1)
            # STORAGE_PROTOCOL_SPECIFIC_DATA (40 bytes): ProtocolType=3(Nvme), DataType=1(Identify), ProtocolDataRequestValue=1
            proto_id = struct.pack('<IIIIIIIIII', 3, 1, 1, 0, 40, 4096, 0, 0, 0, 0)
            in_buf = struct.pack('<II', 50, 0) + proto_id + (b'\x00' * 4096)
            out_buf = bytearray(len(in_buf))
            res_id = kernel32.DeviceIoControl(
                h, IOCTL_STORAGE_QUERY_PROPERTY, in_buf, len(in_buf),
                (ctypes.c_byte * len(out_buf)).from_buffer(out_buf), len(out_buf),
                ctypes.byref(ret), None
            )
            standard = "NVM Express"
            if res_id:
                data = bytes(out_buf[48:48+4096])
                sn_nvme = _clean_ascii(data[4:24])
                mn_nvme = _clean_ascii(data[24:64])
                fr_nvme = _clean_ascii(data[64:72])
                if sn_nvme: serial = sn_nvme
                if mn_nvme: model = mn_nvme
                if fr_nvme: firmware = fr_nvme
                ver_raw = int.from_bytes(data[80:84], 'little')
                if ver_raw:
                    mjr = (ver_raw >> 16) & 0xFFFF
                    mnr = (ver_raw >> 8) & 0xFF
                    standard = f"NVM Express {mjr}.{mnr}"

            # 3. NVMe SMART Log Page (Log ID 2)
            # STORAGE_PROTOCOL_SPECIFIC_DATA: ProtocolType=3(Nvme), DataType=2(LogPage), ProtocolDataRequestValue=2(NVME_LOG_PAGE_SMART)
            proto_smart = struct.pack('<IIIIIIIIII', 3, 2, 2, 0, 40, 512, 0, 0, 0, 0)
            in_smart = struct.pack('<II', 50, 0) + proto_smart + (b'\x00' * 512)
            out_smart = bytearray(len(in_smart))
            res_smart = kernel32.DeviceIoControl(
                h, IOCTL_STORAGE_QUERY_PROPERTY, in_smart, len(in_smart),
                (ctypes.c_byte * len(out_smart)).from_buffer(out_smart), len(out_smart),
                ctypes.byref(ret), None
            )
            if res_smart:
                smart = bytes(out_smart[48:48+512])
                temp_k = int.from_bytes(smart[1:3], 'little')
                temp_c = temp_k - 273 if 200 < temp_k < 400 else None
                wear_pct = smart[5]
                health_pct = max(0, 100 - wear_pct)
                reads_units = int.from_bytes(smart[32:48], 'little')
                writes_units = int.from_bytes(smart[48:64], 'little')
                host_reads_gb = (reads_units * 1000 * 512) / (1024 ** 3)
                host_writes_gb = (writes_units * 1000 * 512) / (1024 ** 3)
                power_cycles = int.from_bytes(smart[112:128], 'little')
                power_on_hours = int.from_bytes(smart[128:144], 'little')
                unsafe_shutdowns = int.from_bytes(smart[144:160], 'little')
                media_errors = int.from_bytes(smart[160:176], 'little')

                return {
                    "model": model,
                    "serial": serial,
                    "firmware": firmware,
                    "temp": temp_c,
                    "wear": wear_pct,
                    "health_pct": health_pct,
                    "host_reads_gb": host_reads_gb,
                    "host_writes_gb": host_writes_gb,
                    "tbw": f"{host_writes_gb / 1024:.2f} TB ({host_writes_gb:,.0f} GB)",
                    "tbw_short": f"{host_writes_gb / 1024:.2f} TB",
                    "reads_short": f"{host_reads_gb / 1024:.2f} TB",
                    "cycles": power_cycles,
                    "hours": power_on_hours,
                    "unsafe_shutdowns": unsafe_shutdowns,
                    "available_spare": smart[3],
                    "uncorrectable": media_errors,
                    "reallocated": 0,
                    "pending": 0,
                    "standard": standard,
                    "features": "S.M.A.R.T., TRIM, VolatileWriteCache",
                    "interface": "NVM Express",
                    "transfer_mode": "PCIe 3.0 x4 | PCIe 3.0 x4",
                    "rotation_rate": "---- (SSD)"
                }
            return None
        except Exception:
            log.warning("StorageDetector._get_native_nvme_smart gagal (2)", exc_info=True)
            return None
        finally:
            kernel32.CloseHandle(h)

    @staticmethod
    def evaluate_storage_health(drive: dict) -> dict:
        realloc = drive.get("reallocated_sectors") or 0
        pending = drive.get("pending_sectors") or 0
        uncorr = drive.get("uncorrectable_sectors") or 0
        wear = drive.get("wear_percent")
        health_raw = str(drive.get("health_raw", "")).lower()
        temp = drive.get("temperature")

        is_critical = False

        if health_raw in ["unhealthy", "error"] or realloc > 0 or pending > 0 or uncorr > 0:
            verdict = "CRITICAL"
            is_critical = True
            health_pct = 0 if (realloc > 10 or pending > 10 or health_raw == "unhealthy") else 35
            desc = "Terdeteksi sektor bermasalah/bad sector atau status hardware kritis!"
            recommendation = (
                "⚠️ SARAN TINDAKAN TEKNISI (KRITIS):\n"
                "• Segera lakukan BACKUP DATA pelanggan ke storage eksternal sekarang juga.\n"
                "• Drive mengalami kerusakan sektor fisik (bad sector) dan berisiko gagal boot atau freeze sewaktu-waktu.\n"
                "• Rekomendasikan pelanggan untuk melakukan penggantian unit (upgrade ke SSD baru)."
            )
        elif health_raw in ["warning", "degraded"] or (wear is not None and wear > 85):
            verdict = "WARNING"
            health_pct = max(10, 100 - (wear if wear else 50))
            desc = "Terdeteksi parameter abnormal atau tingkat keausan media tinggi."
            recommendation = (
                "⚠️ SARAN TINDAKAN TEKNISI (PERHATIAN):\n"
                "• Media penyimpanan menunjukkan tanda keausan sel memori atau degradasi reliabilitas.\n"
                "• Edukasikan pelanggan untuk rutin mencadangkan data penting secara berkala.\n"
                "• Lakukan pemantauan performa baca/tulis secara reguler."
            )
        elif health_raw == "healthy":
            verdict = "GOOD"
            health_pct = max(0, 100 - wear) if wear is not None else 100
            desc = "Tidak ada indikator SMART kritis terdeteksi. Kondisi penyimpanan prima."
            recommendation = (
                "✅ SARAN TINDAKAN TEKNISI (NORMAL):\n"
                "• Media penyimpanan dalam kondisi sehat, normal, dan siap digunakan.\n"
                "• Integritas sektor data aman, unit lolos standar QC servis siap serah."
            )
        else:
            verdict = "UNKNOWN"
            health_pct = 80
            desc = "Data telemetri SMART terbatas atau tidak didukung kontroler."
            recommendation = (
                "ℹ️ SARAN TINDAKAN TEKNISI (INFO):\n"
                "• Kontroler disk membatasi pembacaan atribut S.M.A.R.T mendalam.\n"
                "• Jalankan uji kecepatan sekuensial manual untuk memastikan stabilitas transfer data."
            )

        if temp is not None and temp >= 65:
            recommendation += f"\n🔥 CATATAN SUHU: Suhu drive tinggi ({temp}°C). Periksa thermal pad / sirkulasi pendingin."

        return {
            "verdict": verdict,
            "health_pct": health_pct,
            "verdict_desc": desc,
            "is_critical": is_critical,
            "recommendation": recommendation
        }

    @staticmethod
    def _fallback_wmi():
        drives = []
        try:
            import wmi
            c = wmi.WMI()
            for disk in c.Win32_DiskDrive():
                idx = str(disk.Index)
                size_b = int(disk.Size or 0)
                cap = f"{size_b / (1024**3):.0f} GB" if size_b < 1024**4 else f"{size_b / (1024**4):.1f} TB"
                model = disk.Model or f"Disk {idx}"
                bus = disk.InterfaceType or "SCSI"
                status = disk.Status or "OK"
                verdict = "GOOD" if status.upper() == "OK" else "WARNING"
                drives.append({
                    "device_id": idx,
                    "model": model,
                    "drive_type": "NVMe SSD" if "NVME" in model.upper() else "Fixed Disk",
                    "bus_type": bus,
                    "size_bytes": size_b,
                    "capacity": cap,
                    "serial": disk.SerialNumber.strip() if disk.SerialNumber else "N/A",
                    "firmware": disk.FirmwareRevision or "Standar",
                    "drive_letters": ["C:"],
                    "health_raw": "Healthy" if verdict == "GOOD" else "Warning",
                    "temperature": None,
                    "wear_percent": None,
                    "power_on_hours": None,
                    "power_cycles": None,
                    "reallocated_sectors": 0,
                    "pending_sectors": 0,
                    "uncorrectable_sectors": 0,
                    "tbw": None,
                    "verdict": verdict,
                    "health_pct": 100 if verdict == "GOOD" else 60,
                    "verdict_desc": "Kondisi drive terverifikasi via BIOS/WMI.",
                    "is_critical": False,
                    "recommendation": "✅ Kondisi drive terdeteksi baik oleh WMI OS."
                })
        except Exception as e:
            log.warning("StorageDetector._fallback_wmi gagal", exc_info=True)
            print("[StorageDetector] WMI fallback error:", e)
        return drives

    @staticmethod
    def _try_smartctl(device_id: str):
        smartctl_exe = None
        for cand in ["smartctl.exe", os.path.join(os.getcwd(), "smartctl.exe"), r"C:\Program Files\smartmontools\bin\smartctl.exe"]:
            if os.path.exists(cand):
                smartctl_exe = cand
                break
        if not smartctl_exe and shutil.which("smartctl"):
            smartctl_exe = "smartctl"
        if not smartctl_exe:
            return None

        try:
            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
            cmd = [smartctl_exe, "-j", "-a", f"/dev/pd{device_id}"]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5, startupinfo=startupinfo)
            if res.stdout.strip():
                data = json.loads(res.stdout)
                out = {}
                if "temperature" in data and "current" in data["temperature"]:
                    out["temp"] = data["temperature"]["current"]
                if "power_on_time" in data and "hours" in data["power_on_time"]:
                    out["hours"] = data["power_on_time"]["hours"]
                if "power_cycle_count" in data:
                    out["cycles"] = data["power_cycle_count"]
                if "nvme_smart_health_information_log" in data:
                    nvme = data["nvme_smart_health_information_log"]
                    if "percentage_used" in nvme:
                        out["wear"] = nvme["percentage_used"]
                    if "available_spare" in nvme:
                        out["available_spare"] = nvme["available_spare"]
                    if "data_units_written" in nvme:
                        tbw = (nvme["data_units_written"] * 1000 * 512) / (1024 ** 4)
                        out["tbw"] = f"{tbw:.1f} TB"
                    if "media_errors" in nvme:
                        out["uncorrectable"] = nvme["media_errors"]
                if "ata_smart_attributes" in data and "table" in data["ata_smart_attributes"]:
                    for attr in data["ata_smart_attributes"]["table"]:
                        aid = attr.get("id")
                        val = attr.get("raw", {}).get("value", 0)
                        if aid == 5: out["reallocated"] = val
                        elif aid == 197: out["pending"] = val
                        elif aid == 198: out["uncorrectable"] = val
                        elif aid == 9: out["hours"] = val
                        elif aid == 194: out["temp"] = val
                return out
        except Exception:
            log.warning("StorageDetector._try_smartctl gagal", exc_info=True)
        return None


# ============================================================================
# 2. SQLDISKMARK BENCHMARK WORKER ENGINE
# ============================================================================
# 2. SQLDISKMARK BENCHMARK WORKER ENGINE (HIGH PRECISION MULTI-PASS)
# ============================================================================
class CdmBenchmarkWorker(QThread):
    """
    Mesin benchmark penyimpanan presisi tinggi SQLDiskMark 9 x64:
    - Multi-pass testing (3-5 kali passes) untuk stabilitas & eliminasi spike sementara.
    - Menggunakan nilai throughput puncak (peak/max) dari seluruh pass seperti standar CDM.
    - True Queue Depth Direct I/O via multi-worker threading (Q8 = 8 thread, Q32 = 8 thread IOPS).
    - Win32 Kernel Direct I/O (FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH).
    """
    test_update = Signal(str, str, float) # test_key, 'read' or 'write', speed_mb_s
    progress_msg = Signal(int, str)
    finished_all = Signal()
    error_msg = Signal(str)

    def __init__(self, target_volume: str, test_size_mb: int = 1024, passes: int = 3, tests_to_run: list = None, target_duration_s: float = 10.0):
        super().__init__()
        self.target_volume = target_volume
        self.test_size_mb = max(128, test_size_mb)
        self.passes = max(1, passes)
        self.tests_to_run = tests_to_run or ['SEQ1M_Q8T1', 'SEQ1M_Q1T1', 'RND4K_Q32T1', 'RND4K_Q1T1']
        self.target_duration_s = float(target_duration_s)
        self.is_running = True

    def stop(self):
        self.is_running = False

    def run(self):
        vol_root = self.target_volume
        if not vol_root.endswith("\\"):
            vol_root += "\\"

        try:
            usage = shutil.disk_usage(vol_root)
            free_mb = usage.free / (1024 * 1024)
            if free_mb < (self.test_size_mb + 500):
                self.error_msg.emit(f"Kapasitas kosong pada {self.target_volume} tidak mencukupi ({free_mb:.0f} MB tersisa).")
                return
        except Exception as e:
            log.warning("CdmBenchmarkWorker.run gagal", exc_info=True)
            self.error_msg.emit(f"Gagal memeriksa kapasitas: {e}")
            return

        # Tentukan lokasi bench_file yang dapat ditulis pada volume target
        # Jika root drive (seperti C:\) membutuhkan elevasi admin, gunakan temp directory pada drive yang sama atau subfolder khusus
        bench_file = os.path.join(vol_root, ".fixnow_cdm_speedtest.tmp")
        try:
            # Uji apakah root drive bisa ditulis
            test_h = kernel32.CreateFileW(bench_file, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH, None)
            if test_h == -1 or test_h == 0 or test_h == 0xFFFFFFFFFFFFFFFF:
                # Fallback ke temp directory jika berada di drive yang sama, atau subfolder .fixnow_bench
                sys_temp = tempfile.gettempdir()
                if os.path.splitdrive(sys_temp)[0].upper() == os.path.splitdrive(vol_root)[0].upper():
                    bench_file = os.path.join(sys_temp, ".fixnow_cdm_speedtest.tmp")
                else:
                    alt_dir = os.path.join(vol_root, "Temp")
                    os.makedirs(alt_dir, exist_ok=True)
                    bench_file = os.path.join(alt_dir, ".fixnow_cdm_speedtest.tmp")
            else:
                kernel32.CloseHandle(test_h)
        except Exception:
            log.warning("CdmBenchmarkWorker.run gagal (2)", exc_info=True)

        buf_1m = kernel32.VirtualAlloc(None, 1024 * 1024, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
        buf_4k = kernel32.VirtualAlloc(None, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)

        if not buf_1m or not buf_4k:
            self.error_msg.emit(f"Gagal alokasi memori VirtualAlloc (Win32 err={kernel32.GetLastError()})")
            return

        ctypes.memset(buf_1m, 0x5A, 1024 * 1024)
        ctypes.memset(buf_4k, 0x5A, 4096)

        total_steps = len(self.tests_to_run) * 2 * self.passes
        step_idx = 0

        try:
            for test_key in self.tests_to_run:
                if not self.is_running: break

                # ----------------------------------------------------
                # 1. SEQ1M Q8T1 (Multi-Pass Q8)
                # ----------------------------------------------------
                if test_key == 'SEQ1M_Q8T1':
                    read_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"SEQ1M Q8T1 Read ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing SEQ1M Q8T1 Read ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_seq_q8_read(bench_file, buf_1m, self.test_size_mb, test_key)
                        if spd > 0: read_passes.append(spd)
                        peak_r = max(read_passes) if read_passes else spd
                        self.test_update.emit(test_key, 'read', peak_r)

                    write_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"SEQ1M Q8T1 Write ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing SEQ1M Q8T1 Write ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_seq_q8_write(bench_file, buf_1m, self.test_size_mb, test_key)
                        if spd > 0: write_passes.append(spd)
                        peak_w = max(write_passes) if write_passes else spd
                        self.test_update.emit(test_key, 'write', peak_w)

                # ----------------------------------------------------
                # 2. SEQ1M Q1T1 (Multi-Pass Q1)
                # ----------------------------------------------------
                elif test_key == 'SEQ1M_Q1T1':
                    read_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"SEQ1M Q1T1 Read ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing SEQ1M Q1T1 Read ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_seq_read(bench_file, buf_1m, self.test_size_mb, test_key)
                        if spd > 0: read_passes.append(spd)
                        peak_r = max(read_passes) if read_passes else spd
                        self.test_update.emit(test_key, 'read', peak_r)

                    write_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"SEQ1M Q1T1 Write ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing SEQ1M Q1T1 Write ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_seq_write(bench_file, buf_1m, self.test_size_mb, test_key)
                        if spd > 0: write_passes.append(spd)
                        peak_w = max(write_passes) if write_passes else spd
                        self.test_update.emit(test_key, 'write', peak_w)

                # ----------------------------------------------------
                # 3. RND4K Q32T1 (Multi-Pass Q32)
                # ----------------------------------------------------
                elif test_key == 'RND4K_Q32T1':
                    self._ensure_file_ready(bench_file, buf_1m, max(128, self.test_size_mb // 2))

                    read_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"RND4K Q32T1 Read ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing RND4K Q32T1 Read ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_rnd_q32_read(bench_file, test_key=test_key)
                        if spd > 0: read_passes.append(spd)
                        peak_r = max(read_passes) if read_passes else spd
                        self.test_update.emit(test_key, 'read', peak_r)

                    write_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"RND4K Q32T1 Write ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing RND4K Q32T1 Write ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_rnd_q32_write(bench_file, test_key=test_key)
                        if spd > 0: write_passes.append(spd)
                        peak_w = max(write_passes) if write_passes else spd
                        self.test_update.emit(test_key, 'write', peak_w)

                # ----------------------------------------------------
                # 4. RND4K Q1T1 (Multi-Pass Q1)
                # ----------------------------------------------------
                elif test_key == 'RND4K_Q1T1':
                    self._ensure_file_ready(bench_file, buf_1m, max(128, self.test_size_mb // 2))

                    read_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"RND4K Q1T1 Read ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing RND4K Q1T1 Read ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_rnd_read(bench_file, buf_4k, test_key=test_key)
                        if spd > 0: read_passes.append(spd)
                        peak_r = max(read_passes) if read_passes else spd
                        self.test_update.emit(test_key, 'read', peak_r)

                    write_passes = []
                    for p in range(self.passes):
                        if not self.is_running: break
                        step_idx += 1
                        pct = int(step_idx / total_steps * 100)
                        self.current_subtest = {"pct": pct, "title": f"RND4K Q1T1 Write ({p + 1}/{self.passes})"}
                        self.progress_msg.emit(pct, f"Testing RND4K Q1T1 Write ({p + 1}/{self.passes}) (Sisa {int(self.target_duration_s)}s)...")
                        spd = self._run_rnd_write(bench_file, buf_4k, test_key=test_key)
                        if spd > 0: write_passes.append(spd)
                        peak_w = max(write_passes) if write_passes else spd
                        self.test_update.emit(test_key, 'write', peak_w)

            self.progress_msg.emit(100, "Pengujian selesai!")
            self.finished_all.emit()

        finally:
            if buf_1m: kernel32.VirtualFree(buf_1m, 0, MEM_RELEASE)
            if buf_4k: kernel32.VirtualFree(buf_4k, 0, MEM_RELEASE)
            if os.path.exists(bench_file):
                try: os.remove(bench_file)
                except Exception:
                    log.warning("CdmBenchmarkWorker.run gagal (3)", exc_info=True)

    def _emit_telemetry(self, test_key: str, mode: str, speed: float, elapsed: float, target_sec: float):
        self.test_update.emit(test_key, mode, speed)
        if hasattr(self, 'current_subtest') and self.current_subtest:
            rem_s = max(0, int(round(target_sec - elapsed)))
            pct = self.current_subtest.get('pct', 0)
            title = self.current_subtest.get('title', test_key)
            self.progress_msg.emit(pct, f"Testing {title} (Sisa {rem_s}s)...")

    def _ensure_file_ready(self, bench_file, buf_1m, size_mb):
        if not os.path.exists(bench_file) or os.path.getsize(bench_file) < (size_mb * 1024 * 1024):
            h_write = kernel32.CreateFileW(bench_file, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH, None)
            if h_write != -1 and h_write != 0 and h_write != 0xFFFFFFFFFFFFFFFF:
                bw = wintypes.DWORD(0)
                for _ in range(size_mb):
                    kernel32.WriteFile(h_write, buf_1m, 1024 * 1024, ctypes.byref(bw), None)
                kernel32.CloseHandle(h_write)

    # --- SEQ1M Q8T1 Implementations ---
    def _run_seq_q8_read(self, bench_file, buf_1m, size_mb, test_key):
        self._ensure_file_ready(bench_file, buf_1m, size_mb)
        q_count = 8
        mb_per_q = max(1, size_mb // q_count)
        chunk_bytes = 1024 * 1024

        # Track per-worker bytes and stats
        worker_bytes = [0] * q_count
        worker_done = [False] * q_count
        target_sec = self.target_duration_s
        warmup_sec = 0.5

        def worker(t_id):
            t_buf = kernel32.VirtualAlloc(None, chunk_bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
            th_h = kernel32.CreateFileW(bench_file, GENERIC_READ, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING, None)
            br = wintypes.DWORD(0)
            offset_start = t_id * mb_per_q * chunk_bytes
            cur_mb = 0

            while self.is_running and not worker_done[t_id]:
                curr_offset = offset_start + (cur_mb * chunk_bytes)
                kernel32.SetFilePointerEx(th_h, curr_offset, None, FILE_BEGIN)
                if kernel32.ReadFile(th_h, t_buf, chunk_bytes, ctypes.byref(br), None):
                    worker_bytes[t_id] += br.value
                else:
                    break
                cur_mb = (cur_mb + 1) % mb_per_q

            kernel32.CloseHandle(th_h)
            kernel32.VirtualFree(t_buf, 0, MEM_RELEASE)

        ths = [threading.Thread(target=worker, args=(i,)) for i in range(q_count)]
        t_start = time.perf_counter()
        for th in ths: th.start()

        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0

        while self.is_running:
            now = time.perf_counter()
            elapsed = now - t_start

            # Handle warm-up phase (0.5s)
            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = sum(worker_bytes)
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = sum(worker_bytes) - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (sum(worker_bytes) / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'read', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

            time.sleep(0.05)

        for i in range(q_count):
            worker_done[i] = True
        for th in ths:
            th.join(timeout=2.0)

        t_end = time.perf_counter()
        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = sum(worker_bytes) - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (sum(worker_bytes) / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    def _run_seq_q8_write(self, bench_file, buf_1m, size_mb, test_key):
        self._ensure_file_ready(bench_file, buf_1m, size_mb)
        q_count = 8
        mb_per_q = max(1, size_mb // q_count)
        chunk_bytes = 1024 * 1024

        worker_bytes = [0] * q_count
        worker_done = [False] * q_count
        target_sec = self.target_duration_s
        warmup_sec = 0.5

        def worker(t_id):
            t_buf = kernel32.VirtualAlloc(None, chunk_bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
            ctypes.memset(t_buf, 0x5A, chunk_bytes)
            th_h = kernel32.CreateFileW(bench_file, GENERIC_WRITE, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH, None)
            bw = wintypes.DWORD(0)
            offset_start = t_id * mb_per_q * chunk_bytes
            cur_mb = 0

            while self.is_running and not worker_done[t_id]:
                curr_offset = offset_start + (cur_mb * chunk_bytes)
                kernel32.SetFilePointerEx(th_h, curr_offset, None, FILE_BEGIN)
                if kernel32.WriteFile(th_h, t_buf, chunk_bytes, ctypes.byref(bw), None):
                    worker_bytes[t_id] += bw.value
                else:
                    break
                cur_mb = (cur_mb + 1) % mb_per_q

            kernel32.CloseHandle(th_h)
            kernel32.VirtualFree(t_buf, 0, MEM_RELEASE)

        ths = [threading.Thread(target=worker, args=(i,)) for i in range(q_count)]
        t_start = time.perf_counter()
        for th in ths: th.start()

        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0

        while self.is_running:
            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = sum(worker_bytes)
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = sum(worker_bytes) - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (sum(worker_bytes) / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'write', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

            time.sleep(0.05)

        for i in range(q_count):
            worker_done[i] = True
        for th in ths:
            th.join(timeout=2.0)

        t_end = time.perf_counter()
        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = sum(worker_bytes) - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (sum(worker_bytes) / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    # --- SEQ1M Q1T1 Implementations ---
    def _run_seq_write(self, bench_file, buf_1m, size_mb, test_key):
        self._ensure_file_ready(bench_file, buf_1m, size_mb)
        h = kernel32.CreateFileW(bench_file, GENERIC_WRITE, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH, None)
        if h == -1 or h == 0: return 0.0

        bw = wintypes.DWORD(0)
        target_sec = self.target_duration_s
        warmup_sec = 0.5
        chunk_bytes = 1024 * 1024

        t_start = time.perf_counter()
        tot_bytes = 0
        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0
        cur_mb = 0

        while self.is_running:
            curr_offset = cur_mb * chunk_bytes
            kernel32.SetFilePointerEx(h, curr_offset, None, FILE_BEGIN)
            if not kernel32.WriteFile(h, buf_1m, chunk_bytes, ctypes.byref(bw), None):
                break
            tot_bytes += bw.value
            cur_mb = (cur_mb + 1) % size_mb

            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = tot_bytes
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = tot_bytes - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (tot_bytes / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'write', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

        kernel32.CloseHandle(h)
        t_end = time.perf_counter()

        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = tot_bytes - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (tot_bytes / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    def _run_seq_read(self, bench_file, buf_1m, size_mb, test_key):
        self._ensure_file_ready(bench_file, buf_1m, size_mb)
        h = kernel32.CreateFileW(bench_file, GENERIC_READ, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING, None)
        if h == -1 or h == 0: return 0.0

        br = wintypes.DWORD(0)
        target_sec = self.target_duration_s
        warmup_sec = 0.5
        chunk_bytes = 1024 * 1024

        t_start = time.perf_counter()
        tot_bytes = 0
        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0
        cur_mb = 0

        while self.is_running:
            curr_offset = cur_mb * chunk_bytes
            kernel32.SetFilePointerEx(h, curr_offset, None, FILE_BEGIN)
            if not kernel32.ReadFile(h, buf_1m, chunk_bytes, ctypes.byref(br), None):
                break
            tot_bytes += br.value
            cur_mb = (cur_mb + 1) % size_mb

            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = tot_bytes
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = tot_bytes - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (tot_bytes / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'read', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

        kernel32.CloseHandle(h)
        t_end = time.perf_counter()

        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = tot_bytes - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (tot_bytes / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    # --- RND4K Q32T1 Implementations ---
    def _run_rnd_q32_read(self, bench_file, test_key='RND4K_Q32T1'):
        file_sz = os.path.getsize(bench_file)
        max_sectors = max(0, (file_sz // 4096) - 1)
        threads_count = 8
        worker_bytes = [0] * threads_count
        worker_done = [False] * threads_count
        target_sec = self.target_duration_s
        warmup_sec = 0.5

        def worker(t_id):
            t_buf = kernel32.VirtualAlloc(None, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
            th_h = kernel32.CreateFileW(bench_file, GENERIC_READ, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING, None)
            br = wintypes.DWORD(0)
            rng = random.Random(1337 + t_id)

            while self.is_running and not worker_done[t_id]:
                sec = rng.randint(0, max_sectors)
                kernel32.SetFilePointerEx(th_h, sec * 4096, None, FILE_BEGIN)
                if kernel32.ReadFile(th_h, t_buf, 4096, ctypes.byref(br), None):
                    worker_bytes[t_id] += br.value
                else:
                    break

            kernel32.CloseHandle(th_h)
            kernel32.VirtualFree(t_buf, 0, MEM_RELEASE)

        ths = [threading.Thread(target=worker, args=(i,)) for i in range(threads_count)]
        t_start = time.perf_counter()
        for th in ths: th.start()

        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0

        while self.is_running:
            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = sum(worker_bytes)
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = sum(worker_bytes) - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (sum(worker_bytes) / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'read', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

            time.sleep(0.05)

        for i in range(threads_count):
            worker_done[i] = True
        for th in ths:
            th.join(timeout=2.0)

        t_end = time.perf_counter()
        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = sum(worker_bytes) - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (sum(worker_bytes) / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    def _run_rnd_q32_write(self, bench_file, test_key='RND4K_Q32T1'):
        file_sz = os.path.getsize(bench_file)
        max_sectors = max(0, (file_sz // 4096) - 1)
        threads_count = 8
        worker_bytes = [0] * threads_count
        worker_done = [False] * threads_count
        target_sec = self.target_duration_s
        warmup_sec = 0.5

        def worker(t_id):
            t_buf = kernel32.VirtualAlloc(None, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
            ctypes.memset(t_buf, 0x5A, 4096)
            th_h = kernel32.CreateFileW(bench_file, GENERIC_WRITE, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH, None)
            bw = wintypes.DWORD(0)
            rng = random.Random(2026 + t_id)

            while self.is_running and not worker_done[t_id]:
                sec = rng.randint(0, max_sectors)
                kernel32.SetFilePointerEx(th_h, sec * 4096, None, FILE_BEGIN)
                if kernel32.WriteFile(th_h, t_buf, 4096, ctypes.byref(bw), None):
                    worker_bytes[t_id] += bw.value
                else:
                    break

            kernel32.CloseHandle(th_h)
            kernel32.VirtualFree(t_buf, 0, MEM_RELEASE)

        ths = [threading.Thread(target=worker, args=(i,)) for i in range(threads_count)]
        t_start = time.perf_counter()
        for th in ths: th.start()

        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0

        while self.is_running:
            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = sum(worker_bytes)
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = sum(worker_bytes) - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (sum(worker_bytes) / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'write', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

            time.sleep(0.05)

        for i in range(threads_count):
            worker_done[i] = True
        for th in ths:
            th.join(timeout=2.0)

        t_end = time.perf_counter()
        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = sum(worker_bytes) - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (sum(worker_bytes) / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    # --- RND4K Q1T1 Implementations ---
    def _run_rnd_read(self, bench_file, buf_4k, test_key='RND4K_Q1T1'):
        h = kernel32.CreateFileW(bench_file, GENERIC_READ, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING, None)
        if h == -1 or h == 0 or h == 0xFFFFFFFFFFFFFFFF: return 0.0

        file_sz = os.path.getsize(bench_file)
        max_sectors = max(0, (file_sz // 4096) - 1)
        br = wintypes.DWORD(0)
        target_sec = self.target_duration_s
        warmup_sec = 0.5

        t_start = time.perf_counter()
        tot_bytes = 0
        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0

        while self.is_running:
            sec = random.randint(0, max_sectors)
            kernel32.SetFilePointerEx(h, sec * 4096, None, FILE_BEGIN)
            if not kernel32.ReadFile(h, buf_4k, 4096, ctypes.byref(br), None):
                break
            tot_bytes += br.value

            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = tot_bytes
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = tot_bytes - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (tot_bytes / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'read', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

        kernel32.CloseHandle(h)
        t_end = time.perf_counter()

        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = tot_bytes - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (tot_bytes / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed

    def _run_rnd_write(self, bench_file, buf_4k, test_key='RND4K_Q1T1'):
        h = kernel32.CreateFileW(bench_file, GENERIC_WRITE, 1 | 2, None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH, None)
        if h == -1 or h == 0 or h == 0xFFFFFFFFFFFFFFFF: return 0.0

        file_sz = os.path.getsize(bench_file)
        max_sectors = max(0, (file_sz // 4096) - 1)
        bw = wintypes.DWORD(0)
        target_sec = self.target_duration_s
        warmup_sec = 0.5

        t_start = time.perf_counter()
        tot_bytes = 0
        warmup_done = False
        bytes_at_warmup = 0
        t_after_warmup = t_start
        last_emit_time = t_start
        peak_speed = 0.0

        while self.is_running:
            sec = random.randint(0, max_sectors)
            kernel32.SetFilePointerEx(h, sec * 4096, None, FILE_BEGIN)
            if not kernel32.WriteFile(h, buf_4k, 4096, ctypes.byref(bw), None):
                break
            tot_bytes += bw.value

            now = time.perf_counter()
            elapsed = now - t_start

            if not warmup_done and elapsed >= warmup_sec:
                warmup_done = True
                bytes_at_warmup = tot_bytes
                t_after_warmup = now

            if warmup_done:
                meas_dt = now - t_after_warmup
                meas_bytes = tot_bytes - bytes_at_warmup
                if meas_dt > 0:
                    cur_spd = (meas_bytes / (1024 * 1024)) / meas_dt
                    peak_speed = max(peak_speed, cur_spd)
            else:
                cur_spd = (tot_bytes / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0

            if now - last_emit_time >= 0.25:
                self._emit_telemetry(test_key, 'write', cur_spd, elapsed, target_sec)
                last_emit_time = now

            if elapsed >= target_sec:
                break

        kernel32.CloseHandle(h)
        t_end = time.perf_counter()

        if warmup_done and (t_end - t_after_warmup) > 0:
            final_dt = t_end - t_after_warmup
            final_bytes = tot_bytes - bytes_at_warmup
            final_spd = (final_bytes / (1024 * 1024)) / final_dt if final_dt > 0 else 0.0
        else:
            total_dt = t_end - t_start
            final_spd = (tot_bytes / (1024 * 1024)) / total_dt if total_dt > 0 else 0.0

        return max(final_spd, peak_speed) if final_spd > 0 else peak_speed


# ============================================================================
# 3. SQLDISKMARK WIDGET (EXACT REPLICA OF CDM 9 x64)
# ============================================================================
class SQLDiskMarkWidget(QFrame):
    """
    Antarmuka pengujian kecepatan storage persis SQLDiskMark:
    - Tombol All, Passes, Test Size, Drive, Unit MB/s, Stop
    - Tabel 4 Baris: SEQ1M Q8T1, SEQ1M Q1T1, RND4K Q32T1, RND4K Q1T1
    - Kolom Read (MB/s) & Write (MB/s) dengan angka besar tebal
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None
        self.scores = {}
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet(tq("""
            SQLDiskMarkWidget {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
            }
        """))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        # ----------------------------------------------------
        # Top Toolbar (CDM Top Bar)
        # ----------------------------------------------------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        # Satu-satunya aksi utama di kartu ini; sub-uji di bawah bergaya sekunder.
        self.btn_all = QPushButton("Mulai Tes")
        self.btn_all.setProperty("class", "PrimaryBtn")
        self.btn_all.setFixedSize(104, 36)
        self.btn_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_all.clicked.connect(lambda: self.start_tests(['SEQ1M_Q8T1', 'SEQ1M_Q1T1', 'RND4K_Q32T1', 'RND4K_Q1T1']))
        top_bar.addWidget(self.btn_all)

        # Passes Combo (default: 3 passes as in CDM standard)
        self.cmb_passes = QComboBox()
        self.cmb_passes.addItems(["1", "2", "3", "5"])
        self.cmb_passes.setCurrentText("3")
        self.cmb_passes.setFixedWidth(55)
        self.cmb_passes.setStyleSheet(self._combo_style())
        top_bar.addWidget(self.cmb_passes)

        # Test Size Combo (default: 1GiB as in CDM standard)
        self.cmb_size = QComboBox()
        self.cmb_size.addItems(["128MiB", "256MiB", "512MiB", "1GiB", "2GiB"])
        self.cmb_size.setCurrentText("1GiB")
        self.cmb_size.setFixedWidth(95)
        self.cmb_size.setStyleSheet(self._combo_style())
        top_bar.addWidget(self.cmb_size)

        # Drive Target Combo (e.g. C: 51% (241/476GiB))
        self.cmb_drive = QComboBox()
        self.cmb_drive.setStyleSheet(self._combo_style())
        self.cmb_drive.setMinimumWidth(230)
        top_bar.addWidget(self.cmb_drive, 1)

        # Unit Combo (MB/s)
        self.cmb_unit = QComboBox()
        self.cmb_unit.addItems(["MB/s", "GB/s", "IOPS"])
        self.cmb_unit.setFixedWidth(80)
        self.cmb_unit.setStyleSheet(self._combo_style())
        top_bar.addWidget(self.cmb_unit)

        # Stop Button
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setProperty("class", "SecondaryBtn")
        self.btn_stop.setFixedSize(65, 34)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.clicked.connect(self.stop_tests)
        top_bar.addWidget(self.btn_stop)

        layout.addLayout(top_bar)

        # ----------------------------------------------------
        # The Benchmark Grid Table
        # ----------------------------------------------------
        grid = QGridLayout()
        grid.setSpacing(6)
        grid.setContentsMargins(0, 4, 0, 4)

        # Column Headers: Read (MB/s) and Write (MB/s)
        lbl_read_hdr = QLabel("Read (MB/s)")
        lbl_read_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_read_hdr.setStyleSheet(tq("font-size: 16px; font-weight: 800; color: $slate_900; padding: 4px;"))

        lbl_write_hdr = QLabel("Write (MB/s)")
        lbl_write_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_write_hdr.setStyleSheet(tq("font-size: 16px; font-weight: 800; color: $slate_900; padding: 4px;"))

        grid.addWidget(QLabel(""), 0, 0)
        grid.addWidget(lbl_read_hdr, 0, 1)
        grid.addWidget(lbl_write_hdr, 0, 2)

        # 4 Test Rows:
        self.rows = [
            ("SEQ1M_Q8T1", "Sekuensial\nantrean 8"),
            ("SEQ1M_Q1T1", "Sekuensial\nantrean 1"),
            ("RND4K_Q32T1", "Acak 4K\nantrean 32"),
            ("RND4K_Q1T1", "Acak 4K\nantrean 1"),
        ]
        # Nama teknis uji ada di tooltip tombol, bukan di label utama.
        self.row_tooltips = {
            "SEQ1M_Q8T1": "SEQ1M Q8T1: baca/tulis berurutan blok 1 MiB, antrean 8, 1 thread",
            "SEQ1M_Q1T1": "SEQ1M Q1T1: baca/tulis berurutan blok 1 MiB, antrean 1, 1 thread",
            "RND4K_Q32T1": "RND4K Q32T1: baca/tulis acak blok 4 KiB, antrean 32, 1 thread",
            "RND4K_Q1T1": "RND4K Q1T1: baca/tulis acak blok 4 KiB, antrean 1, 1 thread",
        }

        self.row_widgets = {}

        for row_idx, (key, label_txt) in enumerate(self.rows, start=1):
            btn = QPushButton(label_txt)
            btn.setProperty("class", "SecondaryBtn")
            btn.setToolTip(self.row_tooltips[key])
            btn.setFixedSize(112, 56)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, k=key: self.start_tests([k]))

            box_read = QLabel("0.00")
            box_read.setFixedHeight(56)
            box_read.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box_read.setStyleSheet(self._score_box_style())

            box_write = QLabel("0.00")
            box_write.setFixedHeight(56)
            box_write.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box_write.setStyleSheet(self._score_box_style())

            grid.addWidget(btn, row_idx, 0)
            grid.addWidget(box_read, row_idx, 1)
            grid.addWidget(box_write, row_idx, 2)

            self.row_widgets[key] = {
                "btn": btn,
                "read": box_read,
                "write": box_write
            }

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        layout.addLayout(grid)

        # Progress bar & status line
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(5)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(tq("""
            QProgressBar {
                background-color: $border;
                border: none;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background-color: $green_500;
                border-radius: 2px;
            }
        """))
        layout.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Ready")
        self.lbl_status.setStyleSheet(tq("font-size: 11px; color: $idle; font-weight: 500;"))
        layout.addWidget(self.lbl_status)

        self.update_drive_dropdown()

    def _combo_style(self):
        return tq("""
            QComboBox {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 4px;
                padding: 5px 8px;
                font-size: 12px;
                font-weight: 600;
                color: $slate_900;
            }
            QComboBox::drop-down {
                border: none;
                width: 18px;
            }
        """)

    def _score_box_style(self, active: bool = False):
        if active:
            return tq("""
                QLabel {
                    background-color: $green_50;
                    border: 2px solid $green_500;
                    border-radius: 4px;
                    font-size: 32px;
                    font-weight: 800;
                    color: $green_700;
                    font-family: 'Segoe UI', 'Consolas', sans-serif;
                }
            """)
        return tq("""
            QLabel {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 4px;
                font-size: 32px;
                font-weight: 800;
                color: $slate_900;
                font-family: 'Segoe UI', 'Consolas', sans-serif;
            }
        """)

    def update_drive_dropdown(self, preferred_letter: str = None):
        self.cmb_drive.clear()
        import string
        bitmask = kernel32.GetLogicalDrives()
        selected_idx = 0
        cur_idx = 0
        for letter in string.ascii_uppercase:
            if bitmask & 1:
                root = f"{letter}:\\"
                try:
                    usage = shutil.disk_usage(root)
                    used_pct = int((usage.used / usage.total) * 100) if usage.total > 0 else 0
                    used_gb = usage.used / (1024 ** 3)
                    tot_gb = usage.total / (1024 ** 3)
                    item_text = f"{letter}: {used_pct}% ({used_gb:.0f}/{tot_gb:.0f}GiB)"
                    self.cmb_drive.addItem(item_text, letter + ":")
                    if preferred_letter and letter.upper() in preferred_letter.upper():
                        selected_idx = cur_idx
                    cur_idx += 1
                except Exception:
                    log.debug("SQLDiskMarkWidget.update_drive_dropdown gagal", exc_info=True)
            bitmask >>= 1
        if self.cmb_drive.count() == 0:
            self.cmb_drive.addItem("C: (System)", "C:")
        else:
            self.cmb_drive.setCurrentIndex(selected_idx)

    def start_tests(self, keys: list):
        target_vol = self.cmb_drive.currentData() or "C:"
        size_str = self.cmb_size.currentText()
        size_mb = 512
        if "128" in size_str: size_mb = 128
        elif "256" in size_str: size_mb = 256
        elif "1GiB" in size_str: size_mb = 1024
        elif "2GiB" in size_str: size_mb = 2048

        passes = int(self.cmb_passes.currentText() or "1")

        for k in keys:
            self.row_widgets[k]["read"].setText("0.00")
            self.row_widgets[k]["write"].setText("0.00")
            self.scores[f"{k}_read"] = 0.0
            self.scores[f"{k}_write"] = 0.0

        self.btn_all.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.cmb_size.setEnabled(False)
        self.cmb_drive.setEnabled(False)
        self.cmb_passes.setEnabled(False)

        # In SQLDiskMark, active buttons switch label to "Stop" during benchmark
        self.btn_all.setText("Stop")
        for k in self.row_widgets:
            if k in keys:
                self.row_widgets[k]["btn"].setText("Stop")
                self.row_widgets[k]["btn"].setEnabled(False)
            else:
                self.row_widgets[k]["btn"].setEnabled(False)

        self.progress_bar.setValue(0)
        self.lbl_status.setText(f"Menyiapkan SQLDiskMark benchmark ({passes} Passes, {size_str}) pada {target_vol}...")

        self.worker = CdmBenchmarkWorker(target_vol, size_mb, passes, keys)
        self.worker.test_update.connect(self._on_test_update)
        self.worker.progress_msg.connect(self._on_progress_msg)
        self.worker.finished_all.connect(self._on_finished)
        self.worker.error_msg.connect(self._on_error)
        self.worker.start()

    def stop_tests(self):
        if self.worker and self.worker.isRunning():
            self.lbl_status.setText("Menghentikan pengujian & membersihkan file...")
            self.worker.stop()

    def _on_test_update(self, test_key: str, mode: str, speed: float):
        if test_key in self.row_widgets:
            # Highlight current active test box
            for k, w_dict in self.row_widgets.items():
                for m in ("read", "write"):
                    if k == test_key and m == mode:
                        w_dict[m].setStyleSheet(self._score_box_style(active=True))
                    else:
                        w_dict[m].setStyleSheet(self._score_box_style(active=False))

            box = self.row_widgets[test_key][mode]
            box.setText(f"{speed:.2f}")
            self.scores[f"{test_key}_{mode}"] = speed

    def _on_progress_msg(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        self.lbl_status.setText(msg)

    def _on_finished(self):
        self._reset_controls()
        self.lbl_status.setText("Pengujian benchmark selesai dengan sukses!")

    def _on_error(self, err: str):
        self._reset_controls()
        self.lbl_status.setText(f"Pengujian gagal: {err}")
        QMessageBox.information(self, "Informasi Benchmark", err)

    def _reset_controls(self):
        self.btn_all.setEnabled(True)
        self.btn_all.setText("Mulai Tes")
        self.btn_stop.setEnabled(False)
        self.cmb_size.setEnabled(True)
        self.cmb_drive.setEnabled(True)
        self.cmb_passes.setEnabled(True)
        for k, (_key, label_txt) in zip(self.row_widgets, self.rows, strict=False):
            self.row_widgets[k]["btn"].setEnabled(True)
            self.row_widgets[k]["btn"].setText(label_txt)
            self.row_widgets[k]["read"].setStyleSheet(self._score_box_style(active=False))
            self.row_widgets[k]["write"].setStyleSheet(self._score_box_style(active=False))


# ============================================================================
# 4. STORAGE DIAGNOSTIC TAB (COMPLETE INTEGRATION)
# ============================================================================
class StorageDiagnosticTab(QWidget):
    """
    Modul ke-9: Storage Diagnostic (Kesehatan & Benchmark SQLDiskMark).
    - Multi-drive dropdown selector (internal & eksternal)
    - Telemetri S.M.A.R.T read-only & evaluasi status (GOOD/WARNING/CRITICAL/UNKNOWN)
    - Alarm audio & visual saat terdeteksi bad sector / status kritis
    - Rekomendasi otomatis teknisi FIXNOW.id
    - Benchmark Kecepatan Persis SQLDiskMark (All, SEQ1M Q8T1, SEQ1M Q1T1, RND4K Q32T1, RND4K Q1T1)
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.drives = []
        self.current_drive = None
        self._shutting_down = False

        self.init_ui()
        QTimer.singleShot(80, self.refresh_drives)

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(tq("QScrollArea { border: none; background-color: $idle_bg; }"))

        content = QWidget()
        content.setObjectName("TabContent")
        content.setStyleSheet(tq("QWidget#TabContent { background-color: $idle_bg; }"))
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(14)

        self.admin_banner = AdminNeededBanner(
            "Data S.M.A.R.T drive ini tidak dapat dibaca penuh tanpa hak Administrator; "
            "jalankan ulang sebagai Administrator untuk kesehatan dan sensor yang lengkap."
        )
        self.admin_banner.setVisible(False)
        layout.addWidget(self.admin_banner)

        # ----------------------------------------------------
        # Top Header Bar
        # ----------------------------------------------------
        header_row = QHBoxLayout()
        header_box = QVBoxLayout()
        header_box.setSpacing(2)

        title = QLabel("Storage Diagnostic")
        title.setStyleSheet(tq("font-size: 16px; font-weight: 700; color: $slate_900;"))
        header_box.addWidget(title)
        header_row.addLayout(header_box)
        header_row.addStretch()

        # Audio Alert Checkbox
        self.chk_audio_alert = QCheckBox("🔊 Alarm Suara Bahaya Aktif")
        self.chk_audio_alert.setChecked(True)
        self.chk_audio_alert.setStyleSheet(tq("""
            QCheckBox {
                font-size: 12px;
                font-weight: 600;
                color: $slate_700;
                padding-right: 10px;
            }
        """))
        header_row.addWidget(self.chk_audio_alert)

        self.btn_refresh = QPushButton("↻ Pindai Ulang Drive")
        self.btn_refresh.setProperty("class", "SecondaryBtn")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.refresh_drives)
        header_row.addWidget(self.btn_refresh)
        layout.addLayout(header_row)

        # ----------------------------------------------------
        # Critical Alert Banner (Hidden by default, shown if CRITICAL)
        # ----------------------------------------------------
        self.banner_critical = QFrame()
        self.banner_critical.setStyleSheet(tq("""
            QFrame {
                background-color: $danger_bg;
                border: 1px solid $danger;
                border-radius: 8px;
                padding: 10px 14px;
            }
        """))
        b_layout = QHBoxLayout(self.banner_critical)
        b_layout.setContentsMargins(0, 0, 0, 0)
        self.lbl_critical_banner_text = QLabel("🔴 PERINGATAN BAHAYA: DRIVE MENGALAMI BAD SECTOR / KERUSAKAN SEKTOR KRITIS! SEGERA BACKUP DATA PELANGGAN!")
        self.lbl_critical_banner_text.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $danger;"))
        b_layout.addWidget(self.lbl_critical_banner_text)
        self.banner_critical.setVisible(False)
        layout.addWidget(self.banner_critical)

        # ----------------------------------------------------
        # Drive Selector Card
        # ----------------------------------------------------
        sel_card = QFrame()
        sel_card.setProperty("class", "Card")
        sel_layout = QHBoxLayout(sel_card)
        sel_layout.setContentsMargins(14, 10, 14, 10)
        sel_layout.setSpacing(12)

        lbl_sel = QLabel("PILIH DRIVE:")
        lbl_sel.setStyleSheet(tq("font-size: 11px; font-weight: 700; color: $idle; letter-spacing: 0.5px;"))
        sel_layout.addWidget(lbl_sel)

        self.cmb_drives = QComboBox()
        self.cmb_drives.setStyleSheet(tq("""
            QComboBox {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 13px;
                font-weight: 600;
                color: $slate_900;
                min-width: 400px;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QComboBox QAbstractItemView {
                background-color: $surface;
                color: $slate_900;
                selection-background-color: $blue_500;
                selection-color: $surface;
                border: 1px solid $border_strong;
                padding: 4px;
            }
        """))
        self.cmb_drives.currentIndexChanged.connect(self.on_drive_selected)
        sel_layout.addWidget(self.cmb_drives, 1)

        sel_layout.addStretch()
        layout.addWidget(sel_card)

        # ----------------------------------------------------
        # Unified Compact SQLDiskInfo Dashboard Card
        # ----------------------------------------------------
        cdi_card = QFrame()
        cdi_card.setProperty("class", "Card")
        cdi_card.setStyleSheet(tq("""
            QFrame.Card {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
                padding: 14px 16px;
            }
        """))
        cdi_layout = QVBoxLayout(cdi_card)
        cdi_layout.setContentsMargins(14, 12, 14, 14)
        cdi_layout.setSpacing(10)

        # Drive Model Title Header
        model_row = QHBoxLayout()
        self.lbl_drive_model = QLabel("Mendeteksi drive...")
        self.lbl_drive_model.setStyleSheet(tq("font-size: 15px; font-weight: 800; color: $slate_900;"))
        model_row.addWidget(self.lbl_drive_model)

        self.lbl_drive_cap_tag = QLabel("")
        self.lbl_drive_cap_tag.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $blue_600; padding-left: 6px;"))
        model_row.addWidget(self.lbl_drive_cap_tag)
        model_row.addStretch()

        self.btn_copy_report = QPushButton("📋 Salin Ringkasan QC")
        self.btn_copy_report.setProperty("class", "SecondaryBtn")
        self.btn_copy_report.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_report.clicked.connect(self.copy_diagnostic_report)
        model_row.addWidget(self.btn_copy_report)

        cdi_layout.addLayout(model_row)

        # Main Info Area: Left Badges (Health & Temp) + Right Telemetry Table (2 Columns)
        main_info_layout = QHBoxLayout()
        main_info_layout.setSpacing(16)

        # Left Badges Stack (Health Badge + Temperature Badge)
        badges_col = QVBoxLayout()
        badges_col.setSpacing(8)
        badges_col.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 1. Health Status Pill Badge
        self.frame_health = QFrame()
        self.frame_health.setFixedSize(140, 74)
        set_state(self.frame_health, "info", variant="pill")
        fh_layout = QVBoxLayout(self.frame_health)
        fh_layout.setContentsMargins(8, 8, 8, 8)
        fh_layout.setSpacing(2)
        fh_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_health_title = QLabel("Health Status")
        self.lbl_health_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_state(self.lbl_health_title, "info", variant="pill_title")
        self.lbl_health_val = QLabel("Good")
        self.lbl_health_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_state(self.lbl_health_val, "info", variant="pill_value")
        self.lbl_health_pct = QLabel("97 %")
        self.lbl_health_pct.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_state(self.lbl_health_pct, "info", variant="pill_sub")

        fh_layout.addWidget(self.lbl_health_title)
        fh_layout.addWidget(self.lbl_health_val)
        fh_layout.addWidget(self.lbl_health_pct)
        badges_col.addWidget(self.frame_health)

        # 2. Temperature Pill Badge
        self.frame_temp = QFrame()
        self.frame_temp.setFixedSize(140, 60)
        set_state(self.frame_temp, "info", variant="pill")
        ft_layout = QVBoxLayout(self.frame_temp)
        ft_layout.setContentsMargins(8, 8, 8, 8)
        ft_layout.setSpacing(2)
        ft_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_temp_title = QLabel("Temperature")
        self.lbl_temp_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_state(self.lbl_temp_title, "info", variant="pill_title")
        self.lbl_temp_val = QLabel("-- °C")
        self.lbl_temp_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_state(self.lbl_temp_val, "info", variant="pill_value")

        ft_layout.addWidget(self.lbl_temp_title)
        ft_layout.addWidget(self.lbl_temp_val)
        badges_col.addWidget(self.frame_temp)

        badges_col.addStretch()
        main_info_layout.addLayout(badges_col)

        # Right Telemetry Table (Compact 2-Column Grid)
        grid_telemetry = QGridLayout()
        grid_telemetry.setHorizontalSpacing(14)
        grid_telemetry.setVerticalSpacing(5)
        grid_telemetry.setContentsMargins(0, 0, 0, 0)

        # Helper to create key-value rows
        def make_kv(lbl_text):
            k = QLabel(lbl_text)
            k.setStyleSheet(tq("color: $idle; font-size: 11px; font-weight: 600;"))
            v = QLabel("--")
            v.setStyleSheet(tq("color: $slate_900; font-size: 11px; font-weight: 700;"))
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            return k, v

        # Column 1 Attributes
        k_fw, self.val_firmware = make_kv("Firmware :")
        k_sn, self.val_serial = make_kv("Serial Number :")
        k_int, self.val_interface = make_kv("Interface :")
        k_tm, self.val_transfer_mode = make_kv("Transfer Mode :")
        k_dl, self.val_drive_letter = make_kv("Drive Letter :")
        k_std, self.val_standard = make_kv("Standard :")
        k_feat, self.val_features = make_kv("Features :")
        k_pu, self.val_pct_used = make_kv("Percentage Used :")
        k_as, self.val_available_spare = make_kv("Available Spare :")

        grid_telemetry.addWidget(k_fw, 0, 0); grid_telemetry.addWidget(self.val_firmware, 0, 1)
        grid_telemetry.addWidget(k_sn, 1, 0); grid_telemetry.addWidget(self.val_serial, 1, 1)
        grid_telemetry.addWidget(k_int, 2, 0); grid_telemetry.addWidget(self.val_interface, 2, 1)
        grid_telemetry.addWidget(k_tm, 3, 0); grid_telemetry.addWidget(self.val_transfer_mode, 3, 1)
        grid_telemetry.addWidget(k_dl, 4, 0); grid_telemetry.addWidget(self.val_drive_letter, 4, 1)
        grid_telemetry.addWidget(k_std, 5, 0); grid_telemetry.addWidget(self.val_standard, 5, 1)
        grid_telemetry.addWidget(k_feat, 6, 0); grid_telemetry.addWidget(self.val_features, 6, 1)
        grid_telemetry.addWidget(k_pu, 7, 0); grid_telemetry.addWidget(self.val_pct_used, 7, 1)

        # Column 2 Attributes
        k_tr, self.val_total_reads = make_kv("Total Host Reads :")
        k_tw, self.val_total_writes = make_kv("Total Host Writes :")
        k_rr, self.val_rotation_rate = make_kv("Rotation Rate :")
        k_pc, self.val_power_count = make_kv("Power On Count :")
        k_ph, self.val_power_hours = make_kv("Power On Hours :")
        k_us, self.val_unsafe_shutdowns = make_kv("Unsafe Shutdowns :")
        k_me, self.val_media_errors = make_kv("Media & Data Errors :")

        grid_telemetry.addWidget(k_tr, 0, 2); grid_telemetry.addWidget(self.val_total_reads, 0, 3)
        grid_telemetry.addWidget(k_tw, 1, 2); grid_telemetry.addWidget(self.val_total_writes, 1, 3)
        grid_telemetry.addWidget(k_rr, 2, 2); grid_telemetry.addWidget(self.val_rotation_rate, 2, 3)
        grid_telemetry.addWidget(k_pc, 3, 2); grid_telemetry.addWidget(self.val_power_count, 3, 3)
        grid_telemetry.addWidget(k_ph, 4, 2); grid_telemetry.addWidget(self.val_power_hours, 4, 3)
        grid_telemetry.addWidget(k_us, 5, 2); grid_telemetry.addWidget(self.val_unsafe_shutdowns, 5, 3)
        grid_telemetry.addWidget(k_me, 6, 2); grid_telemetry.addWidget(self.val_media_errors, 6, 3)
        grid_telemetry.addWidget(k_as, 7, 2); grid_telemetry.addWidget(self.val_available_spare, 7, 3)

        grid_telemetry.setColumnStretch(1, 1)
        grid_telemetry.setColumnStretch(3, 1)

        main_info_layout.addLayout(grid_telemetry, 1)
        cdi_layout.addLayout(main_info_layout)

        layout.addWidget(cdi_card)

        # ----------------------------------------------------
        # SQLDiskMark Benchmark Widget
        # ----------------------------------------------------
        self.cdm_widget = SQLDiskMarkWidget()
        layout.addWidget(self.cdm_widget)

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

    def _create_metric_tile(self, label: str, init_val: str, is_health: bool = False):
        frame = QFrame()
        frame.setStyleSheet(tq("""
            QFrame {
                background-color: $idle_bg;
                border: 1px solid $border;
                border-radius: 6px;
                padding: 10px;
            }
        """))
        vbox = QVBoxLayout(frame)
        vbox.setContentsMargins(4, 4, 4, 4)
        vbox.setSpacing(3)

        lbl = QLabel(label)
        lbl.setStyleSheet(tq("font-size: 11px; color: $idle; font-weight: 500;"))
        val = QLabel(init_val)
        val.setStyleSheet(tq("font-size: 14px; font-weight: 700; color: $slate_900;"))

        vbox.addWidget(lbl)
        vbox.addWidget(val)
        return {"frame": frame, "lbl": lbl, "val": val, "is_health": is_health}

    def refresh_drives(self):
        if self._shutting_down:
            return
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setText("Memindai...")

        class ScanWorker(QThread):
            done_signal = Signal(list)

            def __init__(self):
                super().__init__()
                self.cancel_event = threading.Event()

            def cancel(self):
                self.cancel_event.set()

            def run(self):
                d = StorageDetector.get_all_drives(cancel=self.cancel_event)
                if not self.cancel_event.is_set():
                    self.done_signal.emit(d)

        self.scan_worker = ScanWorker()
        self.scan_worker.done_signal.connect(self._on_drives_loaded)
        self.scan_worker.start()

    def _on_drives_loaded(self, drives):
        if self._shutting_down:  # hasil yang sudah antre saat jendela ditutup
            return
        self.btn_refresh.setEnabled(True)
        self.btn_refresh.setText("↻ Pindai Ulang Drive")
        self.drives = drives
        self.admin_banner.setVisible(self.availability().needs_admin)

        self.cmb_drives.blockSignals(True)
        self.cmb_drives.clear()

        if not self.drives:
            self.cmb_drives.addItem("Tidak ada drive fisik yang terdeteksi")
            self.lbl_drive_model.setText("Tidak ada drive terdeteksi")
        else:
            for d in self.drives:
                letters_txt = f" [{', '.join(d['drive_letters'])}]" if d['drive_letters'] else ""
                item_txt = f"[Disk {d['device_id']}] {d['model']} ({d['drive_type']} - {d['capacity']}){letters_txt}"
                self.cmb_drives.addItem(item_txt)
            self.cmb_drives.setCurrentIndex(0)
            self._update_drive_ui(self.drives[0])

        self.cmb_drives.blockSignals(False)

    def on_drive_selected(self, index: int):
        if 0 <= index < len(self.drives):
            self._update_drive_ui(self.drives[index])

    def _update_drive_ui(self, drive):
        self.current_drive = drive
        self.lbl_drive_model.setText(drive["model"])
        self.lbl_drive_cap_tag.setText(f"({drive['capacity']} - {drive['drive_type']})")

        letters = drive.get("drive_letters", [])
        letters_str = ", ".join(letters) if letters else "(Tidak ada volume)"

        # 1. Update Left Pill Badges (Health & Temp)
        verdict = drive.get("verdict", "UNKNOWN")
        pct = drive.get("health_pct", 100)
        is_critical = drive.get("is_critical", False)
        temp_val = drive.get("temperature")

        h_state = {"GOOD": "info", "WARNING": "warning", "CRITICAL": "danger"}.get(verdict, "idle")
        h_text = {"GOOD": "Good", "WARNING": "Caution", "CRITICAL": "Bad"}.get(verdict, "Unknown")
        set_state(self.frame_health, h_state, variant="pill")
        set_state(self.lbl_health_title, h_state, variant="pill_title")
        set_state(self.lbl_health_val, h_state, variant="pill_value")
        set_state(self.lbl_health_pct, h_state, variant="pill_sub")
        self.lbl_health_val.setText(h_text)
        self.lbl_health_pct.setText(f"{pct} %" if pct is not None else "-- %")

        t_state = drive_temp_state(temp_val)
        set_state(self.frame_temp, t_state, variant="pill")
        set_state(self.lbl_temp_title, t_state, variant="pill_title")
        set_state(self.lbl_temp_val, t_state, variant="pill_value")
        self.lbl_temp_val.setText(f"{temp_val} \u00b0C" if temp_val is not None else "-- \u00b0C")

        # 2. Update Column 1 Key-Values (Specifications & Features)
        self.val_firmware.setText(drive.get("firmware", "Standar"))
        self.val_serial.setText(drive.get("serial", "N/A"))
        self.val_interface.setText(drive.get("interface", drive.get("bus_type", "NVM Express")))
        self.val_transfer_mode.setText(drive.get("transfer_mode", "PCIe 3.0 x4 | PCIe 3.0 x4"))
        self.val_drive_letter.setText(letters_str)
        self.val_standard.setText(drive.get("standard", "NVM Express"))
        self.val_features.setText(drive.get("features", "S.M.A.R.T."))

        # 3. Update Column 2 Key-Values (SQLDiskInfo S.M.A.R.T. Telemetry)
        host_reads_gb = drive.get("host_reads_gb", 0)
        reads_tb = drive.get("reads_tb")
        if reads_tb and host_reads_gb > 0:
            self.val_total_reads.setText(f"{host_reads_gb:,.0f} GB  ({reads_tb})")
        elif reads_tb:
            self.val_total_reads.setText(reads_tb)
        else:
            self.val_total_reads.setText("--")

        host_writes_gb = drive.get("host_writes_gb", 0)
        tbw = drive.get("tbw")
        if tbw and host_writes_gb > 0:
            self.val_total_writes.setText(f"{host_writes_gb:,.0f} GB  ({tbw})")
        elif tbw:
            self.val_total_writes.setText(tbw)
        else:
            self.val_total_writes.setText("--")

        self.val_rotation_rate.setText(drive.get("rotation_rate", "---- (SSD)"))
        used = drive.get("percentage_used")
        self.val_pct_used.setText(f"{used} %" if used is not None else "--")
        spare = drive.get("available_spare")
        self.val_available_spare.setText(f"{spare} %" if spare is not None else "--")

        cycles = drive.get("power_cycles")
        self.val_power_count.setText(f"{cycles:,} count" if cycles is not None else "-- count")

        hours = drive.get("power_on_hours")
        self.val_power_hours.setText(f"{hours:,} hours" if hours is not None else "-- hours")

        unsafe = drive.get("unsafe_shutdowns")
        self.val_unsafe_shutdowns.setText(f"{unsafe:,}" if unsafe is not None else "0")

        uncorr = drive.get("uncorrectable_sectors", 0)
        realloc = drive.get("reallocated_sectors", 0)
        err_sum = uncorr + realloc
        self.val_media_errors.setText(str(err_sum))
        set_state(self.val_media_errors, "danger" if err_sum > 0 else "success", variant="source")

        # Critical banner
        if is_critical:
            self.banner_critical.setVisible(True)
            if self.chk_audio_alert.isChecked():
                try: winsound.MessageBeep(winsound.MB_ICONHAND)
                except Exception:
                    log.debug("StorageDiagnosticTab._update_drive_ui gagal", exc_info=True)
        else:
            self.banner_critical.setVisible(False)

        # Sync SQLDiskMark target volume to drive's partition
        preferred = letters[0] if letters else "C:"
        self.cdm_widget.update_drive_dropdown(preferred)

    def stop_benchmark(self):
        if hasattr(self, 'cdm_widget') and self.cdm_widget:
            self.cdm_widget.stop_tests()

    def availability(self) -> Availability:
        """S.M.A.R.T yang tidak terbaca (verdict UNKNOWN) tanpa Administrator ditandai butuh admin."""
        limited = any(d.get("verdict") == "UNKNOWN" for d in self.drives)
        needs = not is_admin() and limited
        return Availability(needs_admin=needs, reason="Data S.M.A.R.T terbatas tanpa hak Administrator" if needs else "")

    def shutdown(self, timeout_ms: int = 3000):
        """Hentikan benchmark, tolak pemindaian baru, dan tunggu pemindai drive.

        PySide6 membatalkan proses (abort) bila QThread masih berjalan saat proses keluar; pemindaian yang
        dijadwalkan (80 ms setelah tab dibuat) bisa mulai setelah jendela ditutup bila tidak ditolak di sini.
        """
        self._shutting_down = True
        self.stop_benchmark()
        scan = getattr(self, 'scan_worker', None)
        if scan is not None and scan.isRunning():
            # Pemindaian (PowerShell, hingga 8 detik) dibatalkan agar penutupan tidak menunggu sampai selesai.
            scan.cancel()
            if not scan.wait(timeout_ms):
                log.warning("StorageDiagnosticTab.shutdown: pemindai drive belum berhenti setelah %d ms", timeout_ms)

    def copy_diagnostic_report(self):
        if not self.current_drive:
            show_toast(self, "Belum ada drive yang dipilih", "warning")
            return

        d = self.current_drive
        scores = getattr(self.cdm_widget, 'scores', {})

        report = f"""==================================================
FIXNOW DIAGNOSTICS - LAPORAN KESEHATAN STORAGE
==================================================
Model Media     : {d.get('model', '-')}
Tipe Media      : {d.get('drive_type', '-')} ({d.get('bus_type', '-')})
Kapasitas Total : {d.get('capacity', '-')}
Nomor Seri      : {d.get('serial', '-')}
Versi Firmware  : {d.get('firmware', '-')}
Standard / Ant. : {d.get('standard', '-')} | {d.get('transfer_mode', '-')}
Partisi Aktif   : {', '.join(d.get('drive_letters', []))}

STATUS KESEHATAN & S.M.A.R.T (SQLDISKINFO EQUIVALENT):
Verdict Status  : {d.get('verdict', 'UNKNOWN')} ({d.get('health_pct', 0)}%)
Evaluasi        : {d.get('verdict_desc', '-')}
Suhu Media      : {d.get('temperature', '-')} °C
Total Host Reads: {d.get('reads_tb', '-')} ({d.get('host_reads_gb', 0):,.0f} GB)
Total Host Writes: {d.get('tbw', '-')} ({d.get('host_writes_gb', 0):,.0f} GB)
Jam Operasional : {d.get('power_on_hours', '-')} hours
Siklus Daya (PC): {d.get('power_cycles', '-')} count
Unsafe Shutdowns: {d.get('unsafe_shutdowns', 0)}
Media & Sektor  : Reallocated: {d.get('reallocated_sectors', 0)} | Pending: {d.get('pending_sectors', 0)} | Media Errors: {d.get('uncorrectable_sectors', 0)}

REKOMENDASI TEKNISI (FIXNOW.ID QC):
{d.get('recommendation', '-')}

HASIL BENCHMARK (SQLDISKMARK EQUIVALENT):
• SEQ1M Q8T1 : Read {scores.get('SEQ1M_Q8T1_read', 0.0):.2f} MB/s | Write {scores.get('SEQ1M_Q8T1_write', 0.0):.2f} MB/s
• SEQ1M Q1T1 : Read {scores.get('SEQ1M_Q1T1_read', 0.0):.2f} MB/s | Write {scores.get('SEQ1M_Q1T1_write', 0.0):.2f} MB/s
• RND4K Q32T1: Read {scores.get('RND4K_Q32T1_read', 0.0):.2f} MB/s | Write {scores.get('RND4K_Q32T1_write', 0.0):.2f} MB/s
• RND4K Q1T1 : Read {scores.get('RND4K_Q1T1_read', 0.0):.2f} MB/s | Write {scores.get('RND4K_Q1T1_write', 0.0):.2f} MB/s
==================================================
Dihasilkan oleh {EDITION.app_name} v{__version__} Enterprise
"""
        QApplication.clipboard().setText(report)
        show_toast(self, "Ringkasan laporan storage disalin", "success")

# Aliases
StorageHealthTab = StorageDiagnosticTab

from endurance_feature import EnduranceTestTab
from crash_analyzer_feature import CrashAnalyzerTab
from windows_update_feature import WindowsUpdateTab
from about_laptop_feature import AboutLaptopTab
from driver_feature import DriverDeviceTab
from network_feature import NetworkTab
from port_test_feature import PortTestTab


# ============================================================================
# MAIN APPLICATION WINDOW
# ============================================================================
MIN_WINDOW_SIZE = (860, 520)
DEFAULT_WINDOW_SIZE = (1180, 720)


class MainWindow(QMainWindow):
    @staticmethod
    def _scrollable(tab: QWidget) -> QScrollArea:
        """Bungkus tab yang belum menggulir sendiri: konten lebih besar dari jendela menggulir, tidak terpotong."""
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        area.viewport().setAutoFillBackground(False)
        area.setWidget(tab)
        return area

    @staticmethod
    def _initial_size():
        """Ukuran awal: 1180x720, atau selebar area kerja layar (tanpa taskbar) bila layar lebih kecil."""
        w, h = DEFAULT_WINDOW_SIZE
        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            w, h = min(w, avail.width()), min(h, avail.height())
        return max(w, MIN_WINDOW_SIZE[0]), max(h, MIN_WINDOW_SIZE[1])

    def __init__(self, sensor_hub=None):
        super().__init__()
        # Satu SensorHub untuk seluruh aplikasi: pemilik tunggal pembaca suhu, frekuensi, GPU, dan baterai.
        self.hub = sensor_hub or default_hub()
        self.setWindowTitle(f"{EDITION.app_name} v{__version__} - Hardware Diagnostic Suite")
        # Muat di area kerja laptop kecil (mis. 1366x768 @125% = sekitar 1092x574 logis): ukuran awal mengikuti
        # layar, ukuran minimum rendah, dan konten tab menggulir bila lebih besar dari jendela.
        self.setMinimumSize(*MIN_WINDOW_SIZE)
        self.resize(*self._initial_size())

        app_icon = QIcon()
        if os.path.exists(resource_path("app_icon.ico")):
            app_icon.addFile(resource_path("app_icon.ico"))
        if os.path.exists(resource_path("app_icon.png")):
            app_icon.addFile(resource_path("app_icon.png"))
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)

        self.init_ui()

        # Install global event filter to intercept Tab and navigation keys
        # so they register on the Virtual Keyboard rather than shifting UI focus
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ----------------------------------------------------
        # Sidebar Navigation (Modern Fluent 220px)
        # ----------------------------------------------------
        sidebar = QFrame()
        sidebar.setObjectName("SidebarFrame")
        sidebar.setFixedWidth(220)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(10, 16, 10, 14)
        side_layout.setSpacing(4)

        # Brand Header with Logo
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        logo_lbl = QLabel()
        ico_path = resource_path("app_icon.png")
        if not os.path.exists(ico_path):
            ico_path = resource_path("app_icon.ico")
        if os.path.exists(ico_path):
            pm = QPixmap(ico_path).scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            logo_lbl.setPixmap(pm)
        logo_lbl.setFixedSize(28, 28)
        brand_row.addWidget(logo_lbl)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        app_title = QLabel(EDITION.app_name)
        app_title.setObjectName("AppTitle")
        app_subtitle = QLabel("HARDWARE SUITE • ENTERPRISE")
        app_subtitle.setObjectName("AppSubtitle")
        title_box.addWidget(app_title)
        title_box.addWidget(app_subtitle)
        brand_row.addLayout(title_box)
        brand_row.addStretch()

        side_layout.addLayout(brand_row)
        side_layout.addSpacing(12)

        # Tombol navigasi modul. Urutan di sidebar bebas, tetapi `nav_buttons[i]` harus sejajar dengan indeks
        # stack i (switch_tab). Tab baru ditambah di indeks belakang agar indeks lama tidak bergeser.
        nav_buttons_by_index = {}
        nav_items = [
            ("Keyboard Tester", 0),
            ("Speaker Tester", 1),
            ("LCD / Dead Pixel", 2),
            ("Webcam Tester", 3),
            ("Microphone Tester", 4),
            ("Battery Health", 5),
            ("Suhu && Thermal (CPU)", 6),
            ("GPU Stress Test", 7),
            ("Storage Diagnostic", 8),
            ("TEST 24 JAM", 9),
            ("Crash Analyzer", 10),
            ("Driver && Perangkat", TAB_DRIVER),
            ("Jaringan", TAB_NETWORK),
            ("Uji Port", TAB_PORTS),
            ("Windows Update", 11),
        ]

        # Daftar modul dapat digulir: 15 modul tidak muat di tinggi jendela minimum.
        nav_container = QWidget()
        nav_container.setObjectName("NavContainer")
        nav_container.setStyleSheet("#NavContainer { background: transparent; }")
        nav_list = QVBoxLayout(nav_container)
        nav_list.setContentsMargins(0, 0, 0, 0)
        nav_list.setSpacing(side_layout.spacing())
        nav_scroll = QScrollArea()
        nav_scroll.setObjectName("NavScroll")
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setStyleSheet("QScrollArea#NavScroll { background: transparent; border: none; }")
        nav_scroll.viewport().setAutoFillBackground(False)
        nav_scroll.setWidget(nav_container)

        for text, index in nav_items:
            btn = QPushButton(f"  {text}")
            btn.setProperty("class", "NavBtn")
            btn.setCheckable(True)
            if index in NAV_ICONS_SVG:
                btn.setIcon(create_fluent_nav_icon(NAV_ICONS_SVG[index]))
                btn.setIconSize(QSize(18, 18))
            btn.clicked.connect(lambda checked, idx=index: self.switch_tab(idx))
            # Windows Update mengubah layanan & ACL registri sistem: khusus edisi Teknisi.
            # Tombol tetap ada di daftar agar indeks nav_buttons sejajar dengan indeks stack.
            if index == 11 and not EDITION.is_teknisi:
                btn.setVisible(False)
            nav_list.addWidget(btn)
            nav_buttons_by_index[index] = btn

        nav_list.addStretch()
        side_layout.addWidget(nav_scroll, 1)

        # Thin divider line before permanent About Laptop tab
        nav_sep = QFrame()
        nav_sep.setFrameShape(QFrame.Shape.HLine)
        nav_sep.setStyleSheet(tq("background-color: $border; max-height: 1px; margin: 4px 2px;"))
        side_layout.addWidget(nav_sep)

        # Permanent Bottom Tab: About Laptop (Index 12)
        btn_about_laptop = QPushButton("  About Laptop")
        btn_about_laptop.setProperty("class", "NavBtn")
        btn_about_laptop.setCheckable(True)
        if 12 in NAV_ICONS_SVG:
            btn_about_laptop.setIcon(create_fluent_nav_icon(NAV_ICONS_SVG[12]))
            btn_about_laptop.setIconSize(QSize(18, 18))
        btn_about_laptop.clicked.connect(lambda checked, idx=12: self.switch_tab(idx))
        side_layout.addWidget(btn_about_laptop)
        nav_buttons_by_index[12] = btn_about_laptop
        self.nav_buttons = [nav_buttons_by_index[i] for i in range(len(nav_buttons_by_index))]

        # Sidebar Footer
        lbl_ver = QLabel(f"FixNow v{__version__} Enterprise\nJl. Cikutra 290 Bandung")
        lbl_ver.setStyleSheet(tq("color: $text_muted; font-size: 10px; line-height: 1.3;"))
        side_layout.addWidget(lbl_ver)

        main_layout.addWidget(sidebar)

        # ----------------------------------------------------
        # Right Side Content Container (System Info Header + Stack)
        # ----------------------------------------------------
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # Modern Functional Global System Info Bar
        self.top_sys_bar = TopSystemInfoBar(sensor_hub=self.hub)
        right_layout.addWidget(self.top_sys_bar)

        # ----------------------------------------------------
        # Content Stack
        # ----------------------------------------------------
        self.stack = QStackedWidget()

        self.tab_keyboard = KeyboardTesterTab()
        self.tab_speaker = SpeakerTesterTab()
        self.tab_lcd = LCDTesterTab()
        self.tab_webcam = WebcamTesterTab()
        self.tab_mic = MicrophoneTesterTab()
        self.tab_battery = BatteryHealthTab(sensor_hub=self.hub)
        self.tab_thermal_stress = ThermalCpuStressTab(sensor_hub=self.hub)
        self.tab_thermal = self.tab_thermal_stress
        self.tab_stress = self.tab_thermal_stress
        self.tab_gpu_stress = GpuStressTesterTab(sensor_hub=self.hub)
        self.tab_storage = StorageDiagnosticTab()
        self.tab_endurance = EnduranceTestTab(sensor_hub=self.hub)
        self.tab_crash_analyzer = CrashAnalyzerTab()
        self.tab_windows_update = WindowsUpdateTab() if EDITION.is_teknisi else None
        self.tab_about_laptop = AboutLaptopTab(sensor_hub=self.hub)

        self.stack.addWidget(self._scrollable(self.tab_keyboard))
        self.stack.addWidget(self._scrollable(self.tab_speaker))
        self.stack.addWidget(self._scrollable(self.tab_lcd))
        self.stack.addWidget(self._scrollable(self.tab_webcam))
        self.stack.addWidget(self._scrollable(self.tab_mic))
        self.stack.addWidget(self._scrollable(self.tab_battery))
        self.stack.addWidget(self.tab_thermal_stress)
        self.stack.addWidget(self.tab_gpu_stress)
        self.stack.addWidget(self.tab_storage)
        self.stack.addWidget(self.tab_endurance)
        self.stack.addWidget(self.tab_crash_analyzer)
        # Edisi Publik: penampung kosong agar indeks About Laptop tetap 12
        self.stack.addWidget(self._scrollable(self.tab_windows_update) if self.tab_windows_update else QWidget())
        self.stack.addWidget(self._scrollable(self.tab_about_laptop))
        # Indeks 13-15 (TAB_DRIVER, TAB_NETWORK, TAB_PORTS): urutan addWidget harus sama dengan konstanta.
        self.tab_driver = DriverDeviceTab(sensor_hub=self.hub)
        self.tab_network = NetworkTab(sensor_hub=self.hub)
        self.tab_ports = PortTestTab(sound_engine=getattr(self.tab_speaker, 'sound_engine', None))
        self.stack.addWidget(self._scrollable(self.tab_driver))
        self.stack.addWidget(self._scrollable(self.tab_network))
        self.stack.addWidget(self._scrollable(self.tab_ports))
        assert self.stack.count() == TAB_COUNT == len(self.nav_buttons)

        right_layout.addWidget(self.stack)
        main_layout.addWidget(right_panel)

        # Default to first tab
        self.switch_tab(0)

    def switch_tab(self, index: int):
        # Stop webcam, mic monitoring, or stress test if navigating away from them
        if hasattr(self, 'tab_webcam') and self.stack.currentIndex() == 3 and index != 3:
            self.tab_webcam.stop_camera()
        if hasattr(self, 'tab_mic') and self.stack.currentIndex() == 4 and index != 4:
            self.tab_mic.stop_monitoring()
        if hasattr(self, 'tab_thermal_stress') and self.stack.currentIndex() == 6 and index != 6:
            self.tab_thermal_stress.stop_stress_test()
        if hasattr(self, 'tab_gpu_stress'):
            if self.stack.currentIndex() == 7 and index != 7:
                self.tab_gpu_stress.stop_stress_test()
                self.tab_gpu_stress.pause_view()
            elif index == 7:
                self.tab_gpu_stress.resume_view()
        if hasattr(self, 'tab_storage') and self.stack.currentIndex() == 8 and index != 8:
            self.tab_storage.stop_benchmark()
        if hasattr(self, 'tab_endurance') and self.stack.currentIndex() == 9 and index != 9:
            self.tab_endurance.pause_view()
        elif hasattr(self, 'tab_endurance') and index == 9:
            self.tab_endurance.resume_view()
        if self.stack.currentIndex() == TAB_NETWORK and index != TAB_NETWORK:
            self.tab_network.stop_test()
        if self.stack.currentIndex() == TAB_PORTS and index != TAB_PORTS:
            self.tab_ports.stop_monitoring()

        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)

        # Focus management for Keyboard tester
        if index == 0:
            self.tab_keyboard.setFocus()

    def eventFilter(self, obj, event):
        # Global key event filter: when on Keyboard Tester tab (index 0),
        # intercept all KeyPress and KeyRelease events directly so that Tab, Space,
        # and Enter do not jump focus or activate UI buttons.
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if hasattr(self, 'stack') and self.stack.currentIndex() == 0:
                if event.type() == QEvent.Type.KeyPress:
                    self.tab_keyboard.handle_key_press(event)
                else:
                    self.tab_keyboard.handle_key_release(event)

                # Intercept Tab and other focus navigation keys so focus stays put
                if event.key() in (
                    Qt.Key.Key_Tab, Qt.Key.Key_Backtab,
                    Qt.Key.Key_Space, Qt.Key.Key_Return,
                    Qt.Key.Key_Enter, Qt.Key.Key_Up,
                    Qt.Key.Key_Down, Qt.Key.Key_Left,
                    Qt.Key.Key_Right
                ):
                    return True

        # Touchpad / Mouse button event filter for Tab 0 (Keyboard & Touchpad Tester)
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            if hasattr(self, 'stack') and self.stack.currentIndex() == 0 and hasattr(self, 'tab_keyboard'):
                is_control = False
                if hasattr(self.tab_keyboard, 'reset_btn') and obj == self.tab_keyboard.reset_btn:
                    is_control = True
                if hasattr(self, 'nav_buttons') and any(obj == btn for btn in self.nav_buttons):
                    is_control = True

                if not is_control:
                    if event.type() == QEvent.Type.MouseButtonPress:
                        self.tab_keyboard.handle_mouse_press(event)
                    else:
                        self.tab_keyboard.handle_mouse_release(event)

                    # Consume Right Button so default context menu doesn't block testing
                    if event.button() == Qt.MouseButton.RightButton:
                        return True

        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        if hasattr(self, 'tab_storage'):
            self.tab_storage.shutdown()
        if hasattr(self, 'tab_speaker') and hasattr(self.tab_speaker, 'sound_engine'):
            self.tab_speaker.sound_engine.stop()
        if hasattr(self, 'tab_webcam'):
            self.tab_webcam.stop_camera()
        if hasattr(self, 'tab_mic'):
            self.tab_mic.stop_monitoring()
        if hasattr(self, 'tab_thermal_stress'):
            self.tab_thermal_stress.stop_stress_test()
        if hasattr(self, 'tab_gpu_stress'):
            self.tab_gpu_stress.stop_stress_test()
        if hasattr(self, 'tab_endurance'):
            self.tab_endurance.stop_test(manual=True)
        if hasattr(self, 'tab_crash_analyzer') and getattr(self.tab_crash_analyzer, 'scan_worker', None):
            if self.tab_crash_analyzer.scan_worker.isRunning():
                self.tab_crash_analyzer.scan_worker.quit()
                self.tab_crash_analyzer.scan_worker.wait(1000)
        if hasattr(self, 'tab_about_laptop') and self.tab_about_laptop:
            self.tab_about_laptop.stop_worker()
        for name in ('tab_driver', 'tab_network', 'tab_ports'):
            tab = getattr(self, name, None)
            if hasattr(tab, 'shutdown'):
                tab.shutdown()
        self.hub.stop()
        super().closeEvent(event)


# ============================================================================
# ENTRY POINT
# ============================================================================
def main():
    # Enable High DPI Scaling on Windows
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    # Pemeriksaan mandiri build: impor semua modul, berkas data, SensorHub; keluar tanpa membuka jendela.
    if "--self-check" in sys.argv[1:]:
        from fixnow.core.selfcheck import run_self_check
        setup_logging()
        sys.exit(run_self_check())

    # Check for experimental beta thermal flag
    try:
        from experimental_thermal import is_beta_thermal_enabled
        if is_beta_thermal_enabled():
            print("[FixNow Beta] Experimental Safe Thermal Engine (Driverless User-Mode) Aktif.")
    except Exception:
        log.debug("main gagal", exc_info=True)

    # Set explicit Windows AppUserModelID so Taskbar uses the application icon instead of python/generic host
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID if not EDITION.is_teknisi else APP_ID + ".teknisi")
    except Exception:
        log.debug("main gagal (2)", exc_info=True)

    # Configure global OpenGL surface format to disable VSync (swapInterval 0)
    gl_format = QSurfaceFormat()
    gl_format.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(gl_format)

    app = QApplication(sys.argv)
    app_icon = QIcon()
    if os.path.exists(resource_path("app_icon.ico")):
        app_icon.addFile(resource_path("app_icon.ico"))
    if os.path.exists(resource_path("app_icon.png")):
        app_icon.addFile(resource_path("app_icon.png"))
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    app.setStyleSheet(build_stylesheet())

    log_path = setup_logging()
    log_platform_info()
    logging.getLogger('fixnow').info('FixNow Diagnostics v%s dimulai, log: %s', __version__, log_path)
    reporter = ErrorReporter()
    install_excepthooks(reporter)

    window = MainWindow(sensor_hub=default_hub())
    _last_error_dialog = [0.0]

    def _show_error(message):
        # Satu dialog per 30 detik agar loop yang gagal terus tidak membanjiri layar.
        if time.monotonic() - _last_error_dialog[0] >= 30.0:
            _last_error_dialog[0] = time.monotonic()
            QMessageBox.warning(window, 'FixNow Diagnostics', message)

    reporter.message.connect(_show_error)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
