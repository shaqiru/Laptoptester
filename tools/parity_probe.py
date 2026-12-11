"""Probe matriks parity: menjalankan kode aplikasi asli (offscreen) dan mencatat bukti per baris
`docs/parity-matrix.md`.

Menjalankan:
    .venv\\Scripts\\python.exe tools\\parity_probe.py            # semua baris
    .venv\\Scripts\\python.exe tools\\parity_probe.py 4 37 41    # baris tertentu

Keluaran: `docs/parity-evidence/v6/results.json` dan tangkapan layar di folder yang sama.

Status mengikuti definisi di matriks: Lulus, Gagal, N/A, atau Belum diuji (bagian manual belum
dilakukan). Data tiruan hanya dipakai untuk kondisi yang tidak ada di laptop uji, sama seperti
probe v4.6.
"""
import ctypes
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Platform offscreen tidak punya basis data font; arahkan ke font Windows agar tangkapan layar terbaca.
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
OUT_DIR = os.path.join(ROOT, "docs", "parity-evidence", "v6")
os.makedirs(OUT_DIR, exist_ok=True)

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QGraphicsDropShadowEffect, QMessageBox  # noqa: E402

from PySide6.QtGui import QSurfaceFormat  # noqa: E402

_fmt = QSurfaceFormat()
_fmt.setSwapInterval(0)
QSurfaceFormat.setDefaultFormat(_fmt)
APP = QApplication.instance() or QApplication(["parity_probe"])

import main  # noqa: E402
from fixnow.ui.qss import build_stylesheet  # noqa: E402

# Sama dengan main.main(): stylesheet global dipasang di QApplication.
APP.setStyleSheet(build_stylesheet())
import about_laptop_feature  # noqa: E402
import crash_analyzer_feature  # noqa: E402
import endurance_feature  # noqa: E402
import report_generator  # noqa: E402

LULUS, GAGAL, NA, BELUM = "Lulus", "Gagal", "N/A", "Belum diuji"
ROWS = {}


def row(n):
    def deco(fn):
        ROWS[n] = fn
        return fn
    return deco


def pump(seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        APP.processEvents()
        time.sleep(0.01)


def shot(widget, name):
    widget.resize(max(widget.width(), 1000), max(widget.height(), 700))
    widget.show()
    pump(0.3)
    path = os.path.join(OUT_DIR, name)
    widget.grab().save(path)
    return os.path.relpath(path, ROOT).replace("\\", "/")


def contrast(fg, bg):
    def lum(hexc):
        c = QColor(hexc)
        vals = []
        for v in (c.redF(), c.greenF(), c.blueF()):
            vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (OSError, AttributeError):
        return False


_WIN = None


def main_window():
    global _WIN
    if _WIN is None:
        _WIN = main.MainWindow()
        _WIN.show()
        pump(1.5)
    return _WIN


def temp_checkpoint_mgr():
    fd, path = tempfile.mkstemp(prefix="parity_endurance_", suffix=".json")
    os.close(fd)
    os.remove(path)
    mgr = endurance_feature.SessionCheckpointManager()
    mgr.filepath = path
    return mgr


def endurance_tab():
    tab = endurance_feature.EnduranceTestTab()
    tab.session_mgr = temp_checkpoint_mgr()
    return tab


# --------------------------------------------------------------------------------------------
# cpu-frequency-telemetry
# --------------------------------------------------------------------------------------------
@row(1)
def r1():
    reader = main.DynamicCpuFrequencyReader()
    base = reader.base_mhz
    cpu = about_laptop_feature.LaptopSpecCollector.get_tier1_fast_specs().get("cpu_name", "")
    # Spesifikasi resmi Intel: i5-1235U base P-core 1,30 GHz.
    ok = "1235U" in cpu and abs(base - 1300) < 50
    return (LULUS if ok else GAGAL), f"Base {base:.0f} MHz ({cpu}); spesifikasi resmi i5-1235U 1300 MHz"


@row(2)
def r2():
    out = []

    class _NoPower:
        def __getattr__(self, _):
            raise OSError("powrprof dinonaktifkan oleh probe")

    real_windll = ctypes.windll

    class _Windll:
        def __getattr__(self, name):
            if name == "powrprof":
                return _NoPower()
            return getattr(real_windll, name)

    with mock.patch.object(main, "win32pdh", None):
        out.append(f"tanpa PDH: {main.DynamicCpuFrequencyReader().base_mhz:.0f} MHz")
        with mock.patch.object(ctypes, "windll", _Windll()):
            out.append(f"tanpa PDH dan Power API: {main.DynamicCpuFrequencyReader().base_mhz:.0f} MHz")
            with mock.patch.object(main, "psutil", None), mock.patch.object(main, "wmi", None):
                v = main.DynamicCpuFrequencyReader().base_mhz
                out.append(f"hanya registry: {v:.0f} MHz")
    ok = all(float(s.split(": ")[1].split()[0]) > 200 for s in out)
    return (LULUS if ok else GAGAL), "; ".join(out) + "; tidak ada crash"


@row(3)
def r3():
    import win32pdh
    from fixnow.sensors.pdh import add_counter

    reader = main.DynamicCpuFrequencyReader()
    # Pembanding independen: query PDH sendiri atas counter yang sama dengan Task Manager (% Processor Performance).
    q = win32pdh.OpenQuery()
    c = add_counter(q, r"\Processor Information(_Total)\% Processor Performance")
    win32pdh.CollectQueryData(q)

    def sample():
        time.sleep(0.5)
        win32pdh.CollectQueryData(q)
        pct = win32pdh.GetFormattedCounterValue(c, win32pdh.PDH_FMT_DOUBLE)[1]
        return reader.get_current_ghz(), reader.base_mhz * pct / 100.0 / 1000.0

    idle = [sample() for _ in range(4)]
    # Proses terpisah agar beban tidak dibatasi GIL.
    procs = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(os.cpu_count() or 4)]
    try:
        time.sleep(1.5)
        load = [sample() for _ in range(4)]
    finally:
        for pr in procs:
            pr.kill()
        win32pdh.CloseQuery(q)
    pairs = idle + load
    in_range = all(0.3 <= got <= 6.5 for got, _ in pairs)
    # Spec: konsisten dengan Task Manager dalam 10%. Dua pembacaan berselang milidetik; cukup 6 dari 8 yang cocok.
    close = sum(1 for got, exp in pairs if exp > 0 and abs(got - exp) / exp <= 0.10)
    ok = in_range and close >= 6
    gi = [g for g, _ in idle]
    gl = [g for g, _ in load]
    return (LULUS if ok else GAGAL), (
        f"Idle {min(gi):.2f}-{max(gi):.2f} GHz, beban {len(procs)} proses {min(gl):.2f}-{max(gl):.2f} GHz; "
        f"{close}/8 sampel dalam 10% dari hitungan independen base x % Processor Performance (counter yang sama dengan "
        "Task Manager). Frekuensi di bawah beban dapat lebih rendah dari idle bila CPU dibatasi panas atau daya; "
        "perbandingan berdampingan dengan Task Manager tidak dilakukan")


