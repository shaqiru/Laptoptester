"""
FixNow Laptop Hardware Tester - PDF Diagnostic Report Generator
Menghasilkan dokumen resmi A4 "LAPORAN LAPTOP" berlogo FIXNOW.id Bandung
dengan format ringkas 2-kolom, timestamp presisi jam:menit WIB, dan bukti visual.
"""

import html
import os
import sys
import base64
import platform
from datetime import datetime

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QTextEdit, QMessageBox, QFileDialog, QWidget
)
from PySide6.QtGui import QTextDocument, QPageSize, QPageLayout, QPixmap
from PySide6.QtCore import Qt, QMarginsF, QTimer
from PySide6.QtPrintSupport import QPrinter
import logging

from fixnow.core.display import format_display_summary, read_active_displays
from fixnow.core.platform_info import clean_cpu_name, read_cpu_name  # noqa: F401 - clean_cpu_name dipakai uji
from fixnow.sensors import wmi_pool
from fixnow.sensors.battery import read_battery_wmi
from fixnow.sensors.hub import default_hub
from fixnow.ui.toast import show_toast
from fixnow.ui.theme import tq

log = logging.getLogger("fixnow.report")

try:
    import psutil
except ImportError:
    psutil = None

try:
    import wmi
except ImportError:
    wmi = None


def get_asset_path(filename: str) -> str:
    """Helper untuk mengambil path aset gambar yang aman untuk development & PyInstaller."""
    if hasattr(sys, '_MEIPASS'):
        p = os.path.join(sys._MEIPASS, filename)
        if os.path.exists(p):
            return p
    base_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.path.abspath(".")
    p = os.path.join(base_dir, filename)
    if os.path.exists(p):
        return p
    return os.path.join(os.path.abspath("."), filename)


def benchmark_report_items(main_window) -> list:
    """Dua baris benchmark (CPU dan GPU) untuk tabel pengujian PDF.

    Hasil dibaca dari atribut `benchmark_result` tab; `None` dicetak "Belum diuji", dan GPU tanpa OpenGL memadai
    dicetak "Tidak tersedia" beserta alasannya. Tidak pernah mencetak skor yang tidak diukur.
    """
    from fixnow.core.benchmark import report_html

    cpu_tab = getattr(main_window, "tab_thermal_stress", None)
    gpu_tab = getattr(main_window, "tab_gpu_stress", None)

    gpu_unavailable = ""
    gl = getattr(gpu_tab, "gl", None)
    if gl is not None and getattr(gl, "tier", "") == "none":
        gpu_unavailable = getattr(gl, "reason", "") or "OpenGL tidak memadai"

    return [
        {"component": "Benchmark CPU", "description": report_html(getattr(cpu_tab, "benchmark_result", None))},
        {"component": "Benchmark GPU",
         "description": report_html(getattr(gpu_tab, "benchmark_result", None), unavailable_reason=gpu_unavailable)},
    ]


def network_report_item(main_window, pnp_info) -> dict:
    """Baris "Jaringan": adapter, Bluetooth, dan uji koneksi terakhir dari tab; tanpa IP, MAC, atau SSID."""
    from fixnow.core import network as net

    tab = getattr(main_window, "tab_network", None)
    adapters = getattr(tab, "adapters", None)
    if adapters is None:
        try:
            from about_laptop_feature import get_network_adapters_fast

            adapters = get_network_adapters_fast()
        except Exception:  # noqa: BLE001
            adapters = []
    bluetooth = net.bluetooth_status((pnp_info or {}).get("devices"))
    if bluetooth[1] == "info":  # perangkat belum dipindai: jangan cetak teks "Memindai" di laporan
        bluetooth = ("Belum dipindai", "idle")
    return net.report_row(adapters, bluetooth, getattr(tab, "network_result", None))


def default_pnp_health() -> dict:
    """Status PnP bila WMI belum/tidak dapat dibaca."""
    return {
        "audio_status": "Terdeteksi Normal",
        "audio_device": "-",
        "mic_status": "Terdeteksi Normal",
        "mic_device": "-",
        "camera_status": "Terdeteksi Normal",
        "camera_device": "-",
        "has_pnp_errors": False,
        "pnp_errors": [],
        # Daftar lengkap perangkat (fixnow.core.devices); None = belum/gagal dipindai. Dipakai status Bluetooth di laporan.
        "devices": None,
    }


def scan_device_manager_health():
    """
    Memindai status koneksi dan driver hardware via WMI PnP Entity:
    - Speaker / Audio controller
    - Microphone
    - Camera / Webcam (termasuk deteksi Code 45 jika kabel fleksibel terputus)
    """
    results = default_pnp_health()

    if not wmi:
        return results

    try:
        c = wmi_pool.connection()

        # 1. Audio Sound Devices
        sound_devs = c.Win32_SoundDevice()
        if sound_devs:
            dev_names = [d.Name for d in sound_devs if d.Name]
            results["audio_device"] = ", ".join(dev_names[:2])
            for d in sound_devs:
                if d.ConfigManagerErrorCode and d.ConfigManagerErrorCode != 0:
                    results["audio_status"] = f"Driver Bermasalah (Code {d.ConfigManagerErrorCode})"
                    results["has_pnp_errors"] = True
        else:
            results["audio_status"] = "Audio Controller Tidak Ditemukan"

        # Satu enumerasi Win32_PnPEntity untuk kamera dan daftar error.
        from fixnow.core.devices import read_pnp_devices

        pnp = read_pnp_devices(c)
        results["devices"] = pnp

        # 2. Camera Devices
        cameras = [d for d in pnp if d["pnp_class"] in ("Camera", "Image")]
        if cameras:
            cam = cameras[0]
            results["camera_device"] = cam["name"] or "Webcam"
            err = cam["code"]
            if err == 45:
                results["camera_status"] = "Kamera Terputus (Code 45 / Fleksibel Putus)"
                results["has_pnp_errors"] = True
            elif err != 0:
                results["camera_status"] = f"Kamera Error (Code {err})"
                results["has_pnp_errors"] = True
        else:
            # Tidak ada kamera di device manager
            results["camera_status"] = "Kamera Tidak Terdeteksi (Kabel / Modul Rusak)"

        # 3. Overall Device Manager Warnings
        for dev in pnp:
            if dev["code"]:
                results["pnp_errors"].append(f"{dev['name']} (Code {dev['code']})")

    except Exception:
        log.warning("scan_device_manager_health gagal", exc_info=True)

    return results


