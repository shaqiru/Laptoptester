"""
Laptop Hardware Tester - Desktop Application
Tech Stack: Python, PySide6, psutil, wmi, winsound
Designed for Windows 10/11 with Modern Dark Fluent UI.
"""

import logging
import sys

from fixnow.__version__ import __version__, APP_ID
from fixnow.core.logging_setup import ErrorReporter, install_excepthooks, setup_logging
from fixnow.core.paths import logs_dir
import os
import math
import time
import struct
import io
import wave
import tempfile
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
from datetime import datetime

# GUI Framework: PySide6
from PySide6.QtCore import Qt, QTimer, Signal, QSize, QEvent, QThread, QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QBrush, QPen, QKeyEvent, QMouseEvent, QPixmap, QSurfaceFormat
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QPushButton, QLabel, QFrame, QProgressBar,
    QGridLayout, QScrollArea, QSizePolicy, QDialog, QMessageBox,
    QComboBox, QGraphicsDropShadowEffect, QCheckBox
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtMultimedia import (
    QMediaDevices, QCamera, QMediaCaptureSession, QAudioFormat, QAudioSource
)
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtOpenGLWidgets import QOpenGLWidget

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


def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    base_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.path.abspath(".")
    file_path = os.path.join(base_dir, relative_path)
    if os.path.exists(file_path):
        return file_path
    return os.path.join(os.path.abspath("."), relative_path)


# ============================================================================
# APPLICATION STYLESHEET (QSS)
# ============================================================================
# ============================================================================
# BRAND COLOR TOKENS (FIXNOW.ID OFFICIAL PALETTE)
# ============================================================================
COLOR_OCEAN_BLUE   = "#0169E9"  # Primary interactive accent, active pill border
COLOR_PURE_WHITE   = "#FFFFFF"  # Card surfaces, inputs, light button fills
COLOR_CLOVER_GREEN = "#25D366"  # Health GOOD status, WhatsApp hotline badge
COLOR_JET_BLACK    = "#000000"  # Main typography, headers, primary metric values
COLOR_CHALK_WHITE  = "#F4F4F4"  # Canvas window background, sidebar background
COLOR_SLATE_TEXT   = "#5A6578"  # Secondary text, metric descriptions, units
COLOR_SLATE_BORDER = "#E2E8F0"  # Subtle borders on cards and dividers
COLOR_AMBER_WARN   = "#D97706"  # Warning status, high temperature
COLOR_CRIMSON_DANGER = "#DC2626"# Danger status, critical errors, stop buttons

MODERN_STYLE = """
QMainWindow, QDialog {
    background-color: #F4F4F4;
    color: #000000;
    font-family: 'Segoe UI', -apple-system, sans-serif;
}

QWidget {
    color: #000000;
    font-family: 'Segoe UI', -apple-system, sans-serif;
}

#SidebarFrame {
    background-color: #F4F4F4;
    border-right: 1px solid #E2E8F0;
}

#AppTitle {
    font-size: 13px;
    font-weight: 800;
    color: #000000;
    letter-spacing: 0.3px;
}

#AppSubtitle {
    font-size: 9px;
    font-weight: 700;
    color: #0169E9;
    letter-spacing: 0.8px;
}

QPushButton.NavBtn {
    background-color: transparent;
    color: #4A5568;
    border: none;
    border-radius: 6px;
    padding: 10px 12px;
    text-align: left;
    font-size: 12px;
    font-weight: 500;
}

QPushButton.NavBtn:hover {
    background-color: #EBEBEB;
    color: #000000;
}

QPushButton.NavBtn:checked {
    background-color: #FFFFFF;
    color: #0169E9;
    font-weight: 700;
    border-left: 3px solid #0169E9;
}

#TopSystemInfoBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}

#BannerTag {
    font-size: 10px;
    font-weight: 700;
    color: #5A6578;
    letter-spacing: 1px;
}

#BannerBrand {
    font-size: 14px;
    font-weight: 700;
    color: #000000;
}

#BannerLoc {
    font-size: 12px;
    font-weight: 500;
    color: #5A6578;
}

#BannerPhone {
    font-size: 14px;
    font-weight: 700;
    color: #25D366;
}

QFrame.Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 14px;
}

QLabel.CardTitle {
    font-size: 14px;
    font-weight: 700;
    color: #000000;
}

QLabel.MetricValue {
    font-size: 26px;
    font-weight: 700;
    color: #000000;
}

QLabel.MetricLabel {
    font-size: 11px;
    color: #5A6578;
    font-weight: 600;
}

QPushButton.PrimaryBtn {
    background-color: #0169E9;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.PrimaryBtn:hover {
    background-color: #0059C6;
}

QPushButton.PrimaryBtn:pressed {
    background-color: #004BB0;
}

QPushButton.SecondaryBtn {
    background-color: #FFFFFF;
    color: #000000;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.SecondaryBtn:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}

QPushButton.DangerBtn {
    background-color: #DC2626;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.DangerBtn:hover {
    background-color: #B91C1C;
}

QProgressBar {
    background-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 4px;
    text-align: center;
    color: #000000;
    font-weight: bold;
    height: 18px;
}

QProgressBar::chunk {
    background-color: #0169E9;
    border-radius: 3px;
}

QScrollArea {
    border: none;
    background-color: #F4F4F4;
}

QScrollArea > QWidget > QWidget {
    background-color: #F4F4F4;
}

QComboBox {
    background-color: #FFFFFF;
    color: #000000;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 12px 5px 10px;
    font-size: 12px;
    font-weight: 500;
}

QComboBox:hover {
    border-color: #0169E9;
    background-color: #FFFFFF;
}

QComboBox:focus {
    border: 1px solid #0169E9;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: none;
}

QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #5A6578;
    width: 0px;
    height: 0px;
    margin-right: 6px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #000000;
    selection-background-color: #0169E9;
    selection-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 4px;
    outline: none;
}

QScrollBar:vertical {
    border: none;
    background: #F4F4F4;
    width: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #CBD5E1;
    min-height: 24px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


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
            resource_path("Suara"),
            os.path.join(os.getcwd(), "Suara"),
            os.path.join(os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv[0] else __file__)), "Suara")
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
                ret = self.winmm.mciSendStringA(f'open "{full_path}" type mpegvideo alias {self.alias}'.encode('utf-8'), buf, 256, 0)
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


# Lucide-style Modern Vector Outline Icons for Navigation
NAV_ICONS_SVG = {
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
    11: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>' # About Laptop (Info / Spec)
}


def create_fluent_nav_icon(svg_path_data: str, size: int = 18) -> QIcon:
    """Membuat multi-state QIcon berbasis vektor SVG yang berubah warna saat aktif/hover."""
    icon = QIcon()
    for stroke, state in [('#4A5568', QIcon.State.Off), ('#0169E9', QIcon.State.On)]:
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
        lbl_app.setStyleSheet("font-size: 20px; font-weight: 800; color: #000000;")
        lbl_ver = QLabel(f"Version {__version__} Enterprise • Diagnostic & Benchmarking Suite")
        lbl_ver.setStyleSheet("font-size: 11px; font-weight: 600; color: #0169E9;")
        title_col.addWidget(lbl_app)
        title_col.addWidget(lbl_ver)
        brand_box.addLayout(title_col)
        brand_box.addStretch()
        layout.addLayout(brand_box)

        # Service Card
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                padding: 16px;
            }
        """)
        c_layout = QVBoxLayout(card)
        c_layout.setSpacing(10)

        lbl_serv_title = QLabel("PUSAT SERVIS & DIAGNOSTIK LAPTOP")
        lbl_serv_title.setStyleSheet("font-size: 10px; font-weight: 700; color: #5A6578; letter-spacing: 0.8px;")
        c_layout.addWidget(lbl_serv_title)

        lbl_brand_name = QLabel("FIXNOW.id Bandung")
        lbl_brand_name.setStyleSheet("font-size: 16px; font-weight: 700; color: #000000;")
        c_layout.addWidget(lbl_brand_name)

        lbl_addr = QLabel("📍 Jl. Cikutra No. 290, Sukapada, Cibeunying Kidul, Kota Bandung")
        lbl_addr.setStyleSheet("font-size: 12px; color: #000000; line-height: 1.4;")
        lbl_addr.setWordWrap(True)
        c_layout.addWidget(lbl_addr)

        lbl_phone = QLabel("📞 WhatsApp / Hotline: 0851-3950-6080")
        lbl_phone.setStyleSheet("font-size: 12px; font-weight: 700; color: #25D366;")
        c_layout.addWidget(lbl_phone)

        lbl_hours = QLabel("⏱️ Jam Kerja: Senin – Sabtu, 09:00 – 20:00 WIB")
        lbl_hours.setStyleSheet("font-size: 11px; color: #5A6578;")
        c_layout.addWidget(lbl_hours)

        lbl_desc = QLabel("Spesialis: Motherboard repair, reballing chipset, penggantian LCD/keyboard, reparasi engsel patah, service thermal, dan recovery data.")
        lbl_desc.setStyleSheet("font-size: 11px; color: #5A6578; font-style: italic;")
        lbl_desc.setWordWrap(True)
        c_layout.addWidget(lbl_desc)

        layout.addWidget(card)
        layout.addStretch()

        # Action Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(12)

        btn_wa = QPushButton("Buka Chat WhatsApp")
        btn_wa.setProperty("class", "PrimaryBtn")
        btn_wa.setStyleSheet("background-color: #25D366; color: #FFFFFF; font-weight: 700; padding: 10px 18px; border-radius: 6px;")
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
            QMessageBox.warning(self, "Folder Log", f"Folder log tidak dapat dibuka: {logs_dir()}")


