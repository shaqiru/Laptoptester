"""Distribusi tidak membawa driver kernel (spec platform-compatibility: Bebas Peringatan Antivirus dari Driver Sensor)."""
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
LHM_DIR = os.path.join(ROOT, "_lhm_lib")
# Penanda driver rentan atau driver yang disematkan. PawnIO (driver bertanda tangan, dipasang pengguna) tidak termasuk.
FORBIDDEN = [b"WinRing0", b"inpoutx64", b"inpout32", b"AsusIo", b"OpenLibSys"]

LOAD_SCRIPT = "\n".join([
    "import os, sys, clr_loader, pythonnet",
    "pythonnet.set_runtime(clr_loader.get_netfx())",
    "import clr",
    "clr.AddReference(os.path.join(sys.argv[1], 'LibreHardwareMonitorLib.dll'))",
    "from LibreHardwareMonitor.Hardware import Computer",
    "pc = Computer(); pc.IsCpuEnabled = True; pc.IsGpuEnabled = True; pc.Open()",
    "n = 0",
    "for hw in pc.Hardware:",
    "    hw.Update(); n += sum(1 for s in hw.Sensors if s.Value is not None)",
    "pc.Close(); print('SENSORS', n)",
])


class TestNoKernelDriverShipped(unittest.TestCase):
    def test_no_driver_binaries_in_lhm_folder(self):
        sys_files = [f for _, _, files in os.walk(LHM_DIR) for f in files if f.lower().endswith((".sys", ".inf", ".cat"))]
        self.assertEqual(sys_files, [])

    def test_no_vulnerable_driver_markers_in_any_bundled_file(self):
        hits = {}
        for dirpath, _, files in os.walk(LHM_DIR):
            for name in files:
                if not name.lower().endswith(".dll"):
                    continue
                with open(os.path.join(dirpath, name), "rb") as f:
                    data = f.read()
                for marker in FORBIDDEN:
                    if re.search(re.escape(marker), data) or re.search(re.escape(marker.decode().encode("utf-16-le")), data):
                        hits.setdefault(name, []).append(marker.decode())
        self.assertEqual(hits, {}, f"penanda driver rentan ditemukan: {hits}")

    def test_library_is_at_least_0_9_5_which_dropped_winring0(self):
        with open(os.path.join(LHM_DIR, "SOURCES.md"), encoding="utf-8") as f:
            sources = f.read()
        self.assertRegex(sources, r"LibreHardwareMonitorLib \| 0\.9\.[5-9]")

    def test_library_loads_and_reads_sensors_without_a_driver(self):
        # Subproses: memuat CLR ke proses pytest akan merusak uji isolasi tanpa-driver yang menegaskan CLR belum dimuat.
        proc = subprocess.run([sys.executable, "-c", LOAD_SCRIPT, LHM_DIR], capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr[-400:])
        count = int(re.search(r"SENSORS (\d+)", proc.stdout).group(1))
        self.assertGreater(count, 0)


if __name__ == "__main__":
    unittest.main()