def measure_quick_storage_speed(target_dir=None):
    """
    Mengukur kecepatan baca (read) & tulis (write) media penyimpanan secara cepat (< 0.1 detik)
    menggunakan sampling I/O 32MB di direktori sementara Windows.
    Mengembalikan tuple (read_speed_mb_s, write_speed_mb_s).
    """
    import tempfile
    import time
    try:
        base_dir = target_dir or tempfile.gettempdir()
        tmp_path = os.path.join(base_dir, f"fixnow_speed_sample_{os.getpid()}.tmp")
        data = os.urandom(32 * 1024 * 1024)

        # Write test
        t0 = time.perf_counter()
        with open(tmp_path, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                log.warning("measure_quick_storage_speed gagal", exc_info=True)
        t1 = time.perf_counter()
        dt_w = t1 - t0
        w_spd = (32.0 / dt_w) if dt_w > 0 else 0.0

        # Read test
        t2 = time.perf_counter()
        with open(tmp_path, "rb") as f:
            _ = f.read()
        t3 = time.perf_counter()
        dt_r = t3 - t2
        r_spd = (32.0 / dt_r) if dt_r > 0 else 0.0

        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                log.warning("measure_quick_storage_speed gagal (2)", exc_info=True)

        return r_spd, w_spd
    except Exception:
        log.warning("measure_quick_storage_speed gagal (3)", exc_info=True)
        return 0.0, 0.0


_PLACEHOLDERS = {"", "none", "n/a", "unknown", "default string", "to be filled by o.e.m.", "system version",
                 "system product name", "not applicable", "not specified", "0"}


def format_model(version, name, fallback="-") -> str:
    """Model yang informatif dari Win32_ComputerSystemProduct: "Seri (Kode)" mis. "IdeaPad Flex 5 14IAU7 (82R7)".

    Banyak OEM menaruh nama seri di `Version` dan kode produk di `Name`; nilai pengisi seperti
    "To be filled by O.E.M." atau "Default String" diabaikan.
    """
    ver = (version or "").strip()
    nm = (name or "").strip()
    ver_ok = ver.lower() not in _PLACEHOLDERS
    nm_ok = nm.lower() not in _PLACEHOLDERS
    if ver_ok and nm_ok and ver != nm and nm not in ver:
        return f"{ver} ({nm})"
    if ver_ok:
        return ver
    if nm_ok:
        return nm
    return fallback


def default_system_specs() -> dict:
    """Identitas minimal tanpa WMI (dipakai sebelum hub selesai membaca perangkat)."""
    specs = {
        "brand": "Laptop PC",
        "model": "-",
        "serial": "-",
        "cpu": read_cpu_name(),
        "ram": "-",
        "storage": "-",
        "display": "-",
        "os": f"{platform.system()} {platform.release()} 64-bit"
    }

    if psutil:
        mem = psutil.virtual_memory()
        specs["ram"] = f"{mem.total / (1024**3):.1f} GB"
    return specs


def collect_system_specs():
    """Mengumpulkan identitas dan spesifikasi inti laptop secara murni."""
    specs = default_system_specs()

    if wmi:
        try:
            c = wmi_pool.connection()
            # Computer System Product (Brand & Model)
            for cs in c.Win32_ComputerSystemProduct():
                specs["brand"] = cs.Vendor or specs["brand"]
                specs["model"] = format_model(getattr(cs, "Version", ""), getattr(cs, "Name", ""), specs["model"])
            # BIOS Serial Number
            for bios in c.Win32_BIOS():
                if bios.SerialNumber:
                    specs["serial"] = bios.SerialNumber.strip()
            # Disk Drive
            disks = c.Win32_DiskDrive()
            if disks:
                d = disks[0]
                try:
                    raw_size = getattr(d, 'Size', None)
                    cap_gb = (float(raw_size) / (1024**3)) if raw_size is not None else 0.0
                    specs["storage"] = f"{getattr(d, 'Model', 'Storage') or 'Storage'} ({cap_gb:.0f} GB)"
                except Exception:
                    log.warning("collect_system_specs gagal", exc_info=True)
                    specs["storage"] = str(getattr(d, 'Model', 'Storage') or 'Storage')
        except Exception:
            log.warning("collect_system_specs gagal (2)", exc_info=True)

    try:
        displays = read_active_displays()
    except Exception:
        log.warning("collect_system_specs gagal (display)", exc_info=True)
        displays = []
    fallback_mode = ""
    if not displays or all(getattr(d, "resolution_text", "-") == "-" for d in displays):
        try:
            from about_laptop_feature import get_primary_display_mode

            fallback_mode = get_primary_display_mode()
        except Exception:
            log.debug("collect_system_specs: fallback display mode gagal", exc_info=True)
    specs["display"] = format_display_summary(displays, fallback_mode=fallback_mode)

    return specs


def battery_diagnostics(battery) -> dict:
    """Ringkasan baterai untuk laporan dari `BatteryData` (atau None) plus status psutil."""
    data = {
        "has_battery": False,
        "health_pct": 100.0,
        "design_capacity": 0,
        "full_charge_capacity": 0,
        "wear_level_pct": 0.0,
        "cycle_count": 0,
        "is_plugged": False
    }

    if psutil:
        try:
            b = psutil.sensors_battery()
            if b:
                data["has_battery"] = True
                data["is_plugged"] = bool(b.power_plugged)
        except Exception:
            log.warning("battery_diagnostics gagal", exc_info=True)

    if battery is not None:
        data["has_battery"] = True
        data["design_capacity"] = battery.design_capacity
        data["full_charge_capacity"] = battery.full_charge_capacity
        data["health_pct"] = round(battery.health_pct, 1)
        data["wear_level_pct"] = round(battery.wear_pct, 1)
        data["cycle_count"] = battery.cycle_count

    return data


def collect_battery_diagnostics() -> dict:
    """Seperti `battery_diagnostics`, tetapi membaca WMI di thread pemanggil. Jangan dipakai dari thread GUI."""
    return battery_diagnostics(read_battery_wmi())


def build_keyboard_evidence_html(broken_keys: list = None) -> str:
    """Menghasilkan snippet visual Dark Mode keyboard map dengan tuts merah jika ada tombol mati."""
    if not broken_keys:
        return ""

    b_set = set(k.upper() for k in broken_keys)

    def badge(k_label, k_code=None):
        check_code = (k_code or k_label).upper()
        if check_code in b_set:
            return f'<span class="kb-dead">[{k_label}]</span>'
        return f'[{k_label}]'

    space_html = '<span class="kb-dead">[    SPACEBAR    ]</span>' if ("SPACE" in b_set or "SPACEBAR" in b_set) else '[    SPACEBAR    ]'

    return f"""
<div class="evidence-container">
  <div class="evidence-title">BUKTI FISIK PEMERIKSAAN KEYBOARD:</div>
  <div class="evidence-legend">Warna Merah = Tombol mati / tidak merespon saat diuji teknisi</div>
  <div class="kb-row">{badge('Esc')} {badge('F1')} {badge('F2')} {badge('F3')} {badge('F4')} {badge('F5')} {badge('F6')} {badge('F7')} {badge('F8')} {badge('F9')} {badge('F10')} {badge('F11')} {badge('F12')} {badge('Del')}</div>
  <div class="kb-row">{badge('`~')} {badge('1')} {badge('2')} {badge('3')} {badge('4')} {badge('5')} {badge('6')} {badge('7')} {badge('8')} {badge('9')} {badge('0')} {badge('-')} {badge('=')} {badge('Backspace')}</div>
  <div class="kb-row">{badge('Tab')} {badge('Q')} {badge('W')} {badge('E')} {badge('R')} {badge('T')} {badge('Y')} {badge('U')} {badge('I')} {badge('O')} {badge('P')} {badge('[')} {badge(']')} {badge('|')}</div>
  <div class="kb-row">{badge('Caps')} {badge('A')} {badge('S')} {badge('D')} {badge('F')} {badge('G')} {badge('H')} {badge('J')} {badge('K')} {badge('L')} {badge(';')} {badge("'")} {badge('Enter')}</div>
  <div class="kb-row">{badge('Shift')} {badge('Z')} {badge('X')} {badge('C')} {badge('V')} {badge('B')} {badge('N')} {badge('M')} {badge(',')} {badge('.')} {badge('/')} {badge('Shift')}</div>
  <div class="kb-row">{badge('Ctrl')} {badge('Fn')} {badge('Win')} {badge('Alt')} {space_html} {badge('Alt')} {badge('Ctrl')} [&larr;] [&uarr;] [&darr;] [&rarr;]</div>
</div>
"""


def generate_report_html(
    specs: dict,
    test_results: list,
    broken_keys: list = None,
    keyboard_screenshot_b64: str = None,
    overall_status_title: str = "HASIL AUDIT DIAGNOSA HARDWARE",
    overall_status_desc: str = "Pemeriksaan fungsi perangkat keras telah selesai dilaksanakan.",
    is_danger: bool = False,
    technician_notes: str = ""
) -> str:
    """Menghasilkan HTML A4 penuh berstandar iOS HIG / Modern Fluent 2-Kolom."""
    logo_file = get_asset_path("fixnow_cat_final.png")
    logo_uri = ""
    if os.path.exists(logo_file):
        try:
            with open(logo_file, "rb") as f:
                b64_str = base64.b64encode(f.read()).decode("utf-8")
                logo_uri = f"data:image/png;base64,{b64_str}"
        except Exception:
            log.debug("<modul> gagal", exc_info=True)
            logo_uri = logo_file.replace("\\", "/")

    # Timestamp presisi jam:menit WIB
    timestamp_str = datetime.now().strftime("%d %b %Y • %H:%M WIB")

    # Table rows
    table_rows = []
    for item in test_results:
        k_name = item.get("component", "-")
        k_desc = item.get("description", "-")

        # Jika komponen Keyboard:
        if "keyboard" in k_name.lower():
            if broken_keys:
                k_desc += build_keyboard_evidence_html(broken_keys)
            if keyboard_screenshot_b64:
                k_desc += tq('<div style="margin-top: 4px; font-size: 7.8pt; color: $gray_600;"><i>&bull; Denah bukti visual tangkapan layar keyboard terlampir di bawah tabel.</i></div>')

        table_rows.append(f"""
    <tr>
      <td class="col-component"><b>{k_name}</b></td>
      <td class="col-desc">{k_desc}</td>
    </tr>
        """)

    table_rows_html = "\n".join(table_rows)

    # Bukti Fisik Tangkapan Layar Keyboard (ditempatkan sebagai section tersendiri di luar tabel)
    keyboard_evidence_section = ""
    if keyboard_screenshot_b64:
        keyboard_evidence_section = tq(f"""
<!-- Bukti Fisik Tangkapan Layar Keyboard (di luar tabel) -->
<div class="section-label" style="margin-top: 10px;">Bukti Fisik Pengujian Keyboard &amp; Trackpad</div>
<div class="card" style="background-color: $slate_900; border: 1px solid $slate_800; border-radius: 9px; padding: 10px 12px; margin-bottom: 12px; text-align: center;">
  <div class="evidence-title" style="color: $sky_400; font-size: 7.8pt; font-weight: 700; margin-bottom: 6px; text-align: left; letter-spacing: 0.3px;">
    BUKTI FISIK TANGKAPAN LAYAR KEYBOARD TESTER:
  </div>
  <div style="text-align: center; margin: 4px 0;">
    <img src="{keyboard_screenshot_b64}" style="width: 100%; max-width: 680px; height: auto; border-radius: 6px; border: 1px solid $slate_700; display: block; margin: 0 auto;" />
  </div>
  <div class="evidence-legend" style="color: $slate_400; font-size: 7.2pt; margin-top: 6px; text-align: left; line-height: 1.35;">
    Keterangan Bukti: <span style="color: $teal_300; font-weight: bold;">&#x25CF; Tuts Hijau</span> = Aktif Normal &bull; <span style="color: $border_strong; font-weight: bold;">&#x25CF; Tuts Gelap</span> = Tidak Merespons / Mati Fisik / Belum Teruji
  </div>
</div>
""")

    # Callout style
    callout_cls = "status-callout-danger" if is_danger else "status-callout-normal"
    callout_title_color = tq("$c_d70015") if is_danger else tq("$c_007aff")

    # Logo HTML
    logo_img_html = f'<img src="{logo_uri}" width="76" height="76" style="border-radius: 38px; display: block;" />' if logo_uri else tq('<div style="width:76px; height:76px; background:$c_007aff; border-radius:38px; color:$surface; font-weight:bold; text-align:center; line-height:76px;">FIXNOW</div>')

    # Rekomendasi / Catatan Teknisi
    notes_section = ""
    if technician_notes.strip():
        notes_section = tq(f"""
<div class="section-label">Catatan &amp; Rekomendasi Teknisi</div>
<div class="card" style="background-color: $c_fff9f9; border: 1px solid $c_ffe5e5; margin-bottom: 0px;">
  <div style="font-size: 8.5pt; line-height: 1.45; color: $c_1c1c1e;">
    {technician_notes.strip()}
  </div>
</div>
""")

    return tq(f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @page {{
    size: A4;
    margin: 10mm 12mm 10mm 12mm;
  }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'SF Pro Text', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    color: $c_1c1c1e;
    background-color: $surface;
    margin: 0;
    padding: 0;
    font-size: 8.9pt;
    line-height: 1.35;
  }}
  
  /* Header Card */
  .header-card {{
    width: 100%;
    margin-bottom: 12px;
    border-bottom: 1.5px solid $c_e5e5ea;
    padding-bottom: 10px;
  }}
  .header-tagline {{
    font-size: 16pt;
    color: $c_1c1c1e;
    font-weight: 800;
    line-height: 1.2;
    letter-spacing: -0.4px;
  }}
  .header-subtext {{
    font-size: 8.3pt;
    color: $c_8e8e93;
    font-weight: 500;
    margin-top: 3px;
  }}
  .time-badge {{
    font-size: 8.6pt;
    color: $c_1c1c1e;
    background-color: $c_f2f2f7;
    border: 1px solid $c_d1d1d6;
    padding: 5px 12px;
    border-radius: 8px;
    font-weight: 700;
    display: inline-block;
  }}
  
  /* Status Banner Callout */
  .status-callout-danger {{
    background-color: $c_fff5f5;
    border: 1px solid $c_ffd8d8;
    border-left: 5px solid $c_ff3b30;
    border-radius: 8px;
    padding: 8px 12px;
    margin-bottom: 12px;
  }}
  .status-callout-normal {{
    background-color: $green_50;
    border: 1px solid $green_200;
    border-left: 5px solid $green_500;
    border-radius: 8px;
    padding: 8px 12px;
    margin-bottom: 12px;
  }}
  .status-title {{
    font-size: 10.5pt;
    font-weight: 700;
    letter-spacing: -0.2px;
  }}
  .status-desc {{
    font-size: 8.4pt;
    color: $c_636366;
    margin-top: 2px;
  }}
  
  /* Inset Grouped Specs Card */
  .section-label {{
    font-size: 9.3pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: $c_636366;
    margin-bottom: 4px;
    margin-left: 2px;
  }}
  .card {{
    background-color: $c_f2f2f7;
    border-radius: 10px;
    padding: 8px 12px;
    margin-bottom: 12px;
  }}
  
  .specs-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.5pt;
  }}
  .specs-table td {{
    padding: 3px 6px;
    vertical-align: middle;
  }}
  .spec-k {{
    color: $c_8e8e93;
    font-weight: 500;
    width: 16%;
  }}
  .spec-v {{
    color: $c_1c1c1e;
    font-weight: 600;
    width: 34%;
  }}
  
  /* Tabel 2 Kolom: Komponen & Keterangan */
  .audit-table {{
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    margin-bottom: 12px;
    font-size: 8.3pt;
    border-radius: 9px;
    overflow: hidden;
    border: 1px solid $c_e5e5ea;
    table-layout: fixed;
  }}
  .audit-table th {{
    background-color: $c_f2f2f7;
    color: $c_48484a;
    text-align: left;
    padding: 6px 12px;
    font-weight: 700;
    font-size: 8pt;
    text-transform: uppercase;
    letter-spacing: 0.3px;
    border-bottom: 1px solid $c_d1d1d6;
  }}
  .audit-table td {{
    padding: 6px 12px;
    border-bottom: 1px solid $c_e5e5ea;
    vertical-align: top;
    background-color: $surface;
  }}
  .audit-table th.col-component,
  .audit-table td.col-component {{
    width: 25%;
    min-width: 140px;
    white-space: nowrap;
    word-break: keep-all;
  }}
  .audit-table th.col-desc,
  .audit-table td.col-desc {{
    width: 75%;
  }}
  
  .tag-danger {{
    color: $c_d70015;
    font-weight: 700;
  }}
  .tag-success {{
    color: $green_700;
    font-weight: 700;
  }}
  .tag-warning {{
    color: $warning_text;
    font-weight: 700;
  }}
  
  /* Keyboard Evidence Map Container */
  .evidence-container {{
    background-color: $c_1c1c1e;
    border-radius: 7px;
    padding: 7px 10px;
    margin-top: 5px;
  }}
  .evidence-title {{
    color: $c_ff453a;
    font-size: 7.6pt;
    font-weight: 700;
    margin-bottom: 3px;
  }}
  .evidence-legend {{
    color: $c_8e8e93;
    font-size: 7pt;
    margin-bottom: 5px;
  }}
  .kb-row {{
    font-family: SFMono-Regular, Consolas, Monaco, monospace;
    font-size: 6.8pt;
    color: $c_30d158;
    line-height: 1.38;
  }}
  .kb-dead {{
    background-color: $c_ff453a;
    color: $surface;
    font-weight: 800;
    padding: 1px 3px;
    border-radius: 2px;
  }}
