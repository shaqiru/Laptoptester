"""fixnow.core.devices: klasifikasi kode Device Manager dan pembaca Win32_PnPEntity."""
from types import SimpleNamespace

from fixnow.core import devices as dv


def _dev(name, cls, code=0, hw=()):
    return {"name": name, "pnp_class": cls, "code": code, "device_id": f"ID\\{name}", "hardware_ids": list(hw)}


def test_classify_codes():
    assert dv.classify(0) == dv.OK
    assert dv.classify(None) == dv.OK
    assert dv.classify(22) == dv.DISABLED
    assert dv.classify(29) == dv.DISABLED
    assert dv.classify(28) == dv.NO_DRIVER
    assert dv.classify(43) == dv.ERROR
    assert dv.classify(999) == dv.ERROR


def test_code_meanings():
    assert dv.code_meaning(28) == "Driver belum terpasang"
    assert dv.code_meaning(22) == "Dinonaktifkan"
    assert dv.code_meaning(999) == "Kode tidak dikenal"


def test_report_separates_errors_disabled_and_missing_drivers():
    rep = dv.DeviceReport.from_dicts([
        _dev("Realtek Audio", "MEDIA", 10),
        _dev("Intel Bluetooth", "Bluetooth", 22),
        _dev("Unknown device", "", 28, hw=["ACPI\\VEN_ABC&DEV_0001"]),
        _dev("Webcam", "Camera", 0),
    ])
    assert [d.name for d in rep.errors] == ["Realtek Audio"]
    assert [d.name for d in rep.disabled] == ["Intel Bluetooth"]
    assert [d.name for d in rep.no_driver] == ["Unknown device"]
    assert rep.no_driver[0].hardware_ids == ("ACPI\\VEN_ABC&DEV_0001",)
    # error dan tanpa driver lebih dulu, nonaktif terakhir
    assert [d.name for d in rep.problems] == ["Realtek Audio", "Unknown device", "Intel Bluetooth"]
    assert not rep.all_ok


def test_all_ok_when_every_code_is_zero_even_without_service():
    rep = dv.DeviceReport.from_dicts([_dev("System Firmware", "Firmware"), _dev("ACPI Fan", "System")])
    assert rep.all_ok and rep.total == 2


def test_read_pnp_devices_uses_one_query_and_returns_plain_dicts():
    calls = []

    class Conn:
        def Win32_PnPEntity(self, fields=()):
            calls.append(tuple(fields))
            return [
                SimpleNamespace(Name="Kamera", PNPClass="Camera", ConfigManagerErrorCode=45,
                                PNPDeviceID="USB\\VID_1", HardwareID=("USB\\VID_1&PID_2", "USB\\VID_1", "x", "y")),
                SimpleNamespace(Name=None, PNPClass=None, ConfigManagerErrorCode=None, PNPDeviceID=None, HardwareID=None),
            ]

    rows = dv.read_pnp_devices(Conn())
    assert calls == [dv.PNP_FIELDS]
    assert rows[0] == {"name": "Kamera", "pnp_class": "Camera", "code": 45, "device_id": "USB\\VID_1",
                       "hardware_ids": ["USB\\VID_1&PID_2", "USB\\VID_1", "x"]}
    assert rows[1]["name"] == "Perangkat tanpa nama" and rows[1]["code"] == 0


def test_read_pnp_devices_stops_when_cancelled():
    import threading

    import pytest

    cancel = threading.Event()
    seen = []

    class Conn:
        def Win32_PnPEntity(self, fields=()):
            for i in range(100):
                seen.append(i)
                if i == 2:
                    cancel.set()
                yield SimpleNamespace(Name=f"D{i}", PNPClass="USB", ConfigManagerErrorCode=0,
                                      PNPDeviceID=str(i), HardwareID=())

    with pytest.raises(dv.ScanCancelled):
        dv.read_pnp_devices(Conn(), cancel=cancel)
    assert len(seen) == 3
