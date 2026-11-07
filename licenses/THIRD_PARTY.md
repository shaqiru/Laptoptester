# Lisensi Pihak Ketiga

FixNow Diagnostics membundel komponen berikut. Teks lisensi lengkap ada di folder ini dan ikut masuk ke folder rilis.
`test_licenses.py` mencocokkan daftar ini dengan `requirements.txt` dan `_lhm_lib/SOURCES.md`.

| Komponen | Versi | Lisensi | Berkas | Sumber |
|---|---|---|---|---|
| PySide6 | 6.11.2 | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://pypi.org/project/PySide6/ |
| PySide6_Essentials | 6.11.2 | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://pypi.org/project/PySide6-Essentials/ |
| PySide6_Addons | 6.11.2 | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://pypi.org/project/PySide6-Addons/ |
| shiboken6 | 6.11.2 | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://pypi.org/project/shiboken6/ |
| Qt | 6.11 | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://www.qt.io/ |
| psutil | 7.2.2 | BSD-3-Clause | `BSD-3-Clause-psutil.txt` | https://pypi.org/project/psutil/ |
| WMI | 1.5.1 | MIT | `MIT-WMI.txt` | https://pypi.org/project/WMI/ |
| pywin32 | 312 | PSF | `pywin32-License.txt` | https://pypi.org/project/pywin32/ |
| pythonnet | 3.2.1 | MIT | `MIT-pythonnet.txt` | https://pypi.org/project/pythonnet/ |
| clr_loader | 0.3.1 | MIT | `MIT-clr_loader.txt` | https://pypi.org/project/clr-loader/ |
| Python | 3.14 | PSF-2.0 | `PSF-Python.txt` | https://www.python.org/ |
| FFmpeg (DLL bawaan Qt Multimedia) | 7.1.5 | LGPL-2.1-or-later | `LGPL-3.0.txt` | https://ffmpeg.org/ |
| OpenSSL (libssl/libcrypto bawaan Python) | 3.5.7 | Apache-2.0 | `Apache-2.0.txt` | https://www.openssl.org/ |
| setuptools | 84.0.0 | MIT | `MIT-setuptools.txt` | https://pypi.org/project/setuptools/ |
| cffi | 2.1.1 | MIT | `MIT-cffi.txt` | https://pypi.org/project/cffi/ |
| LibreHardwareMonitorLib | 0.9.6 | MPL-2.0 | `MPL-2.0.txt` | https://github.com/LibreHardwareMonitor/LibreHardwareMonitor |
| BlackSharp.Core | 1.0.7 | MPL-2.0 | `MPL-2.0.txt` | https://www.nuget.org/packages/BlackSharp.Core |
| HidSharp | 2.6.4 | Apache-2.0 | `Apache-2.0.txt` | https://www.nuget.org/packages/HidSharp |
| System.Buffers | 4.6.1 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Buffers |
| System.Memory | 4.6.3 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Memory |
| System.Numerics.Vectors | 4.6.1 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Numerics.Vectors |
| System.Runtime.CompilerServices.Unsafe | 6.1.2 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Runtime.CompilerServices.Unsafe |
| System.Security.AccessControl | 6.0.0 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Security.AccessControl |
| System.Security.Principal.Windows | 5.0.0 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Security.Principal.Windows |
| System.Threading.AccessControl | 10.0.3 | MIT | `MIT-dotnet.txt` | https://www.nuget.org/packages/System.Threading.AccessControl |

## Catatan LGPL (Qt dan PySide6)

Qt dan PySide6 dipakai sebagai pustaka dinamis (DLL terpisah di folder rilis `--onedir`), tanpa modifikasi. Pengguna dapat
mengganti DLL tersebut dengan versi lain yang kompatibel. Kode sumber Qt tersedia di https://code.qt.io/ dan kode sumber
PySide6 di https://code.qt.io/cgit/pyside/pyside-setup.git/. Aplikasi ini tidak memakai PyQt6 (berlisensi GPL v3).

FFmpeg (avcodec, avformat, avutil, swresample, swscale) dibundel sebagai DLL terpisah tanpa modifikasi dan berasal dari build LGPL
milik Qt (tanpa `--enable-gpl`). Pengguna dapat menggantinya dengan DLL FFmpeg 7.1 yang kompatibel; kode sumber di https://ffmpeg.org/.
Modul Qt yang hanya berlisensi GPL/komersial (Qt Virtual Keyboard) sengaja dikeluarkan dari build oleh `FixNowDiagnostics.spec`;
`test_licenses.py` memeriksa isi folder rilis bila ada.

## Catatan MPL-2.0 (LibreHardwareMonitor)

DLL LibreHardwareMonitorLib dan BlackSharp.Core dibundel tanpa perubahan; kode sumbernya tersedia di tautan pada tabel.
Aplikasi tidak membundel atau memuat driver kernel apa pun (lihat `docs/sensor-driver.md`).