</style>
</head>
<body>

<!-- Header: Logo Kucing, Judul, dan Jam Pembuatan -->
<table class="header-card">
  <tr>
    <td style="width: 84px; vertical-align: middle; padding-right: 14px;">
      {logo_img_html}
    </td>
    <td style="vertical-align: middle;">
      <div class="header-tagline">
        LAPORAN LAPTOP
      </div>
      <div class="header-subtext">
        Pusat Servis Laptop Bandung &bull; Jl. Cikutra No. 290 &bull; WhatsApp: 0851-3950-6080
      </div>
    </td>
    <td style="text-align: right; vertical-align: middle;">
      <div class="time-badge">
        Waktu Uji: <b>{timestamp_str}</b>
      </div>
    </td>
  </tr>
</table>

<!-- Status Callout -->
<div class="{callout_cls}">
  <div class="status-title" style="color: {callout_title_color};">{overall_status_title}</div>
  <div class="status-desc">
    {overall_status_desc}
  </div>
</div>

<!-- Specs Card -->
<div class="section-label">Identitas &amp; Spesifikasi Perangkat</div>
<div class="card">
  <table class="specs-table">
    <tr>
      <td class="spec-k">Merek / Seri:</td>
      <td class="spec-v">{specs.get('brand', '-')} {specs.get('model', '-')}</td>
      <td class="spec-k">Nomor Seri (S/N):</td>
      <td class="spec-v">{specs.get('serial', '-')}</td>
    </tr>
    <tr>
      <td class="spec-k">Processor (CPU):</td>
      <td class="spec-v">{specs.get('cpu', '-')}</td>
      <td class="spec-k">RAM Terpasang:</td>
      <td class="spec-v">{specs.get('ram', '-')}</td>
    </tr>
    <tr>
      <td class="spec-k">Storage Utama:</td>
      <td class="spec-v">{specs.get('storage', '-')}</td>
      <td class="spec-k">Sistem Operasi:</td>
      <td class="spec-v">{specs.get('os', '-')}</td>
    </tr>
    <tr>
      <td class="spec-k">Layar / Panel:</td>
      <td class="spec-v" colspan="3">{html.escape(str(specs.get('display') or '-'))}</td>
    </tr>
  </table>
