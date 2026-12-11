"""fixnow.core.devices: klasifikasi kode Device Manager dan ringkasan per kelas (spec device-driver-health)."""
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


def test_class_summaries():
    rep = dv.DeviceReport.from_dicts([
        _dev("Speaker", "MEDIA", 0),
        _dev("Mic array", "MEDIA", 10),
        _dev("BT", "Bluetooth", 22),
        _dev("Wi-Fi", "Net", 0),
    ])
    by = {s.label: s for s in rep.class_summaries()}
    assert [s.label for s in rep.class_summaries()] == [label for label, _ in dv.SUMMARY_CLASSES]

    audio = by["Audio"]
    assert (audio.status, audio.state) == (dv.CLASS_PROBLEM, "danger")
    assert audio.detail == "1 dari 2 perangkat bermasalah"

    bt = by["Bluetooth"]
    assert (bt.status, bt.state) == (dv.CLASS_PROBLEM, "warning")
    assert bt.detail == "1 dinonaktifkan"

    assert (by["Jaringan"].status, by["Jaringan"].state) == (dv.CLASS_NORMAL, "success")

    cam = by["Kamera"]
    assert (cam.status, cam.state, cam.detail) == (dv.CLASS_MISSING, "idle", dv.CLASS_MISSING)


def test_summary_class_of():
    assert dv.summary_class_of("Bluetooth") == "Bluetooth"
    assert dv.summary_class_of("SDHost") == "Penyimpanan"
    assert dv.summary_class_of("Processor") is None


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


def test_report_row_not_tested_when_not_scanned():
    row = dv.report_row(None)
    assert row["component"] == "Driver & Perangkat"
    assert "Belum diuji" in row["description"] and "tag-success" not in row["description"]


def test_report_row_all_ok():
    row = dv.report_row(dv.DeviceReport.from_dicts([_dev("Wi-Fi", "Net"), _dev("Cam", "Camera")]))
    assert "tag-success" in row["description"] and "2 perangkat diperiksa" in row["description"]


def test_report_row_lists_at_most_five_problems_and_escapes_names():
    rows = [_dev(f"Dev{i}", "USB", 10) for i in range(6)] + [_dev("<script>", "MEDIA", 43)]
    desc = dv.report_row(dv.DeviceReport.from_dicts(rows))["description"]
    assert "tag-danger" in desc and "7 Perangkat Bermasalah" in desc
    assert desc.count("(Code ") == 5
    assert "dan 2 perangkat lain" in desc
    assert "<script>" not in desc


def test_report_row_only_disabled_is_a_warning():
    desc = dv.report_row(dv.DeviceReport.from_dicts([_dev("BT", "Bluetooth", 22)]))["description"]
    assert "tag-warning" in desc and "tag-danger" not in desc and "1 Perangkat Dinonaktifkan" in desc


def test_device_report_item_prefers_the_tab_result_over_hub_data():
    import report_generator as rg

    tab_report = dv.DeviceReport.from_dicts([_dev("Audio", "MEDIA", 10)])
    mw = SimpleNamespace(tab_driver=SimpleNamespace(device_report=tab_report))
    assert "tag-danger" in rg.device_report_item(mw, {"devices": [_dev("Wi-Fi", "Net")]})["description"]

    no_tab = SimpleNamespace()
    assert "tag-success" in rg.device_report_item(no_tab, {"devices": [_dev("Wi-Fi", "Net")]})["description"]
    assert "Belum diuji" in rg.device_report_item(no_tab, rg.default_pnp_health())["description"]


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