class TopSystemInfoBar(QFrame):
    """
    Header bar fungsional modern bergaya Fluent / Enterprise Desktop:
    Menampilkan spesifikasi sistem laptop yang sedang diuji secara real-time
    serta quick action 'Tentang FixNow'.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TopSystemInfoBar")
        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)

        specs = get_system_specs()

        # Device Model Badge
        b_model = QLabel(f"💻  {specs['model']}")
        b_model.setStyleSheet("font-size: 12px; font-weight: 700; color: #000000; background-color: #F8FAFC; border: 1px solid #E2E8F0; padding: 4px 10px; border-radius: 6px;")
        layout.addWidget(b_model)

        # CPU Spec
        b_cpu = QLabel(f"⚡  {specs['cpu']}")
        b_cpu.setStyleSheet("font-size: 11px; font-weight: 600; color: #000000; background-color: #F8FAFC; border: 1px solid #E2E8F0; padding: 4px 9px; border-radius: 6px;")
        layout.addWidget(b_cpu)

        # RAM Spec
        b_ram = QLabel(f"🧠  {specs['ram']}")
        b_ram.setStyleSheet("font-size: 11px; font-weight: 600; color: #000000; background-color: #F8FAFC; border: 1px solid #E2E8F0; padding: 4px 9px; border-radius: 6px;")
        layout.addWidget(b_ram)

        # OS Spec
        b_os = QLabel(f"🪟  {specs['os']}")
        b_os.setStyleSheet("font-size: 11px; font-weight: 500; color: #5A6578; background-color: #F8FAFC; border: 1px solid #E2E8F0; padding: 4px 9px; border-radius: 6px;")
        layout.addWidget(b_os)

        layout.addStretch()

        # FIXNOW.id Hotline Badge
        wa_badge = QLabel("💬 WA: 0851-3950-6080")
        wa_badge.setStyleSheet("font-size: 11px; font-weight: 700; color: #25D366; background-color: #E8FBF0; border: 1px solid #A7F3D0; padding: 4px 10px; border-radius: 6px;")
        layout.addWidget(wa_badge)

        # Cetak Laporan Laptop (PDF) Button
        btn_report = QPushButton("📄 Cetak Laporan (PDF)")
        btn_report.setStyleSheet("""
            QPushButton {
                background-color: #0169E9;
                color: #FFFFFF;
                border: 1px solid #0056C2;
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #0056C2;
            }
        """)
        btn_report.clicked.connect(self._open_export_report)
        layout.addWidget(btn_report)

        # About FixNow Button
        btn_about = QPushButton("ℹ️ Tentang FixNow")
        btn_about.setProperty("class", "SecondaryBtn")
        btn_about.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF;
                color: #000000;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #F8FAFC;
                border-color: #94A3B8;
            }
        """)
        btn_about.clicked.connect(self._open_about)
        layout.addWidget(btn_about)

    def _open_export_report(self):
        try:
            from report_generator import DiagnosticReportExportDialog
            dlg = DiagnosticReportExportDialog(self.window())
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

    def update_style(self):
        if self.is_active:
            self.setStyleSheet("""
                background-color: #0D9488;
                color: #F0FDFA;
                font-weight: 700;
                border: 1px solid #14B8A6;
                border-bottom: 2px solid #0F766E;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """)
        elif self.is_tested:
            self.setStyleSheet("""
                background-color: #115E59;
                color: #5EEAD4;
                font-weight: 700;
                border: 1px solid #14B8A6;
                border-bottom: 2px solid #0F766E;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """)
        elif self.is_accent:
            self.setStyleSheet("""
                background-color: #1E293B;
                color: #94A3B8;
                font-weight: 600;
                border: 1px solid #334155;
                border-bottom: 2px solid #1E293B;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """)
        else:
            self.setStyleSheet("""
                background-color: #1E293B;
                color: #CBD5E1;
                font-weight: 500;
                border: 1px solid #334155;
                border-bottom: 2px solid #1E293B;
                border-radius: 5px;
                font-size: 11px;
                padding: 2px;
            """)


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
        self.stat_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #059669; padding-right: 12px;")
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
        lbl_last.setStyleSheet("color: #64748B; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;")
        self.val_last_key = QLabel("-")
        self.val_last_key.setStyleSheet("font-size: 14px; font-weight: 800; color: #1E40AF;")
        b0.addWidget(lbl_last)
        b0.addWidget(self.val_last_key)
        info_layout.addLayout(b0)

        # Separator
        sep1 = QFrame(); sep1.setFrameShape(QFrame.Shape.VLine); sep1.setStyleSheet("color: #CBD5E1;")
        info_layout.addWidget(sep1)

        # Col 1: Tombol Aktif / Ghosting
        b1 = QHBoxLayout(); b1.setSpacing(6)
        lbl_held = QLabel("AKTIF (GHOSTING):")
        lbl_held.setStyleSheet("color: #64748B; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;")
        self.val_held_keys = QLabel("None")
        self.val_held_keys.setStyleSheet("font-size: 13px; font-weight: 700; color: #D97706;")
        b1.addWidget(lbl_held)
        b1.addWidget(self.val_held_keys)
        info_layout.addLayout(b1)

        # Separator
        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.VLine); sep2.setStyleSheet("color: #CBD5E1;")
        info_layout.addWidget(sep2)

        # Col 2: Scan Code
        b2 = QHBoxLayout(); b2.setSpacing(6)
        lbl_code = QLabel("SCAN & CODE:")
        lbl_code.setStyleSheet("color: #64748B; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;")
        self.val_code = QLabel("Key: - | Scan: -")
        self.val_code.setStyleSheet("font-size: 11px; font-weight: 600; color: #334155; font-family: 'Consolas', monospace;")
        b2.addWidget(lbl_code)
        b2.addWidget(self.val_code)
        info_layout.addLayout(b2)

        info_layout.addStretch()
        layout.addWidget(info_card)

        # Visual Keyboard Layout Deck
        self.kb_card = QFrame()
        self.kb_card.setProperty("class", "Card")
        self.kb_card.setStyleSheet("""
            QFrame.Card {
                background-color: #0F172A;
                border: 1px solid #1E293B;
                border-radius: 10px;
                padding: 10px;
            }
        """)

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
        tp_frame.setStyleSheet("""
            #TouchpadFrame {
                background-color: #0B132B;
                border: 1px solid #1E293B;
                border-radius: 6px;
                padding: 2px;
            }
        """)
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
        self.audio_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #059669;")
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
        lbl_left.setStyleSheet("font-size: 16px; font-weight: 700; color: #1E40AF;")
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
        lbl_right.setStyleSheet("font-size: 16px; font-weight: 700; color: #1E40AF;")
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
            self.audio_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #1E40AF;")
            
            dur_ms = int(dur * 1000) + 300
            QTimer.singleShot(dur_ms, self.reset_audio_status)
        else:
            self.audio_status.setText("Status Audio: Gagal")
            self.audio_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #EF4444;")

    def stop_sound(self):
        self.sound_engine.stop()
        self.reset_audio_status()

    def reset_audio_status(self):
        self.audio_status.setText("Status Audio: Siap")
        self.audio_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #059669;")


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
        c_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #0F172A;")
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
            lbl_step.setStyleSheet("color: #475569; font-size: 13px; line-height: 1.5;")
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
        lbl_device.setStyleSheet("font-weight: 600; font-size: 13px; color: #1E293B;")
        ctrl_layout.addWidget(lbl_device)

        self.combo_cameras = QComboBox()
        self.combo_cameras.setMinimumWidth(260)
        self.combo_cameras.setFixedHeight(36)
        self.combo_cameras.setStyleSheet("""
            QComboBox {
                background-color: #F8FAFC;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
                color: #0F172A;
            }
        """)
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
        self.lbl_status_badge.setStyleSheet("""
            background-color: #F1F5F9;
            color: #475569;
            font-size: 12px;
            font-weight: 600;
            padding: 6px 12px;
            border: 1px solid #CBD5E1;
            border-radius: 6px;
        """)
        ctrl_layout.addWidget(self.lbl_status_badge)

        layout.addWidget(ctrl_card)

        # Video Viewport Container Card
        view_card = QFrame()
        view_card.setProperty("class", "Card")
        view_layout = QVBoxLayout(view_card)
        view_layout.setContentsMargins(12, 12, 12, 12)

        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(380)
        self.video_widget.setStyleSheet("""
            background-color: #0F172A;
            border-radius: 8px;
        """)
        view_layout.addWidget(self.video_widget)

        # Information / guidance note inside card
        info_row = QHBoxLayout()
        self.lbl_info = QLabel("Feed video nonaktif.")
        self.lbl_info.setStyleSheet("color: #64748B; font-size: 12px; font-weight: 500;")
        info_row.addWidget(self.lbl_info)
        info_row.addStretch()

        lbl_tips = QLabel("Catatan: Periksa privacy shutter fisik jika layar gelap.")
        lbl_tips.setStyleSheet("color: #94A3B8; font-size: 11px;")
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
            self.lbl_status_badge.setStyleSheet("background-color: #FEE2E2; color: #DC2626; border: 1px solid #FCA5A5; font-size: 12px; font-weight: 600; padding: 6px 12px; border-radius: 6px;")
        else:
            for d in self.cameras_list:
                self.combo_cameras.addItem(d.description())
            self.btn_toggle.setEnabled(True)
            self.lbl_status_badge.setText(f"{len(self.cameras_list)} Kamera Tersedia")
            self.lbl_status_badge.setStyleSheet("background-color: #F1F5F9; color: #475569; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid #CBD5E1; border-radius: 6px;")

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
            self.btn_toggle.setStyleSheet("""
                background-color: #EF4444;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 600;
            """)
            self.lbl_status_badge.setText("Kamera Aktif")
            self.lbl_status_badge.setStyleSheet("background-color: #DCFCE7; color: #15803D; border: 1px solid #86EFAC; font-size: 12px; font-weight: 600; padding: 6px 12px; border-radius: 6px;")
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
        self.btn_toggle.setStyleSheet("")
        self.lbl_status_badge.setText("Kamera Nonaktif")
        self.lbl_status_badge.setStyleSheet("background-color: #F1F5F9; color: #475569; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid #CBD5E1; border-radius: 6px;")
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
        lbl_mic.setStyleSheet("font-weight: 600; font-size: 13px; color: #1E293B;")
        dev_layout.addWidget(lbl_mic)

        self.combo_mics = QComboBox()
        self.combo_mics.setMinimumWidth(280)
        self.combo_mics.setFixedHeight(36)
        self.combo_mics.setStyleSheet("""
            QComboBox {
                background-color: #F8FAFC;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
                color: #0F172A;
            }
        """)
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
        vu_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        vu_header.addWidget(vu_title)
        vu_header.addStretch()
        self.val_level_pct = QLabel("0 %")
        self.val_level_pct.setStyleSheet("font-size: 18px; font-weight: 700; color: #1E40AF;")
        vu_header.addWidget(self.val_level_pct)
        vu_layout.addLayout(vu_header)

        # Responsive Level Progress Bar
        self.bar_level = QProgressBar()
        self.bar_level.setRange(0, 100)
        self.bar_level.setValue(0)
        self.bar_level.setFixedHeight(24)
        self.bar_level.setTextVisible(False)
        self.bar_level.setStyleSheet("""
            QProgressBar {
                background-color: #E2E8F0;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
            }
            QProgressBar::chunk {
                background-color: #059669;
                border-radius: 5px;
            }
        """)
        vu_layout.addWidget(self.bar_level)

        self.lbl_mic_hint = QLabel("Monitoring audio nonaktif.")
        self.lbl_mic_hint.setStyleSheet("color: #64748B; font-size: 12px;")
        vu_layout.addWidget(self.lbl_mic_hint)

        layout.addWidget(vu_card)

        # Loopback Record & Playback Verification Card
        rec_card = QFrame()
        rec_card.setProperty("class", "Card")
        rec_layout = QVBoxLayout(rec_card)
        rec_layout.setSpacing(14)

        rec_title = QLabel("Uji Rekam & Putar Ulang (Loopback Quality Check):")
        rec_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        rec_layout.addWidget(rec_title)



        action_row = QHBoxLayout()
        self.btn_rec_test = QPushButton("Mulai Rekam 5 Detik & Putar Ulang")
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
        self.lbl_rec_status.setStyleSheet("font-size: 12px; font-weight: 600; color: #334155;")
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
            self.btn_toggle_mon.setStyleSheet("background-color: #E2E8F0; color: #1E293B;")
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
        self.btn_toggle_mon.setStyleSheet("")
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

            # Update level color based on volume
            if pct > 80:
                chunk_color = "#EF4444"
            elif pct > 50:
                chunk_color = "#F59E0B"
            else:
                chunk_color = "#059669"

            self.bar_level.setStyleSheet(f"""
                QProgressBar {{
                    background-color: #E2E8F0;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                }}
                QProgressBar::chunk {{
                    background-color: {chunk_color};
                    border-radius: 5px;
                }}
            """)

    def start_loopback_test(self):
        if not self.is_monitoring:
            self.start_monitoring()

        self.rec_buffer = bytearray()
        self.is_recording_test = True
        self.rec_seconds_left = 5
        self.btn_rec_test.setEnabled(False)
        self.btn_play_sample.setEnabled(False)

        self.lbl_rec_status.setText("🔴 Merekam input audio (5 detik)...")
        self.lbl_rec_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #DC2626;")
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
            self.lbl_rec_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #2563EB;")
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
        self.lbl_rec_status.setStyleSheet("font-size: 12px; font-weight: 600; color: #059669;")

    def play_last_sample(self):
        if os.path.exists(self.temp_wav_path):
            self.lbl_rec_status.setText("🔊 Memutar kembali sampel rekaman...")
            self.lbl_rec_status.setStyleSheet("font-size: 13px; font-weight: 700; color: #2563EB;")
            winsound.PlaySound(self.temp_wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            QTimer.singleShot(5500, self._playback_finished)


# ============================================================================
# 6. BATTERY HEALTH TAB
# ============================================================================
class BatteryHealthTab(QWidget):
    def __init__(self):
        super().__init__()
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
        self.lbl_status.setStyleSheet("font-size: 14px; font-weight: 600; color: #334155;")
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
        self.val_health.setProperty("class", "MetricValue")
        self.sub_health = QLabel("Full Charge / Design")
        self.sub_health.setStyleSheet("color: #64748B; font-size: 11px;")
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
        self.val_design_cap.setStyleSheet("font-size: 20px; font-weight: bold; color: #0F172A;")
        self.sub_design = QLabel("Kapasitas bawaan pabrik")
        self.sub_design.setStyleSheet("color: #64748B; font-size: 11px;")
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
        self.val_full_cap.setStyleSheet("font-size: 20px; font-weight: bold; color: #0F172A;")
        self.sub_full = QLabel("Kapasitas maksimum saat ini")
        self.sub_full.setStyleSheet("color: #64748B; font-size: 11px;")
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
        self.val_time.setStyleSheet("font-size: 20px; font-weight: bold; color: #0F172A;")
        self.sub_time = QLabel("Sumber Daya: --")
        self.sub_time.setStyleSheet("color: #64748B; font-size: 11px;")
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
        self.val_cycle.setStyleSheet("font-size: 20px; font-weight: bold; color: #0F172A;")
        self.sub_cycle = QLabel("Jumlah siklus charge penuh baterai")
        self.sub_cycle.setStyleSheet("color: #64748B; font-size: 11px;")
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
        self.val_wear.setStyleSheet("font-size: 20px; font-weight: bold; color: #0F172A;")
        self.sub_wear = QLabel("Penurunan kapasitas dari awal pabrik")
        self.sub_wear.setStyleSheet("color: #64748B; font-size: 11px;")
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

            # Color chunk based on percentage
            if pct <= 20:
                color = "#EF4444"
            elif pct <= 50:
                color = "#F59E0B"
            else:
                color = "#059669"
            self.progress_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {color}; }}")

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

        # 2. WMI metrics for Design, Full Charge Capacity, and Cycle Count
        if wmi:
            try:
                w_wmi = wmi.WMI(namespace="root\\wmi")
                static_list = w_wmi.BatteryStaticData()
                full_list = w_wmi.BatteryFullChargedCapacity()

                # Baca cycle count jika didukung oleh BIOS/BMS
                cycle_count = 0
                try:
                    cycle_list = getattr(w_wmi, 'BatteryCycleCount', lambda: [])()
                    if cycle_list and hasattr(cycle_list[0], 'CycleCount'):
                        cycle_count = int(cycle_list[0].CycleCount or 0)
                except Exception:
                    log.debug("BatteryHealthTab.update_battery_data gagal", exc_info=True)
                    cycle_count = 0

                if static_list and full_list:
                    design_cap = int(static_list[0].DesignedCapacity or 0)
                    full_cap = int(full_list[0].FullChargedCapacity or 0)

                    if design_cap > 0 and full_cap > 0:
                        health = (full_cap / design_cap) * 100.0
                        wear = max(0.0, 100.0 - health)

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

                        if health >= 80:
                            self.val_health.setStyleSheet("font-size: 28px; font-weight: 700; color: #059669;")
                            self.sub_health.setText("Kondisi Prima (Good Condition)")
                        elif health >= 60:
                            self.val_health.setStyleSheet("font-size: 28px; font-weight: 700; color: #F59E0B;")
                            self.sub_health.setText("Kondisi Normal (Fair)")
                        else:
                            self.val_health.setStyleSheet("font-size: 28px; font-weight: 700; color: #EF4444;")
                            self.sub_health.setText("Degradasi Tinggi (Perlu Servis)")
                        return
            except Exception:
                log.debug("BatteryHealthTab.update_battery_data gagal (2)", exc_info=True)

        # Fallback if WMI BatteryStaticData is not accessible
        self.battery_health_pct = None
        self.design_capacity = None
        self.full_charge_capacity = None
        self.wear_level_pct = None
        self.cycle_count = None

        self.val_health.setText("N/A")
        self.sub_health.setText("WMI Battery info tidak dapat diakses")
        self.val_design_cap.setText("N/A")
        self.val_full_cap.setText("N/A")
        self.val_cycle.setText("N/A")
        self.val_wear.setText("N/A")


