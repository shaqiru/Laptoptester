"""Pembaca status perangkat Device Manager.

Logika murni tanpa Qt: tabel arti kode ConfigManager dan klasifikasi status. Hasilnya dipakai deteksi kamera di
laporan PDF dan status Bluetooth di tab Jaringan. `read_pnp_devices()` satu-satunya fungsi yang menyentuh WMI;
data yang dikembalikan berupa dict biasa agar dapat disimpan di snapshot SensorHub dan diuji tanpa hardware.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Iterable, List, Optional

log = logging.getLogger("fixnow.sensors")

# Arti kode error ConfigManager (Device Manager "Code N") dalam bahasa Indonesia.
CODE_MEANINGS = {
    1: "Perangkat tidak dikonfigurasi dengan benar",
    3: "Driver rusak atau memori sistem tidak cukup",
    10: "Perangkat tidak dapat dimulai",
    12: "Sumber daya tidak cukup (konflik dengan perangkat lain)",
    14: "Perlu restart komputer",
    16: "Windows tidak dapat mengenali semua sumber daya perangkat",
    18: "Driver perlu dipasang ulang",
    19: "Informasi konfigurasi di registri rusak",
    21: "Windows sedang melepas perangkat",
    22: "Dinonaktifkan",
    24: "Perangkat tidak hadir atau driver tidak lengkap",
    28: "Driver belum terpasang",
    29: "Dinonaktifkan oleh BIOS/firmware",
    31: "Perangkat tidak bekerja dengan benar (driver gagal dimuat)",
    32: "Layanan driver dinonaktifkan",
    33: "Windows tidak dapat menentukan sumber daya yang dibutuhkan",
    34: "Windows tidak dapat menentukan pengaturan perangkat",
    35: "Firmware (BIOS) tidak memuat informasi perangkat ini",
    36: "Permintaan interupsi (IRQ) gagal",
    37: "Driver gagal diinisialisasi",
    38: "Driver masih dimuat dari sesi sebelumnya",
    39: "Driver rusak atau hilang",
    40: "Informasi layanan driver di registri hilang",
    41: "Driver dimuat tetapi perangkat tidak ditemukan",
    42: "Perangkat ganda terdeteksi",
    43: "Perangkat melaporkan masalah dan dihentikan Windows",
    44: "Perangkat dihentikan oleh aplikasi atau layanan",
    45: "Perangkat tidak tersambung",
    46: "Windows sedang dimatikan",
    47: "Perangkat siap dilepas (dilepas dengan aman)",
    48: "Driver diblokir karena masalah kompatibilitas",
    49: "Registri sistem melebihi batas ukuran",
    50: "Properti perangkat tidak dapat diterapkan",
    51: "Perangkat menunggu perangkat lain dimulai",
    52: "Tanda tangan digital driver tidak terverifikasi",
    53: "Perangkat dicadangkan oleh debugger kernel",
    54: "Perangkat gagal dan sedang direset",
}
UNKNOWN_CODE = "Kode tidak dikenal"

DISABLED_CODES = frozenset({22, 29})
NO_DRIVER_CODES = frozenset({28})

# Status per perangkat
OK = "ok"
ERROR = "error"
DISABLED = "disabled"
NO_DRIVER = "no_driver"


def code_meaning(code: int) -> str:
    return CODE_MEANINGS.get(int(code), UNKNOWN_CODE)


def classify(code: Optional[int]) -> str:
    """Status satu perangkat dari kode ConfigManager. Tidak adanya layanan driver bukan tanda tanpa driver."""
    code = int(code or 0)
    if code == 0:
        return OK
    if code in DISABLED_CODES:
        return DISABLED
    if code in NO_DRIVER_CODES:
        return NO_DRIVER
    return ERROR


@dataclass(frozen=True)
class Device:
    name: str
    pnp_class: str
    code: int
    device_id: str = ""
    hardware_ids: tuple = ()

    @property
    def status(self) -> str:
        return classify(self.code)

    @property
    def meaning(self) -> str:
        return code_meaning(self.code)

    @classmethod
    def from_dict(cls, d: dict) -> "Device":
        return cls(
            name=str(d.get("name") or "Perangkat tanpa nama"),
            pnp_class=str(d.get("pnp_class") or ""),
            code=int(d.get("code") or 0),
            device_id=str(d.get("device_id") or ""),
            hardware_ids=tuple(d.get("hardware_ids") or ()),
        )

    def to_dict(self) -> dict:
        return {"name": self.name, "pnp_class": self.pnp_class, "code": self.code,
                "device_id": self.device_id, "hardware_ids": list(self.hardware_ids)}


@dataclass
class DeviceReport:
    devices: List[Device] = field(default_factory=list)

    @classmethod
    def from_dicts(cls, rows: Iterable[dict]) -> "DeviceReport":
        return cls([Device.from_dict(r) for r in rows or ()])

    @property
    def total(self) -> int:
        return len(self.devices)

    def with_status(self, status: str) -> List[Device]:
        return sorted((d for d in self.devices if d.status == status), key=lambda d: (d.pnp_class, d.name))

    @property
    def errors(self) -> List[Device]:
        return self.with_status(ERROR)

    @property
    def disabled(self) -> List[Device]:
        return self.with_status(DISABLED)

    @property
    def no_driver(self) -> List[Device]:
        return self.with_status(NO_DRIVER)

    @property
    def problems(self) -> List[Device]:
        """Semua perangkat berkode selain 0, error dan tanpa driver lebih dulu."""
        return self.errors + self.no_driver + self.disabled

    @property
    def all_ok(self) -> bool:
        return not self.problems


PNP_FIELDS = ("Name", "PNPClass", "ConfigManagerErrorCode", "PNPDeviceID", "HardwareID")
_PNP_WQL = f"SELECT {', '.join(PNP_FIELDS)} FROM Win32_PnPEntity"
# WBEM_FLAG_RETURN_IMMEDIATELY | WBEM_FLAG_FORWARD_ONLY: hasil mengalir per item (sekitar 1,4 detik untuk 218
# perangkat pada laptop uji, item pertama 0,15 detik), sehingga pembatalan dapat diperiksa di antara item.
_SEMISYNC_FLAGS = 0x10 | 0x20


class ScanCancelled(Exception):
    """Pemindaian perangkat dibatalkan (aplikasi keluar)."""


def _device_from_values(name, pnp_class, code, device_id, hardware_ids) -> dict:
    return Device(
        name=str(name or "Perangkat tanpa nama"),
        pnp_class=str(pnp_class or ""),
        code=int(code or 0),
        device_id=str(device_id or ""),
        hardware_ids=tuple(str(h) for h in (hardware_ids or ()))[:3],
    ).to_dict()


def read_pnp_devices(connection=None, cancel=None) -> List[dict]:
    """Semua perangkat Win32_PnPEntity dalam satu kueri, sebagai dict biasa. Melempar bila WMI gagal.

    `connection` untuk uji; bila None dipakai koneksi WMI thread pemanggil (wmi_pool). `cancel`
    (threading.Event, opsional) diperiksa di antara item dan melempar `ScanCancelled`.
    """
    if connection is None:
        from fixnow.sensors import wmi_pool

        connection = wmi_pool.connection()

    def _check():
        if cancel is not None and cancel.is_set():
            raise ScanCancelled()

    out = []
    namespace = getattr(connection, "_namespace", None)
    if namespace is not None:
        # Koneksi wmi.WMI asli: kueri semi-sinkron lewat objek COM SWbemServices.
        for obj in namespace.ExecQuery(_PNP_WQL, "WQL", _SEMISYNC_FLAGS):
            _check()
            props = obj.Properties_
            out.append(_device_from_values(*(props(f).Value for f in PNP_FIELDS)))
        return out

    # Koneksi tiruan (uji, tools/parity_probe.py) atau pembungkus lain tanpa objek COM.
    for r in connection.Win32_PnPEntity(list(PNP_FIELDS)):
        _check()
        out.append(_device_from_values(*(getattr(r, f, None) for f in PNP_FIELDS)))
    return out