@row(4)
def r4():
    tab = main.ThermalCpuStressTab()
    tab.show()
    tab.start_stress_test()
    tab.total_duration = 15
    freqs, verdicts = [], []
    t_end = time.perf_counter() + 17
    while time.perf_counter() < t_end and (tab.is_stress_running or not verdicts):
        pump(1.0)
        freqs.append(tab.val_freq.text())
        verdicts.append(tab.lbl_verdict_banner.text())
    baseline = tab.baseline_freq
    if tab.is_stress_running:
        tab.stop_stress_test()
    ghz = [float(f.split()[0]) for f in freqs if f.split()[0].replace(".", "", 1).isdigit()]
    throttle = [v for v in verdicts if "Throttling" in v]
    # Putusan throttling harus mengikuti frekuensi: tanpa penurunan frekuensi >= 15% dari baseline tidak boleh muncul.
    real_drop = bool(baseline and ghz and (baseline - min(ghz[2:] or ghz)) / baseline >= 0.15)
    ok = baseline is not None and (not throttle or real_drop)
    on_battery = ""
    try:
        import psutil
        b = psutil.sensors_battery()
        on_battery = " Laptop memakai baterai." if b and not b.power_plugged else " Laptop memakai charger."
    except (ImportError, OSError, AttributeError):
        on_battery = " Status daya tidak terbaca."
    ev = (f"Stress 15 detik: baseline frekuensi {baseline if baseline is None else round(baseline, 2)} GHz, "
          f"frekuensi {min(ghz) if ghz else '-'} s/d {max(ghz) if ghz else '-'} GHz; putusan terakhir: "
          f"\"{verdicts[-1] if verdicts else '-'}\". Putusan throttling muncul {len(throttle)}x, "
          f"penurunan frekuensi nyata {'ya' if real_drop else 'tidak'} (putusan kini dari frekuensi, bukan Ops/s).{on_battery}")
    return (LULUS if ok else GAGAL), ev


# --------------------------------------------------------------------------------------------
# crash-analyzer
# --------------------------------------------------------------------------------------------
@row(5)
def r5():
    st = crash_analyzer_feature.MinidumpDecoder.get_crash_control_status()
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    tab.refresh_dump_status()
    ok = st["is_ready"] and tab.lbl_pill_val.text() == "AKTIF / SIAP"
    return (LULUS if ok else GAGAL), (
        f"`CrashDumpEnabled={st['dump_type_raw']}` ({st['dump_type_label']}), `{st['minidump_dir']}` "
        f"{'ada' if st['minidump_dir_exists'] else 'tidak ada'}, status \"{st['message']}\", pill \"{tab.lbl_pill_val.text()}\"")


@row(6)
def r6():
    real_query = crash_analyzer_feature.winreg.QueryValueEx

    def fake_query(key, name):
        if name == "CrashDumpEnabled":
            return 0, 4
        return real_query(key, name)

    with mock.patch.object(crash_analyzer_feature.winreg, "QueryValueEx", fake_query):
        tab = crash_analyzer_feature.CrashAnalyzerTab()
        tab.show()
        tab.refresh_dump_status()
        pump(0.2)
    pill, desc = tab.lbl_pill_val.text(), tab.lbl_status_desc.text()
    btn_ok = tab.btn_enable_dump.isVisible() and tab.btn_enable_dump.isEnabled()
    ok = pill == "NONAKTIF" and "Dinonaktifkan" in desc and btn_ok
    return (LULUS if ok else GAGAL), (
        f"Status tiruan nonaktif: label \"{pill}\", \"{desc}\", tombol \"{tab.btn_enable_dump.text().strip()}\" "
        f"{'tampil dan aktif' if btn_ok else 'tidak tampil/aktif'}")


@row(7)
def r7():
    with tempfile.TemporaryDirectory() as d:
        p = crash_analyzer_feature.CrashSimulator.create_synthetic_minidump(
            output_path=os.path.join(d, "syn.dmp"), bugcheck_code=0xC000021A,
            faulting_driver="storport.sys", timestamp=1700000000)
        parsed = crash_analyzer_feature.MinidumpDecoder.parse_dmp_file(p)
    syn_ok = parsed["bugcheck_code_int"] == 0xC000021A and parsed["faulting_driver"] == "storport.sys"
    real = crash_analyzer_feature.MinidumpDecoder.scan_minidump_directory()
    real_txt = ", ".join(f"{r.get('filename')}: {r.get('bugcheck_code')} {r.get('bugcheck_name')}" for r in real[:3])
    ev = (f"Dump sintetis: {parsed['dump_format']} {parsed['bugcheck_code']} {parsed['bugcheck_name']}, driver "
          f"{parsed['faulting_driver']}. Dump nyata ({'admin' if is_admin() else 'non-admin'}): {len(real)} berkas"
          f"{' - ' + real_txt if real_txt else ''}.")
    if not is_admin():
        ev += " Pembacaan dump nyata sebagai Administrator menunggu checklist manual"
        return (BELUM if syn_ok else GAGAL), ev
    return (LULUS if syn_ok and real else GAGAL), ev


@row(8)
def r8():
    with tempfile.TemporaryDirectory() as d:
        recs = crash_analyzer_feature.MinidumpDecoder.scan_minidump_directory(d)
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    tab.populate_table([])
    summary = tab.txt_summary.toPlainText()
    ok = recs == [] and "Tidak ditemukan berkas crash dump (.dmp) maupun rekaman BSOD fatal" in summary
    return (LULUS if ok else GAGAL), f"Folder kosong: {len(recs)} rekaman, ringkasan \"{summary.strip().splitlines()[0][:110]}\""


@row(9)
def r9():
    evs = crash_analyzer_feature.MinidumpDecoder.read_event_log_crashes(max_events=15)
    k41 = [e for e in evs if str(e.get("event_id")) == "41"]
    if not k41:
        return BELUM, f"{len(evs)} event crash terbaca, tidak ada Event 41 di log saat ini"
    e = k41[0]
    ok = "Kernel-Power" in str(e.get("bugcheck_name", ""))
    return (LULUS if ok else GAGAL), f"Event 41 nyata ({e.get('timestamp')}) tercatat sebagai \"{e.get('bugcheck_name')}\""


@row(10)
def r10():
    res = crash_analyzer_feature.BugCheckDatabase.analyze_crash(0x116, "nvlddmkm.sys", [0, 0])
    text = " ".join([res.get("category", ""), res.get("description", "")] + list(res.get("recommendations", [])))
    has = {k: (k.lower() in text.lower()) for k in ("grafis", "DDU", "VRAM", "VRM")}
    ok = all(has.values())
    missing = [k for k, v in has.items() if not v]
    return (LULUS if ok else GAGAL), (
        f"Kategori \"{res.get('category')}\"; {len(res.get('recommendations', []))} rekomendasi. "
        + ("Semua unsur ada" if ok else f"Tidak disebut: {', '.join(missing)}"))


@row(11)
def r11():
    src = inspect.getsource(crash_analyzer_feature.CrashAnalyzerTab.on_simulate_crash_clicked)
    body = src.split("trigger_instant_bsod")[0]
    has_confirm = "QMessageBox" in body
    dry = crash_analyzer_feature.CrashSimulator.trigger_instant_bsod(dry_run=True)
    tab = crash_analyzer_feature.CrashAnalyzerTab()
    btn_vis = tab.btn_simulate_crash.isVisibleTo(tab) if tab.isVisible() else (tab.btn_simulate_crash.isHidden() == (not crash_analyzer_feature.EDITION.is_teknisi))
    ok = has_confirm and dry.get("status") == "success" and btn_vis
    return (LULUS if ok else GAGAL), (
        f"`on_simulate_crash_clicked` meminta konfirmasi dialog sebelum eksekusi; "
        f"visibilitas edisi ({crash_analyzer_feature.EDITION.key}) = {not tab.btn_simulate_crash.isHidden()}; "
        f"dry run: {dry.get('status')}. Crash sungguhan tidak dijalankan")