# ============================================================================
# HELPER: ROBUST THERMAL SENSING ENGINE (LAPTOP MULTI-ZONE AWARE)
# ============================================================================

def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        log.debug("_is_admin gagal", exc_info=True)
        return False


def _try_msacpi_admin():
    """Mencoba membaca MSAcpi_ThermalZoneTemperature saat berjalan dengan hak Administrator."""
    if not wmi or not _is_admin():
        return None
    try:
        w_wmi = wmi.WMI(namespace="root\\wmi")
        zones = w_wmi.MSAcpi_ThermalZoneTemperature()
        if zones:
            valid_temps = []
            for z in zones:
                raw_k = getattr(z, "CurrentTemperature", None)
                if raw_k and raw_k > 2732:
                    c_val = (raw_k - 2732) / 10.0
                    if 28.0 <= c_val <= 115.0:
                        valid_temps.append(c_val)
            if valid_temps:
                max_t = max(valid_temps)
                return round(max_t, 1), f"ACPI WMI Admin ({len(valid_temps)} Zone)"
    except Exception:
        log.warning("_try_msacpi_admin gagal", exc_info=True)
    return None


# ============================================================================
# HELPER: ASYNCHRONOUS BACKGROUND HARDWARE SENSING WORKER (ZERO GUI FREEZE)
# ============================================================================

class BackgroundHardwareMonitor(QThread):
    """
    Worker thread terisolasi untuk membaca sensor perangkat keras MSR Ring-0
    melalui LibreHardwareMonitorLib secara non-blocking di latar belakang.
    
    Keunggulan arsitektur:
    1. Zero GUI Freeze: Inisialisasi scanner bus hardware berjalan di thread terpisah.
       Tampilan aplikasi muncul seketika (<0.3s) tanpa jeda atau micro-freeze.
    2. Zero DPC Latency Spikes: Mematikan pemindaian Super I/O dan SMBus RAM,
       hanya mengaktifkan IsCpuEnabled dan IsGpuEnabled untuk membaca register MSR silikon.
    3. Update Super Ringan: Begitu terbuka, update periodik hanya memakan waktu 2ms
       di latar belakang dan menyimpan nilai terbaru ke variabel thread-safe.
    """
    def __init__(self):
        super().__init__()
        self.latest_cpu_temp = None
        self.latest_gpu_temp = None
        self.sensor_source = "Hardware DTS (Intel/AMD Core)"
        self.is_active = False
        self._running = True

    def run(self):
        computer = None
        try:
            import clr_loader
            import pythonnet
            if not getattr(pythonnet, "_LOADED", False):
                rt = clr_loader.get_netfx()
                pythonnet.set_runtime(rt)
            import clr

            dll_path = resource_path(os.path.join("_lhm_lib", "LibreHardwareMonitorLib.dll"))
            if not os.path.exists(dll_path):
                dll_path = os.path.join(
                    os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv[0] else __file__)),
                    "_lhm_lib", "LibreHardwareMonitorLib.dll"
                )
            if not os.path.exists(dll_path):
                dll_path = os.path.join(os.getcwd(), "_lhm_lib", "LibreHardwareMonitorLib.dll")

            if not os.path.exists(dll_path):
                return

            clr.AddReference(dll_path)
            from LibreHardwareMonitor.Hardware import Computer, SensorType

            computer = Computer()
            computer.IsCpuEnabled = True
            computer.IsGpuEnabled = True
            # Mematikan pemindaian Super I/O & SMBus agar tidak mengunci bus motherboard
            computer.IsMotherboardEnabled = False
            computer.IsMemoryEnabled = False
            computer.IsNetworkEnabled = False
            computer.IsStorageEnabled = False
            computer.IsControllerEnabled = False

            computer.Open()
            self.is_active = True

            while self._running:
                cpu_cand = []
                gpu_cand = []

                for hw in computer.Hardware:
                    try:
                        hw.Update()
                        hw_type = str(hw.HardwareType)
                        for sensor in hw.Sensors:
                            s_type = str(sensor.SensorType)
                            val = float(sensor.Value) if sensor.Value is not None else 0.0
                            if s_type == "Temperature" and val > 15.0:
                                if "Cpu" in hw_type:
                                    name = str(sensor.Name)
                                    if "Package" in name or "Core Max" in name:
                                        cpu_cand.insert(0, val)
                                    elif "Core" in name and "Distance" not in name and "Average" not in name:
                                        cpu_cand.append(val)
                                elif "Gpu" in hw_type:
                                    gpu_cand.append(val)
                    except Exception:
                        log.warning("BackgroundHardwareMonitor.run gagal", exc_info=True)

                if cpu_cand:
                    self.latest_cpu_temp = cpu_cand[0]
                    self.sensor_source = "Hardware DTS (Intel/AMD Core)"
                if gpu_cand:
                    self.latest_gpu_temp = max(gpu_cand)

                # Polling setiap 1 detik
                time.sleep(1.0)

        except BaseException as e:
            log.warning("BackgroundHardwareMonitor.run gagal (2)", exc_info=True)
            self.sensor_source = f"Fallback ({type(e).__name__})"
        finally:
            if computer:
                try:
                    computer.Close()
                except BaseException:
                    log.warning("BackgroundHardwareMonitor.run gagal (3)", exc_info=True)

    def stop(self):
        self._running = False
        self.wait(1500)


class RobustThermalReader:
    """
    Membaca temperatur prosesor & sistem laptop secara instan (< 1ms), akurat, dan non-blocking.
    1. Tier 1: Background Hardware DTS Engine (Ring-0 Intel/AMD Core MSR) jika tersedia.
    2. Tier 2: Native Windows PDH (High performance, < 0.1ms).
    3. Tier 3: Administrator MSAcpi fallback.
    4. Tier 4: psutil / WMI CIMV2 fallback.
    """
    def __init__(self, bg_monitor=None):
        self._bg_monitor = bg_monitor
        self._pdh_query = None
        self._pdh_counter = None
        self._history = {}
        self._active_zone = None
        self._wmi_instance = None
        self._is_ambient_only = False
        self._init_pdh()
        try:
            from experimental_thermal import is_beta_thermal_enabled, UserModeThermalEngine
            if is_beta_thermal_enabled() and self._bg_monitor is None:
                self._bg_monitor = UserModeThermalEngine()
        except Exception:
            log.warning("RobustThermalReader.__init__ gagal", exc_info=True)

    def set_bg_monitor(self, bg_monitor):
        self._bg_monitor = bg_monitor

    def _init_pdh(self):
        if not win32pdh:
            return
        try:
            self._pdh_query = win32pdh.OpenQuery()
            self._pdh_counter = win32pdh.AddCounter(
                self._pdh_query, r'\Thermal Zone Information(*)\Temperature'
            )
            win32pdh.CollectQueryData(self._pdh_query)
        except Exception:
            log.warning("RobustThermalReader._init_pdh gagal", exc_info=True)
            self._pdh_query = None
            self._pdh_counter = None

    @property
    def is_ambient_only(self):
        return self._is_ambient_only

    def read_temperature(self):
        # Tier 1: Real Hardware DTS from isolated background worker (instant variable read: 0.001 ms)
        if self._bg_monitor and self._bg_monitor.latest_cpu_temp:
            t = self._bg_monitor.latest_cpu_temp
            if t and t > 15.0:
                self._is_ambient_only = False
                return round(t, 1), self._bg_monitor.sensor_source

        # Tier 2: Native Windows PDH (High performance, < 0.1ms, zero COM allocs)
        if self._pdh_query and self._pdh_counter:
            try:
                win32pdh.CollectQueryData(self._pdh_query)
                raw_dict = win32pdh.GetFormattedCounterArray(
                    self._pdh_counter, win32pdh.PDH_FMT_DOUBLE
                )
                c_dict = {}
                for k, v in raw_dict.items():
                    if v and v > 200:
                        c_val = v - 273.15
                        if 10.0 <= c_val <= 125.0:
                            c_dict[k] = round(c_val, 1)

                if c_dict:
                    # Update sensor variance history (last 10 samples)
                    for k, v in c_dict.items():
                        if k not in self._history:
                            self._history[k] = []
                        self._history[k].append(v)
                        if len(self._history[k]) > 10:
                            self._history[k].pop(0)

                    # Dynamic sensor selection:
                    # Prefer sensors with variance (>0.4°C over last samples)
                    moving_zones = [
                        k for k, h in self._history.items()
                        if len(h) >= 3 and (max(h) - min(h)) > 0.4 and k in c_dict
                    ]
                    cpu_candidates = [
                        k for k in c_dict
                        if any(sub in k.upper() for sub in ['TZS0', 'CPU', 'PKG', 'THM0', 'TZ00'])
                    ]

                    if moving_zones:
                        chosen = moving_zones[0]
                    elif cpu_candidates:
                        chosen = cpu_candidates[0]
                    else:
                        chosen = max(c_dict, key=c_dict.get)

                    self._active_zone = chosen
                    temp_c = c_dict[chosen]
                    short_name = chosen.replace(r'\_TZ.', '').replace('\\', '')

                    # Ambient detection: Laptop CPU yang berjalan aktif tidak mungkin < 35°C
                    max_all = max(c_dict.values())
                    if max_all < 35.0:
                        self._is_ambient_only = True
                        return temp_c, f"Ambient Chassis ({short_name})"
                    else:
                        self._is_ambient_only = False
                        return temp_c, f"Thermal Zone ({short_name})"
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal", exc_info=True)

        # Tier 3: Administrator MSAcpi fallback
        if _is_admin():
            msacpi = _try_msacpi_admin()
            if msacpi:
                self._is_ambient_only = False
                return msacpi

        # Tier 4: psutil fallback
        if psutil and hasattr(psutil, "sensors_temperatures"):
            try:
                temps_dict = psutil.sensors_temperatures()
                if temps_dict:
                    all_c = []
                    for name, entries in temps_dict.items():
                        for entry in entries:
                            if 10.0 <= entry.current <= 125.0:
                                all_c.append(entry.current)
                    if all_c:
                        val = round(max(all_c), 1)
                        self._is_ambient_only = val < 35.0
                        return val, "psutil.sensors"
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (2)", exc_info=True)

        # Tier 5: WMI Safe Single-Instance Fallback
        if wmi:
            try:
                if self._wmi_instance is None:
                    self._wmi_instance = wmi.WMI()
                temps = []
                for tz in self._wmi_instance.Win32_PerfFormattedData_Counters_ThermalZoneInformation():
                    k = getattr(tz, "Temperature", None)
                    if k and k > 200:
                        c_val = k - 273.15
                        if 10.0 <= c_val <= 125.0:
                            temps.append(c_val)
                if temps:
                    val = round(temps[0], 1)
                    self._is_ambient_only = val < 35.0
                    return val, "WMI ThermalZone"
            except Exception:
                log.warning("RobustThermalReader.read_temperature gagal (3)", exc_info=True)

        return None, "Sensor Terbatas"

    def read_gpu_temperature(self):
        """Membaca suhu GPU die dari background hardware monitor."""
        if self._bg_monitor and self._bg_monitor.latest_gpu_temp:
            t = self._bg_monitor.latest_gpu_temp
            if t and t > 15.0:
                if getattr(self._bg_monitor, "is_beta", False):
                    return round(t, 1), "NVIDIA NVML (User-Mode Beta)"
                return round(t, 1), "GPU Die Sensor (Hardware)"
        return None, None


_global_thermal_reader = RobustThermalReader()


def query_system_cpu_temperature():
    return _global_thermal_reader.read_temperature()


