"""Baris parity yang gagal di versi lama dan diperbaiki di kelompok 6/7: 10 (VRM), 44 (S/N Default String), 47 (jaringan),
serta konfirmasi ringan sebagai toast (bukan dialog modal)."""
from unittest import mock

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import about_laptop_feature as about
from crash_analyzer_feature import BugCheckDatabase


# ---------------- baris 10: rekomendasi crash driver GPU ----------------
def test_row10_tdr_recommendation_mentions_thermal_ddu_and_vrm():
    res = BugCheckDatabase.analyze_crash(0x116, "nvlddmkm.sys", [0, 0])
    text = " ".join([res.get("category", ""), res.get("description", "")] + list(res.get("recommendations", []))).lower()
    for needle in ("grafis", "ddu", "vram", "vrm"):
        assert needle in text, needle


# ---------------- baris 44: fallback saat BIOS berisi placeholder ----------------
@pytest.fixture
def tab(qtbot):
    with mock.patch.object(about.AboutLaptopTab, "load_specs_hybrid", lambda self: None):
        widget = about.AboutLaptopTab()
    qtbot.addWidget(widget)
    return widget


@pytest.mark.parametrize("value", ["Default String", "To Be Filled By O.E.M.", "System Product Name", "None", "", "  ", None])
def test_row44_placeholder_values_are_not_shown_verbatim(tab, value):
    tab.specs = dict(tab.specs, manufacturer=value, model=value, product_name=value, serial_number=value)
    tab.update_ui_with_specs()
    shown = " / ".join([tab.lbl_hero_model.text(), tab.lbl_hero_sub.text(), tab.lbl_hero_sn.text()])
    for placeholder in ("default string", "to be filled", "system product name"):
        assert placeholder not in shown.lower()
    assert tab.lbl_hero_sn.text() == about.FALLBACK_SERIAL
    assert tab.lbl_hero_model.text() == about.FALLBACK_MODEL


def test_row44_real_identity_is_untouched(tab):
    tab.specs = dict(tab.specs, manufacturer="LENOVO", model="IdeaPad Flex 5", product_name="82R7", serial_number="PF3ABC12")
    tab.update_ui_with_specs()
    assert tab.lbl_hero_model.text() == "LENOVO IdeaPad Flex 5"
    assert tab.lbl_hero_sn.text() == "PF3ABC12"


def test_row44_clipboard_text_uses_fallback_too():
    text = about.generate_clipboard_text({"manufacturer": "Default String", "model": "Default String", "serial_number": "Default String"})
    assert "Default String" not in text
    assert about.FALLBACK_SERIAL in text


def test_row44_copy_serial_button_does_not_copy_the_fallback(tab):
    QApplication.clipboard().setText("sebelumnya")
    tab.copy_single_field(about.FALLBACK_SERIAL, "Serial Number Unit")
    assert QApplication.clipboard().text() == "sebelumnya"


# ---------------- baris 47: informasi jaringan ----------------
ADAPTERS = [
    {"name": "Wi-Fi", "kind": "Wi-Fi", "connected": True, "speed_mbps": 866},
    {"name": "Ethernet", "kind": "Ethernet", "connected": False, "speed_mbps": 0},
]


def test_row47_tier1_specs_include_network_adapters():
    specs = about.LaptopSpecCollector.get_tier1_fast_specs()
    assert "network_adapters" in specs and isinstance(specs["network_adapters"], list)


def test_row47_describe_network():
    assert about.describe_network(ADAPTERS, "Wi-Fi") == "Terhubung • 866 Mbps"
    assert about.describe_network(ADAPTERS, "Ethernet") == "Tidak terhubung"
    assert about.describe_network([], "Wi-Fi") == "Tidak ada adapter"


def test_row47_virtual_adapters_are_ignored():
    stats = {
        "Wi-Fi": mock.Mock(isup=True, speed=300),
        "vEthernet (Default Switch)": mock.Mock(isup=True, speed=10000),
        "Loopback Pseudo-Interface 1": mock.Mock(isup=True, speed=1073),
        "Bluetooth Network Connection": mock.Mock(isup=False, speed=3),
        "Ethernet": mock.Mock(isup=True, speed=1000),
    }
    with mock.patch.object(about.psutil, "net_if_stats", return_value=stats):
        adapters = about.get_network_adapters_fast()
    assert [(a["name"], a["kind"]) for a in adapters] == [("Wi-Fi", "Wi-Fi"), ("Ethernet", "Ethernet")]
    assert all(set(a) == {"name", "kind", "connected", "speed_mbps"} for a in adapters)  # tanpa IP/MAC


def test_row47_network_card_shows_adapter_status(tab):
    tab.specs = dict(tab.specs, network_adapters=ADAPTERS)
    tab.update_ui_with_specs()
    assert tab.lbl_net_wifi.text() == "Terhubung • 866 Mbps"
    assert tab.lbl_net_eth.text() == "Tidak terhubung"


def test_row47_network_in_clipboard_text():
    text = about.generate_clipboard_text({"network_adapters": ADAPTERS})
    assert "JARINGAN" in text and "Wi-Fi Terhubung" in text


# ---------------- konfirmasi ringan = toast, bukan QMessageBox ----------------
def test_copy_specs_shows_toast_without_modal_dialog(tab, qtbot):
    tab.specs = dict(tab.specs, manufacturer="LENOVO", model="X")
    win = tab
    win.resize(900, 600)
    win.show()
    with mock.patch.object(QMessageBox, "information", side_effect=AssertionError("dialog modal dipakai")), \
         mock.patch.object(QMessageBox, "warning", side_effect=AssertionError("dialog modal dipakai")):
        tab.copy_specs_to_clipboard()
    toasts = [w for w in tab.findChildren(about.QLabel) if w.objectName() == "FixNowToast"]
    assert toasts and "Spesifikasi disalin" in toasts[0].text()
    assert QApplication.activeModalWidget() is None
