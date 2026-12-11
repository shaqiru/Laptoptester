import os
import json
import time
import math
import glob
import ctypes
import struct
import tempfile
import subprocess
from datetime import datetime
from typing import Optional, Dict, Any

from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QRadialGradient, QLinearGradient, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QProgressBar, QScrollArea, QComboBox, QMessageBox
)
import logging
from fixnow.sensors.hub import THERMAL, default_hub
from fixnow.core.elevation import is_admin
from fixnow.sensors import pawnio
from fixnow.ui.status import temp_state, temp_unavailable
from fixnow.ui.widgets import set_state
from fixnow.ui.theme import tq

log = logging.getLogger("fixnow.endurance")

try:
    import psutil
except ImportError:
    psutil = None

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
ES_AWAYMODE_REQUIRED = 0x00000040


class WakeLockManager:
    @staticmethod
    def acquire() -> bool:
        try:
            res = ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED | ES_AWAYMODE_REQUIRED
            )
            return bool(res)
        except Exception:
            log.warning("WakeLockManager.acquire gagal", exc_info=True)
            return False

    @staticmethod
    def release() -> bool:
        try:
            res = ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            return bool(res)
        except Exception:
            log.warning("WakeLockManager.release gagal", exc_info=True)
            return False


class SessionCheckpointManager:
    def __init__(self, filename: str = "endurance_session.json"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.filepath = os.path.join(base_dir, filename)

    def write_checkpoint(self, data: Dict[str, Any]) -> bool:
        try:
            temp_fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(self.filepath), prefix="chk_", suffix=".tmp")
            with os.fdopen(temp_fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            if os.path.exists(self.filepath):
                os.remove(self.filepath)
            os.rename(temp_path, self.filepath)
            return True
        except Exception:
            log.warning("SessionCheckpointManager.write_checkpoint gagal", exc_info=True)
            if 'temp_path' in locals() and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    log.warning("SessionCheckpointManager.write_checkpoint gagal (2)", exc_info=True)
            return False

    def read_checkpoint(self) -> Optional[Dict[str, Any]]:
        if not os.path.exists(self.filepath):
            return None
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            log.warning("SessionCheckpointManager.read_checkpoint gagal", exc_info=True)
            return None

    def clear_checkpoint(self) -> bool:
        if os.path.exists(self.filepath):
            try:
                os.remove(self.filepath)
                return True
            except Exception:
                log.warning("SessionCheckpointManager.clear_checkpoint gagal", exc_info=True)
                return False
        return True


class CrashDiagnosticService:
    @staticmethod
    def inspect_prior_session(checkpoint: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not checkpoint:
            return None

        status = checkpoint.get("status")
        if status in ("STOPPED_NORMAL", "COMPLETED_PASSED"):
            return None

        last_hb = checkpoint.get("last_heartbeat_timestamp", 0)
        boot_time = psutil.boot_time() if psutil else 0

        is_reboot = (boot_time > last_hb + 5) if boot_time and last_hb else False
        is_timed_out = (time.time() - last_hb > 120) if last_hb else False

        if not (is_reboot or is_timed_out or status in ("RUNNING", "PAUSED")):
            return None

        elapsed_sec = checkpoint.get("elapsed_seconds", 0)
        hours = elapsed_sec // 3600
        minutes = (elapsed_sec % 3600) // 60
        seconds = elapsed_sec % 60
        time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

        result = {
            "elapsed_str": time_str,
            "elapsed_seconds": elapsed_sec,
            "last_heartbeat": checkpoint.get("last_heartbeat_str", "Tidak Diketahui"),
            "last_cpu_temp": checkpoint.get("last_cpu_temp", "--"),
            "last_gpu_temp": checkpoint.get("last_gpu_temp", "--"),
            "bugcheck_code": "0x00000000",
            "bugcheck_name": "Unknown / Thermal Power Loss",
            "dump_file": None,
            "event_source": "Heartbeat Analysis"
        }

        minidump_info = CrashDiagnosticService._scan_minidump(last_hb)
        if minidump_info:
            result.update(minidump_info)
        else:
            event_info = CrashDiagnosticService._scan_event_log()
            if event_info:
                result.update(event_info)

        return result

    @staticmethod
    def _scan_minidump(target_time: float) -> Optional[Dict[str, Any]]:
        dmp_dir = r"C:\Windows\Minidump"
        if not os.path.isdir(dmp_dir):
            return None

        try:
            dmp_files = glob.glob(os.path.join(dmp_dir, "*.dmp"))
            if not dmp_files:
                return None

            dmp_files.sort(key=os.path.getmtime, reverse=True)
            latest_dmp = dmp_files[0]

            bugcheck_code = 0
            with open(latest_dmp, "rb") as f:
                header = f.read(256)
                if len(header) >= 140:
                    sig = header[:4]
                    if sig in (b"PAGE", b"MDMP", b"PAGD"):
                        if len(header) >= 40:
                            bugcheck_code = struct.unpack_from("<I", header, 12)[0]

            code_hex = f"0x{bugcheck_code:08X}"
            return {
                "bugcheck_code": code_hex,
                "bugcheck_name": CrashDiagnosticService._resolve_bugcheck_name(code_hex),
                "dump_file": os.path.basename(latest_dmp),
                "event_source": "Windows Minidump"
            }
        except Exception:
            log.warning("CrashDiagnosticService._scan_minidump gagal", exc_info=True)
            return None

    @staticmethod
    def _scan_event_log() -> Optional[Dict[str, Any]]:
        try:
            ps_cmd = 'Get-WinEvent -FilterHashtable @{LogName="System"; Id=41,1001} -MaxEvents 3 -ErrorAction SilentlyContinue | Select-Object -Property Id,TimeCreated,Message | ConvertTo-Json'
            proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, timeout=4)
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                items = data if isinstance(data, list) else [data]
                for item in items:
                    msg = item.get("Message", "")
                    if "0x" in msg:
                        for token in msg.split():
                            if token.startswith("0x") and len(token) >= 8:
                                return {
                                    "bugcheck_code": token.upper(),
                                    "bugcheck_name": CrashDiagnosticService._resolve_bugcheck_name(token.upper()),
                                    "event_source": "System Event Log (ID 1001)"
                                }
                    if item.get("Id") == 41:
                        return {
                            "bugcheck_code": "EVENT_ID_41",
                            "bugcheck_name": "Kernel-Power (Mati Daya Tiba-tiba / Overheat Trip)",
                            "event_source": "System Event Log (Kernel-Power)"
                        }
        except Exception:
            log.warning("CrashDiagnosticService._scan_event_log gagal", exc_info=True)
        return None

    @staticmethod
    def _resolve_bugcheck_name(code: str) -> str:
        names = {
            "0x00000124": "WHEA_UNCORRECTABLE_ERROR (Hardware/VRM/CPU Bus Malfunction)",
            "0x0000009C": "MACHINE_CHECK_EXCEPTION (Hardware/Memory Bus Error)",
            "0x000000D1": "DRIVER_IRQL_NOT_LESS_OR_EQUAL (Driver Conflict / Memory Error)",
            "0x0000000A": "IRQL_NOT_LESS_OR_EQUAL (Kernel / Paging Error)",
            "0x0000003B": "SYSTEM_SERVICE_EXCEPTION (Driver / Kernel Fault)",
            "0x00000050": "PAGE_FAULT_IN_NONPAGED_AREA (RAM / VRAM Instability)",
            "0x00000116": "VIDEO_TDR_FAILURE (GPU Timeout / VRAM Solder Fault)",
            "0x00000119": "VIDEO_SCHEDULER_INTERNAL_ERROR (GPU Driver Failure)",
            "0x00000133": "DPC_WATCHDOG_VIOLATION (Hardware / SSD Driver Freeze)",
            "0x00000139": "KERNEL_SECURITY_CHECK_FAILURE",
            "0x0000007E": "SYSTEM_THREAD_EXCEPTION_NOT_HANDLED",
            "EVENT_ID_41": "Kernel-Power (Mati Daya / Drop Jalur VCore / Overheat)"
        }
        return names.get(code, "UNEXPECTED_KERNEL_HALT")


class SyntheticVideoCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(190)
        self.angle = 0.0
        self.frame_count = 0
        self._is_running = False

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._render_frame)

    def start_animation(self):
        self._is_running = True
        self.timer.start(16)

    def stop_animation(self):
        self._is_running = False
        self.timer.stop()
        self.update()

    def _render_frame(self):
        self.angle += 0.04
        if self.angle > 2 * math.pi:
            self.angle -= 2 * math.pi
        self.frame_count += 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor(tq("$c_0a0d14")))

        if not self._is_running:
            painter.setPen(QPen(QColor(tq("$idle")), 1))
            painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Workload Standby — Klik [Start Test 24 Jam] untuk memulai")
            return

        cx, cy = w / 2, h / 2

        rad_grad = QRadialGradient(QPointF(cx, cy), max(w, h) * 0.45)
        rad_grad.setColorAt(0.0, QColor(1, 105, 233, 40))
        rad_grad.setColorAt(0.7, QColor(10, 13, 20, 200))
        rad_grad.setColorAt(1.0, QColor(10, 13, 20, 255))
        painter.fillRect(0, 0, w, h, rad_grad)

        for ring_idx in range(4):
            ring_radius = 45 + ring_idx * 26
            orbit_speed = (ring_idx + 1) * 0.7
            cur_angle = self.angle * orbit_speed

            painter.setPen(QPen(QColor(1, 105, 233, 50 - ring_idx * 10), 1, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), ring_radius, ring_radius)

            px = cx + ring_radius * math.cos(cur_angle)
            py = cy + ring_radius * math.sin(cur_angle)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(tq("$primary") if ring_idx % 2 == 0 else tq("$success"))))
            painter.drawEllipse(QPointF(px, py), 4.5, 4.5)

        bar_count = 28
        bar_width = max(3, int(w / (bar_count * 2.2)))
        spacing = 4
        start_x = int(cx - (bar_count * (bar_width + spacing)) / 2)
        bottom_y = h - 20

        for i in range(bar_count):
            wave = math.sin(self.angle * 2.5 + i * 0.28)
            bar_h = int(12 + (wave + 1) * 16)
            bx = start_x + i * (bar_width + spacing)
            by = bottom_y - bar_h

            lin_grad = QLinearGradient(bx, by, bx, bottom_y)
            lin_grad.setColorAt(0.0, QColor(tq("$primary")))
            lin_grad.setColorAt(1.0, QColor(1, 105, 233, 70))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(lin_grad)
            painter.drawRoundedRect(bx, by, bar_width, bar_h, 2, 2)

        painter.setPen(QPen(QColor(tq("$idle_bg")), 1))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        info_text = f"Synthetic Media Workload | 60 FPS Render Loop | Frames: {self.frame_count:,}"
        painter.drawText(16, 24, info_text)