# ============================================================================
# HELPER: DYNAMIC CPU CLOCK FREQUENCY ENGINE (TASK MANAGER ALGORITHM)
# ============================================================================
class DynamicCpuFrequencyReader:
    """
    Membaca clock speed prosesor aktual secara dinamis (termasuk Turbo Boost/SpeedStep)
    persis seperti Windows Task Manager menggunakan:
    Formula: Current_GHz = (Nominal_Base_MHz * %_Processor_Performance) / 100 / 1000
    1. Melalui Windows Performance Data Helper (PDH) Counter (real-time sub-millisecond)
    2. Fallback WMI Win32_PerfFormattedData_Counters_ProcessorInformation
    3. Fallback psutil.cpu_freq()
    """
    def __init__(self):
        self.base_mhz = 2000.0
        base_clock_resolved = False

        # Tier 1 (Utama): Windows PDH Counter Processor Frequency (~1ms)
        if win32pdh:
            try:
                q_freq = win32pdh.OpenQuery()
                c_freq = win32pdh.AddCounter(
                    q_freq,
                    r"\Processor Information(_Total)\Processor Frequency"
                )
                win32pdh.CollectQueryData(q_freq)
                status, val = win32pdh.GetFormattedCounterValue(c_freq, win32pdh.PDH_FMT_DOUBLE)
                if val and float(val) > 200.0:
                    self.base_mhz = float(val)
                    base_clock_resolved = True
                win32pdh.CloseQuery(q_freq)
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal", exc_info=True)

        # Tier 2: Windows Power Management API CallNtPowerInformation (<0.05ms)
        if not base_clock_resolved:
            try:
                import ctypes
                class PROCESSOR_POWER_INFORMATION(ctypes.Structure):
                    _fields_ = [
                        ('Number', ctypes.c_ulong),
                        ('MaxMhz', ctypes.c_ulong),
                        ('CurrentMhz', ctypes.c_ulong),
                        ('MhzLimit', ctypes.c_ulong),
                        ('MaxIdleState', ctypes.c_ulong),
                        ('CurrentIdleState', ctypes.c_ulong),
                    ]
                num_cpus = (psutil.cpu_count(logical=True) if psutil else os.cpu_count()) or 1
                ppi_array = (PROCESSOR_POWER_INFORMATION * num_cpus)()
                status = ctypes.windll.powrprof.CallNtPowerInformation(
                    11,  # ProcessorInformation
                    None, 0,
                    ctypes.byref(ppi_array), ctypes.sizeof(ppi_array)
                )
                if status == 0 and ppi_array[0].MaxMhz > 200:
                    max_nominal = max(p.MaxMhz for p in ppi_array if p.MaxMhz > 200)
                    self.base_mhz = float(max_nominal)
                    base_clock_resolved = True
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal (2)", exc_info=True)

        # Tier 3: psutil / WMI Win32_Processor.MaxClockSpeed
        if not base_clock_resolved:
            if psutil:
                try:
                    f = psutil.cpu_freq()
                    if f and f.max and f.max > 200:
                        self.base_mhz = float(f.max)
                        base_clock_resolved = True
                    elif f and f.current and f.current > 200:
                        self.base_mhz = float(f.current)
                        base_clock_resolved = True
                except Exception:
                    log.warning("DynamicCpuFrequencyReader.__init__ gagal (3)", exc_info=True)

            if not base_clock_resolved and wmi:
                try:
                    c = wmi.WMI()
                    for proc in c.Win32_Processor():
                        max_speed = getattr(proc, 'MaxClockSpeed', None)
                        if max_speed and float(max_speed) > 200:
                            self.base_mhz = float(max_speed)
                            base_clock_resolved = True
                            break
                except Exception:
                    log.warning("DynamicCpuFrequencyReader.__init__ gagal (4)", exc_info=True)

        # Tier 4 (Fallback Terakhir): Registry ~MHz
        if not base_clock_resolved:
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
                    mhz, _ = winreg.QueryValueEx(key, '~MHz')
                    if mhz and float(mhz) > 200:
                        self.base_mhz = float(mhz)
                        base_clock_resolved = True
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal (5)", exc_info=True)

        self.pdh_query = None
        self.pdh_counter = None
        self._last_val_ghz = None
        self._last_collect_time = 0.0
        if win32pdh:
            try:
                self.pdh_query = win32pdh.OpenQuery()
                # Counter standard Windows Task Manager
                self.pdh_counter = win32pdh.AddCounter(
                    self.pdh_query,
                    r"\Processor Information(_Total)\% Processor Performance"
                )
                win32pdh.CollectQueryData(self.pdh_query)
                self._last_collect_time = time.time()
            except Exception:
                log.warning("DynamicCpuFrequencyReader.__init__ gagal (6)", exc_info=True)
                if self.pdh_query:
                    try:
                        win32pdh.CloseQuery(self.pdh_query)
                    except Exception:
                        log.warning("DynamicCpuFrequencyReader.__init__ gagal (7)", exc_info=True)
                self.pdh_query = None
                self.pdh_counter = None

    def get_current_ghz(self):
        # 1. PDH counter (Ultra fast, Task Manager precision)
        if self.pdh_query and self.pdh_counter and win32pdh:
            try:
                now = time.time()
                # Cegah noise/pembagian selisih waktu 0 ms jika dipanggil terlalu cepat
                if self._last_val_ghz is not None and (now - self._last_collect_time) < 0.1:
                    return self._last_val_ghz

                # Pada pemanggilan pertama setelah inisialisasi, pastikan ada interval sampling minimal 50ms
                if self._last_val_ghz is None and (now - self._last_collect_time) < 0.05:
                    time.sleep(0.05 - (now - self._last_collect_time))

                win32pdh.CollectQueryData(self.pdh_query)
                self._last_collect_time = time.time()
                status, pct = win32pdh.GetFormattedCounterValue(self.pdh_counter, win32pdh.PDH_FMT_DOUBLE)
                if pct and pct > 0:
                    effective_mhz = (self.base_mhz * pct) / 100.0
                    ghz = effective_mhz / 1000.0
                    # Sanity check: Frekuensi CPU normal di rentang 0.3 GHz s/d 6.5 GHz
                    if 0.3 <= ghz <= 6.5:
                        self._last_val_ghz = ghz
                        return ghz
            except Exception:
                log.warning("DynamicCpuFrequencyReader.get_current_ghz gagal", exc_info=True)

        # 2. Fallback WMI PerfFormattedData
        if wmi:
            try:
                c = wmi.WMI()
                for pi in c.Win32_PerfFormattedData_Counters_ProcessorInformation(Name='_Total'):
                    pct = getattr(pi, 'PercentProcessorPerformance', None)
                    if pct and int(pct) > 0:
                        ghz = ((self.base_mhz * int(pct)) / 100.0) / 1000.0
                        if 0.3 <= ghz <= 6.5:
                            self._last_val_ghz = ghz
                            return ghz
            except Exception:
                log.warning("DynamicCpuFrequencyReader.get_current_ghz gagal (2)", exc_info=True)

        # 3. Fallback psutil
        if psutil:
            try:
                f = psutil.cpu_freq()
                if f and f.current and f.current > 200:
                    ghz = f.current / 1000.0
                    self._last_val_ghz = ghz
                    return ghz
            except Exception:
                log.warning("DynamicCpuFrequencyReader.get_current_ghz gagal (3)", exc_info=True)

        return self.base_mhz / 1000.0

    def close(self):
        if self.pdh_query and win32pdh:
            try:
                win32pdh.CloseQuery(self.pdh_query)
            except Exception:
                log.warning("DynamicCpuFrequencyReader.close gagal", exc_info=True)
            self.pdh_query = None
            self.pdh_counter = None

    def __del__(self):
        self.close()