@row(12)
def r12():
    w = main_window()
    btn = w.nav_buttons[10]
    btn.click()
    pump(0.3)
    ok = btn.text().strip() == "Crash Analyzer" and w.stack.currentIndex() == 10 and btn.isChecked()
    return (LULUS if ok else GAGAL), f"Tombol ke-11 \"{btn.text().strip()}\" membuka indeks {w.stack.currentIndex()}, aktif={btn.isChecked()}"


# --------------------------------------------------------------------------------------------
# diagnostic-report-pdf
# --------------------------------------------------------------------------------------------
def _html(**kw):
    specs = report_generator.collect_system_specs()
    args = dict(specs=specs, test_results=[{"component": "Panel Layar (LCD)", "description": "Normal"}])
    args.update(kw)
    return report_generator.generate_report_html(**args)


@row(13)
def r13():
    html = _html()
    ts = re.search(r"\d{2} \w{3} \d{4} • \d{2}:\d{2} WIB", html)
    no_audit = not re.search(r"(nomor|no\.?)\s*audit", html, re.I) and not re.search(r"pemeriksab|nama teknisi", html, re.I)
    ok = "data:image/png;base64" in html and "LAPORAN LAPTOP" in html and ts and no_audit
    return (LULUS if ok else GAGAL), (
        f"Logo base64 {'ada' if 'data:image/png;base64' in html else 'tidak ada'}, \"LAPORAN LAPTOP\", timestamp "
        f"\"{ts.group(0) if ts else '-'}\"; {'tanpa' if no_audit else 'ada'} nomor audit atau nama pemeriksa")


@row(14)
def r14():
    s = report_generator.collect_system_specs()
    fields = all(s.get(k) not in (None, "", "-") for k in ("brand", "model", "serial", "cpu", "ram", "storage", "os"))
    cpu_ok = "Core" in s["cpu"] or "Ryzen" in s["cpu"]
    model_ok = len(s["model"]) > 6
    ok = fields and cpu_ok and model_ok
    return (LULUS if ok else GAGAL), (
        f"Field {'lengkap' if fields else 'tidak lengkap'}, Processor \"{s['cpu']}\", Model \"{s['model']}\", "
        f"Storage \"{s['storage']}\"")


@row(15)
def r15():
    w = main_window()
    dlg = report_generator.DiagnosticReportExportDialog(main_window=w)
    items = dlg.test_items
    html = _html(test_results=items)
    two_col = 'style="width: 25%;">Komponen' in html and 'style="width: 75%;">Keterangan' in html
    no_status = not re.search(r"<th[^>]*>\s*Status", html)
    store = next((i["description"] for i in items if "Penyimpanan" in i["component"]), "")
    spd = re.search(r"(\d+) MB/s \(Baca\)</b> \| <b>(\d+) MB/s \(Tulis\)", store)
    ok = two_col and no_status and spd and len(items) >= 8
    return (LULUS if ok else GAGAL), (
        f"Dua kolom (Komponen 25%, Keterangan 75%) {'ya' if two_col else 'tidak'}, "
        f"{'tanpa' if no_status else 'ada'} kolom status; {len(items)} komponen; storage "
        f"\"{spd.group(1) + ' MB/s (Baca) / ' + spd.group(2) + ' MB/s (Tulis)' if spd else '-'}\"")


@row(16)
def r16():
    d = report_generator.collect_battery_diagnostics()
    if not d.get("has_battery"):
        return NA, "Tanpa baterai"
    tab = main.BatteryHealthTab()
    tab.update_battery_data()

    class MW:
        tab_battery = tab
    dlg = report_generator.DiagnosticReportExportDialog(main_window=MW())
    desc = next(i["description"] for i in dlg.test_items if "baterai" in i["component"].lower())
    h = f"{tab.battery_health_pct:.1f}%"
    ok = h in desc and f"{tab.cycle_count:,} Siklus" in desc
    return (LULUS if ok else GAGAL), (
        f"Data WMI nyata: health {h}, {tab.full_charge_capacity:,} / {tab.design_capacity:,} mWh, "
        f"degradasi {tab.wear_level_pct:.1f}%, {tab.cycle_count} siklus; laporan {'cocok' if ok else 'tidak cocok'}")


@row(17)
def r17():
    t = main.ThermalCpuStressTab()
    t.peak_temp, t.baseline_temp = 91.0, 45.0

    class MW:
        tab_thermal_stress = t
    dlg = report_generator.DiagnosticReportExportDialog(main_window=MW())
    desc = next(i["description"] for i in dlg.test_items if "Suhu" in i["component"])
    keys = ["Overheat & Penurunan Performa (Throttling)", "Suhu Standar: 45.0", "Suhu Puncak: 91.0", "fan", "pasta termal"]
    ok = all(k in desc for k in keys)
    return (LULUS if ok else GAGAL), "Puncak 91°C: " + ("semua unsur (status throttling, suhu standar, puncak, fan, pasta termal) ada" if ok else f"kurang: {[k for k in keys if k not in desc]}")


def _kb_html(broken):
    kb = main.KeyboardTesterTab()
    kb.show()
    pump(0.2)
    b64 = kb.capture_keyboard_base64()
    return b64, _html(broken_keys=broken, keyboard_screenshot_b64=b64)


@row(18)
def r18():
    b64, html = _kb_html(["F5", "DEL"])
    ok = b64 and b64 in html and "Tuts Hijau" in html and "Tuts Gelap" in html
    return (LULUS if ok else GAGAL), "Tangkapan layar widget keyboard tersemat, keterangan \"Tuts Hijau = Aktif Normal, Tuts Gelap = Tidak Merespons\"" if ok else "Tangkapan layar atau keterangan tidak ada"


@row(19)
def r19():
    b64, html = _kb_html([])
    ok = b64 and b64 in html
    return (LULUS if ok else GAGAL), "Tangkapan layar tetap disertakan walau tanpa tuts rusak" if ok else "Tangkapan layar tidak disertakan"


class _Dev:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _FakeWmi:
    def __init__(self, cameras):
        self._cams = cameras

    def WMI(self):
        return self

    def Win32_SoundDevice(self):
        return [_Dev(Name="Realtek Audio", ConfigManagerErrorCode=0)]

    def Win32_PnPEntity(self, fields=()):
        return self._cams


@row(20)
def r20():
    cam45 = [_Dev(Name="Integrated Camera", PNPClass="Camera", ConfigManagerErrorCode=45)]
    with mock.patch.object(report_generator.wmi_pool, "connection", lambda *a, **k: _FakeWmi(cam45)):
        a = report_generator.scan_device_manager_health()["camera_status"]
    with mock.patch.object(report_generator.wmi_pool, "connection", lambda *a, **k: _FakeWmi([])):
        b = report_generator.scan_device_manager_health()["camera_status"]
    real = report_generator.scan_device_manager_health()
    ok = "Code 45" in a and "Tidak Terdeteksi" in b
    return (LULUS if ok else GAGAL), (
        f"Kamera tiruan Code 45: \"{a}\"; tanpa kamera: \"{b}\"; kamera nyata: \"{real['camera_device']}\" "
        f"({real['camera_status']}). Pemutusan lewat Device Manager tidak dilakukan")


