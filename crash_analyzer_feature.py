"""
FixNow Diagnostics - Crash Analyzer Feature
Modul analisis crash dump Windows, decoding minidump biner, korelasi Event Log,
database heuristik BugCheck BSOD berbahasa Indonesia, dan simulator pengujian crash.
"""

from html import escape as html_escape
import os
import sys
import time
import base64
import struct
import ctypes
import subprocess
import re
from datetime import datetime
from typing import Optional, Dict, Any, List, Union

try:
    import winreg
except ImportError:
    winreg = None

from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea,
    QProgressBar, QMessageBox, QTextEdit, QSplitter
)
import logging

from fixnow.core.elevation import (
    SE_ERR_ACCESSDENIED,
    SHELLEXECUTE_SUCCESS_MIN,
    Availability,
    is_admin,
    run_elevated,
)
from fixnow.edition import CURRENT as EDITION
from fixnow.ui.admin_banner import AdminNeededBanner
from fixnow.ui.theme import tq
from fixnow.ui.widgets import set_state

log = logging.getLogger("fixnow.crash")

ACCESS_DENIED_TEXT = "Akses ditolak (butuh Administrator)"


def minidump_access_denied(directory: str) -> bool:
    """True bila folder minidump ada tetapi berkas dump tidak dapat dibaca akun ini (butuh Administrator).

    `os.access` di Windows tidak memeriksa ACL, jadi dicoba benar-benar membuka satu berkas.
    """
    try:
        names = [n for n in os.listdir(directory) if n.lower().endswith(".dmp")]
    except PermissionError:
        return True
    except OSError:
        return False
    for name in names[:1]:
        try:
            open(os.path.join(directory, name), "rb").close()
        except PermissionError:
            return True
        except OSError:
            log.debug("minidump_access_denied: %s tidak dapat dibuka", name, exc_info=True)
    return False