# ============================================================================
# 7. UNIFIED THERMAL MONITOR & CPU STRESS TEST TAB
# ============================================================================
class ThermalCpuStressTab(QWidget):
    def __init__(self):
        super().__init__()
        # Dynamic CPU Frequency Reader (Task Manager precision)
        self.freq_reader = DynamicCpuFrequencyReader()
        self.thermal_reader = _global_thermal_reader

        # Stress worker variables
        self.is_stress_running = False
        self.stop_event = threading.Event()
        self.workers = []
        self.worker_threads = []
        self.stress_threads = 0

        # Tracking metrics
        self.baseline_ops = None
        self.baseline_freq = None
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
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #F4F4F4; }")

        content = QWidget()
        content.setStyleSheet("background-color: #F4F4F4;")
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
        self.lbl_sensor_source.setStyleSheet("color: #0169E9; font-size: 11px; font-weight: 600;")
        header_top_row.addWidget(self.lbl_sensor_source)
        h_layout.addLayout(header_top_row)

        # Ambient sensor warning banner (hidden by default)
        self.ambient_warning = QFrame()
        self.ambient_warning.setStyleSheet("""
            QFrame {
                background-color: #FFFBEB;
                border: 1px solid #FCD34D;
                border-radius: 6px;
                padding: 8px 12px;
            }
        """)
        aw_layout = QHBoxLayout(self.ambient_warning)
        aw_layout.setContentsMargins(10, 6, 10, 6)
        aw_layout.setSpacing(10)
        aw_text = QLabel(
            "⚠ Sensor ACPI laptop ini hanya melaporkan suhu ambient (ruangan), "
            "bukan suhu die/package prosesor. Untuk pembacaan suhu CPU yang akurat, "
            "jalankan aplikasi sebagai Administrator."
        )
        aw_text.setStyleSheet("color: #92400E; font-size: 11px; font-weight: 500;")
        aw_text.setWordWrap(True)
        aw_layout.addWidget(aw_text, 1)

        btn_admin = QPushButton("Jalankan sebagai Admin")
        btn_admin.setStyleSheet("""
            background-color: #F59E0B;
            color: #FFFFFF;
            font-size: 11px;
            font-weight: 600;
            padding: 6px 14px;
            border-radius: 5px;
            border: none;
        """)
        btn_admin.clicked.connect(self._relaunch_as_admin)
        aw_layout.addWidget(btn_admin)

        self.ambient_warning.setVisible(False)
        h_layout.addWidget(self.ambient_warning)

        layout.addWidget(header)

        # Controls & Parameters Card (Stress Test Controls)
        ctrl_card = QFrame()
        ctrl_card.setProperty("class", "Card")
        ctrl_layout = QHBoxLayout(ctrl_card)
        ctrl_layout.setContentsMargins(12, 8, 12, 8)
        ctrl_layout.setSpacing(8)

        # Duration Picker
        lbl_dur = QLabel("Durasi Uji:")
        lbl_dur.setStyleSheet("font-weight: 600; font-size: 12px; color: #000000;")
        ctrl_layout.addWidget(lbl_dur)

        self.combo_duration = QComboBox()
        self.combo_duration.setFixedHeight(32)
        self.combo_duration.setMinimumWidth(120)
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
        lbl_threads.setStyleSheet("font-weight: 600; font-size: 12px; color: #000000;")
        ctrl_layout.addWidget(lbl_threads)

        self.combo_threads = QComboBox()
        self.combo_threads.setFixedHeight(32)
        self.combo_threads.setMinimumWidth(140)
        max_threads = psutil.cpu_count(logical=True) if psutil else 4
        self.combo_threads.addItem(f"Semua ({max_threads} Threads)", max_threads)
        if max_threads > 2:
            self.combo_threads.addItem(f"Separuh ({max_threads // 2} Threads)", max_threads // 2)
        self.combo_threads.addItem("Single Core (1 Thread)", 1)
        ctrl_layout.addWidget(self.combo_threads)

        ctrl_layout.addSpacing(4)

        # Start / Stop Buttons
        self.btn_start = QPushButton("Mulai Stress Test")
        self.btn_start.setProperty("class", "DangerBtn")
        self.btn_start.setFixedHeight(32)
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #DC2626;
                color: #FFFFFF;
                font-weight: 700;
                font-size: 12px;
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background-color: #B91C1C;
            }
            QPushButton:pressed {
                background-color: #991B1B;
            }
            QPushButton:disabled {
                background-color: #F1F5F9;
                color: #94A3B8;
                border: 1px solid #CBD5E1;
            }
        """)
        self.btn_start.clicked.connect(self.start_stress_test)
        ctrl_layout.addWidget(self.btn_start)

        self.btn_stop = QPushButton("Hentikan")
        self.btn_stop.setProperty("class", "SecondaryBtn")
        self.btn_stop.setFixedHeight(32)
        self.btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF;
                color: #000000;
                font-weight: 600;
                font-size: 12px;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background-color: #F8FAFC;
                border-color: #94A3B8;
            }
            QPushButton:disabled {
                background-color: #F1F5F9;
                color: #94A3B8;
                border: 1px solid #E2E8F0;
            }
        """)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_stress_test)
        ctrl_layout.addWidget(self.btn_stop)

        ctrl_layout.addStretch()

        self.lbl_status_badge = QLabel("Status: Standby")
        self.lbl_status_badge.setStyleSheet("""
            background-color: #F1F5F9;
            color: #475569;
            font-size: 11px;
            font-weight: 600;
            padding: 4px 10px;
            border: 1px solid #CBD5E1;
            border-radius: 5px;
        """)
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
        lbl_c1.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_temp = QLabel("-- °C")
        self.val_temp.setStyleSheet("font-size: 20px; font-weight: 700; color: #059669;")
        self.bar_temp = QProgressBar()
        self.bar_temp.setRange(20, 105)
        self.bar_temp.setValue(35)
        self.bar_temp.setFixedHeight(5)
        self.bar_temp.setTextVisible(False)
        self.sub_temp_info = QLabel("Min: -- °C | Puncak: -- °C")
        self.sub_temp_info.setStyleSheet("color: #64748B; font-size: 10px;")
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
        lbl_c2.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_cpu_pct = QLabel("0 %")
        self.val_cpu_pct.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        self.bar_cpu_load = QProgressBar()
        self.bar_cpu_load.setRange(0, 100)
        self.bar_cpu_load.setValue(0)
        self.bar_cpu_load.setFixedHeight(5)
        self.bar_cpu_load.setTextVisible(False)
        self.sub_cpu_info = QLabel("Threads: 0 | Real-time")
        self.sub_cpu_info.setStyleSheet("color: #64748B; font-size: 10px;")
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
        lbl_c3.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_freq = QLabel("-- GHz")
        self.val_freq.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        self.bar_freq_placeholder = QWidget()
        self.bar_freq_placeholder.setFixedHeight(5)
        base_ghz = self.freq_reader.base_mhz / 1000.0
        self.sub_freq_info = QLabel(f"Base: {base_ghz:.2f} GHz | Turbo Dinamis")
        self.sub_freq_info.setStyleSheet("color: #64748B; font-size: 10px;")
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
        self.lbl_c4.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_metric4 = QLabel("-- %")
        self.val_metric4.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        self.bar_metric4 = QProgressBar()
        self.bar_metric4.setRange(0, 100)
        self.bar_metric4.setValue(0)
        self.bar_metric4.setFixedHeight(5)
        self.bar_metric4.setTextVisible(False)
        self.sub_metric4_info = QLabel("RAM: -- GB")
        self.sub_metric4_info.setStyleSheet("color: #64748B; font-size: 10px;")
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
        vc_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0F172A;")
        vc_header.addWidget(vc_title)
        vc_header.addStretch()
        self.lbl_time_counter = QLabel("Waktu Tes: 00:00")
        self.lbl_time_counter.setStyleSheet("font-size: 12px; font-weight: 700; color: #1E40AF;")
        vc_header.addWidget(self.lbl_time_counter)
        vc_layout.addLayout(vc_header)

        self.lbl_verdict_banner = QLabel("● Siap Diuji")
        self.lbl_verdict_banner.setStyleSheet("""
            background-color: #F8FAFC;
            color: #475569;
            font-size: 12px;
            font-weight: 600;
            padding: 6px 12px;
            border: 1px solid #E2E8F0;
            border-radius: 6px;
        """)
        self.lbl_verdict_banner.setWordWrap(True)
        vc_layout.addWidget(self.lbl_verdict_banner)


        layout.addWidget(verdict_card)
        layout.addStretch()

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

    def _on_dynamic_tick(self):
        # 1. Real-time dynamic temperature reading
        cur_t, source_name = query_system_cpu_temperature()
        is_ambient = _global_thermal_reader.is_ambient_only

        # Show/hide ambient warning
        if hasattr(self, 'ambient_warning'):
            self.ambient_warning.setVisible(is_ambient and not _is_admin())

        if cur_t is not None:
            if cur_t < self.min_temp:
                self.min_temp = cur_t
            if cur_t > self.peak_temp:
                self.peak_temp = cur_t

            self.val_temp.setText(f"{cur_t:.1f} °C")
            self.bar_temp.setValue(int(cur_t))

            if is_ambient:
                self.sub_temp_info.setText(f"Suhu Ruangan (bukan CPU die)")
                self.lbl_sensor_source.setText(f"Sensor: {source_name}")
                self.lbl_sensor_source.setStyleSheet("color: #B45309; font-size: 11px; font-weight: 600;")
            else:
                self.sub_temp_info.setText(f"Min: {self.min_temp:.1f}°C | Puncak: {self.peak_temp:.1f}°C")
                self.lbl_sensor_source.setText(f"Sensor: {source_name} (Real-Time Otomatis)")
                self.lbl_sensor_source.setStyleSheet("color: #1E40AF; font-size: 11px; font-weight: 600;")

            # Dynamic temperature color coding
            if is_ambient:
                t_color = "#64748B"
            elif cur_t < 60:
                t_color = "#059669"
            elif cur_t < 78:
                t_color = "#F59E0B"
            elif cur_t < 88:
                t_color = "#F97316"
            else:
                t_color = "#DC2626"

            self.val_temp.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {t_color};")
            self.bar_temp.setStyleSheet(f"QProgressBar::chunk {{ background-color: {t_color}; }}")

            # Emergency safety trip during stress test (skip if ambient-only)
            if self.is_stress_running and not is_ambient and cur_t >= 95.0:
                self.stop_stress_test()
                self.lbl_verdict_banner.setText("⚠️ PROTEKSI DARURAT: Suhu CPU mencapai ≥ 95°C! Pengujian dihentikan secara otomatis untuk mengamankan prosesor laptop.")
                self.lbl_verdict_banner.setStyleSheet("background-color: #FEF2F2; color: #DC2626; font-size: 12px; font-weight: 700; padding: 10px 14px; border: 2px solid #EF4444; border-radius: 6px;")
                return
        else:
            self.val_temp.setText("N/A")
            self.val_temp.setStyleSheet("font-size: 20px; font-weight: 700; color: #64748B;")
            self.sub_temp_info.setText("Sensor terbatas")
            self.lbl_sensor_source.setText("Sensor: Jalankan aplikasi sebagai Administrator untuk pembacaan akurat.")

        # 2. Real-time CPU usage percent
        cpu_load = psutil.cpu_percent() if psutil else 0.0
        self.val_cpu_pct.setText(f"{cpu_load:.0f} %")
        self.bar_cpu_load.setValue(int(cpu_load))

        # 3. Real-time dynamic CPU frequency (matches Task Manager)
        cur_freq_ghz = self.freq_reader.get_current_ghz()
        self.val_freq.setText(f"{cur_freq_ghz:.2f} GHz")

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

            # Calibration after 2 seconds
            if self.seconds_elapsed >= 2:
                if self.baseline_ops is None and ops_sec > 0:
                    self.baseline_ops = ops_sec
                    self.baseline_freq = cur_freq_ghz

                if self.baseline_ops and self.baseline_ops > 0 and ops_sec > 0:
                    efficiency_pct = min(100.0, (ops_sec / float(self.baseline_ops)) * 100.0)
                    drop_pct = max(0.0, 100.0 - efficiency_pct)

                    self.sub_metric4_info.setText(f"Base: {self.baseline_ops:,} | Efi: {efficiency_pct:.1f}%")

                    freq_diff_text = ""
                    if self.baseline_freq and cur_freq_ghz:
                        f_diff = ((cur_freq_ghz - self.baseline_freq) / self.baseline_freq) * 100.0
                        freq_diff_text = f" | {f_diff:+.1f}%"
                        self.sub_freq_info.setText(f"Base: {self.baseline_freq:.2f} GHz{freq_diff_text}")

                    # Throttling verdict evaluation
                    if drop_pct >= 15.0 or (cur_t and cur_t >= 88.0):
                        verdict_msg = f"🔴 Thermal Throttling Terdeteksi: Penurunan {drop_pct:.1f}% (Suhu: {cur_t:.1f}°C)"
                        v_bg = "#FEF2F2"; v_color = "#DC2626"; v_border = "#EF4444"
                    elif drop_pct >= 6.0 or (cur_t and cur_t >= 78.0):
                        verdict_msg = f"🟡 Beban Tinggi: Suhu CPU {cur_t:.1f}°C, fluktuasi ({drop_pct:.1f}%)"
                        v_bg = "#FFFBEB"; v_color = "#B45309"; v_border = "#FCD34D"
                    else:
                        verdict_msg = f"🟢 Performa Stabil: Efisiensi {efficiency_pct:.1f}%, suhu {cur_t:.1f}°C"
                        v_bg = "#ECFDF5"; v_color = "#047857"; v_border = "#6EE7B7"

                    self.lbl_verdict_banner.setText(verdict_msg)
                    self.lbl_verdict_banner.setStyleSheet(f"background-color: {v_bg}; color: {v_color}; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid {v_border}; border-radius: 6px;")

            # Check duration completion
            if self.total_duration > 0 and self.seconds_elapsed >= self.total_duration:
                self.stop_stress_test(completed_normally=True)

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

            base_ghz = self.freq_reader.base_mhz / 1000.0
            self.sub_freq_info.setText(f"Base: {base_ghz:.2f} GHz | Turbo Dinamis")

            if not self._has_finished_test:
                self.lbl_verdict_banner.setText("● Siap Diuji")
                self.lbl_verdict_banner.setStyleSheet("background-color: #F8FAFC; color: #475569; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid #E2E8F0; border-radius: 6px;")

    def _relaunch_as_admin(self):
        """Restart aplikasi dengan hak Administrator (UAC elevation)."""
        try:
            exe = sys.executable
            script = os.path.abspath(sys.argv[0]) if sys.argv[0] else ""
            if getattr(sys, '_MEIPASS', None):
                # Running as PyInstaller EXE
                ctypes.windll.shell32.ShellExecuteW(
                    None, "runas", exe, "", None, 1
                )
            else:
                # Running as Python script
                ctypes.windll.shell32.ShellExecuteW(
                    None, "runas", exe, f'"{script}"', None, 1
                )
            QApplication.instance().quit()
        except Exception:
            log.debug("ThermalCpuStressTab._relaunch_as_admin gagal", exc_info=True)

    def start_stress_test(self):
        if self.is_stress_running:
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
        self.stop_event.clear()
        self.workers = []
        self.worker_threads = []
        self.seconds_elapsed = 0
        self.baseline_ops = None
        self.baseline_freq = None
        self.baseline_temp = None
        self.peak_temp = 0.0
        self.prev_total_ops = 0

        # Initial temperature
        init_t, _ = query_system_cpu_temperature()
        if init_t:
            self.baseline_temp = init_t
            self.peak_temp = init_t
            self.val_temp.setText(f"{init_t:.1f} °C")
            self.sub_temp_info.setText(f"Awal: {init_t:.1f} °C | Max: {init_t:.1f} °C")

        base_ghz = self.freq_reader.base_mhz / 1000.0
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
        self.lbl_status_badge.setStyleSheet("""
            background-color: #FEE2E2;
            color: #DC2626;
            font-size: 11px;
            font-weight: 700;
            padding: 4px 10px;
            border: 1px solid #FCA5A5;
            border-radius: 5px;
        """)
        self.sub_cpu_info.setText(f"{threads_count} Threads | 100% Load")
        self.lbl_verdict_banner.setText("● Menguji Performa...")
        self.lbl_verdict_banner.setStyleSheet("background-color: #EFF6FF; color: #1D4ED8; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid #BFDBFE; border-radius: 6px;")

    def stop_stress_test(self, completed_normally=False):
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
        self.lbl_status_badge.setStyleSheet("""
            background-color: #F1F5F9;
            color: #475569;
            font-size: 11px;
            font-weight: 600;
            padding: 4px 10px;
            border: 1px solid #CBD5E1;
            border-radius: 5px;
        """)

        if completed_normally:
            p_text = f" (Puncak: {self.peak_temp:.1f}°C)" if self.peak_temp > 0 else ""
            self.lbl_verdict_banner.setText(f"✓ Lolos Uji Stabilitas{p_text}")
            self.lbl_verdict_banner.setStyleSheet("background-color: #ECFDF5; color: #047857; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid #6EE7B7; border-radius: 6px;")
        else:
            if not self.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT"):
                self.lbl_verdict_banner.setText("● Pengujian Dihentikan Manual")
                self.lbl_verdict_banner.setStyleSheet("background-color: #F1F5F9; color: #475569; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid #CBD5E1; border-radius: 6px;")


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


class NvmlReader:
    """
    Direct hardware telemetry reader for NVIDIA discrete GPUs via nvml.dll.
    Retrieves core temperature, graphics clock, and utilization rates.
    """
    def __init__(self):
        self.available = False
        self.handle = None
        self._init_nvml()

    def _init_nvml(self):
        try:
            self.nvml = ctypes.CDLL("nvml.dll")
            if self.nvml.nvmlInit_v2() == 0:
                count = ctypes.c_uint()
                if self.nvml.nvmlDeviceGetCount_v2(ctypes.byref(count)) == 0 and count.value > 0:
                    handle = ctypes.c_void_p()
                    if self.nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) == 0:
                        self.handle = handle
                        self.available = True
        except Exception:
            log.warning("NvmlReader._init_nvml gagal", exc_info=True)
            self.available = False

    def get_temperature(self):
        if not self.available or not self.handle:
            return None
        temp = ctypes.c_uint()
        try:
            if self.nvml.nvmlDeviceGetTemperature(self.handle, 0, ctypes.byref(temp)) == 0:
                return float(temp.value)
        except Exception:
            log.warning("NvmlReader.get_temperature gagal", exc_info=True)
        return None

    def get_clock_mhz(self):
        if not self.available or not self.handle:
            return None
        clock = ctypes.c_uint()
        try:
            if self.nvml.nvmlDeviceGetClockInfo(self.handle, 0, ctypes.byref(clock)) == 0:
                return int(clock.value)
        except Exception:
            log.warning("NvmlReader.get_clock_mhz gagal", exc_info=True)
        return None

    def get_gpu_load(self):
        if not self.available or not self.handle:
            return None
        class NvmlUtilization(ctypes.Structure):
            _fields_ = [('gpu', ctypes.c_uint), ('memory', ctypes.c_uint)]
        util = NvmlUtilization()
        try:
            if self.nvml.nvmlDeviceGetUtilizationRates(self.handle, ctypes.byref(util)) == 0:
                return float(util.gpu)
        except Exception:
            log.warning("NvmlReader.get_gpu_load gagal", exc_info=True)
        return None


class GpuMetricsReader:
    """
    Comprehensive GPU Telemetry Engine:
    - Queries GPU 3D utilization and VRAM usage via Windows Performance Data Helper (PDH)
    - Queries GPU controller hardware details and VRAM size from Win32_VideoController
    - Integrates NVIDIA NVML telemetry when discrete NVIDIA GPU is present
    """
    def __init__(self):
        self.nvml = NvmlReader()
        self.pdh_query = None
        self.h_gpu_3d = None
        self.h_vram_sh = None
        self.h_vram_ded = None
        self.gpu_name = "GPU Terdeteksi"
        self.gpu_vram_total_mb = 0
        self.gpu_driver = ""
        self._detect_gpu_info()
        self._init_pdh()

    def _detect_gpu_info(self):
        if wmi:
            try:
                c = wmi.WMI()
                controllers = c.Win32_VideoController()
                chosen = None
                for vc in controllers:
                    name = str(getattr(vc, "Name", "")).strip()
                    if any(d in name.upper() for d in ["NVIDIA", "GEFORCE", "RTX", "GTX", "RADEON"]):
                        chosen = vc
                        break
                if not chosen and controllers:
                    chosen = controllers[0]

                if chosen:
                    self.gpu_name = getattr(chosen, "Name", "GPU Adapter")
                    raw_ram = getattr(chosen, "AdapterRAM", 0) or 0
                    self.gpu_vram_total_mb = int(raw_ram) // (1024 * 1024)
                    self.gpu_driver = getattr(chosen, "DriverVersion", "")
            except Exception:
                log.warning("GpuMetricsReader._detect_gpu_info gagal", exc_info=True)

    def _init_pdh(self):
        if not win32pdh:
            return
        try:
            self.pdh_query = win32pdh.OpenQuery()
            try:
                self.h_gpu_3d = win32pdh.AddCounter(
                    self.pdh_query, r'\GPU Engine(*_engtype_3D)\Utilization Percentage'
                )
            except Exception:
                log.warning("GpuMetricsReader._init_pdh gagal", exc_info=True)
            try:
                self.h_vram_ded = win32pdh.AddCounter(
                    self.pdh_query, r'\GPU Adapter Memory(*)\Dedicated Usage'
                )
            except Exception:
                log.warning("GpuMetricsReader._init_pdh gagal (2)", exc_info=True)
            try:
                self.h_vram_sh = win32pdh.AddCounter(
                    self.pdh_query, r'\GPU Adapter Memory(*)\Shared Usage'
                )
            except Exception:
                log.warning("GpuMetricsReader._init_pdh gagal (3)", exc_info=True)
            win32pdh.CollectQueryData(self.pdh_query)
        except Exception:
            log.warning("GpuMetricsReader._init_pdh gagal (4)", exc_info=True)
            self.pdh_query = None

    def read_metrics(self):
        load_3d = None
        if self.nvml.available:
            load_3d = self.nvml.get_gpu_load()

        if load_3d is None and self.pdh_query and self.h_gpu_3d:
            try:
                win32pdh.CollectQueryData(self.pdh_query)
                res = win32pdh.GetFormattedCounterArray(self.h_gpu_3d, win32pdh.PDH_FMT_DOUBLE)
                total = sum(v for v in res.values() if v > 0)
                load_3d = min(100.0, total)
            except Exception:
                log.warning("GpuMetricsReader.read_metrics gagal", exc_info=True)
                load_3d = 0.0

        if load_3d is None:
            load_3d = 0.0

        vram_used_mb = 0.0
        if self.pdh_query:
            try:
                if self.h_vram_ded:
                    res_ded = win32pdh.GetFormattedCounterArray(self.h_vram_ded, win32pdh.PDH_FMT_DOUBLE)
                    vram_used_mb += sum(v for v in res_ded.values()) / (1024 * 1024)
                if self.h_vram_sh:
                    res_sh = win32pdh.GetFormattedCounterArray(self.h_vram_sh, win32pdh.PDH_FMT_DOUBLE)
                    vram_used_mb += sum(v for v in res_sh.values()) / (1024 * 1024)
            except Exception:
                log.warning("GpuMetricsReader.read_metrics gagal (2)", exc_info=True)

        clock_mhz = self.nvml.get_clock_mhz() if self.nvml.available else None
        nvml_temp = self.nvml.get_temperature() if self.nvml.available else None

        return {
            "load_3d": round(load_3d, 1),
            "vram_used_mb": round(vram_used_mb, 1),
            "clock_mhz": clock_mhz,
            "nvml_temp": nvml_temp,
            "gpu_name": self.gpu_name,
            "vram_total_mb": self.gpu_vram_total_mb,
            "driver": self.gpu_driver,
            "is_nvml": self.nvml.available,
        }


