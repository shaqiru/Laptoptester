"""Info platform (Windows, CPU, GPU, RAM) untuk log saat start dan diagnosis jarak jauh.

Hanya registry dan API Win32 murah; tidak ada WMI sehingga aman dipanggil dari thread GUI saat start.
"""
import ctypes
import logging
import platform
import sys

log = logging.getLogger("fixnow.core")

_DISPLAY_CLASS_KEY = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


def clean_cpu_name(name) -> str:
    """"12th Gen Intel(R) Core(TM) i5-1235U" menjadi "12th Gen Intel Core i5-1235U"."""
    cleaned = (name or "").replace("(R)", "").replace("(TM)", "").replace("(tm)", "").replace("(r)", "")
    return " ".join(cleaned.split())


def read_cpu_name() -> str:
    """Nama prosesor dari registry; `platform.processor()` hanya memberi "Intel64 Family 6 Model 154"."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0") as key:
            value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        name = clean_cpu_name(value)
        if name:
            return name
    except OSError:
        log.debug("read_cpu_name: registry tidak terbaca", exc_info=True)
    return platform.processor() or "Multi-Core Processor"


def read_gpu_names() -> list:
    """Nama adapter grafis dari registry kelas display (tanpa WMI)."""
    names = []
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _DISPLAY_CLASS_KEY) as cls:
            index = 0
            while True:
                try:
                    sub = winreg.EnumKey(cls, index)
                except OSError:
                    break
                index += 1
                if not sub.isdigit():
                    continue
                try:
                    with winreg.OpenKey(cls, sub) as dev:
                        desc, _ = winreg.QueryValueEx(dev, "DriverDesc")
                    if desc and desc not in names:
                        names.append(str(desc))
                except OSError:
                    log.debug("read_gpu_names: %s tidak terbaca", sub, exc_info=True)
    except OSError:
        log.debug("read_gpu_names: kelas display tidak terbaca", exc_info=True)
    return names


def windows_language() -> str:
    """Nama locale tampilan, mis. "en-US" atau "de-DE"."""
    try:
        buf = ctypes.create_unicode_buffer(85)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
            return buf.value
    except (OSError, AttributeError):
        log.debug("windows_language gagal", exc_info=True)
    return "?"


def describe() -> dict:
    """Ringkasan platform. Setiap bidang selalu ada; nilai "?" bila tidak terbaca."""
    info = {"windows": "?", "build": "?", "language": windows_language(), "arch": platform.machine() or "?",
            "cpu": read_cpu_name(), "gpu": ", ".join(read_gpu_names()) or "?", "ram_gb": "?", "python": sys.version.split()[0]}
    try:
        v = sys.getwindowsversion()
        info["windows"] = f"{platform.system()} {platform.release()}"
        info["build"] = f"{v.major}.{v.minor}.{v.build}"
    except AttributeError:
        log.debug("describe: bukan Windows", exc_info=True)
    try:
        import psutil

        info["ram_gb"] = f"{psutil.virtual_memory().total / (1024 ** 3):.1f}"
    except (ImportError, OSError):
        log.debug("describe: RAM tidak terbaca", exc_info=True)
    return info


def log_platform_info() -> dict:
    """Tulis satu baris INFO berisi ringkasan platform. Dipanggil sekali per start dari `main()`."""
    info = describe()
    log.info("Platform: %s build %s (%s, %s) | CPU: %s | GPU: %s | RAM: %s GB | Python %s",
             info["windows"], info["build"], info["language"], info["arch"], info["cpu"], info["gpu"],
             info["ram_gb"], info["python"])
    return info