@row(21)
def r21():
    w = main_window()
    top_btns = [b.text() for b in w.top_sys_bar.findChildren(main.QPushButton) if "Laporan" in b.text()]
    about_ok = hasattr(w.tab_about_laptop, "btn_export_pdf")
    path = os.path.join(tempfile.gettempdir(), "parity_probe_report.pdf")
    if os.path.exists(path):
        os.remove(path)
    ok_pdf = report_generator.export_pdf_file(_html(), path) and os.path.getsize(path) > 5000
    size = os.path.getsize(path) if os.path.exists(path) else 0
    if os.path.exists(path):
        os.remove(path)
    ev = (f"Tombol header {top_btns}, tombol About {'ada' if about_ok else 'tidak ada'}; PDF tersimpan ({size:,} byte). "
          "Dialog simpan dan pembukaan di viewer default menunggu checklist manual")
    return (BELUM if (top_btns and about_ok and ok_pdf) else GAGAL), ev


# --------------------------------------------------------------------------------------------
# endurance-testing
# --------------------------------------------------------------------------------------------
@row(22)
def r22():
    tab = endurance_tab()
    tab.show()
    preset = tab.combo_preset.currentText()
    tab.start_test()
    pump(0.2)
    ok = (tab.canvas.timer.interval() == 16 and tab.canvas._is_running and "Active" in tab.lbl_wakelock_status.text()
          and tab.btn_action.text() == "Stop Test" and tab.btn_pause.isEnabled() and "24" in preset)
    ev = (f"Preset default \"{preset}\", animasi interval {tab.canvas.timer.interval()} ms, wake-lock "
          f"\"{tab.lbl_wakelock_status.text()}\", tombol \"{tab.btn_action.text()}\", \"{tab.btn_pause.text()}\" aktif={tab.btn_pause.isEnabled()}")
    tab.stop_test(manual=True)
    tab.session_mgr.clear_checkpoint()
    return (LULUS if ok else GAGAL), ev


