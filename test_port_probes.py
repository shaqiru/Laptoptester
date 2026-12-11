"""Pendeteksi monitor, card reader, dan jack audio (design D7) dengan layar, volume, dan enumerator tiruan."""
from types import SimpleNamespace

from fixnow.core import port_probes as pp
from fixnow.core import port_session as ps


def _screen(model="DELL P2419H", w=1920, h=1080, ratio=1.0, name="\\\\.\\DISPLAY2"):
    size = SimpleNamespace(width=lambda: w, height=lambda: h)
    return SimpleNamespace(devicePixelRatio=lambda: ratio, size=lambda: size, model=lambda: model,
                           manufacturer=lambda: "Inc", name=lambda: name)


def test_screen_arrival_has_model_and_physical_resolution():
    a = pp.screen_arrival(_screen(w=1536, h=864, ratio=1.25))
    assert a.kind == ps.ARRIVAL_MONITOR and a.name == "DELL P2419H" and a.detail == "1920x1080"


def test_screen_without_model_gets_generic_name():
    assert pp.screen_arrival(_screen(model="")).name == "Monitor eksternal"


def test_removable_volume_is_a_card_with_capacity():
    a = pp.volume_arrival("E:", drive_type=lambda d: pp.DRIVE_REMOVABLE, capacity=lambda d: 31_914_983_424,
                          label=lambda d: "SDCARD")
    assert a == ps.Arrival(ps.ARRIVAL_VOLUME, "volume:E:", "SDCARD (E:)", "31,9 GB")


def test_unlabelled_card_and_unreadable_capacity():
    def boom(d):
        raise OSError("not ready")

    a = pp.volume_arrival("F:", drive_type=lambda d: pp.DRIVE_REMOVABLE, capacity=boom, label=lambda d: "")
    assert a.name == "Kartu memori (F:)" and a.detail == "Kapasitas tidak terbaca"


def test_fixed_disk_volume_is_ignored():
    assert pp.volume_arrival("D:", drive_type=lambda d: 3, capacity=lambda d: 1, label=lambda d: "") is None


def test_jack_watcher_reports_new_output_once():
    w = pp.AudioJackWatcher(baseline=["Speakers (Realtek)"], started_at=0)
    assert w.poll(["Speakers (Realtek)"]) is None
    a = w.poll(["Speakers (Realtek)", "Headphones (Realtek)"])
    assert a.kind == ps.ARRIVAL_AUDIO and a.name == "Headphones (Realtek)"
    assert w.poll(["Speakers (Realtek)", "Headphones (Realtek)"]) is None


def test_jack_watcher_counts_duplicate_names():
    w = pp.AudioJackWatcher(baseline=["Speakers"], started_at=0)
    assert w.poll(["Speakers", "Speakers"]) is not None


def test_jack_watcher_asks_for_manual_confirmation_after_10_seconds():
    w = pp.AudioJackWatcher(baseline=[], started_at=100)
    assert not w.needs_manual(109.9) and w.needs_manual(110)


def test_real_wave_out_enumeration_returns_names():
    names = pp.wave_out_devices()
    assert isinstance(names, list) and all(isinstance(n, str) for n in names)
