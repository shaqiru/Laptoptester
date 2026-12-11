"""Logika sesi Uji Port (spec port-testing) dan baris PDF "Port & Konektor"."""
import pytest

from fixnow.core import port_session as ps


def _usb(dev_id="USB\\VID_1&PID_2\\SN1", name="SanDisk Ultra", detail="USB 3.x", warning=""):
    return ps.Arrival(ps.ARRIVAL_USB, dev_id, name, detail, warning)


def _session():
    s = ps.PortSession()
    s.start()
    return s


def test_new_session_has_default_port_types_all_untested():
    s = ps.PortSession()
    assert {p.kind for p in s.ports} == {ps.USB, ps.VIDEO, ps.AUDIO, ps.CARD}
    assert all(p.status == ps.NOT_TESTED for p in s.ports)
    assert s.summary().state == "idle"


def test_usb_arrival_passes_the_active_usb_port_with_name_and_speed():
    s = _session()
    s.begin(0, now=0)
    assert s.on_arrival(_usb()) == 0
    p = s.ports[0]
    assert p.status == ps.PASS and p.describe() == "SanDisk Ultra, USB 3.x" and p.state == "success"
    assert s.active is None


def test_usb3_device_at_usb2_speed_passes_with_warning():
    s = _session()
    s.begin(1, now=0)
    s.on_arrival(_usb(detail="USB 2.0", warning="Port berjalan di kecepatan USB 2.0"))
    assert s.ports[1].status == ps.PASS and s.ports[1].state == "warning"
    assert "USB 2.0" in ps.report_row(s)["description"]


def test_arrival_without_active_port_or_session_is_ignored():
    s = ps.PortSession()
    assert s.on_arrival(_usb()) is None
    s.start()
    assert s.on_arrival(_usb()) is None
    assert all(p.status == ps.NOT_TESTED for p in s.ports)


def test_device_present_before_session_is_not_evidence_until_replugged():
    s = ps.PortSession()
    s.start(baseline_ids=["USB\\OLD"])
    s.begin(0, now=0)
    assert s.on_arrival(_usb(dev_id="USB\\OLD")) is None
    s.on_removal("USB\\OLD")
    assert s.on_arrival(_usb(dev_id="USB\\OLD")) == 0


def test_flashdisk_volume_arrival_does_not_pass_the_card_reader_while_testing_usb():
    s = _session()
    card = next(i for i, p in enumerate(s.ports) if p.kind == ps.CARD)
    s.begin(0, now=0)
    assert s.on_arrival(ps.Arrival(ps.ARRIVAL_VOLUME, "vol", "E:", "29,7 GB")) is None
    assert s.on_arrival(_usb()) == 0
    assert s.ports[card].status == ps.NOT_TESTED


def test_card_reader_passes_on_volume_not_on_usb_arrival():
    s = _session()
    card = next(i for i, p in enumerate(s.ports) if p.kind == ps.CARD)
    s.begin(card, now=0)
    assert s.on_arrival(_usb()) is None
    assert s.on_arrival(ps.Arrival(ps.ARRIVAL_VOLUME, "vol", "Kartu SD (E:)", "29,7 GB")) == card
    assert s.ports[card].detail == "29,7 GB"


def test_monitor_and_audio_arrivals_match_their_ports():
    s = _session()
    video = next(i for i, p in enumerate(s.ports) if p.kind == ps.VIDEO)
    audio = next(i for i, p in enumerate(s.ports) if p.kind == ps.AUDIO)
    s.begin(video, now=0)
    assert s.on_arrival(ps.Arrival(ps.ARRIVAL_MONITOR, "mon", "DELL P2419H", "1920x1080")) == video
    s.begin(audio, now=0)
    assert s.on_arrival(ps.Arrival(ps.ARRIVAL_AUDIO, "wave:3", "Headphones")) == audio


def test_failed_port_stays_failed_until_retested_and_passes():
    s = _session()
    s.begin(0, now=0)
    s.mark(0, ps.FAIL)
    assert s.ports[0].status == ps.FAIL and s.active is None
    s.begin(0, now=5)
    assert s.ports[0].status == ps.FAIL  # menguji ulang belum mengubah status
    s.on_arrival(_usb())
    assert s.ports[0].status == ps.PASS


def test_skipped_card_reader_is_not_counted_as_failure():
    s = _session()
    for i in range(len(s.ports)):
        s.mark(i, ps.PASS if s.ports[i].kind != ps.CARD else ps.SKIP)
    summary = s.summary()
    assert summary.state == "success" and summary.failed == [] and summary.counts[ps.SKIP] == 1


def test_hint_after_20_seconds_without_device():
    s = _session()
    s.begin(0, now=100)
    assert not s.needs_hint(119.9)
    assert s.needs_hint(120)
    s.on_arrival(_usb())
    assert not s.needs_hint(200)


def test_summary_with_five_passed_and_one_failed_names_the_failed_port():
    s = _session()
    s.add_port("USB kanan", ps.USB)
    for i in range(5):
        s.mark(i, ps.PASS)
    s.mark(5, ps.FAIL)
    summary = s.summary()
    assert summary.state == "danger" and summary.failed == ["USB kanan"] and "USB kanan" in summary.text


def test_stop_keeps_results():
    s = _session()
    s.begin(0, now=0)
    s.on_arrival(_usb())
    s.begin(1, now=1)
    s.stop()
    assert not s.running and s.active is None and s.ports[0].status == ps.PASS


def test_ports_can_be_added_and_renamed():
    s = ps.PortSession()
    i = s.add_port("  ", ps.USB)
    assert s.ports[i].label == "USB"
    s.rename(i, "USB kiri 1")
    s.rename(i, "   ")
    assert s.ports[i].label == "USB kiri 1"
    with pytest.raises(ValueError):
        s.add_port("x", "thunderbolt")
    with pytest.raises(ValueError):
        s.mark(0, "Rusak")


def test_begin_requires_running_session():
    with pytest.raises(RuntimeError):
        ps.PortSession().begin(0, now=0)


def test_report_row_states():
    assert "Belum diuji" in ps.report_row(None)["description"]
    untouched = ps.report_row(ps.PortSession())["description"]
    assert "Belum diuji" in untouched and "tag-success" not in untouched

    s = _session()
    s.mark(0, ps.PASS)
    s.mark(2, ps.FAIL)
    desc = ps.report_row(s)["description"]
    assert "tag-danger" in desc and "Gagal: Video keluar (HDMI)" in desc

    s2 = _session()
    for i in range(len(s2.ports)):
        s2.mark(i, ps.PASS)
    assert "tag-success" in ps.report_row(s2)["description"]

    s3 = _session()
    s3.rename(0, "<b>USB</b>")
    s3.mark(0, ps.FAIL)
    assert "<b>USB</b>" not in ps.report_row(s3)["description"]


def test_report_generator_reads_the_tab_session():
    from types import SimpleNamespace

    import report_generator as rg

    assert "Belum diuji" in rg.port_report_item(SimpleNamespace())["description"]
    s = _session()
    s.mark(0, ps.FAIL)
    desc = rg.port_report_item(SimpleNamespace(tab_ports=SimpleNamespace(port_session=s)))["description"]
    assert "tag-danger" in desc and "Gagal: USB 1" in desc