class EnduranceTestTab(QWidget):
    def __init__(self, parent=None, sensor_hub=None):
        super().__init__(parent)
        self.hub = sensor_hub or default_hub()
        self.session_mgr = SessionCheckpointManager()
        self.is_running = False
        self.is_paused = False
        self.target_seconds = 24 * 3600
        self.elapsed_seconds = 0
        self.session_start_time = 0.0

        self.sec_timer = QTimer(self)
        self.sec_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.sec_timer.timeout.connect(self._tick_second)

        self.heartbeat_timer = QTimer(self)
        self.heartbeat_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.heartbeat_timer.timeout.connect(self._save_heartbeat)

        self.telemetry_timer = QTimer(self)
        self.telemetry_timer.timeout.connect(self._update_telemetry)
        self.telemetry_timer.start(1000)

        self.init_ui()
        QTimer.singleShot(250, self.check_prior_session)

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(tq("QScrollArea { border: none; background-color: $idle_bg; }"))

        content = QWidget()
        content.setStyleSheet(tq("background-color: $idle_bg;"))
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(14)

        # Header Bar
        header = QFrame()
        header.setStyleSheet(tq("background-color: $surface; border: 1px solid $border; border-radius: 8px; padding: 12px;"))
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(8, 4, 8, 4)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        h_title = QLabel("TEST 24 JAM — ENDURANCE & BURN-IN STABILITY")
        h_title.setStyleSheet(tq("font-size: 15px; font-weight: 800; color: $text; letter-spacing: 0.3px;"))
        title_box.addWidget(h_title)
        h_layout.addLayout(title_box)
        h_layout.addStretch()

        self.lbl_overall_status = QLabel("READY")
        self.lbl_overall_status.setStyleSheet(
            tq("background-color: $slate_100; color: $slate_600; font-size: 12px; font-weight: 700; "
            "padding: 6px 14px; border-radius: 6px; border: 1px solid $border_strong;")
        )
        h_layout.addWidget(self.lbl_overall_status)
        layout.addWidget(header)

        # Crash Alert Banner
        self.crash_banner = QFrame()
        self.crash_banner.setStyleSheet(tq("background-color: $danger_bg; border: 1px solid $red_400; border-radius: 8px; padding: 12px;"))
        self.crash_banner.setVisible(False)
        cb_layout = QVBoxLayout(self.crash_banner)
        cb_layout.setSpacing(6)

        cb_top = QHBoxLayout()
        self.lbl_crash_title = QLabel("PERINGATAN: PENGUJIAN SEBELUMNYA MATI SEBELUM WAKTU HABIS")
        self.lbl_crash_title.setStyleSheet(tq("color: $danger; font-size: 13px; font-weight: 800;"))
        cb_top.addWidget(self.lbl_crash_title)
        cb_top.addStretch()

        btn_dismiss_crash = QPushButton("Tutup Notifikasi")
        btn_dismiss_crash.setStyleSheet(
            tq("background-color: $surface; color: $danger; border: 1px solid $red_300; "
            "border-radius: 4px; padding: 3px 10px; font-size: 11px; font-weight: 600;")
        )
        btn_dismiss_crash.clicked.connect(self._dismiss_crash_banner)
        cb_top.addWidget(btn_dismiss_crash)
        cb_layout.addLayout(cb_top)

        self.lbl_crash_detail = QLabel()
        self.lbl_crash_detail.setStyleSheet(tq("color: $red_900; font-size: 11px; line-height: 1.4;"))
        cb_layout.addWidget(self.lbl_crash_detail)
        layout.addWidget(self.crash_banner)

        # Main Countdown Card
        card_timer = QFrame()
        card_timer.setStyleSheet(tq("background-color: $surface; border: 1px solid $border; border-radius: 8px; padding: 18px;"))
        ct_layout = QVBoxLayout(card_timer)
        ct_layout.setSpacing(12)

        # Preset & Controls
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)

        lbl_dur = QLabel("Target Durasi:")
        lbl_dur.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $text;"))
        ctrl_row.addWidget(lbl_dur)

        self.combo_preset = QComboBox()
        self.combo_preset.addItems(["24 Jam (Standar QC Mesin)", "12 Jam", "6 Jam", "2 Jam", "1 Jam", "10 Menit (Quick Test)"])
        self.combo_preset.currentIndexChanged.connect(self._on_preset_changed)
        ctrl_row.addWidget(self.combo_preset)

        ctrl_row.addStretch()

        # Primary Action Button (Unified Start/Stop)
        self.btn_action = QPushButton("Start Test 24 Jam")
        self.btn_action.setProperty("class", "PrimaryBtn")
        self.btn_action.setStyleSheet(
            tq("background-color: $primary; color: $surface; border: none; border-radius: 6px; "
            "padding: 8px 22px; font-size: 13px; font-weight: 700;")
        )
        self.btn_action.clicked.connect(self.toggle_action)
        ctrl_row.addWidget(self.btn_action)

        # Secondary Pause/Resume Button
        self.btn_pause = QPushButton("Pause Test")
        self.btn_pause.setStyleSheet(
            tq("background-color: $slate_100; color: $slate_600; border: 1px solid $border_strong; border-radius: 6px; "
            "padding: 8px 18px; font-size: 13px; font-weight: 600;")
        )
        self.btn_pause.setEnabled(False)
        self.btn_pause.clicked.connect(self.toggle_pause)
        ctrl_row.addWidget(self.btn_pause)

        ct_layout.addLayout(ctrl_row)

        # Big Digital Countdown
        time_container = QHBoxLayout()
        time_container.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_countdown = QLabel("24:00:00")
        self.lbl_countdown.setStyleSheet(
            tq("font-family: 'Consolas', 'Segoe UI', monospace; font-size: 56px; font-weight: 800; "
            "color: $primary; padding: 10px 20px; letter-spacing: 2px;")
        )
        self.lbl_countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        time_container.addWidget(self.lbl_countdown)
        ct_layout.addLayout(time_container)

        self.pbar = QProgressBar()
        self.pbar.setRange(0, 1000)
        self.pbar.setValue(0)
        self.pbar.setTextVisible(True)
        self.pbar.setFormat("Progress: 0.0%")
        self.pbar.setStyleSheet(
            tq("QProgressBar { background-color: $border; border: none; border-radius: 4px; height: 16px; text-align: center; font-size: 10px; font-weight: 700; } "
            "QProgressBar::chunk { background-color: $primary; border-radius: 4px; }")
        )
        ct_layout.addWidget(self.pbar)

        layout.addWidget(card_timer)

        # Synthetic Video Canvas
        card_canvas = QFrame()
        card_canvas.setStyleSheet(tq("background-color: $surface; border: 1px solid $border; border-radius: 8px; padding: 12px;"))
        cc_layout = QVBoxLayout(card_canvas)
        cc_layout.setSpacing(8)

        cc_top = QHBoxLayout()
        lbl_c_title = QLabel("OFFLINE MULTIMEDIA WORKLOAD SIMULATOR")
        lbl_c_title.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $text;"))
        cc_top.addWidget(lbl_c_title)
        cc_top.addStretch()

        self.lbl_wakelock_status = QLabel("Display Wake-Lock: Inactive")
        self.lbl_wakelock_status.setStyleSheet(tq("font-size: 11px; color: $text_muted; font-weight: 600;"))
        cc_top.addWidget(self.lbl_wakelock_status)
        cc_layout.addLayout(cc_top)

        self.canvas = SyntheticVideoCanvas()
        cc_layout.addWidget(self.canvas)
        layout.addWidget(card_canvas)

        # Telemetry Metrics Grid
        card_telemetry = QFrame()
        card_telemetry.setStyleSheet(tq("background-color: $surface; border: 1px solid $border; border-radius: 8px; padding: 14px;"))
        t_layout = QHBoxLayout(card_telemetry)
        t_layout.setSpacing(16)

        self.val_elapsed = self._add_metric_tile(t_layout, "Waktu Berjalan", "00:00:00")
        self.val_cpu_temp = self._add_metric_tile(t_layout, "Suhu CPU", "-- °C", caption=True)
        self.lbl_cpu_temp_source = self.val_cpu_temp.caption_label
        self.val_power = self._add_metric_tile(t_layout, "Daya / Charger", "--")
        self.val_cpu_usage = self._add_metric_tile(t_layout, "Utilisasi CPU", "-- %")

        layout.addWidget(card_telemetry)
        layout.addStretch()

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

    def _add_metric_tile(self, parent_layout: QHBoxLayout, label: str, default_val: str, caption: bool = False) -> QLabel:
        box = QVBoxLayout()
        box.setSpacing(2)
        lbl = QLabel(label)
        lbl.setStyleSheet(tq("font-size: 11px; color: $text_muted; font-weight: 600;"))
        val = QLabel(default_val)
        set_state(val, "success", variant="metric_sm")
        box.addWidget(lbl)
        box.addWidget(val)
        if caption:
            # Keterangan kecil di bawah nilai (mis. sumber sensor)
            val.caption_label = QLabel("")
            val.caption_label.setStyleSheet(tq("font-size: 10px; color: $text_muted;"))
            box.addWidget(val.caption_label)
        parent_layout.addLayout(box)
        return val

    def _on_preset_changed(self, idx: int):
        durations = [24 * 3600, 12 * 3600, 6 * 3600, 2 * 3600, 3600, 600]
        if idx < len(durations) and not self.is_running:
            self.target_seconds = durations[idx]
            self._update_countdown_display(self.target_seconds)

    def check_prior_session(self):
        # Checkpoint milik sesi yang sedang berjalan bukan sesi terputus; memeriksanya akan memicu
        # pemindaian Event Log (PowerShell, hingga 4 detik) di thread GUI dan salah melapor BSOD.
        if self.is_running:
            return
        checkpoint = self.session_mgr.read_checkpoint()
        crash_data = CrashDiagnosticService.inspect_prior_session(checkpoint)
        if crash_data:
            msg = (
                tq(f"<b>Sesi terputus pada:</b> {crash_data.get('elapsed_str')} "
                f"(Heartbeat terakhir tercatat: {crash_data.get('last_heartbeat')})<br>"
                f"<b>Suhu CPU Terakhir:</b> {crash_data.get('last_cpu_temp')} °C<br>"
                f"<b>Kode Kerusakan (BSOD):</b> <span style='color: $danger; font-weight: bold;'>{crash_data.get('bugcheck_code')}</span> — {crash_data.get('bugcheck_name')}<br>"
                f"<b>Sumber Informasi:</b> {crash_data.get('event_source')}")
            )
            if crash_data.get("dump_file"):
                msg += f"<br><b>File Dump:</b> {crash_data.get('dump_file')}"

            self.lbl_crash_detail.setText(msg)
            self.crash_banner.setVisible(True)
            self.lbl_overall_status.setText("CRASH DETECTED")
            self.lbl_overall_status.setStyleSheet(
                tq("background-color: $danger_bg; color: $danger; font-size: 12px; font-weight: 800; "
                "padding: 6px 14px; border-radius: 6px; border: 1px solid $red_400;")
            )

    def _dismiss_crash_banner(self):
        self.crash_banner.setVisible(False)
        self.session_mgr.clear_checkpoint()
        self.lbl_overall_status.setText("READY")
        self.lbl_overall_status.setStyleSheet(
            tq("background-color: $slate_100; color: $slate_600; font-size: 12px; font-weight: 700; "
            "padding: 6px 14px; border-radius: 6px; border: 1px solid $border_strong;")
        )

    def toggle_action(self):
        if not self.is_running:
            self.start_test()
        else:
            ans = QMessageBox.question(
                self,
                "Konfirmasi Stop Pengujian",
                f"Apakah Anda yakin ingin menghentikan pengujian 24 jam?\n\n"
                f"Progres saat ini: {self.val_elapsed.text()} dari total pengujian.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if ans == QMessageBox.StandardButton.Yes:
                self.stop_test(manual=True)

    def toggle_pause(self):
        if not self.is_running:
            return

        if not self.is_paused:
            self.is_paused = True
            self.sec_timer.stop()
            self.canvas.stop_animation()
            self.btn_pause.setText("Resume Test")
            self.btn_pause.setStyleSheet(
                tq("background-color: $amber_100; color: $warning_text; border: 1px solid $amber_300; border-radius: 6px; "
                "padding: 8px 18px; font-size: 13px; font-weight: 700;")
            )
            self.lbl_overall_status.setText("TEST PAUSED")
            self.lbl_overall_status.setStyleSheet(
                tq("background-color: $amber_100; color: $warning_text; font-size: 12px; font-weight: 800; "
                "padding: 6px 14px; border-radius: 6px; border: 1px solid $amber_300;")
            )
            self._save_heartbeat(status_override="PAUSED")
        else:
            self.is_paused = False
            self.sec_timer.start(1000)
            self.canvas.start_animation()
            self.btn_pause.setText("Pause Test")
            self.btn_pause.setStyleSheet(
                tq("background-color: $slate_100; color: $slate_600; border: 1px solid $border_strong; border-radius: 6px; "
                "padding: 8px 18px; font-size: 13px; font-weight: 600;")
            )
            self.lbl_overall_status.setText("TESTING RUNNING")
            self.lbl_overall_status.setStyleSheet(
                tq("background-color: $info_bg; color: $primary; font-size: 12px; font-weight: 800; "
                "padding: 6px 14px; border-radius: 6px; border: 1px solid $blue_300;")
            )
            self._save_heartbeat(status_override="RUNNING")

    def start_test(self):
        if self.is_running:
            return

        self.is_running = True
        self.is_paused = False
        self.elapsed_seconds = 0
        self.session_start_time = time.time()

        WakeLockManager.acquire()
        self.lbl_wakelock_status.setText("Display Wake-Lock: Active (Screen ON & AwayMode)")
        self.lbl_wakelock_status.setStyleSheet(tq("font-size: 11px; color: $success_text; font-weight: 700;"))

        self.canvas.start_animation()

        # Update action button to STOP style
        self.btn_action.setText("Stop Test")
        self.btn_action.setStyleSheet(
            tq("background-color: $danger; color: $surface; border: none; border-radius: 6px; "
            "padding: 8px 22px; font-size: 13px; font-weight: 700;")
        )

        self.btn_pause.setEnabled(True)
        self.btn_pause.setText("Pause Test")
        self.btn_pause.setStyleSheet(
            tq("background-color: $slate_100; color: $slate_600; border: 1px solid $border_strong; border-radius: 6px; "
            "padding: 8px 18px; font-size: 13px; font-weight: 600;")
        )

        self.combo_preset.setEnabled(False)

        self.lbl_overall_status.setText("TESTING RUNNING")
        self.lbl_overall_status.setStyleSheet(
            tq("background-color: $info_bg; color: $primary; font-size: 12px; font-weight: 800; "
            "padding: 6px 14px; border-radius: 6px; border: 1px solid $blue_300;")
        )

        self._save_heartbeat()
        self.sec_timer.start(1000)
        self.heartbeat_timer.start(5000)

    def stop_test(self, manual=True):
        if not self.is_running:
            return

        self.is_running = False
        self.is_paused = False
        self.sec_timer.stop()
        self.heartbeat_timer.stop()

        self.canvas.stop_animation()
        WakeLockManager.release()

        self.lbl_wakelock_status.setText("Display Wake-Lock: Inactive")
        self.lbl_wakelock_status.setStyleSheet(tq("font-size: 11px; color: $text_muted; font-weight: 600;"))

        # Update action button back to START style
        self.btn_action.setText("Start Test 24 Jam")
        self.btn_action.setStyleSheet(
            tq("background-color: $primary; color: $surface; border: none; border-radius: 6px; "
            "padding: 8px 22px; font-size: 13px; font-weight: 700;")
        )

        self.btn_pause.setEnabled(False)
        self.btn_pause.setText("Pause Test")
        self.btn_pause.setStyleSheet(
            tq("background-color: $slate_100; color: $slate_600; border: 1px solid $border_strong; border-radius: 6px; "
            "padding: 8px 18px; font-size: 13px; font-weight: 600;")
        )

        self.combo_preset.setEnabled(True)

        status_text = "STOPPED_NORMAL" if manual else "COMPLETED_PASSED"
        self._save_final_checkpoint(status_text)

        if manual:
            self.lbl_overall_status.setText("STOPPED")
            self.lbl_overall_status.setStyleSheet(
                tq("background-color: $amber_100; color: $warning; font-size: 12px; font-weight: 800; "
                "padding: 6px 14px; border-radius: 6px; border: 1px solid $amber_300;")
            )
        else:
            self.lbl_overall_status.setText("PASSED (24 JAM SUKSES)")
            self.lbl_overall_status.setStyleSheet(
                tq("background-color: $green_100; color: $green_700; font-size: 12px; font-weight: 800; "
                "padding: 6px 14px; border-radius: 6px; border: 1px solid $green_300;")
            )
            QMessageBox.information(self, "Pengujian Selesai", "Selamat! Laptop berhasil melewati pengujian ketahanan tanpa kendala.")

    def pause_view(self):
        """Hentikan rendering animasi jika pengetesan tidak sedang berjalan saat berpindah tab."""
        if not self.is_running and hasattr(self, 'canvas'):
            self.canvas.stop_animation()

    def resume_view(self):
        """Lanjutkan rendering animasi saat tab aktif kembali jika sedang berjalan."""
        if self.is_running and not self.is_paused and hasattr(self, 'canvas'):
            self.canvas.start_animation()
        self._update_telemetry()

    def _tick_second(self):
        self.elapsed_seconds += 1
        rem = max(0, self.target_seconds - self.elapsed_seconds)
        self._update_countdown_display(rem)

        pct = min(100.0, (self.elapsed_seconds / max(1, self.target_seconds)) * 100.0)
        self.pbar.setValue(int(pct * 10))
        self.pbar.setFormat(f"Progress: {pct:.1f}%")

        eh = self.elapsed_seconds // 3600
        em = (self.elapsed_seconds % 3600) // 60
        es = self.elapsed_seconds % 60
        self.val_elapsed.setText(f"{eh:02d}:{em:02d}:{es:02d}")

        if rem <= 0:
            self.stop_test(manual=False)

    def _update_countdown_display(self, seconds: int):
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        self.lbl_countdown.setText(f"{h:02d}:{m:02d}:{s:02d}")

    def _update_telemetry(self):
        if psutil:
            try:
                cpu = psutil.cpu_percent()
                self.val_cpu_usage.setText(f"{cpu:.1f} %")
                bat = psutil.sensors_battery()
                if bat:
                    pwr_str = f"{'AC Charger' if bat.power_plugged else 'Battery'} ({bat.percent}%)"
                    self.val_power.setText(pwr_str)
            except Exception:
                log.debug("EnduranceTestTab._update_telemetry gagal", exc_info=True)

        try:
            # Nilai yang sama dengan tab Thermal: keduanya membaca snapshot SensorHub.
            snap = self.hub.snapshot()
            temp = snap.cpu_temp
            if temp is not None and temp > 0:
                self.val_cpu_temp.setText(f"{temp:.1f} °C")
                self.lbl_cpu_temp_source.setText(f"Sensor: {snap.cpu_temp_label()}")
                set_state(self.val_cpu_temp, temp_state(temp, "cpu", ambient=snap.is_ambient_only), variant="metric_sm")
            elif THERMAL in snap.ready:
                value, detail = temp_unavailable(snap.cpu_temp_source, is_admin(), pawnio.is_pawnio_installed())
                self.val_cpu_temp.setText(value)
                self.lbl_cpu_temp_source.setText(f"Sensor: {detail}")
                set_state(self.val_cpu_temp, "idle", variant="metric_sm")
        except Exception:
            log.debug("EnduranceTestTab._update_telemetry gagal (2)", exc_info=True)

    def _checkpoint_data(self, status: str) -> Dict[str, Any]:
        """Isi checkpoint: waktu, durasi berjalan dan sisa, serta suhu CPU/GPU terakhir dari SensorHub."""
        snap = self.hub.snapshot()
        gpu_temp = snap.gpu.get("nvml_temp") or snap.gpu_temp
        return {
            "status": status,
            "session_start_time": self.session_start_time,
            "target_duration_sec": self.target_seconds,
            "elapsed_seconds": self.elapsed_seconds,
            "remaining_seconds": max(0, self.target_seconds - self.elapsed_seconds),
            "last_heartbeat_timestamp": time.time(),
            "last_heartbeat_str": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_cpu_temp": self.val_cpu_temp.text().replace(" °C", ""),
            "last_gpu_temp": f"{gpu_temp:.1f}" if gpu_temp else "--"
        }

    def _save_heartbeat(self, status_override: Optional[str] = None):
        status = status_override if status_override else ("PAUSED" if self.is_paused else "RUNNING")
        self.session_mgr.write_checkpoint(self._checkpoint_data(status))

    def _save_final_checkpoint(self, status: str):
        self.session_mgr.write_checkpoint(self._checkpoint_data(status))