class GpuStressCanvas(QOpenGLWidget):
    """
    Hardware-accelerated 3D Stress Rendering Canvas via Windows native OpenGL.
    Renders rotating multi-faceted geometry with lighting, depth-buffer sorting,
    and a real-time HUD with FPS, frame-times, and polygon metrics.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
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

    def initializeGL(self):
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

    def paintGL(self):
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
        fps_color = QColor("#059669") if self.fps >= 50 else (QColor("#F59E0B") if self.fps >= 25 else QColor("#DC2626"))
        painter.setPen(fps_color)
        painter.drawText(22, 32, f"FPS: {self.fps:.1f}")

        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Normal))
        painter.setPen(QColor("#94A3B8"))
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
            painter.setPen(QColor("#CBD5E1"))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(20, self.height() - 17, f"Renderer: {self.renderer_name[:42]}")

        painter.end()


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
        btn_close.setStyleSheet("""
            background-color: rgba(15, 23, 42, 0.8);
            color: #F1F5F9;
            border: 1px solid #475569;
            padding: 8px 16px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 600;
        """)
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
    4. Emergency safety cutoff at >= 92°C to prevent hardware damage.
    """
    def __init__(self):
        super().__init__()
        self.metrics_reader = GpuMetricsReader()
        self.thermal_reader = _global_thermal_reader

        self.is_stress_running = False
        self.seconds_elapsed = 0
        self.total_duration = 30
        self.baseline_fps = None
        self.peak_temp = 0.0
        self.min_temp = 999.0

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
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #F4F4F4; }")

        content = QWidget()
        content.setStyleSheet("background-color: #F4F4F4;")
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
        title.setStyleSheet("font-size: 15px; font-weight: 700; color: #000000;")
        header_top_row.addWidget(title)
        header_top_row.addStretch()

        gpu_desc = f"GPU: {self.metrics_reader.gpu_name}"
        if self.metrics_reader.gpu_vram_total_mb > 0:
            gpu_desc += f" ({self.metrics_reader.gpu_vram_total_mb} MB VRAM)"
        if self.metrics_reader.gpu_driver:
            gpu_desc += f" | Driver: {self.metrics_reader.gpu_driver}"

        self.sub_header = QLabel(gpu_desc)
        self.sub_header.setStyleSheet("color: #5A6578; font-size: 11px;")
        header_top_row.addWidget(self.sub_header)
        h_layout.addLayout(header_top_row)

        # Ambient sensor warning banner (hidden by default)
        self.ambient_warning = QFrame()
        self.ambient_warning.setStyleSheet("""
            QFrame {
                background-color: #FFFBEB;
                border: 1px solid #FCD34D;
                border-radius: 6px;
                padding: 8px 12px;
            }
        """)
        aw_layout = QHBoxLayout(self.ambient_warning)
        aw_layout.setContentsMargins(10, 6, 10, 6)
        aw_layout.setSpacing(10)
        aw_text = QLabel(
            "⚠ Sensor GPU laptop ini hanya membaca suhu ambient motherboard (24-27°C). "
            "Untuk membaca suhu GPU/SoC hardware sesungguhnya, jalankan aplikasi sebagai Administrator."
        )
        aw_text.setStyleSheet("color: #92400E; font-size: 11px; font-weight: 500;")
        aw_text.setWordWrap(True)
        aw_layout.addWidget(aw_text, 1)

        btn_admin = QPushButton("Jalankan sebagai Admin")
        btn_admin.setStyleSheet("""
            background-color: #F59E0B;
            color: #FFFFFF;
            font-size: 11px;
            font-weight: 600;
            padding: 6px 14px;
            border-radius: 5px;
            border: none;
        """)
        btn_admin.clicked.connect(self._relaunch_as_admin)
        aw_layout.addWidget(btn_admin)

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
        lbl_c1.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_gpu_temp = QLabel("-- °C")
        self.val_gpu_temp.setStyleSheet("font-size: 20px; font-weight: 700; color: #059669;")
        self.bar_gpu_temp = QProgressBar()
        self.bar_gpu_temp.setRange(0, 100)
        self.bar_gpu_temp.setValue(0)
        self.bar_gpu_temp.setFixedHeight(5)
        self.bar_gpu_temp.setTextVisible(False)
        self.sub_gpu_temp = QLabel("Min: --°C | Puncak: --°C")
        self.sub_gpu_temp.setStyleSheet("color: #64748B; font-size: 10px;")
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
        lbl_c2.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_gpu_load = QLabel("-- %")
        self.val_gpu_load.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        self.bar_gpu_load = QProgressBar()
        self.bar_gpu_load.setRange(0, 100)
        self.bar_gpu_load.setValue(0)
        self.bar_gpu_load.setFixedHeight(5)
        self.bar_gpu_load.setTextVisible(False)
        self.sub_gpu_load = QLabel("Engine: 3D Rasterizer")
        self.sub_gpu_load.setStyleSheet("color: #64748B; font-size: 10px;")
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
        lbl_c3.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_gpu_fps = QLabel("-- FPS")
        self.val_gpu_fps.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        self.bar_fps_placeholder = QWidget()
        self.bar_fps_placeholder.setFixedHeight(5)
        self.sub_gpu_fps = QLabel("Standby Preview")
        self.sub_gpu_fps.setStyleSheet("color: #64748B; font-size: 10px;")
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
        lbl_c4.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748B;")
        self.val_vram = QLabel("-- MB")
        self.val_vram.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        self.bar_vram = QProgressBar()
        self.bar_vram.setRange(0, 100)
        self.bar_vram.setValue(0)
        self.bar_vram.setFixedHeight(5)
        self.bar_vram.setTextVisible(False)
        self.sub_vram = QLabel("Memori Grafis")
        self.sub_vram.setStyleSheet("color: #64748B; font-size: 10px;")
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
        vc_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0F172A;")
        vc_header.addWidget(vc_title)
        vc_header.addStretch()
        self.lbl_time_counter = QLabel("Waktu Tes: 00:00")
        self.lbl_time_counter.setStyleSheet("font-size: 12px; font-weight: 700; color: #1E40AF;")
        vc_header.addWidget(self.lbl_time_counter)
        vc_layout.addLayout(vc_header)

        self.lbl_verdict_banner = QLabel("● Siap Diuji")
        self.lbl_verdict_banner.setStyleSheet("""
            background-color: #F8FAFC;
            color: #475569;
            font-size: 12px;
            font-weight: 600;
            padding: 6px 12px;
            border: 1px solid #E2E8F0;
            border-radius: 6px;
        """)
        self.lbl_verdict_banner.setWordWrap(True)
        vc_layout.addWidget(self.lbl_verdict_banner)
        layout.addWidget(verdict_card)

        # 4. 3D OpenGL Canvas Card
        canvas_card = QFrame()
        canvas_card.setProperty("class", "Card")
        cc_layout = QVBoxLayout(canvas_card)
        cc_layout.setContentsMargins(10, 10, 10, 10)
        cc_layout.setSpacing(8)

        self.canvas = GpuStressCanvas()
        self.canvas.setMinimumHeight(240)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.canvas.renderer_name = self.metrics_reader.gpu_name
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
        lbl_dur.setStyleSheet("font-size: 12px; font-weight: 600; color: #000000;")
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
        lbl_int.setStyleSheet("font-size: 12px; font-weight: 600; color: #000000;")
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
        self.btn_fullscreen.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF;
                color: #000000;
                font-size: 13px;
                font-weight: 600;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background-color: #F8FAFC;
                border-color: #94A3B8;
            }
        """)
        self.btn_fullscreen.clicked.connect(self._open_fullscreen)
        c_layout.addWidget(self.btn_fullscreen)

        # Start / Stop Toggle Button
        self.btn_toggle = QPushButton("Mulai Stress Test GPU")
        self.btn_toggle.setProperty("class", "PrimaryBtn")
        self.btn_toggle.setFixedHeight(32)
        self.btn_toggle.setStyleSheet("""
            QPushButton {
                background-color: #0169E9;
                color: #FFFFFF;
                font-size: 13px;
                font-weight: 700;
                border: none;
                border-radius: 6px;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background-color: #0059C6;
            }
            QPushButton:pressed {
                background-color: #004BB0;
            }
        """)
        self.btn_toggle.clicked.connect(self.toggle_stress_test)
        c_layout.addWidget(self.btn_toggle)

        layout.addWidget(ctrl_card)
        layout.addStretch()

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

    def _on_intensity_changed(self, index: int):
        self.canvas.intensity = index

    def _open_fullscreen(self):
        dlg = GpuFullscreenDialog(
            intensity=self.canvas.intensity,
            is_stressing=self.is_stress_running,
            renderer_name=self.metrics_reader.gpu_name,
            parent=self
        )
        dlg.exec()

    def _relaunch_as_admin(self):
        """Restart aplikasi dengan hak Administrator (UAC elevation)."""
        try:
            exe = sys.executable
            script = os.path.abspath(sys.argv[0]) if sys.argv[0] else ""
            if getattr(sys, '_MEIPASS', None):
                ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, "", None, 1)
            else:
                ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, f'"{script}"', None, 1)
            QApplication.instance().quit()
        except Exception:
            log.debug("GpuStressTesterTab._relaunch_as_admin gagal", exc_info=True)

    def toggle_stress_test(self):
        if self.is_stress_running:
            self.stop_stress_test(completed_normally=False)
        else:
            self.start_stress_test()

    def start_stress_test(self):
        dur_map = {0: 30, 1: 60, 2: 180, 3: 300, 4: 0}
        self.total_duration = dur_map.get(self.combo_duration.currentIndex(), 30)

        self.is_stress_running = True
        self.seconds_elapsed = 0
        self.baseline_fps = None
        self.canvas.is_stressing = True
        self.canvas.intensity = self.combo_intensity.currentIndex()

        # Drive unconstrained 3D rendering updates
        self.anim_timer.stop()
        self.anim_timer.start(0)

        self.combo_duration.setEnabled(False)
        self.combo_intensity.setEnabled(False)

        self.btn_toggle.setText("Hentikan Stress Test GPU")
        self.btn_toggle.setProperty("class", "DangerBtn")
        self.btn_toggle.setStyleSheet("""
            QPushButton {
                background-color: #DC2626;
                color: #FFFFFF;
                font-size: 13px;
                font-weight: 700;
                border: none;
                border-radius: 6px;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background-color: #B91C1C;
            }
            QPushButton:pressed {
                background-color: #991B1B;
            }
        """)

        self.lbl_verdict_banner.setText("● Menguji Performa...")
        self.lbl_verdict_banner.setStyleSheet("""
            background-color: #EFF6FF;
            color: #1D4ED8;
            font-size: 12px;
            font-weight: 600;
            padding: 6px 12px;
            border: 1px solid #BFDBFE;
            border-radius: 6px;
        """)

    def stop_stress_test(self, completed_normally=False):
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
        self.btn_toggle.setProperty("class", "PrimaryBtn")
        self.btn_toggle.setStyleSheet("""
            QPushButton {
                background-color: #0169E9;
                color: #FFFFFF;
                font-size: 13px;
                font-weight: 700;
                border: none;
                border-radius: 6px;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background-color: #0059C6;
            }
            QPushButton:pressed {
                background-color: #004BB0;
            }
        """)

        if completed_normally:
            p_text = f" (Puncak: {self.peak_temp:.1f}°C)" if self.peak_temp > 0 else ""
            self.lbl_verdict_banner.setText(f"✓ Lolos Uji Stabilitas{p_text}")
            self.lbl_verdict_banner.setStyleSheet("""
                background-color: #ECFDF5;
                color: #047857;
                font-size: 12px;
                font-weight: 600;
                padding: 6px 12px;
                border: 1px solid #6EE7B7;
                border-radius: 6px;
            """)
        else:
            if not self.lbl_verdict_banner.text().startswith("⚠️ PROTEKSI DARURAT"):
                self.lbl_verdict_banner.setText("● Pengujian Dihentikan Manual")
                self.lbl_verdict_banner.setStyleSheet("""
                    background-color: #F1F5F9;
                    color: #475569;
                    font-size: 12px;
                    font-weight: 600;
                    padding: 6px 12px;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                """)

    def pause_view(self):
        """Hentikan rendering 3D saat tab tidak dilihat untuk menghemat resource GPU/CPU."""
        if not self.is_stress_running and self.anim_timer.isActive():
            self.anim_timer.stop()

    def resume_view(self):
        """Lanjutkan rendering 3D saat tab aktif dibuka."""
        if not self.anim_timer.isActive():
            self.anim_timer.start(0 if self.is_stress_running else 33)
        self._on_dynamic_tick()

    def _on_dynamic_tick(self):
        # 1. GPU Telemetry
        metrics = self.metrics_reader.read_metrics()

        # Determine Temperature: NVML (NVIDIA), LHM GPU (DTS), or Package SoC Thermal Zone (Intel/AMD)
        gpu_temp = metrics["nvml_temp"]
        temp_src = "NVIDIA NVML"
        if gpu_temp is None:
            lhm_gpu, lhm_gpu_src = self.thermal_reader.read_gpu_temperature()
            if lhm_gpu is not None:
                gpu_temp = lhm_gpu
                temp_src = lhm_gpu_src
            else:
                soc_temp, soc_src = self.thermal_reader.read_temperature()
                if soc_temp is not None:
                    gpu_temp = soc_temp
                    temp_src = f"SoC ({soc_src})"

        is_ambient = self.thermal_reader.is_ambient_only and (temp_src.startswith("SoC") or "Ambient" in temp_src)
        if hasattr(self, 'ambient_warning'):
            self.ambient_warning.setVisible(is_ambient and not _is_admin())

        if gpu_temp is not None:
            if is_ambient:
                self.sub_gpu_temp.setText(f"Suhu Ruangan / Ambient (bukan GPU die)")
                t_col = "#64748B"
            else:
                if gpu_temp < self.min_temp:
                    self.min_temp = gpu_temp
                if gpu_temp > self.peak_temp:
                    self.peak_temp = gpu_temp
                self.sub_gpu_temp.setText(f"Min: {self.min_temp:.1f}°C | Puncak: {self.peak_temp:.1f}°C")
                if gpu_temp < 65:
                    t_col = "#059669"
                elif gpu_temp < 78:
                    t_col = "#F59E0B"
                elif gpu_temp < 88:
                    t_col = "#F97316"
                else:
                    t_col = "#DC2626"

            self.val_gpu_temp.setText(f"{gpu_temp:.1f} °C")
            self.bar_gpu_temp.setValue(int(gpu_temp))
            self.val_gpu_temp.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {t_col};")
            self.bar_gpu_temp.setStyleSheet(f"QProgressBar::chunk {{ background-color: {t_col}; }}")

            # Emergency Safety Cutoff (only when not ambient)
            if self.is_stress_running and not is_ambient and gpu_temp >= 92.0:
                self.stop_stress_test(completed_normally=False)
                self.lbl_verdict_banner.setText("⚠️ PROTEKSI DARURAT: Suhu GPU mencapai ≥ 92°C! Pengujian dihentikan secara otomatis untuk mencegah kerusakan chip grafis.")
                self.lbl_verdict_banner.setStyleSheet("background-color: #FEF2F2; color: #DC2626; font-size: 12px; font-weight: 700; padding: 10px 14px; border: 2px solid #EF4444; border-radius: 6px;")
                return
        else:
            self.val_gpu_temp.setText("N/A")
            self.val_gpu_temp.setStyleSheet("font-size: 20px; font-weight: 700; color: #64748B;")
            self.sub_gpu_temp.setText("Sensor GPU Terbatas")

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
                        v_bg = "#FEF2F2"; v_color = "#DC2626"; v_border = "#EF4444"
                    elif fps_drop_pct >= 12.0 or (gpu_temp and gpu_temp >= 78.0):
                        v_msg = f"🟡 Beban Tinggi: Suhu GPU {gpu_temp:.1f}°C, fluktuasi ({fps_drop_pct:.1f}%)"
                        v_bg = "#FFFBEB"; v_color = "#B45309"; v_border = "#FCD34D"
                    else:
                        v_msg = f"🟢 Performa GPU Prima: Rendering stabil ({fps_val:.1f} FPS), suhu {gpu_temp:.1f}°C"
                        v_bg = "#ECFDF5"; v_color = "#047857"; v_border = "#6EE7B7"

                    self.lbl_verdict_banner.setText(v_msg)
                    self.lbl_verdict_banner.setStyleSheet(f"background-color: {v_bg}; color: {v_color}; font-size: 12px; font-weight: 600; padding: 6px 12px; border: 1px solid {v_border}; border-radius: 6px;")

            if self.total_duration > 0 and self.seconds_elapsed >= self.total_duration:
                self.stop_stress_test(completed_normally=True)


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
class StorageDetector:
    """Mendeteksi seluruh drive fisik yang terpasang pada laptop dan mengevaluasi telemetri S.M.A.R.T."""
    @staticmethod
    def get_all_drives():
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

            res = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True, text=True, timeout=8, startupinfo=startupinfo
            )
            if res.stdout.strip():
                data = json.loads(res.stdout)
                if isinstance(data, dict):
                    data = [data]
                for item in data:
                    parsed = StorageDetector._parse_drive_item(item)
                    if parsed:
                        drives.append(parsed)
        except Exception as e:
            log.warning("StorageDetector.get_all_drives gagal", exc_info=True)
            print(f"[StorageDetector] Query error: {e}")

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
            model = None
            serial = None
            firmware = None
            if res_dev:
                raw = bytes(out_dev)
                p_off = int.from_bytes(raw[16:20], 'little')
                r_off = int.from_bytes(raw[20:24], 'little')
                s_off = int.from_bytes(raw[24:28], 'little')
                if p_off and p_off < len(raw):
                    model = raw[p_off:].split(b'\x00')[0].decode('ascii', errors='ignore').strip()
                if r_off and r_off < len(raw):
                    firmware = raw[r_off:].split(b'\x00')[0].decode('ascii', errors='ignore').strip()
                if s_off and s_off < len(raw):
                    serial = raw[s_off:].split(b'\x00')[0].decode('ascii', errors='ignore').strip()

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
                sn_nvme = data[4:24].decode('ascii', errors='ignore').strip()
                mn_nvme = data[24:64].decode('ascii', errors='ignore').strip()
                fr_nvme = data[64:72].decode('ascii', errors='ignore').strip()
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
        self.setStyleSheet("""
            SQLDiskMarkWidget {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        # ----------------------------------------------------
        # Top Toolbar (CDM Top Bar)
        # ----------------------------------------------------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        # Big "All" Green Button
        self.btn_all = QPushButton("All")
        self.btn_all.setFixedSize(92, 36)
        self.btn_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_all.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #86EFAC, stop:0.5 #22C55E, stop:1 #16A34A);
                color: #052E16;
                font-size: 15px;
                font-weight: 800;
                border: 1px solid #15803D;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #A7F3D0, stop:0.5 #34D399, stop:1 #10B981);
            }
            QPushButton:pressed {
                background-color: #15803D;
                color: #FFFFFF;
            }
            QPushButton:disabled {
                background-color: #E2E8F0;
                color: #94A3B8;
                border: 1px solid #CBD5E1;
            }
        """)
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
        self.btn_stop.setFixedSize(65, 34)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #F1F5F9;
                color: #64748B;
                border: 1px solid #CBD5E1;
                border-radius: 4px;
                font-weight: 700;
                font-size: 13px;
            }
            QPushButton:enabled {
                background-color: #EF4444;
                color: #FFFFFF;
                border: 1px solid #DC2626;
            }
            QPushButton:enabled:hover {
                background-color: #DC2626;
            }
        """)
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
        lbl_read_hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #0F172A; padding: 4px;")

        lbl_write_hdr = QLabel("Write (MB/s)")
        lbl_write_hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_write_hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #0F172A; padding: 4px;")

        grid.addWidget(QLabel(""), 0, 0)
        grid.addWidget(lbl_read_hdr, 0, 1)
        grid.addWidget(lbl_write_hdr, 0, 2)

        # 4 Test Rows:
        self.rows = [
            ("SEQ1M_Q8T1", "SEQ1M\nQ8T1"),
            ("SEQ1M_Q1T1", "SEQ1M\nQ1T1"),
            ("RND4K_Q32T1", "RND4K\nQ32T1"),
            ("RND4K_Q1T1", "RND4K\nQ1T1")
        ]

        self.row_widgets = {}

        for row_idx, (key, label_txt) in enumerate(self.rows, start=1):
            btn = QPushButton(label_txt)
            btn.setFixedSize(92, 56)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #BBF7D0, stop:0.5 #4ADE80, stop:1 #22C55E);
                    color: #052E16;
                    font-size: 12px;
                    font-weight: 800;
                    border: 1px solid #16A34A;
                    border-radius: 4px;
                    text-align: center;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #DCFCE7, stop:0.5 #86EFAC, stop:1 #4ADE80);
                }
                QPushButton:pressed {
                    background-color: #15803D;
                    color: #FFFFFF;
                }
                QPushButton:disabled {
                    background-color: #E2E8F0;
                    color: #94A3B8;
                    border: 1px solid #CBD5E1;
                }
            """)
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
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #E2E8F0;
                border: none;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background-color: #22C55E;
                border-radius: 2px;
            }
        """)
        layout.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Ready")
        self.lbl_status.setStyleSheet("font-size: 11px; color: #64748B; font-weight: 500;")
        layout.addWidget(self.lbl_status)

        self.update_drive_dropdown()

    def _combo_style(self):
        return """
            QComboBox {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 4px;
                padding: 5px 8px;
                font-size: 12px;
                font-weight: 600;
                color: #0F172A;
            }
            QComboBox::drop-down {
                border: none;
                width: 18px;
            }
        """

    def _score_box_style(self, active: bool = False):
        if active:
            return """
                QLabel {
                    background-color: #F0FDF4;
                    border: 2px solid #22C55E;
                    border-radius: 4px;
                    font-size: 32px;
                    font-weight: 800;
                    color: #15803D;
                    font-family: 'Segoe UI', 'Consolas', sans-serif;
                }
            """
        return """
            QLabel {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 4px;
                font-size: 32px;
                font-weight: 800;
                color: #0F172A;
                font-family: 'Segoe UI', 'Consolas', sans-serif;
            }
        """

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
        self.btn_all.setText("All")
        self.btn_stop.setEnabled(False)
        self.cmb_size.setEnabled(True)
        self.cmb_drive.setEnabled(True)
        self.cmb_passes.setEnabled(True)
        for k, (key, label_txt) in zip(self.row_widgets, self.rows):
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

        self.init_ui()
        QTimer.singleShot(80, self.refresh_drives)

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #F8FAFC; }")

        content = QWidget()
        content.setStyleSheet("background-color: #F8FAFC;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(14)

        # ----------------------------------------------------
        # Top Header Bar
        # ----------------------------------------------------
        header_row = QHBoxLayout()
        header_box = QVBoxLayout()
        header_box.setSpacing(2)

        title = QLabel("Storage Diagnostic")
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        header_box.addWidget(title)
        header_row.addLayout(header_box)
        header_row.addStretch()

        # Audio Alert Checkbox
        self.chk_audio_alert = QCheckBox("🔊 Alarm Suara Bahaya Aktif")
        self.chk_audio_alert.setChecked(True)
        self.chk_audio_alert.setStyleSheet("""
            QCheckBox {
                font-size: 12px;
                font-weight: 600;
                color: #334155;
                padding-right: 10px;
            }
        """)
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
        self.banner_critical.setStyleSheet("""
            QFrame {
                background-color: #FEF2F2;
                border: 1px solid #EF4444;
                border-radius: 8px;
                padding: 10px 14px;
            }
        """)
        b_layout = QHBoxLayout(self.banner_critical)
        b_layout.setContentsMargins(0, 0, 0, 0)
        self.lbl_critical_banner_text = QLabel("🔴 PERINGATAN BAHAYA: DRIVE MENGALAMI BAD SECTOR / KERUSAKAN SEKTOR KRITIS! SEGERA BACKUP DATA PELANGGAN!")
        self.lbl_critical_banner_text.setStyleSheet("font-size: 12px; font-weight: 700; color: #DC2626;")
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
        lbl_sel.setStyleSheet("font-size: 11px; font-weight: 700; color: #64748B; letter-spacing: 0.5px;")
        sel_layout.addWidget(lbl_sel)

        self.cmb_drives = QComboBox()
        self.cmb_drives.setStyleSheet("""
            QComboBox {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 13px;
                font-weight: 600;
                color: #0F172A;
                min-width: 400px;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QComboBox QAbstractItemView {
                background-color: #FFFFFF;
                color: #0F172A;
                selection-background-color: #3B82F6;
                selection-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                padding: 4px;
            }
        """)
        self.cmb_drives.currentIndexChanged.connect(self.on_drive_selected)
        sel_layout.addWidget(self.cmb_drives, 1)

        sel_layout.addStretch()
        layout.addWidget(sel_card)

        # ----------------------------------------------------
        # Unified Compact SQLDiskInfo Dashboard Card
        # ----------------------------------------------------
        cdi_card = QFrame()
        cdi_card.setProperty("class", "Card")
        cdi_card.setStyleSheet("""
            QFrame.Card {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 8px;
                padding: 14px 16px;
            }
        """)
        cdi_layout = QVBoxLayout(cdi_card)
        cdi_layout.setContentsMargins(14, 12, 14, 14)
        cdi_layout.setSpacing(10)

        # Drive Model Title Header
        model_row = QHBoxLayout()
        self.lbl_drive_model = QLabel("Mendeteksi drive...")
        self.lbl_drive_model.setStyleSheet("font-size: 15px; font-weight: 800; color: #0F172A;")
        model_row.addWidget(self.lbl_drive_model)

        self.lbl_drive_cap_tag = QLabel("")
        self.lbl_drive_cap_tag.setStyleSheet("font-size: 13px; font-weight: 700; color: #2563EB; padding-left: 6px;")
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
        self.frame_health.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1E3A8A, stop:1 #3B82F6);
                border-radius: 8px;
                border: 1px solid #1D4ED8;
            }
        """)
        fh_layout = QVBoxLayout(self.frame_health)
        fh_layout.setContentsMargins(8, 8, 8, 8)
        fh_layout.setSpacing(2)
        fh_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_health_title = QLabel("Health Status")
        self.lbl_health_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_health_title.setStyleSheet("color: #BFDBFE; font-size: 11px; font-weight: 600;")
        self.lbl_health_val = QLabel("Good")
        self.lbl_health_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_health_val.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: 800;")
        self.lbl_health_pct = QLabel("97 %")
        self.lbl_health_pct.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_health_pct.setStyleSheet("color: #93C5FD; font-size: 12px; font-weight: 700;")

        fh_layout.addWidget(self.lbl_health_title)
        fh_layout.addWidget(self.lbl_health_val)
        fh_layout.addWidget(self.lbl_health_pct)
        badges_col.addWidget(self.frame_health)

        # 2. Temperature Pill Badge
        self.frame_temp = QFrame()
        self.frame_temp.setFixedSize(140, 60)
        self.frame_temp.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1E40AF, stop:1 #60A5FA);
                border-radius: 8px;
                border: 1px solid #2563EB;
            }
        """)
        ft_layout = QVBoxLayout(self.frame_temp)
        ft_layout.setContentsMargins(8, 8, 8, 8)
        ft_layout.setSpacing(2)
        ft_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_temp_title = QLabel("Temperature")
        self.lbl_temp_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_temp_title.setStyleSheet("color: #DBEAFE; font-size: 11px; font-weight: 600;")
        self.lbl_temp_val = QLabel("-- °C")
        self.lbl_temp_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_temp_val.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: 800;")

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
            k.setStyleSheet("color: #64748B; font-size: 11px; font-weight: 600;")
            v = QLabel("--")
            v.setStyleSheet("color: #0F172A; font-size: 11px; font-weight: 700;")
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

        grid_telemetry.addWidget(k_fw, 0, 0); grid_telemetry.addWidget(self.val_firmware, 0, 1)
        grid_telemetry.addWidget(k_sn, 1, 0); grid_telemetry.addWidget(self.val_serial, 1, 1)
        grid_telemetry.addWidget(k_int, 2, 0); grid_telemetry.addWidget(self.val_interface, 2, 1)
        grid_telemetry.addWidget(k_tm, 3, 0); grid_telemetry.addWidget(self.val_transfer_mode, 3, 1)
        grid_telemetry.addWidget(k_dl, 4, 0); grid_telemetry.addWidget(self.val_drive_letter, 4, 1)
        grid_telemetry.addWidget(k_std, 5, 0); grid_telemetry.addWidget(self.val_standard, 5, 1)
        grid_telemetry.addWidget(k_feat, 6, 0); grid_telemetry.addWidget(self.val_features, 6, 1)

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
        frame.setStyleSheet("""
            QFrame {
                background-color: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 6px;
                padding: 10px;
            }
        """)
        vbox = QVBoxLayout(frame)
        vbox.setContentsMargins(4, 4, 4, 4)
        vbox.setSpacing(3)

        lbl = QLabel(label)
        lbl.setStyleSheet("font-size: 11px; color: #64748B; font-weight: 500;")
        val = QLabel(init_val)
        val.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")

        vbox.addWidget(lbl)
        vbox.addWidget(val)
        return {"frame": frame, "lbl": lbl, "val": val, "is_health": is_health}

    def refresh_drives(self):
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setText("Memindai...")

        class ScanWorker(QThread):
            done_signal = Signal(list)
            def run(self):
                d = StorageDetector.get_all_drives()
                self.done_signal.emit(d)

        self.scan_worker = ScanWorker()
        self.scan_worker.done_signal.connect(self._on_drives_loaded)
        self.scan_worker.start()

    def _on_drives_loaded(self, drives):
        self.btn_refresh.setEnabled(True)
        self.btn_refresh.setText("↻ Pindai Ulang Drive")
        self.drives = drives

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

        if verdict == "GOOD":
            h_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1E3A8A, stop:1 #3B82F6)"
            h_border = "#1D4ED8"
            h_title_col = "#BFDBFE"
            h_val_col = "#FFFFFF"
            h_pct_col = "#93C5FD"
            h_text = "Good"
        elif verdict == "WARNING":
            h_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #78350F, stop:1 #D97706)"
            h_border = "#B45309"
            h_title_col = "#FEF3C7"
            h_val_col = "#FFFFFF"
            h_pct_col = "#FDE68A"
            h_text = "Caution"
        elif verdict == "CRITICAL":
            h_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7F1D1D, stop:1 #EF4444)"
            h_border = "#DC2626"
            h_title_col = "#FEE2E2"
            h_val_col = "#FFFFFF"
            h_pct_col = "#FECACA"
            h_text = "Bad"
        else:
            h_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #334155, stop:1 #64748B)"
            h_border = "#475569"
            h_title_col = "#E2E8F0"
            h_val_col = "#FFFFFF"
            h_pct_col = "#CBD5E1"
            h_text = "Unknown"

        self.frame_health.setStyleSheet(f"""
            QFrame {{
                background: {h_bg};
                border-radius: 8px;
                border: 1px solid {h_border};
            }}
        """)
        self.lbl_health_title.setStyleSheet(f"color: {h_title_col}; font-size: 11px; font-weight: 600;")
        self.lbl_health_val.setText(h_text)
        self.lbl_health_val.setStyleSheet(f"color: {h_val_col}; font-size: 15px; font-weight: 800;")
        self.lbl_health_pct.setText(f"{pct} %" if pct is not None else "-- %")
        self.lbl_health_pct.setStyleSheet(f"color: {h_pct_col}; font-size: 12px; font-weight: 700;")

        # Temperature Badge styling
        if temp_val is not None:
            if temp_val >= 60:
                t_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #991B1B, stop:1 #F87171)"
                t_border = "#DC2626"
            elif temp_val >= 50:
                t_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #9A3412, stop:1 #FB923C)"
                t_border = "#EA580C"
            else:
                t_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1E40AF, stop:1 #60A5FA)"
                t_border = "#2563EB"
            self.lbl_temp_val.setText(f"{temp_val} °C")
        else:
            t_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #334155, stop:1 #64748B)"
            t_border = "#475569"
            self.lbl_temp_val.setText("-- °C")

        self.frame_temp.setStyleSheet(f"""
            QFrame {{
                background: {t_bg};
                border-radius: 8px;
                border: 1px solid {t_border};
            }}
        """)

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
        if err_sum > 0:
            self.val_media_errors.setStyleSheet("color: #DC2626; font-size: 11px; font-weight: 800;")
        else:
            self.val_media_errors.setStyleSheet("color: #059669; font-size: 11px; font-weight: 700;")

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

    def copy_diagnostic_report(self):
        if not self.current_drive:
            QMessageBox.warning(self, "Peringatan", "Belum ada drive yang dipilih.")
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
Dihasilkan oleh FixNow Diagnostics v{__version__} Enterprise
"""
        QApplication.clipboard().setText(report)
        QMessageBox.information(self, "Laporan Disalin", "Ringkasan laporan QC storage telah disalin ke clipboard.")

# Aliases
StorageHealthTab = StorageDiagnosticTab

from endurance_feature import EnduranceTestTab
from crash_analyzer_feature import CrashAnalyzerTab
from about_laptop_feature import AboutLaptopTab


# ============================================================================
# MAIN APPLICATION WINDOW
# ============================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"FixNow Diagnostics v{__version__} - Hardware Diagnostic Suite")
        self.resize(1180, 720)
        self.setMinimumSize(980, 620)

        app_icon = QIcon()
        if os.path.exists(resource_path("app_icon.ico")):
            app_icon.addFile(resource_path("app_icon.ico"))
        if os.path.exists(resource_path("app_icon.png")):
            app_icon.addFile(resource_path("app_icon.png"))
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)

        # Start isolated non-blocking background hardware monitor thread (0ms GUI impact)
        try:
            from experimental_thermal import is_beta_thermal_enabled, UserModeThermalEngine
            if is_beta_thermal_enabled():
                self.bg_monitor = UserModeThermalEngine()
            else:
                self.bg_monitor = BackgroundHardwareMonitor()
        except Exception:
            log.debug("MainWindow.__init__ gagal", exc_info=True)
            self.bg_monitor = BackgroundHardwareMonitor()

        self.bg_monitor.start()
        _global_thermal_reader.set_bg_monitor(self.bg_monitor)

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
        app_title = QLabel("FixNow Diagnostics")
        app_title.setObjectName("AppTitle")
        app_subtitle = QLabel("HARDWARE SUITE • ENTERPRISE")
        app_subtitle.setObjectName("AppSubtitle")
        title_box.addWidget(app_title)
        title_box.addWidget(app_subtitle)
        brand_row.addLayout(title_box)
        brand_row.addStretch()

        side_layout.addLayout(brand_row)
        side_layout.addSpacing(12)

        # Nav Buttons (8 Main Diagnostic Categories with Outline SVG Icons + Beta Features)
        self.nav_buttons = []
        nav_items = [
            ("Keyboard Tester", 0),
            ("Speaker Tester", 1),
            ("LCD / Dead Pixel", 2),
            ("Webcam Tester", 3),
            ("Microphone Tester", 4),
            ("Battery Health", 5),
            ("Suhu & Thermal (CPU)", 6),
            ("GPU Stress Test", 7),
            ("Storage Diagnostic", 8),
            ("TEST 24 JAM", 9),
            ("Crash Analyzer", 10),
        ]

        for text, index in nav_items:
            btn = QPushButton(f"  {text}")
            btn.setProperty("class", "NavBtn")
            btn.setCheckable(True)
            if index in NAV_ICONS_SVG:
                btn.setIcon(create_fluent_nav_icon(NAV_ICONS_SVG[index]))
                btn.setIconSize(QSize(18, 18))
            btn.clicked.connect(lambda checked, idx=index: self.switch_tab(idx))
            side_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        side_layout.addStretch()

        # Thin divider line before permanent About Laptop tab
        nav_sep = QFrame()
        nav_sep.setFrameShape(QFrame.Shape.HLine)
        nav_sep.setStyleSheet("background-color: #E2E8F0; max-height: 1px; margin: 4px 2px;")
        side_layout.addWidget(nav_sep)

        # Permanent Bottom Tab: About Laptop (Index 11)
        btn_about_laptop = QPushButton("  About Laptop")
        btn_about_laptop.setProperty("class", "NavBtn")
        btn_about_laptop.setCheckable(True)
        if 11 in NAV_ICONS_SVG:
            btn_about_laptop.setIcon(create_fluent_nav_icon(NAV_ICONS_SVG[11]))
            btn_about_laptop.setIconSize(QSize(18, 18))
        btn_about_laptop.clicked.connect(lambda checked, idx=11: self.switch_tab(idx))
        side_layout.addWidget(btn_about_laptop)
        self.nav_buttons.append(btn_about_laptop)

        # Sidebar Footer
        lbl_ver = QLabel(f"FixNow v{__version__} Enterprise\nJl. Cikutra 290 Bandung")
        lbl_ver.setStyleSheet("color: #5A6578; font-size: 10px; line-height: 1.3;")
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
        self.top_sys_bar = TopSystemInfoBar()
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
        self.tab_battery = BatteryHealthTab()
        self.tab_thermal_stress = ThermalCpuStressTab()
        self.tab_thermal = self.tab_thermal_stress
        self.tab_stress = self.tab_thermal_stress
        self.tab_gpu_stress = GpuStressTesterTab()
        self.tab_storage = StorageDiagnosticTab()
        self.tab_endurance = EnduranceTestTab()
        self.tab_crash_analyzer = CrashAnalyzerTab()
        self.tab_about_laptop = AboutLaptopTab()

        self.stack.addWidget(self.tab_keyboard)
        self.stack.addWidget(self.tab_speaker)
        self.stack.addWidget(self.tab_lcd)
        self.stack.addWidget(self.tab_webcam)
        self.stack.addWidget(self.tab_mic)
        self.stack.addWidget(self.tab_battery)
        self.stack.addWidget(self.tab_thermal_stress)
        self.stack.addWidget(self.tab_gpu_stress)
        self.stack.addWidget(self.tab_storage)
        self.stack.addWidget(self.tab_endurance)
        self.stack.addWidget(self.tab_crash_analyzer)
        self.stack.addWidget(self.tab_about_laptop)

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
            self.tab_storage.stop_benchmark()
            # PySide6 membongkar QThread yang masih berjalan saat interpreter keluar sehingga proses crash.
            scan = getattr(self.tab_storage, 'scan_worker', None)
            if scan is not None and scan.isRunning():
                scan.wait(3000)
        if hasattr(self, 'tab_speaker') and hasattr(self.tab_speaker, 'sound_engine'):
            self.tab_speaker.sound_engine.stop()
        if hasattr(self, 'bg_monitor'):
            self.bg_monitor.stop()
        if hasattr(self, 'tab_webcam'):
            self.tab_webcam.stop_camera()
        if hasattr(self, 'tab_mic'):
            self.tab_mic.stop_monitoring()
        if hasattr(self, 'tab_thermal_stress'):
            self.tab_thermal_stress.stop_stress_test()
            if hasattr(self.tab_thermal_stress, 'freq_reader') and self.tab_thermal_stress.freq_reader:
                self.tab_thermal_stress.freq_reader.close()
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
        super().closeEvent(event)


# ============================================================================
# ENTRY POINT
# ============================================================================
def main():
    # Enable High DPI Scaling on Windows
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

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
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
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

    app.setStyleSheet(MODERN_STYLE)

    log_path = setup_logging()
    logging.getLogger('fixnow').info('FixNow Diagnostics v%s dimulai, log: %s', __version__, log_path)
    reporter = ErrorReporter()
    install_excepthooks(reporter)

    window = MainWindow()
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