class BugCheckDatabase:
    """
    Database pemetaan kode BugCheck BSOD Windows (WHEA, VIDEO_TDR, IRQL, dll.)
    ke penjelasan teknis dan rekomendasi perbaikan dalam Bahasa Indonesia.
    """

    # Kode BugCheck yang secara langsung mengindikasikan masalah RAM / manajemen memori fisik.
    RAM_RELATED_BUGCHECKS = frozenset({
        0x0000000A,  # IRQL_NOT_LESS_OR_EQUAL
        0x0000001A,  # MEMORY_MANAGEMENT
        0x0000004E,  # PFN_LIST_CORRUPT
        0x00000050,  # PAGE_FAULT_IN_NONPAGED_AREA
        0x0000007F,  # UNEXPECTED_KERNEL_MODE_TRAP
        0x000000C2,  # BAD_POOL_CALLER
        0x000000C5,  # DRIVER_CORRUPTED_EXPOOL
        0x00000109,  # CRITICAL_STRUCTURE_CORRUPTION
        0x00000124,  # WHEA_UNCORRECTABLE_ERROR
        0x0000012B,  # FAULTY_HARDWARE_CORRUPTED_PAGE
    })

    BUGCHECK_CODES: Dict[int, Dict[str, Any]] = {
        0x0000000A: {
            "name": "IRQL_NOT_LESS_OR_EQUAL",
            "category": "Driver / Memori",
            "hardware_suspect": "Sedang",
            "description": (
                "Proses kernel mencoba mengakses alamat memori yang tidak valid atau "
                "tidak dapat dipaginasi pada tingkat IRQL (Interrupt Request Level) yang terlalu tinggi. "
                "Sangat sering disebabkan oleh driver pihak ketiga yang korup, overclocking RAM/CPU, "
                "atau modul RAM yang mulai mengalami error bit."
            ),
            "recommendations": [
                "Periksa modul driver (.sys) yang dilaporkan dalam dump crash.",
                "Uji kestabilan memori dengan Windows Memory Diagnostic (mdsched.exe) atau MemTest86.",
                "Nonaktifkan profil XMP/DOCP/EXPO sementara jika RAM dioverclock.",
                "Jalankan 'sfc /scannow' dan 'DISM /Online /Cleanup-Image /RestoreHealth'."
            ]
        },
        0x0000001A: {
            "name": "MEMORY_MANAGEMENT",
            "category": "RAM / Manajemen Memori",
            "hardware_suspect": "Tinggi",
            "description": (
                "Subsistem Memory Manager Windows mendeteksi korupsi parah pada struktur "
                "manajemen memori internal. Ini adalah indikator kuat adanya modul RAM fisik yang rusak, "
                "konektor slot RAM berdebu, atau kesalahan timing memori pada motherboard."
            ),
            "recommendations": [
                "Lepas dan bersihkan pin emas modul RAM menggunakan karet penghapus pensil halus.",
                "Jalankan Windows Memory Diagnostic (mdsched.exe) per slot/keping secara bergantian untuk mengisolasi keping yang rusak.",
                "Periksa apakah kapasitas paging file dikelola otomatis oleh sistem (System Managed).",
                "Periksa kesehatan SSD/HDD penyimpanan tempat berkas pagefile.sys berada."
            ]
        },
        0x0000001E: {
            "name": "KMODE_EXCEPTION_NOT_HANDLED",
            "category": "Driver / Kernel",
            "hardware_suspect": "Rendah",
            "description": (
                "Program kernel menghasilkan exception yang gagal ditangkap oleh exception handler. "
                "Sebagian besar kasus disebabkan oleh driver perangkat yang tidak kompatibel dengan versi Windows."
            ),
            "recommendations": [
                "Identifikasi driver pihak ketiga yang baru saja diinstal atau diperbarui.",
                "Masuk ke Safe Mode dan lakukan Roll Back driver yang mencurigakan.",
                "Periksa kecocokan versi BIOS laptop terhadap pembaruan sistem operasi."
            ]
        },
        0x00000024: {
            "name": "NTFS_FILE_SYSTEM",
            "category": "Penyimpanan / NTFS",
            "hardware_suspect": "Tinggi",
            "description": (
                "Terjadi kegagalan baca/tulis pada driver subsistem filesystem NTFS (Ntfs.sys). "
                "Sering kali mengindikasikan bad sector pada media penyimpanan SSD/HDD atau kabel/konektor longgar."
            ),
            "recommendations": [
                "Buka Command Prompt (Administrator) dan jalankan 'chkdsk C: /f /r'.",
                "Periksa kesehatan SMART SSD/HDD melalui Tab Storage FixNow.",
                "Cadangkan data penting segera jika media penyimpanan menunjukkan status Warning/Bad."
            ]
        },
        0x0000003B: {
            "name": "SYSTEM_SERVICE_EXCEPTION",
            "category": "Driver / GPU / Subsystem",
            "hardware_suspect": "Sedang",
            "description": (
                "Eksepsi terjadi saat mengeksekusi rutin layanan sistem kernel. "
                "Penyebab paling dominan adalah driver kartu grafis (GPU), driver audio, atau software antivirus."
            ),
            "recommendations": [
                "Lakukan instalasi bersih (clean install) driver GPU menggunakan DDU (Display Driver Uninstaller).",
                "Perbarui driver chipset motherboard dan driver audio ke versi resmi pabrikan laptop.",
                "Jalankan verifikasi integritas file sistem via 'sfc /scannow'."
            ]
        },
        0x00000050: {
            "name": "PAGE_FAULT_IN_NONPAGED_AREA",
            "category": "RAM / Driver Cache",
            "hardware_suspect": "Tinggi",
            "description": (
                "Sistem mereferensikan alamat memori nonpaged yang tidak tersedia. "
                "Kerap dipicu oleh kegagalan hardware RAM fisik, cache L2/L3 CPU, atau driver antivirus/VPN."
            ),
            "recommendations": [
                "Lakukan pengujian modul RAM dengan Windows Memory Diagnostic (mdsched.exe) atau MemTest86 minimal 2 pass.",
                "Jika baru menambah modul RAM, pastikan timing, latensi, dan voltase cocok.",
                "Uninstall sementara software antivirus pihak ketiga atau driver virtual network adapter."
            ]
        },
        0x0000007B: {
            "name": "INACCESSIBLE_BOOT_DEVICE",
            "category": "Storage / Controller",
            "hardware_suspect": "Sedang",
            "description": (
                "Sistem operasi kehilangan akses ke partisi boot storage selama proses startup. "
                "Biasa terjadi akibat perubahan konfigurasi SATA/NVMe di BIOS (RAID vs AHCI), atau driver storage korup."
            ),
            "recommendations": [
                "Periksa mode Storage Controller di BIOS/UEFI (pastikan sesuai antara AHCI / Intel RST / VMD).",
                "Gunakan Windows Recovery Environment (WinRE) untuk memperbaiki boot configuration (bootrec /rebuildbcd).",
                "Periksa konektor slot NVMe/SATA laptop."
            ]
        },
        0x0000007E: {
            "name": "SYSTEM_THREAD_EXCEPTION_NOT_HANDLED",
            "category": "Driver / Komponen Sistem",
            "hardware_suspect": "Rendah",
            "description": (
                "Sebuah thread sistem di mode kernel menghasilkan error fatal yang tidak tertangani. "
                "Periksa nama file .sys yang tercantum untuk mengetahui driver penyebab langsung."
            ),
            "recommendations": [
                "Cocokkan nama file driver (.sys) yang tertera dengan tabel komponen.",
                "Perbarui atau instal ulang driver perangkat terkait ke versi stabil.",
                "Pastikan ruang disk pada partisi sistem C: masih mencukupi."
            ]
        },
        0x0000007F: {
            "name": "UNEXPECTED_KERNEL_MODE_TRAP",
            "category": "Hardware / CPU / VRM",
            "hardware_suspect": "Sangat Tinggi",
            "description": (
                "CPU membangkitkan hardware trap yang tidak terduga (misal double-fault atau stack overflow). "
                "Sering kali merupakan sinyal lonjakan panas ekstrem pada CPU, penurunan voltase VRM, atau RAM cacat."
            ),
            "recommendations": [
                "Periksa suhu termal CPU pada Tab Monitoring FixNow; pastikan tidak mencapai 95°C+.",
                "Ganti thermal paste pasta pendingin dan bersihkan sirip heatsink kipas laptop.",
                "Periksa kestabilan adaptor charger (power brick) laptop saat beban kerja tinggi."
            ]
        },
        0x0000009F: {
            "name": "DRIVER_POWER_STATE_FAILURE",
            "category": "Manajemen Daya / Driver ACPI",
            "hardware_suspect": "Rendah",
            "description": (
                "Driver perangkat gagal merespons permintaan transisi status daya sistem (Sleep, Wake, Hibernate, atau Shutdown). "
                "Sering terjadi pada driver Wi-Fi/Bluetooth, driver SSD NVMe, atau driver grafis transisi Optimus."
            ),
            "recommendations": [
                "Perbarui driver adaptor Wireless Wi-Fi dan Bluetooth ke rilis terbaru.",
                "Perbarui firmware SSD NVMe dan driver Intel RST / Intel MEI (Management Engine Interface).",
                "Matikan fitur 'Fast Startup' di Windows Power Options jika masalah berulang saat booting."
            ]
        },
        0x000000BE: {
            "name": "ATTEMPTED_WRITE_TO_READONLY_MEMORY",
            "category": "Driver / Memori",
            "hardware_suspect": "Rendah",
            "description": (
                "Sebuah driver berusaha menulis ke segmen memori yang diproteksi hanya-baca (read-only)."
            ),
            "recommendations": [
                "Update driver yang menyebabkan crash.",
                "Periksa apakah ada driver pihak ketiga tidak bersertifikat WHQL."
            ]
        },
        0x000000C1: {
            "name": "SPECIAL_POOL_DETECTED_MEMORY_CORRUPTION",
            "category": "Driver / Pool Memori",
            "hardware_suspect": "Rendah",
            "description": (
                "Driver merusak alokasi pool memori kernel khusus."
            ),
            "recommendations": [
                "Hapus driver yang baru diinstal baru-baru ini.",
                "Gunakan Driver Verifier untuk memverifikasi integritas driver."
            ]
        },
        0x000000C2: {
            "name": "BAD_POOL_CALLER",
            "category": "Driver / Memori",
            "hardware_suspect": "Sedang",
            "description": (
                "Thread sistem membuat permintaan alokasi pool memori yang salah."
            ),
            "recommendations": [
                "Periksa driver yang tercatat pada dump.",
                "Jalankan tes memori untuk mengesampingkan masalah RAM."
            ]
        },
        0x000000C4: {
            "name": "DRIVER_VERIFIER_DETECTED_VIOLATION",
            "category": "Driver / Debug",
            "hardware_suspect": "Rendah",
            "description": (
                "Utilitas Driver Verifier Windows mendeteksi pelanggaran aturan kernel oleh driver pihak ketiga."
            ),
            "recommendations": [
                "Buka 'verifier.exe' dan pilih 'Delete existing settings' jika pengujian verifier sudah selesai.",
                "Instal versi driver terbaru atau hubungi vendor pembuat driver."
            ]
        },
        0x000000C5: {
            "name": "DRIVER_CORRUPTED_EXPOOL",
            "category": "Driver / Memori",
            "hardware_suspect": "Sedang",
            "description": (
                "Driver merusak memori eksekutif pool pada IRQL tinggi."
            ),
            "recommendations": [
                "Periksa modul driver penyebab langsung.",
                "Lakukan scan RAM dan scan integritas sistem Windows."
            ]
        },
        0x000000D1: {
            "name": "DRIVER_IRQL_NOT_LESS_OR_EQUAL",
            "category": "Driver / Jaringan / GPU",
            "hardware_suspect": "Sedang",
            "description": (
                "Driver mencoba mengakses memori yang dapat dipaginasi pada level IRQL DISPATCH_LEVEL atau lebih tinggi. "
                "Salah satu kode BSOD driver paling sering dijumpai (kartu Wi-Fi, driver GPU, atau anti-cheat)."
            ),
            "recommendations": [
                "Identifikasi driver .sys yang memicu crash (misal: rtwlanu.sys, nvlddmkm.sys).",
                "Uninstall driver tersebut dari Device Manager dan instal driver resmi dari vendor.",
                "Jika terjadi saat bermain game, perbarui software anti-cheat ke versi teranyar."
            ]
        },
        0x000000E6: {
            "name": "DRIVER_VERIFIER_DMA_VIOLATION",
            "category": "Driver / Perangkat Keras DMA",
            "hardware_suspect": "Sedang",
            "description": (
                "Driver mencoba melakukan operasi DMA (Direct Memory Access) yang melanggar buffer keamanan."
            ),
            "recommendations": [
                "Perbarui driver controller Thunderbolt / PCIe / chipset laptop.",
                "Periksa pengaturan DMA Protection di BIOS/UEFI."
            ]
        },
        0x000000EF: {
            "name": "CRITICAL_PROCESS_DIED",
            "category": "Sistem Windows / Storage",
            "hardware_suspect": "Sedang",
            "description": (
                "Proses sistem Windows krusial (seperti csrss.exe, svchost.exe, services.exe) mati mendadak. "
                "Bisa diakibatkan infeksi malware, integritas file Windows rusak, atau SSD tiba-tiba disconnect."
            ),
            "recommendations": [
                "Jalankan 'sfc /scannow' di Command Prompt Administrator.",
                "Periksa apakah koneksi SSD NVMe/SATA stabil dan tidak mengalami disconnect sesaat.",
                "Pindai sistem dari kemungkinan malware menggunakan antivirus terpercaya."
            ]
        },
        0x000000FC: {
            "name": "ATTEMPTED_EXECUTE_OF_NOEXECUTE_MEMORY",
            "category": "Keamanan / Driver",
            "hardware_suspect": "Rendah",
            "description": (
                "Driver mencoba mengeksekusi instruksi dari area memori yang ditandai non-executable (Data Execution Prevention)."
            ),
            "recommendations": [
                "Perbarui driver perangkat yang bermasalah.",
                "Pastikan fitur DEP diaktifkan sesuai rekomendasi standar Windows."
            ]
        },
        0x00000101: {
            "name": "CLOCK_WATCHDOG_TIMEOUT",
            "category": "Hardware / CPU / Stabilitas Core",
            "hardware_suspect": "Sangat Tinggi",
            "description": (
                "Inti sekunder prosesor multi-core tidak merespons interupsi clock tepat waktu. "
                "Merupakan indikasi kuat ketidakstabilan CPU, drop voltase VRM motherboard, atau overheating."
            ),
            "recommendations": [
                "Kembalikan setelan BIOS laptop ke Default (hilangkan undervolt / overclock jika ada).",
                "Pantau suhu termal CPU menggunakan Tab Monitoring FixNow saat pengujian stres.",
                "Perbarui microcode CPU dengan menginstal update BIOS motherboard terbaru."
            ]
        },
        0x00000109: {
            "name": "CRITICAL_STRUCTURE_CORRUPTION",
            "category": "Integritas Kernel / RAM",
            "hardware_suspect": "Sedang",
            "description": (
                "Kernel Patch Protection (PatchGuard) mendeteksi kode kernel kritis termodifikasi secara ilegal. "
                "Bisa disebabkan oleh RAM rusak yang mengubah bit data di memori atau software modifikasi/cheat."
            ),
            "recommendations": [
                "Uji RAM secara menyeluruh untuk mendeteksi 'bit flip' fisik.",
                "Uninstall driver atau aplikasi yang menyuntikkan hook ke kernel Windows.",
                "Lakukan perbaikan image Windows via DISM."
            ]
        },
        0x0000010D: {
            "name": "WDF_VIOLATION",
            "category": "Driver / KMDF Framework",
            "hardware_suspect": "Rendah",
            "description": (
                "Kerangka kerja Kernel-Mode Driver Framework (KMDF) menemukan kesalahan fatal pada driver."
            ),
            "recommendations": [
                "Cari driver yang menyebabkan crash dan instal ulang versi terverifikasi.",
                "Perbarui Windows ke build update terbaru."
            ]
        },
        0x00000116: {
            "name": "VIDEO_TDR_FAILURE",
            "category": "GPU / Display Driver",
            "hardware_suspect": "Sangat Tinggi",
            "description": (
                "Driver kartu grafis (GPU) gagal merespons instruksi rendering dalam jendela waktu TDR "
                "(Timeout Detection and Recovery). Sering disebabkan oleh overheat GPU, kerusakan VRAM, "
                "atau driver display yang corrupt."
            ),
            "recommendations": [
                "Bersihkan seluruh sisa driver GPU menggunakan DDU di Safe Mode, lalu instal driver resmi terbaru.",
                "Pantau temperatur GPU dan VRAM menggunakan Tab Monitoring FixNow.",
                "Periksa apakah terjadi artefak grafis visual (garis/kotak) pada layar sebelum crash.",
                "Periksa daya VRM (regulator tegangan) GPU dan motherboard: ukur tegangan saat beban dan cari komponen VRM yang panas, menggembung, atau rusak.",
                "Bagi teknisi: jika masalah berulang setelah instalasi ulang OS, periksa chip VRAM/reball GPU."
            ]
        },
        0x00000117: {
            "name": "VIDEO_TDR_TIMEOUT_DETECTED",
            "category": "GPU / Display Driver",
            "hardware_suspect": "Tinggi",
            "description": (
                "GPU mengalami timeout rendering namun berhasil di-reset sesaat sebelum terjadi crash sistem total."
            ),
            "recommendations": [
                "Lakukan downgrade atau update driver kartu grafis.",
                "Periksa ventilasi kipas pendingin laptop dan pasta pendingin GPU."
            ]
        },
        0x00000119: {
            "name": "VIDEO_SCHEDULER_INTERNAL_ERROR",
            "category": "GPU / DirectX Subsystem",
            "hardware_suspect": "Sedang",
            "description": (
                "Subsistem penjadwal video grafis mendeteksi error fatal yang tidak dapat dipulihkan."
            ),
            "recommendations": [
                "Instal ulang driver grafis diskrit (NVIDIA/AMD) dan grafis terintegrasi (Intel/AMD iGPU).",
                "Jalankan DirectX Diagnostic Tool ('dxdiag') untuk memverifikasi akselerasi perangkat keras."
            ]
        },
        0x00000124: {
            "name": "WHEA_UNCORRECTABLE_ERROR",
            "category": "Hardware Fatal (CPU/PCIe/NVMe)",
            "hardware_suspect": "Sangat Tinggi",
            "description": (
                "Windows Hardware Error Architecture (WHEA) mendeteksi kesalahan perangkat keras fisik yang "
                "tidak dapat dipulihkan (misal: CPU Cache Parity Error, Bus Interconnect, atau kegagalan PCIe SSD). "
                "Kerusakan ini hampir pasti murni bersifat HARDWARE."
            ),
            "recommendations": [
                "Periksa slot PCIe dan pasokan daya SSD M.2 NVMe; coba ganti SSD pengetesan.",
                "Periksa voltase dan suhu prosesor (CPU); bersihkan sistem pendingin laptop.",
                "Uji modul memori RAM fisik.",
                "Periksa soket/kondisi motherboard dari korosi atau solder retak di sekitar CPU/VRM."
            ]
        },
        0x00000133: {
            "name": "DPC_WATCHDOG_VIOLATION",
            "category": "Driver / SSD Controller / Latensi DPC",
            "hardware_suspect": "Sedang",
            "description": (
                "Rutinitas DPC (Deferred Procedure Call) atau ISR berjalan melebihi batas waktu watchdog. "
                "Penyebab paling lumrah adalah driver storage controller SSD NVMe (stornvme.sys / iaStorA.sys) "
                "atau driver wireless adaptor Wi-Fi."
            ),
            "recommendations": [
                "Perbarui driver SATA/NVMe Controller di Device Manager ke driver Microsoft Standard.",
                "Perbarui firmware SSD melalui software resmi vendor SSD (Samsung Magician, WD Dashboard, dll.).",
                "Perbarui driver adapter Wi-Fi/Bluetooth."
            ]
        },
        0x00000139: {
            "name": "KERNEL_SECURITY_CHECK_FAILURE",
            "category": "Driver / Keamanan Kernel",
            "hardware_suspect": "Sedang",
            "description": (
                "Kernel mendeteksi korupsi pada struktur data kritis atau buffer overflow. "
                "Bisa diakibatkan oleh driver pihak ketiga yang menulis di luar alokasi atau RAM fisik yang tidak stabil."
            ),
            "recommendations": [
                "Update driver yang tertera pada berkas dump.",
                "Jalankan tes memori untuk memastikan integritas data RAM.",
                "Pastikan build sistem operasi Windows sudah terinstal patch keamanan terbaru."
            ]
        },
        0x00000144: {
            "name": "BUGCODE_USB3_DRIVER",
            "category": "USB 3.0 / Controller Host",
            "hardware_suspect": "Sedang",
            "description": (
                "Terjadi crash pada tumpukan driver USB 3.0 (xHCI host controller). "
                "Bisa disebabkan oleh perangkat USB eksternal yang cacat atau driver chipset motherboard bermasalah."
            ),
            "recommendations": [
                "Cabut semua perangkat periferal USB eksternal dan uji kembali laptop.",
                "Perbarui driver USB 3.0 eXtensible Host Controller dan chipset laptop."
            ]
        },
        0x00000154: {
            "name": "UNEXPECTED_STORE_EXCEPTION",
            "category": "Penyimpanan SSD / Store Manager",
            "hardware_suspect": "Sangat Tinggi",
            "description": (
                "Komponen store manager kernel gagal membaca memori yang terkompresi dari disk penyimpanan. "
                "Indikator kuat bahwa SSD/HDD laptop mengalami kegagalan baca, freeze controller, atau bad sector."
            ),
            "recommendations": [
                "Segera periksa kesehatan SSD melalui tab Storage FixNow (cek atribut 0E / Critical Warning).",
                "Periksa apakah SSD longgar di slot M.2 laptop.",
                "Lakukan pencadangan (backup) data pelanggan sesegera mungkin."
            ]
        },
        0x00000164: {
            "name": "INTERNAL_POWER_ERROR",
            "category": "Manajemen Daya / Baterai",
            "hardware_suspect": "Sedang",
            "description": (
                "Manajer daya sistem operasi mendeteksi inkonsistensi status penanganan transisi daya."
            ),
            "recommendations": [
                "Periksa kesehatan baterai laptop pada Tab Baterai FixNow.",
                "Instal ulang driver Microsoft ACPI-Compliant Control Method Battery."
            ]
        },
        0x0000017E: {
            "name": "MICROCODE_REVISION_MISMATCH",
            "category": "Hardware / CPU Microcode",
            "hardware_suspect": "Tinggi",
            "description": (
                "Prosesor mendeteksi perbedaan versi microcode antar inti CPU."
            ),
            "recommendations": [
                "Perbarui BIOS/UEFI motherboard ke rilis terbaru.",
                "Reset setelan BIOS ke konfigurasi standar pabrik (Load Optimized Defaults)."
            ]
        },
        0x00000192: {
            "name": "KERNEL_AUTO_BOOST_LOCK_ACQUISITION_WITH_RAISED_IRQL",
            "category": "Driver / Lock Sinkronisasi",
            "hardware_suspect": "Rendah",
            "description": (
                "Driver mencoba mengakuisisi lock sinkronisasi kernel saat level IRQL dinaikkan secara tidak sah."
            ),
            "recommendations": [
                "Update driver yang terlibat dalam crash.",
                "Uninstall software sistem atau utilitas tuning pihak ketiga."
            ]
        },
        0x000001D5: {
            "name": "DRIVER_PNP_WATCHDOG",
            "category": "Driver / Plug and Play",
            "hardware_suspect": "Sedang",
            "description": (
                "Driver Plug and Play memblokir proses enumerasi perangkat keras melebihi batas waktu yang diizinkan."
            ),
            "recommendations": [
                "Lepas perangkat keras tambahan yang baru saja dipasang.",
                "Perbarui driver perangkat keras terkait via Device Manager."
            ]
        },
        0xC000021A: {
            "name": "STATUS_SYSTEM_PROCESS_TERMINATED",
            "category": "Sistem Operasi / Winlogon / CSRSS",
            "hardware_suspect": "Rendah",
            "description": (
                "Subsistem mode-pengguna kritis (seperti winlogon.exe atau csrss.exe) mengalami kegagalan fatal "
                "sehingga sistem operasi Windows terpaksa mematikan kernel. "
                "Kode ini juga merupakan kode standar yang dibangkitkan saat simulasi crash buatan dieksekusi."
            ),
            "recommendations": [
                "Jika ini adalah hasil simulasi/pengujian crash FixNow, kondisi sistem normal.",
                "Jika terjadi spontan, periksa file sistem korup via 'sfc /scannow'.",
                "Periksa apakah terdapat modifikasi file sistem oleh software pihak ketiga."
            ]
        }
    }

    KNOWN_DRIVERS: Dict[str, Dict[str, str]] = {
        "nvlddmkm.sys": {
            "component": "NVIDIA GeForce / RTX Display Driver",
            "vendor": "NVIDIA Corporation",
            "category": "GPU Diskrit",
            "advice": "Lakukan clean install driver GPU via DDU, pantau temperatur VRAM/GPU, dan periksa daya VRM."
        },
        "amdkmdag.sys": {
            "component": "AMD Radeon Graphics Kernel Driver",
            "vendor": "Advanced Micro Devices (AMD)",
            "category": "GPU Diskrit / APU",
            "advice": "Instal driver AMD Adrenalin versi WHQL dan periksa stabilitas suhu."
        },
        "atikmdag.sys": {
            "component": "AMD ATI Radeon Graphics Kernel Driver",
            "vendor": "AMD / ATI",
            "category": "GPU Diskrit",
            "advice": "Perbarui driver grafis AMD dan bersihkan debu heatsink pendingin."
        },
        "atikmpag.sys": {
            "component": "AMD Radeon Video Driver",
            "vendor": "AMD",
            "category": "GPU Diskrit",
            "advice": "Lakukan instal ulang driver grafis AMD melalui Safe Mode."
        },
        "igdkmd64.sys": {
            "component": "Intel Graphics Kernel Driver",
            "vendor": "Intel Corporation",
            "category": "GPU Terintegrasi (iGPU)",
            "advice": "Perbarui driver Intel Iris Xe / UHD Graphics dari situs resmi pabrikan laptop."
        },
        "i915.sys": {
            "component": "Intel Graphics Driver",
            "vendor": "Intel Corporation",
            "category": "GPU Terintegrasi (iGPU)",
            "advice": "Perbarui driver tampilan grafis Intel."
        },
        "rtwlanu.sys": {
            "component": "Realtek USB Wireless LAN Driver",
            "vendor": "Realtek Semiconductor Corp.",
            "category": "Adaptor Wi-Fi USB",
            "advice": "Ganti atau perbarui driver adapter Realtek Wi-Fi ke rilis stabil terbaru."
        },
        "rtwlane.sys": {
            "component": "Realtek PCI-E Wireless LAN Driver",
            "vendor": "Realtek Semiconductor Corp.",
            "category": "Kartu Wi-Fi Internal",
            "advice": "Perbarui driver kartu Wi-Fi Realtek melalui Device Manager."
        },
        "rt640x64.sys": {
            "component": "Realtek PCIe GBE Family Controller",
            "vendor": "Realtek Semiconductor Corp.",
            "category": "Port LAN Ethernet",
            "advice": "Perbarui driver kartu jaringan kabel Realtek LAN."
        },
        "netwtw10.sys": {
            "component": "Intel Wi-Fi 6 / 6E Adapter Driver",
            "vendor": "Intel Corporation",
            "category": "Kartu Wi-Fi Internal",
            "advice": "Perbarui paket Intel Wireless Wi-Fi Driver ke versi resmi Intel."
        },
        "netwtw08.sys": {
            "component": "Intel Wi-Fi AC Adapter Driver",
            "vendor": "Intel Corporation",
            "category": "Kartu Wi-Fi Internal",
            "advice": "Perbarui driver Intel Wi-Fi AC."
        },
        "qcwlan.sys": {
            "component": "Qualcomm Atheros Wireless Network Driver",
            "vendor": "Qualcomm Technologies, Inc.",
            "category": "Kartu Wi-Fi Internal",
            "advice": "Instal ulang driver adaptor Wi-Fi Qualcomm."
        },
        "athw8x.sys": {
            "component": "Atheros Wireless Network Adapter Driver",
            "vendor": "Qualcomm Atheros",
            "category": "Kartu Wi-Fi Internal",
            "advice": "Perbarui driver modul Wi-Fi Atheros."
        },
        "iastora.sys": {
            "component": "Intel Rapid Storage Technology (RST) Driver",
            "vendor": "Intel Corporation",
            "category": "Storage Controller",
            "advice": "Perbarui driver Intel RST atau ganti ke Microsoft Standard SATA AHCI Controller."
        },
        "iastoravc.sys": {
            "component": "Intel RST NVMe / AHCI Controller Driver",
            "vendor": "Intel Corporation",
            "category": "Storage Controller",
            "advice": "Perbarui driver storage controller dan pastikan firmware SSD terbaru."
        },
        "stornvme.sys": {
            "component": "Microsoft Standard NVM Express Driver",
            "vendor": "Microsoft Corporation",
            "category": "Storage SSD NVMe",
            "advice": "Periksa kondisi kesehatan SSD M.2 NVMe dan soket konektor motherboard."
        },
        "fltmgr.sys": {
            "component": "Microsoft Filesystem Filter Manager",
            "vendor": "Microsoft Corporation",
            "category": "Sistem Berkas / Antivirus Filter",
            "advice": "Penyebab biasanya driver antivirus pihak ketiga yang menempel pada Filter Manager."
        },
        "ntoskrnl.exe": {
            "component": "Windows NT Operating System Kernel",
            "vendor": "Microsoft Corporation",
            "category": "Inti Sistem Operasi",
            "advice": "ntoskrnl.exe adalah korban sekunder; penyebab primer biasanya kerusakan RAM fisik atau driver lain."
        },
        "hal.dll": {
            "component": "Hardware Abstraction Layer",
            "vendor": "Microsoft Corporation",
            "category": "Lapisan Abstraksi Hardware",
            "advice": "Periksa stabilitas CPU, voltase baterai/charger, dan perbarui BIOS motherboard."
        },
        "win32k.sys": {
            "component": "Windows Multi-User Win32 Driver",
            "vendor": "Microsoft Corporation",
            "category": "Subsistem Grafis GDI",
            "advice": "Jalankan 'sfc /scannow' dan instal seluruh pembaruan kualitas Windows Update."
        },
        "dumpfve.sys": {
            "component": "BitLocker Drive Encryption Crashdump Filter",
            "vendor": "Microsoft Corporation",
            "category": "Enkripsi BitLocker / Storage",
            "advice": "Filter penulisan dump terenkripsi BitLocker saat terjadi BSOD."
        }
    }

    @classmethod
    def normalize_code(cls, code: Union[int, str]) -> int:
        """Konversi berbagai format kode BugCheck (int, str hex, str dec) menjadi integer murni."""
        if isinstance(code, int):
            return code
        if isinstance(code, str):
            code_str = code.strip()
            if code_str.lower().startswith("0x"):
                try:
                    return int(code_str, 16)
                except ValueError:
                    return 0
            # Coba konversi integer
            try:
                return int(code_str)
            except ValueError:
                # Coba tanpa prefix 0x
                try:
                    return int(code_str, 16)
                except ValueError:
                    return 0
        return 0

    @classmethod
    def get_bugcheck_info(cls, code: Union[int, str]) -> Dict[str, Any]:
        """Mencari informasi kode BugCheck dari database."""
        norm_code = cls.normalize_code(code)
        hex_str = f"0x{norm_code:08X}"
        if norm_code in cls.BUGCHECK_CODES:
            data = cls.BUGCHECK_CODES[norm_code].copy()
            data["code_int"] = norm_code
            data["code_hex"] = hex_str
            return data

        # Fallback jika kode tidak ada di database khusus
        return {
            "code_int": norm_code,
            "code_hex": hex_str,
            "name": f"UNKNOWN_BUGCHECK_{hex_str}",
            "category": "Tidak Terdefinisi / Driver Pihak Ketiga",
            "hardware_suspect": "Sedang",
            "description": (
                f"Kode crash Windows {hex_str} terdeteksi. Sistem mengalami pengecualian "
                "kernel kritis yang menghentikan eksekusi operasi."
            ),
            "recommendations": [
                "Periksa modul driver (.sys) yang dilaporkan dalam laporan analisis dump.",
                "Jalankan 'sfc /scannow' di Command Prompt Administrator.",
                "Periksa kesehatan RAM dan media penyimpanan SSD/HDD laptop.",
                "Perbarui seluruh driver perangkat keras ke versi terbaru."
            ]
        }

    @classmethod
    def lookup_driver(cls, driver_name: Optional[str]) -> Optional[Dict[str, str]]:
        """Mencari identitas driver dari nama filenya."""
        if not driver_name:
            return None
        clean_name = os.path.basename(driver_name).strip().lower()
        if clean_name in cls.KNOWN_DRIVERS:
            data = cls.KNOWN_DRIVERS[clean_name].copy()
            data["filename"] = clean_name
            return data
        return {
            "filename": clean_name,
            "component": f"Modul Driver Kernel ({clean_name})",
            "vendor": "Vendor Pihak Ketiga / OEM",
            "category": "Driver Perangkat Keras",
            "advice": f"Perbarui atau instal ulang paket driver untuk {clean_name}."
        }

    @classmethod
    def analyze_crash(
        cls,
        bugcheck_code: Union[int, str],
        driver_name: Optional[str] = None,
        params: Optional[List[Any]] = None
    ) -> Dict[str, Any]:
        """
        Melakukan analisis menyeluruh terhadap kejadian crash:
        mengkorelasikan kode BugCheck dan driver penyebab ke rekomendasi teknisi.
        """
        info = cls.get_bugcheck_info(bugcheck_code)
        driver_info = cls.lookup_driver(driver_name) if driver_name else None
        norm_code = int(info.get("code_int", 0))

        # Evaluasi kecurigaan hardware
        hw_suspect = info.get("hardware_suspect", "Sedang")
        category = info.get("category", "Kernel / Driver")

        # Indikasi keterkaitan RAM / memori fisik untuk kontekstualisasi uji mdsched.exe
        category_lower = category.lower()
        ram_related = (
            norm_code in cls.RAM_RELATED_BUGCHECKS
            or "ram" in category_lower
            or "memori" in category_lower
        )

        # Jika driver diketahui berasal dari GPU, sesuaikan kesimpulan
        if driver_info and "GPU" in driver_info.get("category", ""):
            category = f"GPU / Display ({driver_info['vendor']})"
            if hw_suspect != "Sangat Tinggi":
                hw_suspect = "Tinggi"

        # Rekomendasi gabungan
        recommendations = list(info.get("recommendations", []))
        if driver_info and driver_info.get("advice"):
            if driver_info["advice"] not in recommendations:
                recommendations.insert(0, driver_info["advice"])

        if ram_related and not any("mdsched" in str(rec).lower() for rec in recommendations):
            recommendations.insert(
                0,
                "Jalankan Windows Memory Diagnostic (mdsched.exe) melalui tombol 'Uji RAM (mdsched.exe)' "
                "di tab Crash Analyzer, lalu periksa hasil MemoryDiagnostics-Results setelah Windows menyala kembali."
            )

        # Parameter string
        param_strs = []
        if params:
            for p in params:
                if isinstance(p, int):
                    param_strs.append(f"0x{p:016X}" if p > 0xFFFFFFFF else f"0x{p:08X}")
                else:
                    param_strs.append(str(p))

        summary = (
            f"Insiden BSOD {info['name']} ({info['code_hex']}). "
            f"Kategori: {category}. Tingkat Kecurigaan Hardware: {hw_suspect}."
        )
        if driver_info:
            summary += f" Modul pemicu terdeteksi: {driver_info['filename']} ({driver_info['component']})."

        return {
            "bugcheck_code": info["code_hex"],
            "bugcheck_name": info["name"],
            "category": category,
            "hardware_suspect": hw_suspect,
            "ram_related": ram_related,
            "faulting_driver": driver_info["filename"] if driver_info else (driver_name or "Tidak Diketahui"),
            "driver_info": driver_info,
            "description": info["description"],
            "recommendations": recommendations,
            "parameters": param_strs,
            "summary": summary
        }