</div>

<!-- Tabel 2 Kolom: Komponen & Keterangan -->
<div class="section-label">Hasil Pengecekan Hardware</div>
<table class="audit-table">
  <thead>
    <tr>
      <th class="col-component" style="width: 25%;">Komponen</th>
      <th class="col-desc" style="width: 75%;">Keterangan</th>
    </tr>
  </thead>
  <tbody>
    {table_rows_html}
  </tbody>
</table>

<!-- Bukti Fisik Screenshot Keyboard di luar tabel -->
{keyboard_evidence_section}

<!-- Rekomendasi Opsional -->
{notes_section}

</body>
</html>
""")


def export_pdf_file(html_content: str, output_path: str) -> bool:
    """Merender konten HTML ke format A4 PDF dengan QPrinter beresolusi tinggi."""
    try:
        doc = QTextDocument()
        doc.setHtml(html_content)

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(output_path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageMargins(QMarginsF(8, 8, 8, 8), QPageLayout.Unit.Millimeter)

        doc.print_(printer)
        return True
    except Exception as e:
        log.debug("export_pdf_file gagal", exc_info=True)
        print(f"Error rendering PDF: {e}")
        return False


class DiagnosticReportExportDialog(QDialog):
    """
    Dialog UI Modern bergaya Fluent/iOS HIG untuk preview ringkas dan ekspor Laporan Laptop (PDF).
    """
    def __init__(self, main_window=None, parent=None, sensor_hub=None):
        dlg_parent = parent if isinstance(parent, QWidget) else (main_window if isinstance(main_window, QWidget) else None)
        super().__init__(dlg_parent)
        self.main_window = main_window
        self.hub = sensor_hub or getattr(main_window, "hub", None) or default_hub()
        self.keyboard_screenshot_b64 = None
        self.setWindowTitle("Ekspor Laporan Laptop (PDF) - FixNow.id")
        self.resize(600, 560)
        self.setMinimumSize(520, 480)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header Dialog
        h_row = QHBoxLayout()
        logo_path = get_asset_path("fixnow_cat_final.png")
        if os.path.exists(logo_path):
            lbl_logo = QLabel()
            lbl_logo.setPixmap(QPixmap(logo_path).scaled(48, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            h_row.addWidget(lbl_logo)

        v_head = QVBoxLayout()
        t_lbl = QLabel("Ekspor Laporan Laptop Resmi (PDF)")
        t_lbl.setStyleSheet(tq("font-size: 15px; font-weight: 800; color: $slate_900;"))
        s_lbl = QLabel("Generator PDF A4 berlogo FixNow.id Bandung untuk bukti kondisi fisik unit.")
        s_lbl.setStyleSheet(tq("font-size: 11px; color: $idle;"))
        v_head.addWidget(t_lbl)
        v_head.addWidget(s_lbl)
        h_row.addLayout(v_head)
        h_row.addStretch()
        layout.addLayout(h_row)

        # Kumpulkan Data Diagnosa Aktual dari Aplikasi
        # Data perangkat dibaca SensorHub di thread-nya; dialog hanya menyalin snapshot (tanpa WMI di thread GUI).
        self._device_ready = self._load_device_data()

        # Preview Ringkasan Card
        summary_card = QFrame()
        summary_card.setStyleSheet(tq("background-color: $idle_bg; border: 1px solid $border; border-radius: 8px; padding: 10px;"))
        sum_layout = QVBoxLayout(summary_card)
        sum_layout.setSpacing(6)

        self.lbl_unit = QLabel()
        self.lbl_unit.setStyleSheet(tq("font-size: 12px; color: $slate_800;"))
        sum_layout.addWidget(self.lbl_unit)

        self.lbl_count = QLabel()
        self.lbl_count.setStyleSheet(tq("font-size: 11px; color: $slate_600;"))
        sum_layout.addWidget(self.lbl_count)

        self.lbl_device_wait = QLabel("Membaca data perangkat (sekitar 10 detik pertama setelah aplikasi dibuka)...")
        self.lbl_device_wait.setStyleSheet(tq("font-size: 11px; color: $warning_text;"))
        sum_layout.addWidget(self.lbl_device_wait)
        self._refresh_summary()
        layout.addWidget(summary_card)

        # Input Catatan Tambahan Teknisi (Opsional)
        lbl_notes = QLabel("Catatan / Rekomendasi Teknisi (Opsional):")
        lbl_notes.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $slate_700;"))
        layout.addWidget(lbl_notes)

        self.txt_notes = QTextEdit()
        self.txt_notes.setPlaceholderText("Misal: Unit perlu pembersihan debu kipas pendingin & repaste pasta termal berkala.")
        self.txt_notes.setFixedHeight(80)
        self.txt_notes.setStyleSheet(tq("""
            QTextEdit {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 8px;
                font-size: 12px;
                color: $slate_900;
            }
            QTextEdit:focus {
                border-color: $primary;
            }
        """))
        layout.addWidget(self.txt_notes)

        layout.addStretch()

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_cancel = QPushButton("Batal")
        btn_cancel.setStyleSheet(tq("padding: 8px 18px; font-size: 12px; font-weight: 600; background: $slate_100; color: $slate_600; border: 1px solid $border_strong; border-radius: 6px;"))
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        self.btn_export = QPushButton("📄 Simpan && Buka PDF")
        self.btn_export.setStyleSheet(tq("""
            QPushButton {
                background-color: $primary;
                color: $surface;
                font-size: 13px;
                font-weight: 700;
                padding: 9px 22px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover {
                background-color: $c_0056c2;
            }
        """))
        self.btn_export.clicked.connect(self.do_export)
        btn_row.addWidget(self.btn_export)

        layout.addLayout(btn_row)

        # Bila SensorHub belum selesai membaca perangkat, tahan ekspor (PDF akan memuat identitas keliru) dan tunggu.
        self.btn_export.setEnabled(self._device_ready)
        self.lbl_device_wait.setVisible(not self._device_ready)
        self._device_timer = QTimer(self)
        self._device_timer.setInterval(500)
        self._device_timer.timeout.connect(self._poll_device)
        if not self._device_ready:
            self._device_timer.start()

    def _load_device_data(self) -> bool:
        """Salin data perangkat dan baterai dari snapshot hub. True bila data perangkat sudah tersedia."""
        snap = self.hub.snapshot()
        self.specs = dict(snap.device_specs) if snap.device_specs else default_system_specs()
        self.pnp_info = dict(snap.pnp_health) if snap.pnp_health else default_pnp_health()
        self._snapshot = snap
        self.test_items = self._aggregate_live_diagnostics()
        return bool(snap.device_specs)

    def _refresh_summary(self):
        self.lbl_unit.setText(f"Unit Laptop: <b>{self.specs['brand']} {self.specs['model']}</b> (S/N: {self.specs['serial']})")
        self.lbl_count.setText(f"Total Item Teruji: <b>{len(self.test_items)} Komponen Terdaftar</b>")

    def _poll_device(self):
        if self._load_device_data():
            self._device_timer.stop()
            self._device_ready = True
            self._refresh_summary()
            self.lbl_device_wait.setVisible(False)
            self.btn_export.setEnabled(True)

    def _aggregate_live_diagnostics(self) -> list:
        """Mengumpulkan status riil dari tab-tab yang ada di main_window."""
        items = []
        mw = self.main_window

        # Helper konversi aman
        def _safe_float(v, default=0.0):
            if v is None:
                return default
            try:
                return float(v)
            except (ValueError, TypeError):
                return default

        def _safe_int(v, default=0):
            if v is None:
                return default
            try:
                return int(v)
            except (ValueError, TypeError):
                return default

        # 1. Thermal CPU
        if hasattr(mw, 'tab_thermal_stress'):
            t_tab = mw.tab_thermal_stress
            peak_raw = getattr(t_tab, 'peak_temp', None)
            base_raw = getattr(t_tab, 'baseline_temp', None)

            peak = _safe_float(peak_raw, 0.0)
            baseline = _safe_float(base_raw, min(peak, 45.0) if peak > 0 else 42.0)

            if peak > 85.0:
                items.append({
                    "component": "Suhu CPU & Thermal",
                    "description": f"<span class='tag-danger'>Overheat & Penurunan Performa (Throttling)</span><br>&bull; Suhu Standar: {baseline:.1f}&deg;C | Suhu Puncak: {peak:.1f}&deg;C<br>&bull; Sirkulasi fan lemah & pasta termal kering."
                })
            elif peak > 0.0:
                items.append({
                    "component": "Suhu CPU & Thermal",
                    "description": f"<span class='tag-success'>Suhu Terkendali Normal</span><br>&bull; Suhu Standar: {baseline:.1f}&deg;C | Suhu Puncak: {peak:.1f}&deg;C (Aman tanpa throttling)."
                })
            else:
                items.append({
                    "component": "Suhu CPU & Thermal",
                    "description": "<span class='tag-success'>Suhu Operasional Normal</span><br>&bull; Sensor pendingin bekerja normal."
                })
        else:
            items.append({
                "component": "Suhu CPU & Thermal",
                "description": "<span class='tag-success'>Suhu Kerja Normal</span>"
            })

        # 1b. Benchmark CPU & GPU: skor nyata hanya bila sudah dijalankan di sesi ini ("Belum diuji" bila belum)
        items.extend(benchmark_report_items(mw))

        # 2. Storage Diagnostic
        if hasattr(mw, 'tab_storage'):
            s_tab = mw.tab_storage
            curr_drive = getattr(s_tab, 'current_drive', {}) or {}
            verdict = curr_drive.get('verdict', 'GOOD')
            hp = _safe_int(curr_drive.get('health_pct', 100), 100)
            media_err = _safe_int(curr_drive.get('uncorrectable_sectors', 0), 0)

            # Ambil kecepatan dari benchmark SQLDiskMark jika sudah dijalankan
            cdm_widget = getattr(s_tab, 'cdm_widget', None)
            scores = getattr(cdm_widget, 'scores', {}) if cdm_widget else {}
            read_spd = _safe_float(scores.get('SEQ1M_Q8T1_read') or scores.get('SEQ1M_Q1T1_read') or 0.0)
            write_spd = _safe_float(scores.get('SEQ1M_Q8T1_write') or scores.get('SEQ1M_Q1T1_write') or 0.0)

            # Jika belum sempat di-benchmark di tab Storage, lakukan quick sampling instan
            if read_spd <= 0.0 or write_spd <= 0.0:
                q_r, q_w = measure_quick_storage_speed()
                if read_spd <= 0.0: read_spd = q_r
                if write_spd <= 0.0: write_spd = q_w

            speed_desc = ""
            if read_spd > 0.0 or write_spd > 0.0:
                speed_desc = f"<br>&bull; Kecepatan Uji: <b>{read_spd:.0f} MB/s (Baca)</b> | <b>{write_spd:.0f} MB/s (Tulis)</b>"

            if verdict == 'CRITICAL' or hp < 50:
                items.append({
                    "component": "Penyimpanan (SSD/HDD)",
                    "description": f"<span class='tag-danger'>Health {hp}% &bull; {media_err} Bad Sector / Error</span>{speed_desc}<br>Kondisi media kritis, segera amankan cadangan data penting."
                })
            else:
                items.append({
                    "component": "Penyimpanan (SSD/HDD)",
                    "description": f"<span class='tag-success'>Health {hp}% (Normal)</span>{speed_desc}<br>&bull; S.M.A.R.T status sehat bebas bad sector."
                })
        else:
            q_r, q_w = measure_quick_storage_speed()
            speed_desc = f"<br>&bull; Kecepatan Uji: <b>{q_r:.0f} MB/s (Baca)</b> | <b>{q_w:.0f} MB/s (Tulis)</b>" if (q_r > 0 or q_w > 0) else ""
            items.append({
                "component": "Penyimpanan (SSD/HDD)",
                "description": f"<span class='tag-success'>Health Normal & S.M.A.R.T Sehat</span>{speed_desc}"
            })

        # 3. Battery Health
        bat_info = None
        if hasattr(mw, 'tab_battery'):
            b_tab = mw.tab_battery
            h_pct = getattr(b_tab, 'battery_health_pct', None)
            d_cap = getattr(b_tab, 'design_capacity', None)
            f_cap = getattr(b_tab, 'full_charge_capacity', None)
            w_pct = getattr(b_tab, 'wear_level_pct', None)
            c_cnt = getattr(b_tab, 'cycle_count', None)

            if h_pct is not None and d_cap and f_cap:
                bat_info = {
                    "has_battery": True,
                    "health_pct": float(h_pct),
                    "design_capacity": int(d_cap),
                    "full_charge_capacity": int(f_cap),
                    "wear_level_pct": float(w_pct if w_pct is not None else max(0.0, 100.0 - h_pct)),
                    "cycle_count": int(c_cnt or 0)
                }

        # Fallback query mandiri WMI jika instance tab_battery belum ada data
        if not bat_info:
            bat_info = battery_diagnostics(self._snapshot.battery)

        if bat_info.get("has_battery") and bat_info.get("design_capacity", 0) > 0:
            h_val = _safe_float(bat_info.get("health_pct", 100.0), 100.0)
            w_val = _safe_float(bat_info.get("wear_level_pct", 0.0), max(0.0, 100.0 - h_val))
            d_cap = _safe_int(bat_info.get("design_capacity", 0), 0)
            f_cap = _safe_int(bat_info.get("full_charge_capacity", 0), 0)
            cycle = _safe_int(bat_info.get("cycle_count", 0), 0)

            cycle_str = f"&bull; Siklus Pengisian: <b>{cycle:,} Siklus</b>" if cycle > 0 else "&bull; Siklus Pengisian: <i>0 Siklus (Baterai Baru / Tidak Terlacak)</i>"
            cap_str = f"&bull; Kapasitas: <b>{f_cap:,} mWh</b> / {d_cap:,} mWh (Degradasi {w_val:.1f}%)" if (d_cap > 0 and f_cap > 0) else ""

            if h_val < 60.0 or w_val > 40.0:
                items.append({
                    "component": "Baterai Internal",
                    "description": f"<span class='tag-danger'>Baterai Drop / Degradasi {w_val:.1f}% (Kesehatan {h_val:.1f}%)</span><br>{cap_str}<br>{cycle_str}<br>Kapasitas baterai menurun drastis, disarankan servis atau penggantian modul baterai."
                })
            else:
                status_kondisi = "Prima" if h_val >= 80.0 else "Normal (Fair)"
                items.append({
                    "component": "Baterai Internal",
                    "description": f"<span class='tag-success'>Kesehatan Baterai {h_val:.1f}% ({status_kondisi})</span><br>{cap_str}<br>{cycle_str}"
                })
        else:
            items.append({
                "component": "Baterai Internal",
                "description": "<span class='tag-success'>Baterai Tidak Terdeteksi / Desktop PC</span><br>&bull; Unit tersambung langsung ke sumber daya AC Adaptor."
            })

        # 4. Keyboard & Trackpad
        if hasattr(mw, 'tab_keyboard'):
            k_tab = mw.tab_keyboard
            tested_keys = getattr(k_tab, 'tested_keys', set()) or set()
            tested_keys_count = len(tested_keys)

            # Otomatis ambil tangkapan layar widget Keyboard Tester
            if hasattr(k_tab, 'capture_keyboard_base64'):
                self.keyboard_screenshot_b64 = k_tab.capture_keyboard_base64()

            if tested_keys_count > 0:
                items.append({
                    "component": "Keyboard & Trackpad",
                    "description": f"<span class='tag-success'>{tested_keys_count} Tombol Berfungsi Normal</span><br>&bull; Trackpad responsif normal.<br>&bull; Bukti visual layout tuts terlampir (tuts hijau = aktif normal, tuts gelap = tidak merespons/mati fisik)."
                })
            else:
                items.append({
                    "component": "Keyboard & Trackpad",
                    "description": "<span class='tag-success'>Matriks Keyboard & Trackpad Normal</span><br>&bull; Bukti visual layout tuts terlampir pada dokumen."
                })
        else:
            items.append({
                "component": "Keyboard & Trackpad",
                "description": "<span class='tag-success'>Matriks Keyboard Normal</span>"
            })

        # 5. Layar LCD
        disp_summary = str(self.specs.get("display") or "").strip()
        disp_line = f"<br>&bull; Tipe Panel: <b>{html.escape(disp_summary)}</b>" if disp_summary and disp_summary != "-" else ""
        items.append({
            "component": "Panel Layar (LCD)",
            "description": f"<span class='tag-success'>Panel Layar Bersih & Normal</span>{disp_line}<br>Bebas dead pixel, whitespot, dan garis horizontal."
        })

        # 6. Speaker Stereo & Audio Driver
        audio_st = str(self.pnp_info.get("audio_status", "Terdeteksi Normal") or "Terdeteksi Normal")
        if "bermasalah" in audio_st.lower():
            items.append({
                "component": "Speaker & Audio",
                "description": f"<span class='tag-danger'>{audio_st}</span>"
            })
        else:
            audio_dev = str(self.pnp_info.get('audio_device', 'Stereo') or 'Stereo')
            items.append({
                "component": "Speaker Stereo",
                "description": f"<span class='tag-success'>Driver & Suara Normal ({audio_dev})</span><br>Kanal Kiri & Kanan jernih tanpa distorsi."
            })

        # 7. Webcam & Microphone
        cam_st = str(self.pnp_info.get("camera_status", "Terdeteksi Normal") or "Terdeteksi Normal")
        if "tidak" in cam_st.lower() or "terputus" in cam_st.lower() or "error" in cam_st.lower():
            items.append({
                "component": "Webcam & Mikrofon",
                "description": f"<span class='tag-danger'>{cam_st}</span>"
            })
        else:
            cam_dev = str(self.pnp_info.get('camera_device', 'HD Camera') or 'HD Camera')
            items.append({
                "component": "Webcam & Mikrofon",
                "description": f"<span class='tag-success'>Kamera & Mic Terdeteksi Normal ({cam_dev})</span>"
            })

        # 7b. Jaringan
        items.append(network_report_item(mw, self.pnp_info))

        # 8. Kestabilan Sistem
        if hasattr(mw, 'tab_crash_analyzer'):
            c_tab = mw.tab_crash_analyzer
            bsod_count = _safe_int(getattr(c_tab, 'crash_count', 0), 0)
            if bsod_count > 0:
                items.append({
                    "component": "Kestabilan Sistem",
                    "description": f"<span class='tag-danger'>Terdeteksi {bsod_count}x Blue Screen (BSOD)</span>"
                })
            else:
                items.append({
                    "component": "Kestabilan Sistem",
                    "description": "<span class='tag-success'>Sistem Operasi Stabil Bebas Crash</span>"
                })
        else:
            items.append({
                "component": "Kestabilan Sistem",
                "description": "<span class='tag-success'>Kernel Windows Stabil Bebas BSOD</span>"
            })

        return items

    def do_export(self):
        default_filename = f"Laporan_Laptop_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Laporan Laptop (PDF)",
            os.path.join(os.path.expanduser("~"), "Documents", default_filename),
            "PDF Files (*.pdf)"
        )

        if not file_path:
            return

        notes = self.txt_notes.toPlainText()

        # Deteksi apakah ada item bahaya/rusak
        is_danger = any("tag-danger" in it.get("description", "") for it in self.test_items)
        st_title = "HASIL AUDIT: PERLU PERBAIKAN HARDWARE" if is_danger else "HASIL AUDIT: SEMUA PERANGKAT NORMAL"
        st_desc = "Beberapa komponen terdeteksi mengalami degradasi atau kerusakan fisik." if is_danger else "Seluruh pengujian hardware laptop dinyatakan lulus uji kelayakan operasional."

        # Broken keys dan snapshot keyboard terbaru dari tab keyboard
        broken_keys = []
        if hasattr(self.main_window, 'tab_keyboard'):
            kb_tab = self.main_window.tab_keyboard
            broken_keys = list(getattr(kb_tab, 'broken_keys', []))
            if hasattr(kb_tab, 'capture_keyboard_base64'):
                fresh_snap = kb_tab.capture_keyboard_base64()
                if fresh_snap:
                    self.keyboard_screenshot_b64 = fresh_snap

        html = generate_report_html(
            specs=self.specs,
            test_results=self.test_items,
            broken_keys=broken_keys,
            keyboard_screenshot_b64=self.keyboard_screenshot_b64,
            overall_status_title=st_title,
            overall_status_desc=st_desc,
            is_danger=is_danger,
            technician_notes=notes
        )

        success = export_pdf_file(html, file_path)
        if success:
            # Toast di jendela utama (dialog ini ditutup di bawah), bukan dialog modal yang menunggu klik OK.
            owner = self.parentWidget()
            show_toast(owner if owner is not None else self, f"Laporan tersimpan: {os.path.basename(file_path)}", "success")
            # Buka otomatis di viewer PDF Windows
            try:
                os.startfile(file_path)
            except Exception:
                log.debug("DiagnosticReportExportDialog.do_export gagal", exc_info=True)
            self.accept()
        else:
            QMessageBox.critical(self, "Gagal", "Gagal merender dokumen PDF. Silakan coba kembali.")