@row(23)
def r23():
    tab = endurance_tab()
    tab.start_test()
    with mock.patch.object(endurance_feature.QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as q:
        tab.toggle_action()
        asked_no, still = q.called, tab.is_running
    with mock.patch.object(endurance_feature.QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as q:
        tab.toggle_action()
        asked_yes = q.called
    ok = asked_no and still and asked_yes and not tab.is_running and "Inactive" in tab.lbl_wakelock_status.text()
    tab.session_mgr.clear_checkpoint()
    return (LULUS if ok else GAGAL), (
        f"Dialog konfirmasi {'muncul' if asked_no else 'tidak muncul'}; \"No\" {'tetap berjalan' if still else 'berhenti'}, "
        f"\"Yes\" {'berhenti' if not tab.is_running else 'tetap berjalan'} dan wake-lock \"{tab.lbl_wakelock_status.text()}\"")


@row(24)
def r24():
    tab = endurance_tab()
    tab.start_test()
    pump(3.3)
    tab.toggle_pause()
    chk = tab.session_mgr.read_checkpoint() or {}
    a = tab.elapsed_seconds
    pump(2.0)
    b = tab.elapsed_seconds
    paused_ok = not tab.sec_timer.isActive() and chk.get("status") == "PAUSED" and tab.btn_pause.text() == "Resume Test" and a == b
    tab.toggle_pause()
    pump(1.3)
    c = tab.elapsed_seconds
    tab.stop_test(manual=True)
    tab.session_mgr.clear_checkpoint()
    ok = paused_ok and c > b
    return (LULUS if ok else GAGAL), (
        f"Pause: timer {'berhenti' if paused_ok else 'tidak berhenti'}, checkpoint \"{chk.get('status')}\", detik tetap {a} "
        f"selama 2 detik (={b}); resume lanjut ke {c}")


@row(25)
def r25():
    tab = endurance_tab()
    tab.start_test()
    start = tab.lbl_countdown.text()
    pump(6.2)
    now, pb = tab.lbl_countdown.text(), tab.pbar.format()
    tab.stop_test(manual=True)
    tab.session_mgr.clear_checkpoint()
    ok = now in ("23:59:54", "23:59:53") and "Progress" in pb
    return (LULUS if ok else GAGAL), f"{start} menjadi {now} setelah 6 detik, progress bar \"{pb}\""


@row(26)
def r26():
    tab = endurance_tab()
    tab.target_seconds = 3
    with mock.patch.object(endurance_feature.QMessageBox, "information") as info:
        tab.start_test()
        pump(4.0)
        shown = info.called
    chk = tab.session_mgr.read_checkpoint() or {}
    ok = (tab.lbl_overall_status.text() == "PASSED (24 JAM SUKSES)" and shown and chk.get("status") == "COMPLETED_PASSED"
          and "Inactive" in tab.lbl_wakelock_status.text())
    tab.session_mgr.clear_checkpoint()
    return (LULUS if ok else GAGAL), (
        f"Target 3 detik (jalur kode sama dengan preset 10 menit): status \"{tab.lbl_overall_status.text()}\", dialog selesai "
        f"{'tampil' if shown else 'tidak tampil'}, checkpoint \"{chk.get('status')}\", wake-lock \"{tab.lbl_wakelock_status.text()}\"")


@row(27)
def r27():
    src = inspect.getsource(endurance_feature.WakeLockManager.acquire)
    flags = all(f in src for f in ("ES_CONTINUOUS", "ES_SYSTEM_REQUIRED", "ES_DISPLAY_REQUIRED", "ES_AWAYMODE_REQUIRED"))
    ok = flags and endurance_feature.WakeLockManager.acquire()
    endurance_feature.WakeLockManager.release()
    return (LULUS if ok else GAGAL), f"Keempat flag ES_* {'dipakai' if flags else 'tidak lengkap'}, `SetThreadExecutionState` {'berhasil' if ok else 'gagal'}"


@row(28)
def r28():
    calls = []
    real = ctypes.windll.kernel32.SetThreadExecutionState

    class K32:
        def __getattr__(self, n):
            return getattr(ctypes.windll.kernel32, n)

        def SetThreadExecutionState(self, f):
            calls.append(f)
            return real(f)

    class WD:
        kernel32 = K32()

        def __getattr__(self, n):
            return getattr(ctypes.windll, n)

    with mock.patch.object(endurance_feature.ctypes, "windll", WD()):
        tab = endurance_tab()
        tab.start_test()
        tab.stop_test(manual=True)
        tab.target_seconds = 1
        with mock.patch.object(endurance_feature.QMessageBox, "information"):
            tab.start_test()
            pump(1.8)
    tab.session_mgr.clear_checkpoint()
    releases = [c for c in calls if c == endurance_feature.ES_CONTINUOUS]
    ok = len(releases) >= 2
    return (LULUS if ok else GAGAL), f"Release ke `ES_CONTINUOUS` dipanggil {len(releases)}x (stop manual dan selesai)"


@row(29)
def r29():
    from fixnow.sensors.hub import GPU, THERMAL, default_hub
    hub = default_hub()
    hub.wait_for(THERMAL, 20)
    hub.wait_for(GPU, 20)
    tab = endurance_tab()
    tab.start_test()
    pump(5.5)
    chk = tab.session_mgr.read_checkpoint() or {}
    snap = hub.snapshot()
    tab.stop_test(manual=True)
    tab.session_mgr.clear_checkpoint()
    has_rem = isinstance(chk.get("remaining_seconds"), int) and chk["remaining_seconds"] <= chk.get("target_duration_sec", 0)
    gpu_hub = snap.gpu.get("nvml_temp") or snap.gpu_temp
    gpu = chk.get("last_gpu_temp")
    # Suhu GPU = nilai hub; "--" hanya sah bila hub memang tidak punya sensor suhu GPU (iGPU tanpa sensor).
    gpu_ok = (gpu == "--") if not gpu_hub else (gpu not in (None, "--"))
    ok = (tab.heartbeat_timer.interval() == 5000 and chk.get("status") == "RUNNING" and has_rem and gpu_ok
          and "last_heartbeat_timestamp" in chk and "elapsed_seconds" in chk and "last_cpu_temp" in chk)
    return (LULUS if ok else GAGAL), (
        f"Interval {tab.heartbeat_timer.interval()} ms, field {sorted(chk)}. Sisa durasi "
        f"{'ditulis (' + str(chk.get('remaining_seconds')) + ' s)' if has_rem else 'tidak ditulis'}; suhu GPU \"{gpu}\" "
        f"(nilai hub: {gpu_hub if gpu_hub else 'tidak ada sensor suhu GPU di perangkat ini'})")


@row(30)
def r30():
    tab = endurance_tab()
    tab.start_test()
    tab.stop_test(manual=True)
    st = (tab.session_mgr.read_checkpoint() or {}).get("status")
    tab.session_mgr.clear_checkpoint()
    return (LULUS if st == "STOPPED_NORMAL" else GAGAL), f"Checkpoint \"{st}\" setelah stop manual"


@row(31)
def r31():
    import psutil
    tab = endurance_tab()
    tab.session_mgr.write_checkpoint({
        "status": "RUNNING", "session_start_time": psutil.boot_time() - 7200, "target_duration_sec": 86400,
        "elapsed_seconds": 3723, "last_heartbeat_timestamp": psutil.boot_time() - 600,
        "last_heartbeat_str": "sebelum boot", "last_cpu_temp": "71.0", "last_gpu_temp": "--"})
    tab.show()
    tab.check_prior_session()
    pump(0.2)
    detail = tab.lbl_crash_detail.text()
    code = re.search(r"0x[0-9A-F]{8}", detail, re.I)
    ok = tab.crash_banner.isVisible() and tab.lbl_overall_status.text() == "CRASH DETECTED" and "01:02:03" in detail
    tab.session_mgr.clear_checkpoint()
    return (LULUS if ok else GAGAL), (
        f"Checkpoint \"RUNNING\" sebelum waktu boot: banner \"{tab.lbl_overall_status.text()}\", waktu 01:02:03 "
        f"{'ada' if '01:02:03' in detail else 'tidak ada'}, kode {code.group(0) if code else '-'}. Mematikan paksa sungguhan tidak dilakukan")


@row(32)
def r32():
    results = []
    for chk in ({"status": "STOPPED_NORMAL"}, {"status": "COMPLETED_PASSED"}, None):
        tab = endurance_tab()
        if chk:
            tab.session_mgr.write_checkpoint(chk)
        tab.check_prior_session()
        results.append(tab.crash_banner.isVisibleTo(tab))
        tab.session_mgr.clear_checkpoint()
    ok = not any(results)
    return (LULUS if ok else GAGAL), "\"STOPPED_NORMAL\", \"COMPLETED_PASSED\", dan tanpa checkpoint: banner " + ("tidak muncul" if ok else f"muncul {results}")


@row(33)
def r33():
    from fixnow.sensors.hub import THERMAL, default_hub
    hub = default_hub()
    hub.wait_for(THERMAL, 20)
    tab = endurance_tab()
    tab._update_telemetry()
    src = hub.snapshot().cpu_temp_source
    txt = tab.val_cpu_temp.text()
    ok = "°C" in txt
    return (LULUS if ok else GAGAL), f"{txt} dari \"{src}\""


# --------------------------------------------------------------------------------------------
# fluent-light-ui
# --------------------------------------------------------------------------------------------
BRAND = ["#0169E9", "#FFFFFF", "#25D366", "#000000", "#F4F4F4"]


def _card_bg(frame):
    img = frame.grab().toImage()
    return img.pixelColor(4, img.height() // 2).name().upper()


@row(34)
def r34():
    style = build_stylesheet().upper()
    present = [c for c in BRAND if c in style]
    w = main_window()
    w.switch_tab(6)
    pump(0.5)
    p1 = shot(w, "thermal-standby.png")
    w.switch_tab(11)
    pump(1.0)
    p2 = shot(w, "about-laptop.png")
    win_bg = w.grab().toImage().pixelColor(110, w.height() - 160).name().upper()
    thermal_cards = [f for f in w.tab_thermal_stress.findChildren(QFrame) if f.property("class") == "Card" or "Card" in (f.objectName() or "")]
    w.switch_tab(6)
    pump(0.3)
    t_bg = sorted({_card_bg(f) for f in thermal_cards if f.isVisible() and f.width() > 40}) or ["(kartu tidak ditemukan)"]
    ok = len(present) == 5 and all(c == "#FFFFFF" for c in t_bg)
    return (LULUS if ok else GAGAL), (
        f"{len(present)}/5 warna brand ada di stylesheet global; latar sidebar/jendela {win_bg}; latar kartu Thermal {', '.join(t_bg)} "
        f"(`{p1}`, `{p2}`)")


@row(35)
def r35():
    style = build_stylesheet()
    rule = re.search(r"QFrame\.Card\s*\{([^}]*)\}", style)
    body = rule.group(1) if rule else ""
    w = main_window()
    shadows = [x for x in w.findChildren(QGraphicsDropShadowEffect)]
    ok = "1px solid #E2E8F0" in body and "border-radius: 8px" in body and not shadows
    return (LULUS if ok else GAGAL), (
        f"`QFrame.Card`: {' '.join(body.split())}; efek bayangan aktif: {len(shadows)}")


@row(36)
def r36():
    style = build_stylesheet()
    rule = re.search(r"QPushButton\.NavBtn:checked\s*\{([^}]*)\}", style)
    body = " ".join(rule.group(1).split()) if rule else ""
    w = main_window()
    w.switch_tab(5)
    pump(0.3)
    p = shot(w, "nav-pill-battery.png")
    ok = "#FFFFFF" in body.upper() and "#0169E9" in body.upper() and "border-left: 3px solid" in body
    return (LULUS if ok else GAGAL), f"`NavBtn:checked`: {body} (`{p}`)"


@row(37)
def r37():
    w = main_window()
    w.switch_tab(6)
    pump(0.3)
    t = w.tab_thermal_stress
    card = t.val_temp.parentWidget()
    card_bg = _card_bg(card)
    # Nilai normal: Jet Black; peringatan dan bahaya: warna status. Diukur dari palet widget setelah QSS diterapkan.
    measured = {}
    for state in ("success", "warning", "danger"):
        main.set_state(t.val_temp, state, variant="metric")
        t.val_temp.ensurePolished()
        measured[state] = t.val_temp.palette().color(t.val_temp.foregroundRole()).name().upper()
    main.set_state(t.val_temp, "idle", variant="metric")
    px = t.val_temp.font().pixelSize()
    bold = t.val_temp.font().weight() >= 700
    normal_black = measured["success"] == "#000000"
    contrasts = {state: contrast(color, card_bg) for state, color in measured.items()}
    bat = w.tab_battery
    bat_px = bat.val_health.font().pixelSize()
    ok = px >= 24 and bold and normal_black and all(v >= 4.5 for v in contrasts.values()) and bat_px >= 24
    return (LULUS if ok else GAGAL), (
        f"Nilai Thermal {px}px (bold={bold}); warna per status {measured}; kontras terhadap kartu ({card_bg}): "
        + ", ".join(f"{k} {v:.2f}:1" for k, v in contrasts.items())
        + f"; Battery Health {bat_px}px. Nilai normal Jet Black {contrast('#000000', card_bg):.0f}:1")


@row(38)
def r38():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT,
                       capture_output=True, text=True, timeout=900)
    last = (r.stdout.strip().splitlines() or ["-"])[-1]
    m = re.search(r"(\d+) passed", last)
    ok = r.returncode == 0 and m
    return (LULUS if ok else GAGAL), f"`pytest`: {last}"


@row(39)
def r39():
    w = main_window()
    labels = [lbl.text() for lbl in w.findChildren(main.QLabel)]
    sub_ok = "HARDWARE SUITE • ENTERPRISE" in labels
    beta = [b.text() for b in w.nav_buttons if "Beta" in b.text()]
    mnemonic = [b.text().strip() for b in w.nav_buttons if re.search(r"(?<!&)&(?!&)", b.text())]
    title_ok = any(t == "Thermal Monitor & CPU Stress Diagnostic" for t in labels)
    ok = sub_ok and title_ok and not beta and not mnemonic
    ev = f"Subtitle {'benar' if sub_ok else 'salah'}, judul kartu Thermal {'benar' if title_ok else 'salah'}, tanpa \"Beta Tester\"={not beta}."
    if mnemonic:
        ev += f" Tombol nav {mnemonic}: `&` dibaca Qt sebagai penanda mnemonic sehingga hilang"
    return (LULUS if ok else GAGAL), ev


@row(40)
def r40():
    t = main.ThermalCpuStressTab()
    g = main.GpuStressTesterTab()
    t._on_dynamic_tick()
    ok = t.lbl_verdict_banner.text() == "● Siap Diuji" and g.lbl_verdict_banner.text() == "● Siap Diuji" and t.lbl_status_badge.text() == "Status: Standby"
    t.monitor_timer.stop()
    g.monitor_timer.stop()
    return (LULUS if ok else GAGAL), (
        f"Thermal \"{t.lbl_verdict_banner.text()}\", GPU \"{g.lbl_verdict_banner.text()}\", badge \"{t.lbl_status_badge.text()}\", tanpa kalimat instruksi")


@row(41)
def r41():
    t = main.ThermalCpuStressTab()
    t.start_stress_test()
    from fixnow.sensors.hub import SensorSnapshot
    fake = SensorSnapshot(cpu_temp=96.0, cpu_temp_source="CPU Package (tiruan)", is_ambient_only=False, cpu_ghz=3.0, ready=frozenset({"thermal"}))
    # Penjaga suhu v6.1.0: 95°C membuka jendela 4 detik, jadi plateau 96°C (jam tiruan 1 dtk per tick) menghentikan uji.
    ticks = iter(range(100, 200))
    with mock.patch.object(t.hub, "snapshot", return_value=fake), mock.patch.object(main, "_guard_clock", lambda: float(next(ticks))):
        for _ in range(6):
            t._on_dynamic_tick()
            if not t.is_stress_running:
                break
    banner = t.lbl_verdict_banner
    ok = (not t.is_stress_running and banner.text().startswith("⚠️ PROTEKSI DARURAT")
          and banner.property("state") == "danger" and banner.property("emphasis") == "strong")
    if t.is_stress_running:
        t.stop_stress_test()
    t.monitor_timer.stop()
    return (LULUS if ok else GAGAL), f"Suhu tiruan plateau 96°C saat stress: stress {'berhenti' if ok else 'tetap berjalan'}, banner \"{t.lbl_verdict_banner.text()[:22]}...\" bergaya bahaya tebal (state=danger, emphasis=strong)"


@row(42)
def r42():
    tab = about_laptop_feature.AboutLaptopTab()
    card = tab.report_action_card
    texts = [lbl.text() for lbl in card.findChildren(main.QLabel) if re.search(r"\w", lbl.text())]
    btns = [b.text() for b in card.findChildren(main.QPushButton)]
    tab.stop_worker()
    em = "—" in inspect.getsource(endurance_feature.EnduranceTestTab.init_ui)
    ok = texts == ["Laporan Laptop Resmi FixNow (PDF A4)"] and len(btns) == 1
    ev = f"Kartu berisi teks {texts} dan tombol {btns}."
    if em:
        ev += " Catatan: em dash masih ada di judul \"TEST 24 JAM — ENDURANCE & BURN-IN STABILITY\""
    return (LULUS if ok else GAGAL), ev


# --------------------------------------------------------------------------------------------
# laptop-hardware-specifications
# --------------------------------------------------------------------------------------------
@row(43)
def r43():
    tab = about_laptop_feature.AboutLaptopTab()
    tab.show()
    pump(6.0)
    hero = f"{tab.lbl_hero_model.text()} | {tab.lbl_hero_sub.text()} | S/N {tab.lbl_hero_sn.text()}"
    uuid, mbsn = tab.specs.get("system_uuid"), tab.specs.get("motherboard_serial")
    tab.stop_worker()
    ok = tab.lbl_hero_sn.text() not in ("Memuat...", "-", "") and uuid not in ("Memuat...", "-") and mbsn not in ("Memuat...", "-")
    return (LULUS if ok else GAGAL), f"{hero}; UUID {'ada' if uuid else '-'}; serial motherboard {'ada' if mbsn else '-'}"


@row(44)
def r44():
    tab = about_laptop_feature.AboutLaptopTab()
    tab.stop_worker()
    tab.specs = dict(tab.specs, manufacturer="Default String", model="Default String", serial_number="Default String")
    tab.update_ui_with_specs()
    shown = f"{tab.lbl_hero_model.text()} / {tab.lbl_hero_sn.text()}"
    ok = "Default String" not in shown
    return (LULUS if ok else GAGAL), f"BIOS tiruan \"Default String\": kartu menampilkan \"{shown}\"" + ("" if ok else " apa adanya, bukan fallback informatif")


@row(45)
def r45():
    gpus = about_laptop_feature.LaptopSpecCollector.collect_all_specs().get("gpus", [])
    if len(gpus) < 2:
        return NA, f"Laptop uji hanya punya {len(gpus)} GPU ({', '.join(g.get('name', '?') for g in gpus)}); uji di perangkat matriks D9"
    return BELUM, f"{len(gpus)} GPU terdeteksi; periksa kartu secara manual"


@row(46)
def r46():
    gpus = about_laptop_feature.LaptopSpecCollector.collect_all_specs().get("gpus", [])
    if not gpus:
        return GAGAL, "Tidak ada GPU terdeteksi"
    g = gpus[0]
    keys = {k: g.get(k) for k in g if k not in ("pnp_id",)}
    ok = g.get("name") and (g.get("vram_gb") or g.get("vram_mb") or g.get("vram"))
    return (LULUS if ok else GAGAL), f"Kartu GPU: {keys}"


@row(47)
def r47():
    s = about_laptop_feature.LaptopSpecCollector.collect_all_specs()
    have = {
        "CPU": bool(s.get("cpu_name")) and s.get("cpu_cores_physical", 0) > 0,
        "RAM": bool(s.get("ram_modules")),
        "storage": bool(s.get("storage_drives")),
        "motherboard": s.get("motherboard_product") not in (None, "-"),
        "BIOS": s.get("bios_version") not in (None, "Unknown"),
        "OS": bool(s.get("os_name")),
        "jaringan": any(re.search(r"net|wifi|wlan|ethernet|mac_addr", k, re.I) for k in s),
    }
    missing = [k for k, v in have.items() if not v]
    return (LULUS if not missing else GAGAL), (
        f"CPU ({s.get('cpu_cores_physical')} core, {s.get('cpu_threads_logical')} thread, base {s.get('cpu_base_mhz')} MHz). "
        + ("Semua bagian ada" if not missing else f"Tidak ada: {', '.join(missing)}"))


@row(48)
def r48():
    w = main_window()
    btn = w.nav_buttons[11]
    layout = btn.parentWidget().layout()
    idx_btn = layout.indexOf(btn)
    sep_before = any(isinstance(layout.itemAt(i).widget(), QFrame) and layout.itemAt(i).widget().frameShape() == QFrame.Shape.HLine
                     for i in range(max(0, idx_btn - 2), idx_btn))
    btn.click()
    pump(0.3)
    ok = sep_before and w.stack.currentIndex() == 11 and btn.isChecked()
    return (LULUS if ok else GAGAL), f"Tombol terakhir {'di bawah pembatas' if sep_before else 'tanpa pembatas'}, membuka indeks {w.stack.currentIndex()}, aktif={btn.isChecked()}"


@row(49)
def r49():
    w = main_window()
    w.switch_tab(6)
    w.tab_thermal_stress.start_stress_test()
    running = w.tab_thermal_stress.is_stress_running
    w.switch_tab(11)
    pump(0.3)
    ok = running and not w.tab_thermal_stress.is_stress_running
    return (LULUS if ok else GAGAL), f"Stress CPU berjalan={running}, setelah pindah ke About Laptop berjalan={w.tab_thermal_stress.is_stress_running}"


@row(50)
def r50():
    tab = about_laptop_feature.AboutLaptopTab()
    tab.specs = about_laptop_feature.LaptopSpecCollector.collect_all_specs()
    tab.stop_worker()
    APP.clipboard().clear()
    tab.resize(1000, 700)
    tab.show()
    with mock.patch.object(QMessageBox, "information", side_effect=AssertionError("dialog modal dipakai")):
        tab.copy_specs_to_clipboard()
    clip = APP.clipboard().text()
    toasts = [w.text() for w in tab.findChildren(main.QLabel) if w.objectName() == "FixNowToast"]
    ok = len(clip) > 500 and "IDENTITAS PERANGKAT" in clip and any("Spesifikasi disalin" in t for t in toasts)
    return (LULUS if ok else GAGAL), f"Clipboard {len(clip):,} karakter terstruktur; umpan balik toast {toasts}, tanpa dialog OK"


@row(51)
def r51():
    t0 = time.perf_counter()
    about_laptop_feature.LaptopSpecCollector.get_tier1_fast_specs()
    t1 = time.perf_counter() - t0
    about_laptop_feature._GLOBAL_SPECS_CACHE = None
    tab = about_laptop_feature.AboutLaptopTab()
    done = {}
    t_start = time.perf_counter()
    tab.worker.specs_ready.connect(lambda d: done.setdefault("t", time.perf_counter() - t_start))
    gui_gaps = []
    last = time.perf_counter()
    while "t" not in done and time.perf_counter() - t_start < 15:
        APP.processEvents()
        now = time.perf_counter()
        gui_gaps.append(now - last)
        last = now
        time.sleep(0.005)
    tab.stop_worker()
    ok = t1 < 0.1 and "t" in done and max(gui_gaps) < 0.1
    return (LULUS if ok else GAGAL), f"Tier 1 {t1:.3f} detik; tier 2 (WMI) {done.get('t', -1):.2f} detik di worker; jeda GUI terpanjang {max(gui_gaps) * 1000:.0f} ms"


# --------------------------------------------------------------------------------------------
# storage-diagnostics
# --------------------------------------------------------------------------------------------
_DRIVES = None


def drives():
    global _DRIVES
    if _DRIVES is None:
        _DRIVES = main.StorageDetector.get_all_drives()
    return _DRIVES


_KEEP = []


def storage_tab():
    """Tab Storage baru yang thread pemindainya sudah selesai; PySide6 crash bila QThread dibuang saat berjalan."""
    tab = main.StorageDiagnosticTab()
    _KEEP.append(tab)
    pump(0.3)
    w = getattr(tab, "scan_worker", None)
    if w is not None:
        w.wait(15000)
    pump(0.1)
    return tab


def _drive_label(d):
    letters = f" [{', '.join(d['drive_letters'])}]" if d["drive_letters"] else ""
    return f"[Disk {d['device_id']}] {d['model']} ({d['drive_type']} - {d['capacity']}){letters}"


@row(52)
def r52():
    ds = drives()
    usb = [d for d in ds if "USB" in str(d.get("bus_type", "")).upper()]
    ev = f"{len(ds)} drive: " + "; ".join(_drive_label(d) for d in ds)
    if not usb:
        return BELUM, ev + ". Flashdisk USB tidak terpasang; menunggu checklist manual"
    return LULUS, ev


@row(53)
def r53():
    tab = storage_tab()
    tab._on_drives_loaded(drives())
    t0 = time.perf_counter()
    tab.on_drive_selected(0)
    dt = time.perf_counter() - t0
    tab.stop_benchmark()
    return (LULUS if dt < 1.0 else GAGAL), f"`on_drive_selected` {dt:.3f} detik"


@row(54)
def r54():
    hdd = [d for d in drives() if "HDD" in str(d.get("drive_type", "")).upper() or "rpm" in str(d.get("rotation_rate", "")).lower()]
    if not hdd:
        return NA, "Laptop uji tanpa HDD; uji di perangkat matriks D9"
    return BELUM, f"HDD terdeteksi: {[d['model'] for d in hdd]}"


@row(55)
def r55():
    d = next((x for x in drives() if "NVME" in str(x.get("drive_type", "")).upper()), drives()[0])
    tab = storage_tab()
    tab._on_drives_loaded([d])
    tab.resize(1180, 900)
    p = shot(tab, "storage.png")
    labels = " ".join(lbl.text() for lbl in tab.findChildren(main.QLabel))
    spare_text, used_text = tab.val_available_spare.text(), tab.val_pct_used.text()
    shown = "Available Spare" in labels and "Percentage Used" in labels and spare_text != "--" and used_text != "--"
    tab.stop_benchmark()
    ev = (f"Suhu {d.get('temperature')}°C, health {d.get('health_pct')}% (wear {d.get('wear_percent')}%), "
          f"Percentage Used {used_text}, Available Spare {spare_text}, "
          f"Total Host Writes \"{tab.val_total_writes.text()}\", Media & Data Errors {tab.val_media_errors.text()} (`{p}`)")
    return (LULUS if shown else GAGAL), ev


def _eval(**kw):
    base = {"health_raw": "healthy", "wear_percent": 3, "reallocated_sectors": 0, "pending_sectors": 0, "uncorrectable_sectors": 0}
    base.update(kw)
    return main.StorageDetector.evaluate_storage_health(base)


@row(56)
def r56():
    r = _eval()
    real = drives()[0]
    ok = r["verdict"] == "GOOD" and r["health_pct"] == 97
    return (LULUS if ok else GAGAL), f"Tiruan: {r['verdict']}, {r['health_pct']}%; drive nyata {real.get('verdict')} {real.get('health_pct')}%"


@row(57)
def r57():
    r = _eval(reallocated_sectors=4, pending_sectors=1)
    tab = main.StorageDiagnosticTab()
    d = dict(drives()[0], **{"reallocated_sectors": 4, "pending_sectors": 1, "verdict": r["verdict"], "health_pct": r["health_pct"], "is_critical": r["is_critical"]})
    tab.chk_audio_alert.setChecked(False)
    tab._on_drives_loaded([d])
    badge = tab.lbl_health_val.text()
    tab.stop_benchmark()
    ok = r["verdict"] == "CRITICAL" and badge == "Bad"
    return (LULUS if ok else GAGAL), f"Reallocated 4, pending 1: {r['verdict']}, badge \"{badge}\""


@row(58)
def r58():
    r = _eval(reallocated_sectors=4, pending_sectors=1)
    tab = storage_tab()
    tab.show()
    tab.chk_audio_alert.setChecked(True)
    d = dict(drives()[0], **{"verdict": r["verdict"], "health_pct": r["health_pct"], "is_critical": True, "reallocated_sectors": 4})
    with mock.patch.object(main.winsound, "MessageBeep") as beep:
        tab._on_drives_loaded([d])
        pump(0.2)
    shown = tab.banner_critical.isVisible()
    tab.stop_benchmark()
    ok = shown and beep.call_count == 1 and beep.call_args[0][0] == main.winsound.MB_ICONHAND
    return (LULUS if ok else GAGAL), f"Banner bahaya {'tampil' if shown else 'tidak tampil'} dan `MessageBeep(MB_ICONHAND)` dipanggil {beep.call_count}x; bunyi tidak didengar langsung"


@row(59)
def r59():
    w = main.CdmBenchmarkWorker(target_volume="C:", test_size_mb=256, passes=1,
                                tests_to_run=["SEQ1M_Q1T1", "RND4K_Q1T1"], target_duration_s=2.0)
    res = {}
    w.test_update.connect(lambda k, m, s: res.__setitem__(f"{k}_{m}", s))
    w.run()
    leftover = os.path.exists(os.path.join("C:\\", ".fixnow_cdm_speedtest.tmp"))
    seq = (res.get("SEQ1M_Q1T1_read"), res.get("SEQ1M_Q1T1_write"))
    rnd = (res.get("RND4K_Q1T1_read"), res.get("RND4K_Q1T1_write"))
    ok = all(v and v > 0 for v in seq + rnd) and not leftover
    fmt = lambda v: f"{v:.0f}" if v else "-"  # noqa: E731
    return (LULUS if ok else GAGAL), (
        f"Time-bounded 2 detik per uji: SEQ1M Q1T1 {fmt(seq[0])} MB/s baca / {fmt(seq[1])} MB/s tulis, "
        f"RND4K Q1T1 {fmt(rnd[0])} / {fmt(rnd[1])} MB/s; berkas sementara {'tertinggal' if leftover else 'bersih'}")


@row(60)
def r60():
    tmp = os.path.join("C:\\", ".fixnow_cdm_speedtest.tmp")
    w = main.CdmBenchmarkWorker(target_volume="C:", test_size_mb=256, passes=1, tests_to_run=["SEQ1M_Q1T1"], target_duration_s=5.0)
    th = threading.Thread(target=w.run)
    th.start()
    time.sleep(1.5)
    mid = os.path.exists(tmp)
    w.stop()
    th.join(timeout=10)
    gone = not os.path.exists(tmp)
    sw = "stop_benchmark" in inspect.getsource(main.MainWindow.switch_tab)
    # closeEvent memanggil StorageDiagnosticTab.shutdown(), yang memanggil stop_benchmark().
    ce = ("stop_benchmark" in inspect.getsource(main.MainWindow.closeEvent)
          or ("tab_storage.shutdown()" in inspect.getsource(main.MainWindow.closeEvent)
              and "stop_benchmark" in inspect.getsource(main.StorageDiagnosticTab.shutdown)))
    ok = gone and not th.is_alive() and sw and ce
    return (LULUS if ok else GAGAL), (
        f"Stop di tengah uji: berkas sementara {'ada' if mid else 'tidak terlihat'} saat berjalan, {'terhapus' if gone else 'tertinggal'} setelah stop; "
        f"`switch_tab` {'memanggil' if sw else 'tidak memanggil'} dan `closeEvent` {'memanggil' if ce else 'tidak memanggil'} `stop_benchmark`")


@row(61)
def r61():
    r = _eval(reallocated_sectors=4, pending_sectors=1)
    rec = r["recommendation"]
    ok = "BACKUP DATA" in rec and "penggantian unit" in rec
    return (LULUS if ok else GAGAL), "\"" + " ".join(rec.split())[:150] + "...\""


# --------------------------------------------------------------------------------------------
def run(selected):
    results = {}
    out_path = os.path.join(OUT_DIR, "results.json")
    if selected and os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            results = {int(k): v for k, v in json.load(f).items() if not k.startswith("_")}
    for n in sorted(selected or ROWS):
        t0 = time.perf_counter()
        try:
            status, evidence = ROWS[n]()
        except Exception as e:  # noqa: BLE001 - probe harus lanjut ke baris berikutnya
            status, evidence = "Error", f"{type(e).__name__}: {e} | {traceback.format_exc().splitlines()[-3].strip()}"
        results[n] = {"status": status, "evidence": evidence, "seconds": round(time.perf_counter() - t0, 2)}
        print(f"{n:>2} {status:<11} {evidence}", flush=True)
    meta = {"python": sys.version.split()[0], "admin": is_admin(), "when": time.strftime("%Y-%m-%d %H:%M")}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in sorted(results.items())} | {"_meta": meta}, f, ensure_ascii=False, indent=1)
    return results


if __name__ == "__main__":
    sel = [int(a) for a in sys.argv[1:]]
    run(sel)
    if _WIN is not None:
        _WIN.close()
    QTimer.singleShot(0, APP.quit)
    sys.stdout.flush()
    os._exit(0)