class MinidumpDecoder:
    """
    Decoder berkas crash dump Windows (.dmp biner) zero-dependency
    dan pembaca rekaman crash dari Windows Event Log (Event ID 1001 & 41).
    """

    MDMP_SIGNATURE = b"MDMP"
    PAGE_SIGNATURE = b"PAGE"
    DU64_SIGNATURE = b"DU64"

    STREAM_MODULE_LIST = 4
    STREAM_EXCEPTION = 6
    STREAM_SYSTEM_INFO = 7

    MEMORY_DIAG_PROVIDER = "Microsoft-Windows-MemoryDiagnostics-Results"

    MEMORY_DIAG_STATUS_LABELS: Dict[str, str] = {
        "passed": "Lolos",
        "error_detected": "Terdeteksi Error",
        "not_run": "Belum Pernah Dijalankan",
        "unavailable": "Tidak Terbaca",
    }

    @staticmethod
    def get_crash_control_status() -> Dict[str, Any]:
        """
        Membaca status konfigurasi crash dump Windows dari Registry
        HKLM\\SYSTEM\\CurrentControlSet\\Control\\CrashControl.
        """
        status: Dict[str, Any] = {
            "dump_enabled": False,
            "dump_type_raw": 0,
            "dump_type_label": "Tidak Diketahui",
            "minidump_dir": r"C:\Windows\Minidump",
            "dump_file": r"C:\Windows\MEMORY.DMP",
            "auto_reboot": True,
            "log_event": True,
            "minidump_dir_exists": False,
            "access_denied": False,
            "is_ready": False,
            "message": ""
        }

        if winreg is None:
            status["message"] = "winreg tidak tersedia (lingkungan non-Windows)."
            return status

        try:
            reg_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\CrashControl",
                0,
                winreg.KEY_READ
            )

            try:
                val, _ = winreg.QueryValueEx(reg_key, "CrashDumpEnabled")
                status["dump_type_raw"] = int(val)
                type_labels = {
                    0: "Dinonaktifkan (None)",
                    1: "Complete Memory Dump",
                    2: "Kernel Memory Dump",
                    3: "Small Memory Dump (Minidump 256KB)",
                    7: "Automatic Memory Dump"
                }
                status["dump_type_label"] = type_labels.get(int(val), f"Tipe Khusus ({val})")
                status["dump_enabled"] = int(val) > 0
            except OSError:
                pass

            try:
                val, _ = winreg.QueryValueEx(reg_key, "MinidumpDir")
                status["minidump_dir"] = os.path.expandvars(str(val))
            except OSError:
                pass

            try:
                val, _ = winreg.QueryValueEx(reg_key, "DumpFile")
                status["dump_file"] = os.path.expandvars(str(val))
            except OSError:
                pass

            try:
                val, _ = winreg.QueryValueEx(reg_key, "AutoReboot")
                status["auto_reboot"] = bool(val)
            except OSError:
                pass

            try:
                val, _ = winreg.QueryValueEx(reg_key, "LogEvent")
                status["log_event"] = bool(val)
            except OSError:
                pass

            winreg.CloseKey(reg_key)
        except OSError as e:
            status["message"] = f"Gagal membaca registry CrashControl: {e}"

        # Periksa keberadaan direktori Minidump
        dir_path = status["minidump_dir"]
        status["minidump_dir_exists"] = os.path.exists(dir_path) and os.path.isdir(dir_path)
        if status["minidump_dir_exists"]:
            status["access_denied"] = minidump_access_denied(dir_path)
        status["is_ready"] = status["dump_enabled"] and status["minidump_dir_exists"]

        if status["is_ready"]:
            status["message"] = f"Windows Crash Dump Siap ({status['dump_type_label']}). Direktori: {dir_path}"
        elif not status["dump_enabled"]:
            status["message"] = "Peringatan: CrashDumpEnabled bernilai 0 (Pencatatan dump mati)."
        else:
            status["message"] = f"Direktori Minidump belum dibuat ({dir_path})."

        return status

    @staticmethod
    def enable_minidump() -> bool:
        """
        Mengaktifkan konfigurasi Small Memory Dump (Minidump) di Registry Windows
        dan memastikan direktori C:\\Windows\\Minidump tersedia.
        """
        if winreg is None:
            return False

        try:
            # Buat direktori jika belum ada
            minidump_dir = os.path.expandvars(r"%SystemRoot%\Minidump")
            os.makedirs(minidump_dir, exist_ok=True)

            reg_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\CrashControl",
                0,
                winreg.KEY_SET_VALUE
            )
            # 3 = Small Memory Dump (256 KB)
            winreg.SetValueEx(reg_key, "CrashDumpEnabled", 0, winreg.REG_DWORD, 3)
            winreg.SetValueEx(reg_key, "MinidumpDir", 0, winreg.REG_EXPAND_SZ, r"%SystemRoot%\Minidump")
            winreg.SetValueEx(reg_key, "LogEvent", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(reg_key)
            return True
        except OSError:
            # Coba menggunakan PowerShell dengan hak akses admin
            try:
                ps_cmd = (
                    "Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\CrashControl' "
                    "-Name 'CrashDumpEnabled' -Value 3; "
                    "New-Item -ItemType Directory -Force -Path 'C:\\Windows\\Minidump'"
                )
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                    capture_output=True,
                    timeout=5
                )
                return res.returncode == 0
            except Exception:
                log.warning("MinidumpDecoder.enable_minidump gagal", exc_info=True)
                return False

    @classmethod
    def parse_dmp_file(cls, filepath: str) -> Dict[str, Any]:
        """
        Membaca dan membedah berkas dump biner (.dmp) Windows.
        Mengekstrak BugCheck code, parameter, modul driver kernel, dan timestamp.
        """
        filename = os.path.basename(filepath)
        file_size = os.path.getsize(filepath) if os.path.exists(filepath) else 0

        # Waktu modifikasi file sebagai fallback timestamp
        try:
            file_mtime = os.path.getmtime(filepath)
            formatted_time = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            log.warning("MinidumpDecoder.parse_dmp_file gagal", exc_info=True)
            formatted_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        result: Dict[str, Any] = {
            "filepath": filepath,
            "filename": filename,
            "file_size": file_size,
            "timestamp": formatted_time,
            "dump_format": "Unknown",
            "bugcheck_code": "0x00000000",
            "bugcheck_code_int": 0,
            "bugcheck_name": "UNKNOWN",
            "faulting_driver": "Tidak Diketahui",
            "parameters": [],
            "analysis": {},
            "status": "OK"
        }

        if file_size < 32:
            result["status"] = "Corrupt / Berkas Terlalu Kecil"
            return result

        try:
            with open(filepath, "rb") as f:
                data = f.read()
        except PermissionError:
            log.warning("MinidumpDecoder.parse_dmp_file: akses ditolak untuk %s", filename)
            result["status"] = ACCESS_DENIED_TEXT
            result["bugcheck_name"] = ACCESS_DENIED_TEXT
            result["needs_admin"] = True
            return result
        except Exception as e:
            log.warning("MinidumpDecoder.parse_dmp_file gagal (2)", exc_info=True)
            result["status"] = f"Gagal Membaca File: {e}"
            return result

        sig = data[:4]

        # 1. Format Standard MINIDUMP (MDMP)
        if sig == cls.MDMP_SIGNATURE:
            result["dump_format"] = "Small Memory Dump (MDMP)"
            cls._parse_mdmp_streams(data, result)
        # 2. Format Kernel / Full Memory Dump (PAGE / DU64)
        elif sig in (cls.PAGE_SIGNATURE, cls.DU64_SIGNATURE):
            result["dump_format"] = "Kernel Memory Dump (PAGE/DU64)"
            cls._parse_kernel_dump_header(data, result)
        else:
            result["dump_format"] = "Raw / Non-Standard Dump"
            # Coba deteksi heuristik string pada binary
            cls._scan_raw_dump_strings(data, result)

        # Jika driver belum ditemukan melalui stream, lakukan pencarian driver via regex pada biner
        if result["faulting_driver"] == "Tidak Diketahui":
            suspect = cls._extract_suspect_driver_from_bytes(data)
            if suspect:
                result["faulting_driver"] = suspect

        # Jalankan korelasi analisis BugCheckDatabase
        analysis = BugCheckDatabase.analyze_crash(
            result["bugcheck_code_int"],
            result["faulting_driver"],
            result["parameters"]
        )
        result["bugcheck_code"] = analysis["bugcheck_code"]
        result["bugcheck_name"] = analysis["bugcheck_name"]
        result["analysis"] = analysis

        return result

    @classmethod
    def _parse_mdmp_streams(cls, data: bytes, result: Dict[str, Any]) -> None:
        """Membedah direktori stream pada berkas biner MDMP."""
        try:
            # Header format: <4sIIIIIQ (32 bytes)
            # Signature, Version, NumberOfStreams, StreamDirectoryRva, CheckSum, TimeDateStamp, Flags
            sig, ver, num_streams, dir_rva, checksum, time_stamp, flags = struct.unpack("<4sIIIIIQ", data[:32])
            if time_stamp > 0:
                try:
                    result["timestamp"] = datetime.fromtimestamp(time_stamp).strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    log.warning("MinidumpDecoder._parse_mdmp_streams gagal", exc_info=True)

            modules_found: List[str] = []

            # Baca stream entries
            entry_offset = dir_rva
            for _ in range(num_streams):
                if entry_offset + 12 > len(data):
                    break
                stream_type, data_size, rva = struct.unpack("<III", data[entry_offset:entry_offset + 12])
                entry_offset += 12

                if rva + data_size > len(data):
                    continue

                stream_bytes = data[rva:rva + data_size]

                # Stream 6: Exception Stream
                if stream_type == cls.STREAM_EXCEPTION and data_size >= 32:
                    cls._parse_exception_stream(stream_bytes, result)

                # Stream 4: Module List Stream
                elif stream_type == cls.STREAM_MODULE_LIST and data_size >= 4:
                    num_modules = struct.unpack("<I", stream_bytes[:4])[0]
                    mod_offset = 4
                    for _ in range(min(num_modules, 256)):
                        if mod_offset + 108 > len(stream_bytes):
                            break
                        # Module struct: BaseOfImage(8), SizeOfImage(4), CheckSum(4), TimeDateStamp(4), ModuleNameRva(4)...
                        mod_name_rva = struct.unpack("<I", stream_bytes[mod_offset + 20:mod_offset + 24])[0]
                        mod_offset += 108

                        if mod_name_rva < len(data) - 4:
                            str_len = struct.unpack("<I", data[mod_name_rva:mod_name_rva + 4])[0]
                            if str_len > 0 and mod_name_rva + 4 + str_len <= len(data):
                                try:
                                    mod_str = data[mod_name_rva + 4:mod_name_rva + 4 + str_len].decode("utf-16le", errors="ignore")
                                    mod_base = os.path.basename(mod_str).strip().lower()
                                    if mod_base.endswith(".sys") or mod_base.endswith(".dll"):
                                        modules_found.append(mod_base)
                                except Exception:
                                    log.warning("MinidumpDecoder._parse_mdmp_streams gagal (2)", exc_info=True)

            # Evaluasi modul yang paling mencurigakan dari daftar modul
            if modules_found:
                for m in modules_found:
                    if m in BugCheckDatabase.KNOWN_DRIVERS and m not in ("ntoskrnl.exe", "hal.dll", "win32k.sys"):
                        result["faulting_driver"] = m
                        break
                if result["faulting_driver"] == "Tidak Diketahui" and modules_found:
                    # Pilih driver .sys pertama yang bukan ntoskrnl
                    sys_mods = [m for m in modules_found if m.endswith(".sys") and m != "ntoskrnl.exe"]
                    if sys_mods:
                        result["faulting_driver"] = sys_mods[0]

        except Exception as e:
            log.warning("MinidumpDecoder._parse_mdmp_streams gagal (3)", exc_info=True)
            result["status"] = f"Parsing Stream Parsial: {e}"

    @classmethod
    def _parse_exception_stream(cls, stream_bytes: bytes, result: Dict[str, Any]) -> None:
        """Ekstraksi ExceptionCode dan Parameter dari ExceptionStream."""
        try:
            # Header: ThreadId (4), alignment (4) -> 8 bytes
            # ExceptionRecord: ExceptionCode (4), ExceptionFlags (4), ExceptionRecord (8),
            # ExceptionAddress (8), NumberParameters (4), unused (4) -> 32 bytes
            exc_code, exc_flags, exc_rec, exc_addr, num_params, unused = struct.unpack(
                "<IIQQII", stream_bytes[8:40]
            )
            result["bugcheck_code_int"] = exc_code
            result["bugcheck_code"] = f"0x{exc_code:08X}"

            # Parameter list: offset 40 adalah awal ExceptionInformation array (15 x uint64)
            params: List[int] = []
            param_offset = 40
            for _ in range(min(num_params, 4)):
                if param_offset + 8 <= len(stream_bytes):
                    p_val = struct.unpack("<Q", stream_bytes[param_offset:param_offset + 8])[0]
                    params.append(p_val)
                    param_offset += 8
            result["parameters"] = params
        except Exception:
            log.warning("MinidumpDecoder._parse_exception_stream gagal", exc_info=True)

    @classmethod
    def _parse_kernel_dump_header(cls, data: bytes, result: Dict[str, Any]) -> None:
        """Membedah header PAGE / DU64 pada Windows 64-bit / 32-bit Kernel Dump."""
        try:
            # Pada header 64-bit Windows dump:
            # Offset 0x38 (56 dec): BugCheckCode (uint32)
            # Offset 0x40 (64 dec): 4 parameter masing-masing uint64
            if len(data) >= 96:
                bugcheck_code = struct.unpack("<I", data[56:60])[0]
                p1, p2, p3, p4 = struct.unpack("<QQQQ", data[64:96])
                result["bugcheck_code_int"] = bugcheck_code
                result["bugcheck_code"] = f"0x{bugcheck_code:08X}"
                result["parameters"] = [p1, p2, p3, p4]
        except Exception:
            log.warning("MinidumpDecoder._parse_kernel_dump_header gagal", exc_info=True)

    @classmethod
    def _scan_raw_dump_strings(cls, data: bytes, result: Dict[str, Any]) -> None:
        """Mendeteksi kode BugCheck dan driver melalui scanning string biner jika header corrupt."""
        suspect = cls._extract_suspect_driver_from_bytes(data)
        if suspect:
            result["faulting_driver"] = suspect

    @classmethod
    def _extract_suspect_driver_from_bytes(cls, data: bytes) -> Optional[str]:
        """Ekstraksi nama driver pihak ketiga (.sys) yang tertanam di biner dump."""
        try:
            # Cari string ASCII dan UTF-16LE .sys
            pattern_ascii = re.compile(rb"\b([a-zA-Z0-9_\-]{3,32}\.sys)\b", re.IGNORECASE)
            matches = pattern_ascii.findall(data)
            drivers_found = [m.decode("ascii", errors="ignore").lower() for m in matches]

            # Prioritaskan driver pihak ketiga yang dikenal
            for drv in drivers_found:
                if drv in BugCheckDatabase.KNOWN_DRIVERS and drv not in ("dumpfve.sys", "volmgr.sys"):
                    return drv

            # Jika tidak ada yang di database, ambil yang non-windows umum
            system_drivers = {
                "ntoskrnl.exe", "hal.dll", "kd.dll", "mcupdate.dll", "clipsp.sys",
                "fltmgr.sys", "fs_rec.sys", "dumpfve.sys", "volmgr.sys", "partmgr.sys"
            }
            candidates = [d for d in drivers_found if d not in system_drivers]
            if candidates:
                return candidates[0]
        except Exception:
            log.warning("MinidumpDecoder._extract_suspect_driver_from_bytes gagal", exc_info=True)
        return None

    @classmethod
    def scan_minidump_directory(cls, directory: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Memindai direktori Minidump Windows untuk semua berkas .dmp,
        menguraikannya secara biner, dan mengurutkannya dari yang paling baru.
        """
        if directory is None:
            status = cls.get_crash_control_status()
            directory = status["minidump_dir"]

        results: List[Dict[str, Any]] = []
        if not os.path.exists(directory) or not os.path.isdir(directory):
            return results

        try:
            for item in os.listdir(directory):
                if item.lower().endswith(".dmp"):
                    full_path = os.path.join(directory, item)
                    try:
                        parsed = cls.parse_dmp_file(full_path)
                        results.append(parsed)
                    except Exception as e:
                        log.warning("MinidumpDecoder.scan_minidump_directory gagal", exc_info=True)
                        results.append({
                            "filepath": full_path,
                            "filename": item,
                            "timestamp": "-",
                            "bugcheck_code": "ERROR",
                            "bugcheck_name": f"Gagal Parse: {e}",
                            "faulting_driver": "-",
                            "analysis": {}
                        })
        except Exception:
            log.warning("MinidumpDecoder.scan_minidump_directory gagal (2)", exc_info=True)

        # Urutkan berdasarkan waktu modifikasi descending (terbaru di atas)
        results.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return results

    @classmethod
    def read_event_log_crashes(cls, max_events: int = 15) -> List[Dict[str, Any]]:
        """
        Membaca rekaman kejadian crash dari Windows Event Log:
        - Event ID 1001 (Microsoft-Windows-WER-SystemErrorReporting / BugCheck)
        - Event ID 41 (Microsoft-Windows-Kernel-Power: Mati mendadak / proteksi daya)
        """
        events: List[Dict[str, Any]] = []

        # Script PowerShell menggunakan Base64 EncodedCommand agar aman dari karakter escaping
        ps_script = f"""
$events = Get-WinEvent -FilterHashtable @{{LogName='System'; Id=@(1001, 41)}} -MaxEvents {max_events} -ErrorAction SilentlyContinue
$list = @()
foreach ($e in $events) {{
    $list += [PSCustomObject]@{{
        TimeCreated = $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')
        Id = $e.Id
        ProviderName = $e.ProviderName
        Message = $e.Message
    }}
}}
$list | ConvertTo-Json -Compress
"""
        try:
            encoded_bytes = ps_script.encode("utf-16le")
            encoded_str = base64.b64encode(encoded_bytes).decode("ascii")

            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded_str],
                capture_output=True,
                text=True,
                timeout=8
            )

            stdout = proc.stdout.strip()
            if not stdout:
                return events

            import json
            raw_data = json.loads(stdout)
            raw_list = raw_data if isinstance(raw_data, list) else [raw_data]

            for item in raw_list:
                time_str = item.get("TimeCreated", "-")
                event_id = item.get("Id", 0)
                message = item.get("Message", "") or ""

                if event_id == 1001:
                    # BugCheck Event ID 1001
                    # Contoh message: "The computer has rebooted from a bugcheck. The bugcheck was: 0x00000116 (...)"
                    code_match = re.search(r"0x[0-9a-fA-F]{4,8}", message)
                    code_hex = code_match.group(0) if code_match else "0x00000000"
                    code_int = int(code_hex, 16) if code_hex != "0x00000000" else 0

                    # Ekstraksi driver jika disebutkan
                    drv_match = re.search(r"([a-zA-Z0-9_\-]{3,32}\.sys)", message, re.IGNORECASE)
                    faulting_drv = drv_match.group(1).lower() if drv_match else "Tidak Disebutkan di Log"

                    analysis = BugCheckDatabase.analyze_crash(code_int, faulting_drv)

                    events.append({
                        "source": "Event Log (ID 1001 BugCheck)",
                        "event_id": 1001,
                        "timestamp": time_str,
                        "bugcheck_code": analysis["bugcheck_code"],
                        "bugcheck_code_int": code_int,
                        "bugcheck_name": analysis["bugcheck_name"],
                        "faulting_driver": faulting_drv,
                        "details": message,
                        "analysis": analysis
                    })

                elif event_id == 41:
                    # Kernel-Power Event ID 41 (Mati mendadak / daya hilang)
                    # Periksa apakah BugcheckCode disertakan dalam log parameter
                    bc_match = re.search(r"BugcheckCode\s+([0-9]+)", message)
                    bc_val = int(bc_match.group(1)) if bc_match else 0
                    bc_hex = f"0x{bc_val:08X}" if bc_val > 0 else "0x00000000"

                    if bc_val > 0:
                        analysis = BugCheckDatabase.analyze_crash(bc_val, None)
                        name_str = f"Kernel-Power: {analysis['bugcheck_name']}"
                    else:
                        analysis = {
                            "bugcheck_code": "0x00000000",
                            "bugcheck_name": "KERNEL_POWER_SUDDEN_OFF",
                            "category": "Daya / Proteksi Thermal / Baterai",
                            "hardware_suspect": "Sangat Tinggi",
                            "faulting_driver": "Tidak Ada (Power Cut)",
                            "description": (
                                "Sistem mati mendadak atau me-reboot tanpa proses shutdown bersih. "
                                "Biasa disebabkan oleh pemutusan daya charger/baterai, proteksi panas thermal cut-off, "
                                "atau hard power off oleh pengguna."
                            ),
                            "recommendations": [
                                "Periksa konektor DC jack adaptor dan kesehatan baterai laptop.",
                                "Pantau suhu prosesor dan GPU saat pengujian beban tinggi (Thermal Cut-off).",
                                "Periksa kestabilan motherboard dan IC Power controller."
                            ],
                            "summary": "Mati mendadak akibat kehilangan daya atau proteksi suhu darurat."
                        }
                        name_str = "Kernel-Power (Mati Mendadak / Daya Putus)"

                    events.append({
                        "source": "Event Log (ID 41 Kernel-Power)",
                        "event_id": 41,
                        "timestamp": time_str,
                        "bugcheck_code": bc_hex,
                        "bugcheck_code_int": bc_val,
                        "bugcheck_name": name_str,
                        "faulting_driver": "Sistem Daya / Thermal",
                        "details": message,
                        "analysis": analysis
                    })

        except Exception:
            log.warning("MinidumpDecoder.read_event_log_crashes gagal", exc_info=True)

        return events

    @classmethod
    def read_memory_diagnostics_results(cls, max_events: int = 5) -> Dict[str, Any]:
        """
        Membaca hasil Windows Memory Diagnostic (`mdsched.exe`) dari System Event Log
        provider `Microsoft-Windows-MemoryDiagnostics-Results`.

        Mengembalikan dict terstandar dengan kunci `status` (`passed`, `error_detected`,
        `not_run`, `unavailable`), `timestamp`, `event_id`, `summary`, dan `raw_message`.
        """
        result: Dict[str, Any] = {
            "status": "not_run",
            "timestamp": None,
            "event_id": None,
            "summary": (
                "Windows Memory Diagnostic (mdsched.exe) belum pernah dijalankan "
                "atau riwayatnya tidak tersedia."
            ),
            "raw_message": "",
        }

        ps_script = f"""
$events = Get-WinEvent -FilterHashtable @{{LogName='System'; ProviderName='{cls.MEMORY_DIAG_PROVIDER}'}} -MaxEvents {max_events} -ErrorAction SilentlyContinue
$list = @()
foreach ($e in $events) {{
    $list += [PSCustomObject]@{{
        TimeCreated = $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')
        Id = $e.Id
        ProviderName = $e.ProviderName
        Level = $e.Level
        LevelDisplayName = $e.LevelDisplayName
        Message = $e.Message
    }}
}}
$list | ConvertTo-Json -Compress
"""
        try:
            encoded_bytes = ps_script.encode("utf-16le")
            encoded_str = base64.b64encode(encoded_bytes).decode("ascii")

            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded_str],
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )

            stdout = proc.stdout.strip()
            if not stdout:
                if proc.returncode not in (0, None):
                    result["status"] = "unavailable"
                    result["summary"] = (
                        "Status Windows Memory Diagnostic tidak dapat dibaca dari Event Log "
                        "pada saat ini (butuh akses Event Log atau PowerShell)."
                    )
                return result

            import json
            raw_data = json.loads(stdout)
            raw_list = raw_data if isinstance(raw_data, list) else [raw_data]

            # Get-WinEvent mengembalikan entri terbaru lebih dahulu; lewati event data biner mentah (2001).
            fallback_classified: Optional[Dict[str, Any]] = None
            for item in raw_list:
                if not item:
                    continue
                classified = cls.classify_memory_diagnostics_result(item)
                if classified["event_id"] == 2001:
                    if fallback_classified is None:
                        fallback_classified = classified
                    continue
                return classified
            return fallback_classified or result
        except Exception:
            log.warning("MinidumpDecoder.read_memory_diagnostics_results gagal", exc_info=True)
            result["status"] = "unavailable"
            result["summary"] = (
                "Status Windows Memory Diagnostic tidak dapat dibaca dari Event Log "
                "pada saat ini (butuh akses Event Log atau PowerShell)."
            )
            return result

    @classmethod
    def classify_memory_diagnostics_result(cls, event: Dict[str, Any]) -> Dict[str, Any]:
        """Mengklasifikasikan satu entri Event Log `MemoryDiagnostics-Results` ke status terstandar."""
        try:
            event_id = int(event.get("Id") or event.get("event_id") or 0)
        except (TypeError, ValueError):
            event_id = 0

        timestamp = event.get("TimeCreated") or event.get("timestamp") or None
        message = str(event.get("Message") or event.get("raw_message") or "")
        level = event.get("Level")
        message_lower = message.lower()

        negative_markers = (
            "no errors", "no error", "without errors", "no problems",
            "tidak ada kesalahan", "tidak ditemukan kesalahan", "tidak ada masalah",
        )
        positive_markers = (
            "detected hardware problems", "hardware problems were detected",
            "hardware problems detected", "detected errors", "errors were detected",
            "error was detected", "mendeteksi kesalahan", "kesalahan perangkat keras",
            "masalah perangkat keras",
        )

        has_negative = any(marker in message_lower for marker in negative_markers)
        has_positive = any(marker in message_lower for marker in positive_markers)

        # Event ID resmi menentukan hasil; teks pesan (bisa terlokalisasi, mis. "tidak mendeteksi
        # kesalahan") dan Level (0 = LogAlways, bukan error) hanya dipakai untuk event yang tidak dikenal.
        if event_id in (1102, 1202):
            status = "error_detected"
        elif event_id in (1101, 1201):
            status = "passed"
        elif event_id in (1103, 1104):
            status = "unavailable"
        elif has_positive and not has_negative:
            status = "error_detected"
        elif isinstance(level, int) and level in (1, 2):
            status = "error_detected"
        elif has_negative:
            status = "passed"
        else:
            status = "unavailable"

        time_label = timestamp or "waktu tidak diketahui"
        if status == "passed":
            summary = f"Windows Memory Diagnostic terakhir LOLOS (tidak ada error) pada {time_label}."
        elif status == "error_detected":
            summary = (
                f"PERINGATAN: Windows Memory Diagnostic mendeteksi kerusakan hardware memori pada {time_label}. "
                "Isolasi lalu ganti keping RAM yang bermasalah."
            )
        elif event_id == 1103:
            summary = f"Windows Memory Diagnostic dibatalkan sebelum selesai pada {time_label}."
        elif event_id == 1104:
            summary = f"Windows Memory Diagnostic tidak dapat menyelesaikan pengujian pada {time_label}."
        else:
            summary = (
                "Entri Windows Memory Diagnostic ditemukan, tetapi hasilnya tidak dapat "
                "diklasifikasikan sebagai lolos atau error."
            )

        return {
            "status": status,
            "timestamp": timestamp,
            "event_id": event_id or None,
            "summary": summary,
            "raw_message": message,
        }

    @staticmethod
    def resolve_memory_diagnostic_path() -> str:
        """Mengembalikan path `mdsched.exe` bawaan Windows (fallback ke nama perintah)."""
        system_root = os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"
        candidate = os.path.join(system_root, "System32", "mdsched.exe")
        return candidate if os.path.exists(candidate) else "mdsched.exe"

    @classmethod
    def launch_memory_diagnostic(cls) -> Dict[str, Any]:
        """
        Meluncurkan Windows Memory Diagnostic (`mdsched.exe`) secara non-blocking
        agar UI tidak membeku menunggu dialog Windows.
        """
        if sys.platform != "win32":
            return {
                "status": "error",
                "message": "Windows Memory Diagnostic hanya tersedia pada sistem operasi Windows."
            }

        try:
            exe_path = cls.resolve_memory_diagnostic_path()
            if is_admin():
                subprocess.Popen([exe_path])
            else:
                # mdsched.exe ber-manifest requireAdministrator: CreateProcess dari proses non-admin
                # gagal dengan WinError 740, jadi minta elevasi lewat UAC.
                rc = run_elevated(exe_path)
                if rc < SHELLEXECUTE_SUCCESS_MIN:
                    if rc == SE_ERR_ACCESSDENIED:
                        return {
                            "status": "cancelled",
                            "message": "Izin Administrator (UAC) ditolak; Windows Memory Diagnostic tidak dijalankan.",
                        }
                    return {
                        "status": "error",
                        "message": f"Gagal meluncurkan mdsched.exe (kode ShellExecute {rc}).",
                    }
            return {
                "status": "launched",
                "message": (
                    "Windows Memory Diagnostic diluncurkan. Pilih jadwal restart pada dialog Windows, "
                    "lalu baca hasilnya di tab Crash Analyzer setelah masuk Windows kembali."
                )
            }
        except OSError as exc:
            log.warning("MinidumpDecoder.launch_memory_diagnostic gagal", exc_info=True)
            return {
                "status": "error",
                "message": f"Gagal meluncurkan mdsched.exe: {exc}"
            }

    @classmethod
    def get_all_crashes(cls, minidump_dir: Optional[str] = None, max_events: int = 15) -> List[Dict[str, Any]]:
        """
        Menggabungkan berkas minidump biner (.dmp) dan rekaman Event Log Windows
        ke dalam satu daftar riwayat kejadian terpadu yang diurutkan kronologis.
        """
        all_records: List[Dict[str, Any]] = []

        # 1. Ambil berkas .dmp
        dumps = cls.scan_minidump_directory(minidump_dir)
        for d in dumps:
            record = d.copy()
            record["record_type"] = "Minidump File (.dmp)"
            all_records.append(record)

        # 2. Ambil event log
        event_logs = cls.read_event_log_crashes(max_events)
        for ev in event_logs:
            record = ev.copy()
            record["record_type"] = f"Event Log ({ev.get('source', 'ID 1001/41')})"
            record["filename"] = f"Event_{ev.get('event_id')}_{ev.get('timestamp', '').replace(':', '').replace(' ', '_')}"
            all_records.append(record)

        # Urutkan berdasarkan timestamp descending
        all_records.sort(key=lambda x: str(x.get("timestamp", "")), reverse=True)
        return all_records


class CrashSimulator:
    """
    Simulator pemicu crash sistem instan (Crash Test) untuk memvalidasi
    kemampuan perekaman berkas dump Windows, serta pembuatan synthetic dump untuk pengujian unit QA.
    """

    @classmethod
    def is_supported(cls) -> bool:
        """Mengecek apakah sistem operasi mendukung pemanggilan native crash."""
        return sys.platform == "win32"

    @classmethod
    def trigger_instant_bsod(cls, dry_run: bool = False) -> Dict[str, Any]:
        """
        Memicu BugCheck sistem operasi Windows secara instan.
        Jika dry_run=True, memvalidasi hak akses tanpa merobohkan kernel OS (aman untuk test).
        Jika dry_run=False, langsung memanggil WinAPI NtRaiseHardError untuk simulasi BSOD instan!
        """
        if dry_run:
            return {
                "status": "success",
                "method": "dry_run",
                "message": "Simulasi Crash BSOD berhasil dieksekusi dalam mode verifikasi (dry-run)."
            }

        if not cls.is_supported():
            return {
                "status": "error",
                "method": "unsupported",
                "message": "Simulasi crash hanya didukung pada sistem operasi Windows."
            }

        try:
            # Panggilan Native WinAPI RtlAdjustPrivilege + NtRaiseHardError
            ntdll = ctypes.windll.ntdll
            prev_priv = ctypes.c_bool()

            # 19 = SeShutdownPrivilege
            ntdll.RtlAdjustPrivilege(
                ctypes.c_ulong(19),
                ctypes.c_bool(True),
                ctypes.c_bool(False),
                ctypes.byref(prev_priv)
            )

            # STATUS_SYSTEM_PROCESS_TERMINATED = 0xC000021A
            # ResponseOption = 6 (OptionShutdownSystem)
            resp = ctypes.c_uint()
            ntdll.NtRaiseHardError(
                ctypes.c_uint(0xC000021A),
                ctypes.c_uint(0),
                ctypes.c_uint(0),
                ctypes.c_void_p(0),
                ctypes.c_uint(6),
                ctypes.byref(resp)
            )

            return {
                "status": "executed",
                "method": "NtRaiseHardError",
                "message": "Perintah crash instan dikirim ke kernel Windows."
            }
        except Exception as e:
            # Fallback jika panggilan ntdll gagal
            log.warning("CrashSimulator.trigger_instant_bsod gagal", exc_info=True)
            try:
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", "Stop-Process -ProcessName svchost -Force"],
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                return {
                    "status": "executed",
                    "method": "powershell_kill",
                    "message": "Crash dipicu via terminasi proses sistem."
                }
            except Exception as e2:
                log.warning("CrashSimulator.trigger_instant_bsod gagal (2)", exc_info=True)
                return {
                    "status": "error",
                    "method": "failed",
                    "message": f"Gagal mengeksekusi crash test: {e} / {e2}"
                }

    @classmethod
    def create_synthetic_minidump(
        cls,
        output_path: str,
        bugcheck_code: int = 0x00000116,
        faulting_driver: str = "nvlddmkm.sys",
        timestamp: Optional[int] = None
    ) -> str:
        """
        Membuat berkas biner .dmp sintetis yang valid (MDMP) untuk pengujian unit QA,
        lengkap dengan header MDMP, ExceptionStream, dan ModuleListStream.
        """
        if timestamp is None:
            timestamp = int(time.time())

        # Header MDMP: 32 bytes
        # Signature (4s: b'MDMP'), Version (I: 0xa793), NumberOfStreams (I: 2),
        # StreamDirectoryRva (I: 32), CheckSum (I: 0), TimeDateStamp (I: timestamp), Flags (Q: 0)
        dir_rva = 32
        num_streams = 2
        hdr = struct.pack("<4sIIIIIQ", b"MDMP", 0xA793, num_streams, dir_rva, 0, timestamp, 0)

        # Direktori Stream: 2 streams x 12 bytes = 24 bytes
        # Offset data stream dimulai pada 32 + 24 = 56
        data_start_rva = 56

        # Stream 1: ExceptionStream (StreamType = 6)
        # Format ExceptionStream: 168 bytes
        # ThreadId(4), alignment(4), ExceptionCode(4), ExceptionFlags(4), ExceptionRecord(8),
        # ExceptionAddress(8), NumberParameters(4), unused(4), 15 x ExceptionInfo(8) = 120, ThreadContext desc(8)
        exc_body = struct.pack(
            "<IIIIQQII" + "Q" * 15 + "II",
            0x1000, 0,
            bugcheck_code, 0, 0, 0x7FFF0000, 4, 0,
            0xFFFF80000001, 0x0, 0x0, 0x0,
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
            0, 0
        )
        exc_size = len(exc_body)  # 168 bytes

        # Stream 2: ModuleListStream (StreamType = 4)
        # NumberOfModules (4 bytes)
        # 1 Module: 108 bytes
        # String data ditempatkan setelah ModuleList
        mod_list_rva = data_start_rva + exc_size
        str_rva = mod_list_rva + 4 + 108

        driver_encoded = faulting_driver.encode("utf-16le")
        str_len = len(driver_encoded)
        minidump_str = struct.pack("<I", str_len) + driver_encoded

        # MINIDUMP_MODULE: 108 bytes
        # BaseOfImage(8), SizeOfImage(4), CheckSum(4), TimeDateStamp(4), ModuleNameRva(4),
        # 13 x VersionInfo(4) = 52, 2 x LocDesc(8) = 16, Reserved0(8), Reserved1(8)
        mod_record = struct.pack(
            "<QIIII" + "I" * 13 + "IIIIQQ",
            0xFFFFF80010000000, 0x200000, 0, timestamp, str_rva,
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
            0, 0, 0, 0,
            0, 0
        )
        mod_stream_data = struct.pack("<I", 1) + mod_record
        mod_stream_size = len(mod_stream_data)

        # Susun 2 Directory Entry:
        # Entry 1: Type=6 (Exception), Size=exc_size, Rva=data_start_rva
        entry1 = struct.pack("<III", 6, exc_size, data_start_rva)
        # Entry 2: Type=4 (ModuleList), Size=mod_stream_size, Rva=mod_list_rva
        entry2 = struct.pack("<III", 4, mod_stream_size, mod_list_rva)

        # Gabungkan seluruh payload biner
        full_payload = hdr + entry1 + entry2 + exc_body + mod_stream_data + minidump_str

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(full_payload)

        return output_path


class CrashScanWorker(QThread):
    """Worker thread untuk memindai berkas minidump, Event Log, dan hasil Memory Diagnostic secara asinkron."""
    finished_signal = Signal(list, dict, dict)

    def __init__(self, minidump_dir: Optional[str] = None):
        super().__init__()
        self.minidump_dir = minidump_dir

    def run(self):
        records = MinidumpDecoder.get_all_crashes(self.minidump_dir)
        status = MinidumpDecoder.get_crash_control_status()
        memory_diag = MinidumpDecoder.read_memory_diagnostics_results()
        self.finished_signal.emit(records, status, memory_diag)


class CrashAnalyzerTab(QWidget):
    """
    Antarmuka Diagnostik Crash Dump & BSOD dengan Fluent Light UI:
    - Kartu Status Kesiapan Dump Windows (Registry, Paging file/Direktori, Tombol Aktifkan)
    - Tombol Aksi Diagnostik (Scan & Analisis Dump, Aktifkan Minidump, Simulasi BSOD)
    - Tabel Riwayat Kejadian Crash (Waktu, Tipe/Sumber, Kode BugCheck, Driver Penyebab, Hardware Suspect)
    - Kartu Detail Rekomendasi Solusi Teknisi Berbahasa Indonesia
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.crash_records: List[Dict[str, Any]] = []
        self.memory_diag_result: Dict[str, Any] = {
            "status": "not_run",
            "timestamp": None,
            "event_id": None,
            "summary": (
                "Windows Memory Diagnostic (mdsched.exe) belum pernah dijalankan "
                "atau riwayatnya belum diperiksa. Tekan 'Scan & Analisis Dump'."
            ),
            "raw_message": "",
        }
        self.scan_worker: Optional[CrashScanWorker] = None
        self.init_ui()
        self.refresh_dump_status()

    def init_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(12)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(14)

        self.admin_banner = AdminNeededBanner(
            "Berkas crash dump di folder Minidump Windows hanya dapat dibaca dengan hak Administrator; "
            "tanpa itu analisis BSOD tidak lengkap. Jalankan ulang sebagai Administrator."
        )
        self.admin_banner.setVisible(False)
        layout.addWidget(self.admin_banner)

        # -------------------------------------------------------------
        # 1. HEADER SECTION
        # -------------------------------------------------------------
        header_card = QFrame()
        header_card.setProperty("class", "Card")
        header_card.setStyleSheet(tq("""
            QFrame.Card {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
                padding: 14px 18px;
            }
        """))
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(12, 10, 12, 10)
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        self.lbl_main_title = QLabel("Windows Crash Dump & BSOD Analyzer")
        self.lbl_main_title.setStyleSheet(tq("font-size: 16px; font-weight: 800; color: $slate_900;"))
        self.lbl_sub_title = QLabel(
            "Diagnostik kernel crash dump offline, korelasi Windows Event Log (ID 1001 & 41), "
            "dan rekomendasi teknisi hardware/software."
        )
        self.lbl_sub_title.setStyleSheet(tq("font-size: 12px; color: $idle;"))
        title_col.addWidget(self.lbl_main_title)
        title_col.addWidget(self.lbl_sub_title)
        header_layout.addLayout(title_col, 1)

        layout.addWidget(header_card)

        # -------------------------------------------------------------
        # 2. STATUS KESIAPAN DUMP & QUICK ACTION BAR
        # -------------------------------------------------------------
        status_card = QFrame()
        status_card.setProperty("class", "Card")
        status_card.setStyleSheet(tq("""
            QFrame.Card {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
                padding: 12px 16px;
            }
        """))
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(14, 12, 14, 12)
        status_layout.setSpacing(10)

        # Baris Info Kesiapan (Indicator Pill + Path)
        info_row = QHBoxLayout()
        info_row.setSpacing(12)

        self.pill_status = QFrame()
        self.pill_status.setFixedSize(140, 48)
        self.pill_status.setStyleSheet(tq("""
            QFrame {
                background-color: $emerald_500;
                border-radius: 6px;
            }
        """))
        pill_layout = QVBoxLayout(self.pill_status)
        pill_layout.setContentsMargins(4, 4, 4, 4)
        pill_layout.setSpacing(1)
        pill_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_pill_title = QLabel("DUMP STATUS")
        self.lbl_pill_title.setStyleSheet(tq("color: $emerald_100; font-size: 9px; font-weight: 700; letter-spacing: 0.5px;"))
        self.lbl_pill_val = QLabel("SIAP")
        self.lbl_pill_val.setStyleSheet(tq("color: $surface; font-size: 13px; font-weight: 800;"))
        pill_layout.addWidget(self.lbl_pill_title, 0, Qt.AlignmentFlag.AlignCenter)
        pill_layout.addWidget(self.lbl_pill_val, 0, Qt.AlignmentFlag.AlignCenter)
        info_row.addWidget(self.pill_status)

        config_col = QVBoxLayout()
        config_col.setSpacing(3)
        self.lbl_status_desc = QLabel("Memeriksa status konfigurasi dump...")
        self.lbl_status_desc.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $slate_900;"))
        self.lbl_dir_info = QLabel("Direktori: C:\\Windows\\Minidump | Tipe: Small Memory Dump")
        self.lbl_dir_info.setStyleSheet(tq("font-size: 11px; color: $idle;"))
        config_col.addWidget(self.lbl_status_desc)
        config_col.addWidget(self.lbl_dir_info)
        info_row.addLayout(config_col, 1)

        status_layout.addLayout(info_row)

        # Status hasil Windows Memory Diagnostic terakhir (mdsched.exe)
        self.lbl_memory_diag = QLabel("Status Uji RAM: belum diperiksa.")
        self.lbl_memory_diag.setWordWrap(True)
        self.lbl_memory_diag.setStyleSheet(tq("font-size: 11px; font-weight: 600; color: $slate_600;"))
        status_layout.addWidget(self.lbl_memory_diag)

        # Baris Tombol Aksi
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.btn_scan = QPushButton("🔍 Scan && Analisis Dump")
        self.btn_scan.setProperty("class", "PrimaryBtn")
        self.btn_scan.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_scan.setStyleSheet(tq("""
            QPushButton {
                background-color: $primary;
                color: $surface;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: $primary_hover; }
            QPushButton:disabled { background-color: $slate_400; }
        """))
        self.btn_scan.clicked.connect(self.start_scan)
        btn_row.addWidget(self.btn_scan)

        self.btn_enable_dump = QPushButton("⚙️ Aktifkan Minidump")
        self.btn_enable_dump.setProperty("class", "SecondaryBtn")
        self.btn_enable_dump.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_enable_dump.setStyleSheet(tq("""
            QPushButton {
                background-color: $surface;
                color: $slate_900;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: $idle_bg; border-color: $slate_400; }
        """))
        self.btn_enable_dump.clicked.connect(self.on_enable_minidump_clicked)
        btn_row.addWidget(self.btn_enable_dump)

        self.btn_run_memory_diag = QPushButton("Uji RAM (mdsched.exe)")
        self.btn_run_memory_diag.setProperty("class", "SecondaryBtn")
        self.btn_run_memory_diag.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run_memory_diag.setToolTip(
            "Meluncurkan Windows Memory Diagnostic (mdsched.exe) yang berjalan sebelum Windows menyala."
        )
        self.btn_run_memory_diag.setStyleSheet(tq("""
            QPushButton {
                background-color: $surface;
                color: $slate_900;
                border: 1px solid $border_strong;
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: $idle_bg; border-color: $slate_400; }
        """))
        self.btn_run_memory_diag.clicked.connect(self.on_run_memory_diag_clicked)
        btn_row.addWidget(self.btn_run_memory_diag)

        btn_row.addStretch()

        self.btn_simulate_crash = QPushButton("💥 Simulasi BSOD (Crash Test)")
        # Aksi berisiko tetap berwarna bahaya, tetapi bukan aksi utama kartu (aksi utama: Scan & Analisis).
        self.btn_simulate_crash.setProperty("class", "SecondaryBtn")
        set_state(self.btn_simulate_crash, "danger")
        self.btn_simulate_crash.setCursor(Qt.CursorShape.PointingHandCursor)
        # Hanya tampil di edisi Teknisi untuk mencegah crash tidak disengaja di laptop pelanggan publik
        self.btn_simulate_crash.setVisible(EDITION.is_teknisi)
        self.btn_simulate_crash.clicked.connect(self.on_simulate_crash_clicked)
        btn_row.addWidget(self.btn_simulate_crash)

        status_layout.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 0)
        self.progress_bar.hide()
        status_layout.addWidget(self.progress_bar)

        layout.addWidget(status_card)

        # -------------------------------------------------------------
        # 3. SPLITTER AREA: TABEL RIWAYAT CRASH & KARTU REKOMENDASI SOLUSI
        # -------------------------------------------------------------
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)

        # Panel Atas: Tabel Riwayat Crash
        table_card = QFrame()
        table_card.setProperty("class", "Card")
        table_card.setStyleSheet(tq("""
            QFrame.Card {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
                padding: 12px;
            }
        """))
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(10, 8, 10, 8)
        table_layout.setSpacing(8)

        table_header_row = QHBoxLayout()
        self.lbl_table_title = QLabel("Riwayat Insiden Crash & Shutdown")
        self.lbl_table_title.setStyleSheet(tq("font-size: 13px; font-weight: 700; color: $slate_900;"))
        table_header_row.addWidget(self.lbl_table_title)

        self.lbl_records_count = QLabel("0 insiden terdeteksi")
        self.lbl_records_count.setStyleSheet(tq("font-size: 11px; font-weight: 600; color: $blue_600;"))
        table_header_row.addWidget(self.lbl_records_count)
        table_header_row.addStretch()

        table_layout.addLayout(table_header_row)

        self.table_crashes = QTableWidget()
        self.table_crashes.setColumnCount(5)
        self.table_crashes.setHorizontalHeaderLabels([
            "Waktu Kejadian", "Tipe / Sumber", "Kode BugCheck", "Modul Driver Pemicu", "Kecurigaan Hardware"
        ])
        self.table_crashes.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_crashes.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_crashes.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_crashes.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table_crashes.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table_crashes.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table_crashes.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table_crashes.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table_crashes.setMinimumHeight(220)
        self.table_crashes.setStyleSheet(tq("""
            QTableWidget {
                background-color: $surface;
                border: 1px solid $border;
                border-radius: 6px;
                gridline-color: $slate_100;
                font-size: 11px;
            }
            QTableWidget::item {
                padding: 6px 8px;
            }
            QTableWidget::item:selected {
                background-color: $info_bg;
                color: $blue_900;
            }
            QHeaderView::section {
                background-color: $idle_bg;
                color: $slate_600;
                font-weight: 700;
                border: none;
                border-bottom: 1px solid $border_strong;
                padding: 6px 8px;
            }
        """))
        self.table_crashes.itemSelectionChanged.connect(self.on_table_row_selected)
        table_layout.addWidget(self.table_crashes)

        splitter.addWidget(table_card)

        # Panel Bawah: Kartu Detail Rekomendasi Solusi Teknisi
        detail_card = QFrame()
        detail_card.setProperty("class", "Card")
        detail_card.setStyleSheet(tq("""
            QFrame.Card {
                background-color: $surface;
                border: 1px solid $border_strong;
                border-radius: 8px;
                padding: 14px;
            }
        """))
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(14, 12, 14, 12)
        detail_layout.setSpacing(10)

        detail_header_row = QHBoxLayout()
        self.lbl_detail_title = QLabel("Analisis & Rekomendasi Solusi Teknisi")
        self.lbl_detail_title.setStyleSheet(tq("font-size: 14px; font-weight: 700; color: $slate_900;"))
        detail_header_row.addWidget(self.lbl_detail_title)

        self.lbl_selected_code = QLabel("-")
        self.lbl_selected_code.setStyleSheet(tq("font-size: 12px; font-weight: 700; color: $danger;"))
        detail_header_row.addWidget(self.lbl_selected_code)
        detail_header_row.addStretch()

        detail_layout.addLayout(detail_header_row)

        self.txt_summary = QTextEdit()
        self.txt_summary.setReadOnly(True)
        self.txt_summary.setMinimumHeight(150)
        self.txt_summary.setStyleSheet(tq("""
            QTextEdit {
                background-color: $idle_bg;
                border: 1px solid $border;
                border-radius: 6px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 12px;
                color: $slate_900;
                padding: 8px;
            }
        """))
        self.txt_summary.setHtml(
            tq("<p style='color: $idle;'>Pilih salah satu baris crash pada tabel di atas "
            "atau tekan <b>'Scan & Analisis Dump'</b> untuk melihat diagnosa mendalam dan langkah perbaikan.</p>")
        )
        detail_layout.addWidget(self.txt_summary)

        splitter.addWidget(detail_card)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter)

        scroll.setWidget(content_widget)
        root_layout.addWidget(scroll)

    # -------------------------------------------------------------
    # LOGIKA & EVENT HANDLER
    # -------------------------------------------------------------
    def refresh_dump_status(self) -> None:
        """Memperbarui banner kesiapan konfigurasi Windows crash dump."""
        status = MinidumpDecoder.get_crash_control_status()
        self.admin_banner.setVisible(not is_admin() and bool(status.get("access_denied")))
        is_ready = status.get("is_ready", False)
        dump_type = status.get("dump_type_label", "Tidak Diketahui")
        minidump_dir = status.get("minidump_dir", r"C:\Windows\Minidump")

        if is_ready:
            self.pill_status.setStyleSheet(tq("QFrame { background-color: $emerald_500; border-radius: 6px; }"))
            self.lbl_pill_title.setStyleSheet(tq("color: $emerald_100; font-size: 9px; font-weight: 700;"))
            self.lbl_pill_val.setText("AKTIF / SIAP")
            self.lbl_status_desc.setText(f"Sistem Siap Merekam Crash ({dump_type})")
            self.lbl_dir_info.setText(f"Folder Dump: {minidump_dir} | Perekaman Event Log: Aktif")
        elif not status.get("dump_enabled", False):
            self.pill_status.setStyleSheet(tq("QFrame { background-color: $danger; border-radius: 6px; }"))
            self.lbl_pill_title.setStyleSheet(tq("color: $red_100; font-size: 9px; font-weight: 700;"))
            self.lbl_pill_val.setText("NONAKTIF")
            self.lbl_status_desc.setText("Perekaman Crash Dump Dinonaktifkan di Windows")
            self.lbl_dir_info.setText("Klik tombol 'Aktifkan Minidump' untuk mengaktifkan pencatatan BSOD otomatis.")
        else:
            self.pill_status.setStyleSheet(tq("QFrame { background-color: $warning; border-radius: 6px; }"))
            self.lbl_pill_title.setStyleSheet(tq("color: $amber_100; font-size: 9px; font-weight: 700;"))
            self.lbl_pill_val.setText("PERINGATAN")
            self.lbl_status_desc.setText(f"Folder Minidump Belum Ada ({minidump_dir})")
            self.lbl_dir_info.setText("Sistem belum pernah membuat berkas crash dump pertama.")

        self.update_memory_diag_display()

    def availability(self) -> Availability:
        """Dump yang tidak terbaca akun ini (tanpa Administrator) ditandai butuh admin; modul tetap berfungsi."""
        denied = not is_admin() and bool(MinidumpDecoder.get_crash_control_status().get("access_denied"))
        return Availability(needs_admin=denied, reason="Berkas dump butuh hak Administrator" if denied else "")

    def update_memory_diag_display(self, diag: Optional[Dict[str, Any]] = None) -> None:
        """Memperbarui label status hasil Windows Memory Diagnostic (mdsched.exe) terakhir."""
        if diag is not None:
            self.memory_diag_result = diag

        info = self.memory_diag_result or {}
        status = str(info.get("status") or "not_run")
        summary = str(info.get("summary") or "Status Windows Memory Diagnostic belum tersedia.")
        label = MinidumpDecoder.MEMORY_DIAG_STATUS_LABELS.get(status, "Tidak Diketahui")
        color = {
            "passed": "$emerald_600",
            "error_detected": "$danger",
            "not_run": "$slate_600",
            "unavailable": "$warning",
        }.get(status, "$slate_600")

        self.lbl_memory_diag.setText(f"Status Uji RAM Terakhir: {label} — {summary}")
        self.lbl_memory_diag.setStyleSheet(tq(f"font-size: 11px; font-weight: 700; color: {color};"))

    def start_scan(self) -> None:
        """Memulai proses pemindaian berkas minidump dan Event Log secara asinkron."""
        self.btn_scan.setEnabled(False)
        self.btn_scan.setText("Memindai...")
        self.progress_bar.show()

        self.scan_worker = CrashScanWorker()
        self.scan_worker.finished_signal.connect(self.on_scan_finished)
        self.scan_worker.start()

    def on_scan_finished(
        self,
        records: List[Dict[str, Any]],
        status: Dict[str, Any],
        memory_diag: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Dipanggil setelah worker selesai membaca dump, event log, dan hasil Memory Diagnostic."""
        self.btn_scan.setEnabled(True)
        self.btn_scan.setText("🔍 Scan && Analisis Dump")
        self.progress_bar.hide()

        self.crash_records = records
        self.refresh_dump_status()
        self.update_memory_diag_display(memory_diag)
        self.populate_table(records)

    def populate_table(self, records: List[Dict[str, Any]]) -> None:
        """Mengisi data ke dalam tabel riwayat crash."""
        self.crash_records = records
        self.table_crashes.setRowCount(0)
        self.lbl_records_count.setText(f"{len(records)} insiden terdeteksi")

        if not records:
            self.txt_summary.setHtml(
                tq("<div style='padding: 10px; color: $emerald_500; font-weight: 600;'>"
                "✅ Tidak ditemukan berkas crash dump (.dmp) maupun rekaman BSOD fatal di sistem ini.<br>"
                "<span style='color: $idle; font-weight: normal; font-size: 11px;'>"
                "Sistem berjalan stabil atau belum pernah mengalami crash kernel sejak pembersihan log terakhir.</span>"
                "</div>")
            )
            return

        self.table_crashes.setRowCount(len(records))
        for row, item in enumerate(records):
            time_str = str(item.get("timestamp", "-"))
            rec_type = str(item.get("record_type", item.get("source", "Dump")))
            code_str = str(item.get("bugcheck_code", "-"))
            name_str = str(item.get("bugcheck_name", ""))
            code_display = f"{code_str} ({name_str})" if name_str and name_str != "UNKNOWN" else code_str

            driver_str = str(item.get("faulting_driver", "-"))

            analysis = item.get("analysis", {})
            hw_suspect = analysis.get("hardware_suspect", "Sedang")

            item_time = QTableWidgetItem(time_str)
            item_type = QTableWidgetItem(rec_type)
            item_code = QTableWidgetItem(code_display)
            item_driver = QTableWidgetItem(driver_str)
            item_hw = QTableWidgetItem(hw_suspect)

            # Pewarnaan teks kecurigaan hardware
            if hw_suspect in ("Sangat Tinggi", "Tinggi"):
                item_hw.setForeground(QColor(tq("$danger")))  # Merah
                item_code.setForeground(QColor(tq("$danger_hover")))
            elif hw_suspect == "Sedang":
                item_hw.setForeground(QColor(tq("$warning")))  # Kuning / Oranye
            else:
                item_hw.setForeground(QColor(tq("$blue_600")))  # Biru (Software/Driver)

            self.table_crashes.setItem(row, 0, item_time)
            self.table_crashes.setItem(row, 1, item_type)
            self.table_crashes.setItem(row, 2, item_code)
            self.table_crashes.setItem(row, 3, item_driver)
            self.table_crashes.setItem(row, 4, item_hw)

        # Pilih baris pertama secara otomatis jika ada data
        if len(records) > 0:
            self.table_crashes.selectRow(0)

    def on_table_row_selected(self) -> None:
        """Menampilkan detail analisis dan rekomendasi ketika pengguna memilih baris crash."""
        selected_rows = self.table_crashes.selectionModel().selectedRows()
        if not selected_rows:
            return

        row_idx = selected_rows[0].row()
        if row_idx < 0 or row_idx >= len(self.crash_records):
            return

        record = self.crash_records[row_idx]
        analysis = record.get("analysis", {})
        if not analysis:
            # Fallback analisis langsung
            bc_code = record.get("bugcheck_code_int", record.get("bugcheck_code", 0))
            drv = record.get("faulting_driver", None)
            analysis = BugCheckDatabase.analyze_crash(bc_code, drv)

        bc_code_str = analysis.get("bugcheck_code", record.get("bugcheck_code", "-"))
        bc_name = analysis.get("bugcheck_name", record.get("bugcheck_name", "-"))
        category = analysis.get("category", "Umum")
        hw_suspect = analysis.get("hardware_suspect", "Sedang")
        faulting_drv = analysis.get("faulting_driver", record.get("faulting_driver", "Tidak Diketahui"))
        desc = analysis.get("description", "-")
        recommendations = analysis.get("recommendations", [])
        driver_info = analysis.get("driver_info", None)

        self.lbl_selected_code.setText(f"{bc_name} ({bc_code_str})")

        # Susun laporan HTML yang rapi
        html = tq(f"""
        <div style='font-family: Segoe UI, sans-serif; line-height: 1.5;'>
            <div style='margin-bottom: 8px;'>
                <b style='font-size: 13px; color: $slate_900;'>Ringkasan Analisis Kejadian:</b><br>
                <span style='color: $slate_700;'><b>Kategori Kerusakan:</b> {category} | <b>Kecurigaan Hardware:</b> <span style='color: {"$danger" if hw_suspect in ("Sangat Tinggi", "Tinggi") else "$blue_600"}; font-weight: bold;'>{hw_suspect}</span></span><br>
                <span style='color: $slate_700;'><b>Modul Driver Pemicu:</b> <code style='background: $border; padding: 2px 4px; border-radius: 3px;'>{faulting_drv}</code></span>
            </div>
        """)

        if driver_info:
            html += tq(f"""
            <div style='background-color: $info_bg; border-left: 3px solid $blue_600; padding: 8px 10px; margin-bottom: 8px; border-radius: 4px;'>
                <b style='color: $blue_800;'>Identitas Komponen Driver:</b><br>
                <span style='color: $blue_900;'>{driver_info.get("component", "-")} ({driver_info.get("vendor", "-")})</span><br>
                <span style='color: $slate_600; font-size: 11px;'>Saran Modul: {driver_info.get("advice", "-")}</span>
            </div>
            """)

        if analysis.get("ram_related"):
            diag = self.memory_diag_result or {}
            diag_status = str(diag.get("status") or "not_run")
            diag_summary = html_escape(str(diag.get("summary") or "Status Windows Memory Diagnostic belum tersedia."))
            if diag_status == "error_detected":
                bg, border, title_color = "$danger_bg", "$danger", "$danger"
            elif diag_status == "passed":
                bg, border, title_color = "$emerald_50", "$emerald_600", "$emerald_800"
            else:
                bg, border, title_color = "$warning_bg", "$warning", "$amber_800"
            html += tq(f"""
            <div style='background-color: {bg}; border-left: 3px solid {border}; padding: 8px 10px; margin-bottom: 8px; border-radius: 4px;'>
                <b style='color: {title_color};'>Konteks Uji RAM Fisik (Windows Memory Diagnostic):</b><br>
                <span style='color: $slate_700;'>{diag_summary}</span><br>
                <span style='color: $slate_600; font-size: 11px;'>Jalankan tombol "Uji RAM (mdsched.exe)" untuk menguji RAM di luar Windows, lalu pindai ulang setelah restart.</span>
            </div>
            """)

        html += tq(f"""
            <div style='margin-bottom: 8px;'>
                <b style='color: $slate_900;'>Penjelasan Masalah:</b><br>
                <span style='color: $slate_600;'>{desc}</span>
            </div>
            <div>
                <b style='color: $slate_900;'>Langkah Rekomendasi Solusi Teknisi:</b>
                <ol style='margin-top: 4px; margin-bottom: 4px; padding-left: 20px; color: $slate_700;'>
        """)

        for rec in recommendations:
            html += f"<li style='margin-bottom: 3px;'>{rec}</li>"

        html += """
                </ol>
            </div>
        </div>
        """
        self.txt_summary.setHtml(html)

    def on_enable_minidump_clicked(self) -> None:
        """Mengaktifkan konfigurasi registry Small Memory Dump."""
        success = MinidumpDecoder.enable_minidump()
        if success:
            QMessageBox.information(
                self,
                "Konfigurasi Berhasil",
                "Konfigurasi Small Memory Dump (Minidump) berhasil diaktifkan pada Registry Windows.\n"
                "Direktori C:\\Windows\\Minidump siap merekam kejadian crash selanjutnya."
            )
        else:
            QMessageBox.warning(
                self,
                "Gagal Mengubah Pengaturan",
                "Tidak dapat mengubah setelan registry CrashControl.\n"
                "Pastikan FixNow dijalankan dengan hak akses Administrator (Run as Administrator)."
            )
        self.refresh_dump_status()

    def on_run_memory_diag_clicked(self) -> None:
        """Meluncurkan Windows Memory Diagnostic (mdsched.exe) setelah konfirmasi teknisi."""
        reply = QMessageBox.warning(
            self,
            "Konfirmasi Uji RAM (mdsched.exe)",
            "Windows Memory Diagnostic (mdsched.exe) akan dijalankan.\n\n"
            "Pengujian RAM berjalan di luar Windows (pre-boot) setelah restart, sehingga semua "
            "pekerjaan yang belum disimpan akan hilang bila memilih restart sekarang.\n\n"
            "Pada dialog Windows, pilih 'Restart now and check for problems' atau "
            "'Check for problems the next time I start my computer'. Hasilnya dapat dibaca kembali "
            "di tab Crash Analyzer setelah masuk Windows.\n\n"
            "Lanjutkan meluncurkan Windows Memory Diagnostic?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        result = MinidumpDecoder.launch_memory_diagnostic()
        if result.get("status") == "error":
            QMessageBox.critical(
                self,
                "Uji RAM Gagal Diluncurkan",
                f"{result.get('message', 'Gagal meluncurkan mdsched.exe.')}\n"
                "Jalankan FixNow sebagai Administrator atau buka mdsched.exe secara manual."
            )

    def on_simulate_crash_clicked(self) -> None:
        """
        Memicu simulasi BSOD setelah konfirmasi pengguna.
        Hanya untuk edisi Teknisi dengan dialog konfirmasi agar tidak mematikan laptop tanpa sengaja.
        """
        reply = QMessageBox.warning(
            self,
            "Konfirmasi Simulasi BSOD",
            "PERINGATAN SISTEM KRITIS:\n\n"
            "Tindakan ini akan memicu Blue Screen of Death (BSOD) seketika untuk menguji perekaman crash dump Windows.\n\n"
            "Semua dokumen dan pekerjaan yang belum disimpan AKAN HILANG dan laptop akan langsung restart.\n\n"
            "Apakah Anda yakin ingin memicu crash sekarang?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # Eksekusi pemanggilan CrashSimulator setelah konfirmasi teknisi
        res = CrashSimulator.trigger_instant_bsod(dry_run=False)
        # Jika berhasil dieksekusi di Windows riil, sistem biasanya langsung crash seketika.
        # Namun jika gagal karena izin atau sistem non-Windows, tampilkan peringatan status
        if res.get("status") == "error":
            QMessageBox.critical(
                self,
                "Simulasi Crash Gagal",
                f"Eksekusi simulasi crash gagal:\n{res.get('message', 'Akses ditolak.')}\n"
                "Jalankan aplikasi sebagai Administrator."
            )

