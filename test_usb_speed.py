"""Klasifikasi kecepatan USB (design D6) dengan nilai IOCTL tiruan, plus jalan keluar saat gagal."""
import pytest

from fixnow.core import usb_speed as us


@pytest.mark.parametrize("speed, flags, text, warns", [
    (us.SPEED_LOW, None, "USB 1.1 (Low Speed)", False),
    (us.SPEED_FULL, None, "USB 1.1", False),
    (us.SPEED_HIGH, None, "USB 2.0", False),
    (us.SPEED_HIGH, 0, "USB 2.0", False),
    (us.SPEED_SUPER, None, "USB 3.x", False),
    (us.SPEED_HIGH, us.FLAG_OPERATING_SUPERSPEED | us.FLAG_SUPERSPEED_CAPABLE, "USB 3.x", False),
    (us.SPEED_SUPER, us.FLAG_OPERATING_SUPERSPEED_PLUS | us.FLAG_OPERATING_SUPERSPEED, "USB 3.x (SuperSpeed+)", False),
    # Flashdisk USB 3 di port USB 2: mampu SuperSpeed tetapi berjalan High Speed
    (us.SPEED_HIGH, us.FLAG_SUPERSPEED_CAPABLE, "USB 2.0", True),
])
def test_classify(speed, flags, text, warns):
    result = us.classify(speed, flags)
    assert result.text == text and result.readable
    assert bool(result.warning) is warns
    if warns:
        assert "USB 2.0" in result.warning


@pytest.mark.parametrize("speed, flags", [(None, None), (9, None), (None, 0)])
def test_unknown_speed_is_unreadable_not_an_error(speed, flags):
    result = us.classify(speed, flags)
    assert result.text == us.UNREADABLE and not result.readable and result.warning == ""


def test_missing_device_is_unreadable():
    assert us.read_usb_speed("USB\\VID_FFFF&PID_FFFF\\TIDAK_ADA").text == us.UNREADABLE


def test_hub_query_failure_is_unreadable(monkeypatch):
    monkeypatch.setattr(us, "_locate", lambda iid: 1)
    monkeypatch.setattr(us, "_parent", lambda d: 2)
    monkeypatch.setattr(us, "_instance_id", lambda d: "USB\\ROOT_HUB30\\X")
    monkeypatch.setattr(us, "_hub_interface_path", lambda iid: "\\\\?\\hub")
    monkeypatch.setattr(us, "_address", lambda d: 3)
    monkeypatch.setattr(us, "_query_hub", lambda path, port: (None, None))
    assert us.read_usb_speed("USB\\VID_1&PID_2\\SN").text == us.UNREADABLE
    monkeypatch.setattr(us, "_query_hub", lambda path, port: (us.SPEED_HIGH, us.FLAG_SUPERSPEED_CAPABLE))
    assert us.read_usb_speed("USB\\VID_1&PID_2\\SN").warning


def test_composite_interface_climbs_to_the_hub(monkeypatch):
    # MI_00 (3) -> perangkat komposit (2) -> hub (1)
    parents = {3: 2, 2: 1}
    monkeypatch.setattr(us, "_locate", lambda iid: 3)
    monkeypatch.setattr(us, "_parent", lambda d: parents.get(d))
    monkeypatch.setattr(us, "_instance_id", lambda d: {2: "USB\\VID_1&PID_2\\SN", 1: "USB\\ROOT_HUB30\\X"}[d])
    monkeypatch.setattr(us, "_hub_interface_path", lambda iid: "\\\\?\\hub" if "ROOT_HUB" in iid else None)
    seen = []
    monkeypatch.setattr(us, "_address", lambda d: seen.append(d) or 4)
    monkeypatch.setattr(us, "_query_hub", lambda path, port: (us.SPEED_SUPER, None))
    assert us.read_usb_speed("USB\\VID_1&PID_2&MI_00\\X").text == "USB 3.x"
    assert seen == [2]  # nomor port dibaca dari perangkat komposit, bukan dari antarmukanya
