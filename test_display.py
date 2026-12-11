"""Unit tests untuk pembaca EDID dan tipe display (`fixnow/core/display.py`)."""
from types import SimpleNamespace

from fixnow.core.display import (
    EDID_HEADER,
    VOT_DISPLAYPORT_EXTERNAL,
    VOT_HDMI,
    VOT_INTERNAL,
    decode_vendor_code,
    detect_aspect_ratio,
    format_display_copy_text,
    format_display_summary,
    parse_edid,
    read_active_displays,
)


def _encode_vendor(code: str) -> bytes:
    assert len(code) == 3
    v = ((ord(code[0]) - 64) << 10) | ((ord(code[1]) - 64) << 5) | (ord(code[2]) - 64)
    return bytes([(v >> 8) & 0xFF, v & 0xFF])


def _make_edid(
    vendor: str = "BOE",
    product_code: int = 0x095B,
    input_byte: int = 0xA5,
    width_cm: int = 34,
    height_cm: int = 19,
    h_res: int = 1920,
    v_res: int = 1080,
    hz: int = 60,
    descriptors=(),
) -> bytes:
    buf = bytearray(128)
    buf[0:8] = EDID_HEADER
    buf[8:10] = _encode_vendor(vendor)
    buf[10:12] = product_code.to_bytes(2, "little")
    buf[18:20] = b"\x01\x04"  # EDID 1.4
    buf[20] = input_byte
    buf[21] = width_cm
    buf[22] = height_cm

    # Detailed Timing Descriptor di offset 54
    h_blank = 160
    v_blank = 45
    total_px = (h_res + h_blank) * (v_res + v_blank)
    pixel_clock_10khz = int(round((total_px * hz) / 10_000))
    buf[54:56] = pixel_clock_10khz.to_bytes(2, "little")
    buf[56] = h_res & 0xFF
    buf[57] = h_blank & 0xFF
    buf[58] = ((h_res >> 8) << 4) | ((h_blank >> 8) & 0x0F)
    buf[59] = v_res & 0xFF
    buf[60] = v_blank & 0xFF
    buf[61] = ((v_res >> 8) << 4) | ((v_blank >> 8) & 0x0F)

    for idx, (tag, text) in enumerate(descriptors[:3]):
        off = 72 + idx * 18
        blk = bytearray(18)
        blk[0:3] = b"\x00\x00\x00"
        blk[3] = tag
        raw_txt = text.encode("ascii")[:13].ljust(13, b" ")
        blk[5:18] = raw_txt
        buf[off:off + 18] = blk

    buf[127] = (-sum(buf[:127])) & 0xFF
    return bytes(buf)


def test_decode_vendor_code():
    assert decode_vendor_code(bytes.fromhex("30ae")) == "LEN"
    assert decode_vendor_code(_encode_vendor("BOE")) == "BOE"
    assert decode_vendor_code(b"\x00") == ""


def test_parse_edid_real_lenovo_oem_panel():
    raw = _make_edid(
        vendor="LEN",
        product_code=0x9125,
        input_byte=0xA5,  # Digital, 8-bit, DisplayPort
        width_cm=30,
        height_cm=19,
        h_res=1920,
        v_res=1200,
        hz=60,
        descriptors=[(0xFE, "LENOVO"), (0xFE, "LEN140WUXGA")],
    )
    info = parse_edid(raw, instance_name=r"DISPLAY\LEN9125\4&33F67ECA&0&UID8388688_0", video_output_tech=VOT_INTERNAL)
    assert info is not None
    assert info.pnp_id == "LEN9125"
    assert info.vendor_name == "Lenovo (OEM)"
    assert info.panel_model == "LEN140WUXGA"
    assert info.is_oem_label is True
    assert info.is_internal is True
    assert info.connection_type == "Internal eDP"
    assert info.bit_depth == "8-bit"
    assert info.diagonal_inches == 14.0
    assert info.aspect_ratio == "16:10"
    assert info.resolution_text == "1920 x 1200 @ 60 Hz"
    assert "Kode OEM" in info.model_display_text


def test_parse_edid_non_oem_raw_panel_part_number():
    raw = _make_edid(
        vendor="BOE",
        product_code=0x095B,
        input_byte=0x95,  # Digital, 6-bit (bits 6..4 = 001), DisplayPort
        width_cm=34,
        height_cm=19,
        h_res=1920,
        v_res=1080,
        hz=144,
        descriptors=[(0xFE, "BOE"), (0xFE, "NV156FHM-N4K")],
    )
    info = parse_edid(raw, video_output_tech=VOT_INTERNAL)
    assert info is not None
    assert info.pnp_id == "BOE095B"
    assert info.vendor_name == "BOE Technology"
    assert info.panel_model == "NV156FHM-N4K"
    assert info.is_oem_label is False
    assert info.bit_depth == "6-bit"
    assert info.aspect_ratio == "16:9"
    assert info.diagonal_inches == 15.3
    assert info.native_width == 1920 and info.native_height == 1080 and info.refresh_hz == 144
    assert info.model_display_text == "NV156FHM-N4K"


def test_parse_edid_invalid_or_truncated_returns_none():
    assert parse_edid(b"") is None
    assert parse_edid(b"\x00" * 64) is None
    assert parse_edid(b"\x01" * 128) is None


def test_read_active_displays_filters_inactive_and_orders_internal_first():
    ext_edid = _make_edid(
        vendor="XMI",
        product_code=0x27B2,
        input_byte=0xA2,
        width_cm=60,
        height_cm=34,
        h_res=2560,
        v_res=1440,
        hz=144,
        descriptors=[(0xFC, "Mi Monitor"), (0xFF, "5744900049792")],
    )
    int_edid = _make_edid(
        vendor="AUO",
        product_code=0x63ED,
        input_byte=0xA5,
        width_cm=31,
        height_cm=17,
        h_res=1920,
        v_res=1080,
        hz=60,
        descriptors=[(0xFE, "B140HAN04.0")],
    )
    old_cached_edid = _make_edid(vendor="DEL", product_code=0x1234, descriptors=[(0xFC, "DELL U2419H")])

    fake_wmi = SimpleNamespace(
        WmiMonitorConnectionParams=lambda: [
            SimpleNamespace(InstanceName=r"DISPLAY\XMI27B2\EXT1_0", Active=True, VideoOutputTechnology=VOT_HDMI),
            SimpleNamespace(InstanceName=r"DISPLAY\AUO63ED\INT1_0", Active=True, VideoOutputTechnology=VOT_INTERNAL),
            SimpleNamespace(InstanceName=r"DISPLAY\DEL1234\OLD1_0", Active=False, VideoOutputTechnology=VOT_DISPLAYPORT_EXTERNAL),
        ],
        WmiMonitorID=lambda: [],
        WmiMonitorBasicDisplayParams=lambda: [],
    )

    edids = {
        r"DISPLAY\XMI27B2\EXT1_0": ext_edid,
        r"DISPLAY\AUO63ED\INT1_0": int_edid,
        r"DISPLAY\DEL1234\OLD1_0": old_cached_edid,
    }
    displays = read_active_displays(wmi_conn=fake_wmi, edid_reader=lambda inst: edids.get(inst))
    assert [d.pnp_id for d in displays] == ["AUO63ED", "XMI27B2"]
    assert displays[0].is_internal is True
    assert displays[0].panel_model == "B140HAN04.0"
    assert displays[1].is_internal is False
    assert displays[1].connection_type == "HDMI"
    assert "5744900049792" not in format_display_copy_text(displays[1])
    assert "5744900049792" not in format_display_summary(displays)


def test_read_active_displays_fallback_without_registry_edid():
    fake_wmi = SimpleNamespace(
        WmiMonitorConnectionParams=lambda: [
            SimpleNamespace(InstanceName=r"DISPLAY\CMN15E7\4&1234_0", Active=True, VideoOutputTechnology=VOT_INTERNAL),
        ],
        WmiMonitorID=lambda: [
            SimpleNamespace(
                InstanceName=r"DISPLAY\CMN15E7\4&1234_0",
                ManufacturerName=[ord(c) for c in "CMN"],
                ProductCodeID=[ord(c) for c in "15E7"],
                UserFriendlyName=[ord(c) for c in "N156HCE-EN1"],
            )
        ],
        WmiMonitorBasicDisplayParams=lambda: [
            SimpleNamespace(InstanceName=r"DISPLAY\CMN15E7\4&1234_0", MaxHorizontalImageSize=34, MaxVerticalImageSize=19, VideoInputType=1),
        ],
    )
    displays = read_active_displays(wmi_conn=fake_wmi, edid_reader=lambda _inst: None)
    assert len(displays) == 1
    assert displays[0].pnp_id == "CMN15E7"
    assert displays[0].panel_model == "N156HCE-EN1"
    assert displays[0].edid_available is False
    assert displays[0].diagonal_inches == 15.3


def test_format_display_summary_and_copy_text():
    raw = _make_edid(
        vendor="LEN",
        product_code=0x9125,
        width_cm=30,
        height_cm=19,
        h_res=1920,
        v_res=1200,
        hz=60,
        descriptors=[(0xFE, "LEN140WUXGA")],
    )
    info = parse_edid(raw, video_output_tech=VOT_INTERNAL)
    assert format_display_summary([info]) == '14.0" 1920 x 1200 @ 60Hz (LEN9125 / LEN140WUXGA)'
    assert format_display_summary([], fallback_mode="1920 x 1080 @ 60Hz") == "1920 x 1080 @ 60Hz"
    copy_txt = format_display_copy_text(info)
    assert "LEN9125" in copy_txt and "LEN140WUXGA" in copy_txt


def test_about_laptop_display_card_and_clipboard(qtbot):
    from unittest import mock
    from PySide6.QtWidgets import QApplication, QMessageBox
    import about_laptop_feature as about

    raw = _make_edid(
        vendor="BOE",
        product_code=0x095B,
        input_byte=0xA5,
        width_cm=34,
        height_cm=19,
        h_res=1920,
        v_res=1080,
        hz=144,
        descriptors=[(0xFE, "NV156FHM-N4K")],
    )
    panel = parse_edid(raw, video_output_tech=VOT_INTERNAL)
    ext = parse_edid(
        _make_edid(vendor="XMI", product_code=0x27B2, width_cm=60, height_cm=34, h_res=2560, v_res=1440, hz=144, descriptors=[(0xFC, "Mi Monitor")]),
        video_output_tech=VOT_HDMI,
    )

    with mock.patch.object(about.AboutLaptopTab, "load_specs_hybrid", lambda self: None):
        tab = about.AboutLaptopTab()
    qtbot.addWidget(tab)
    tab.resize(900, 600)
    tab.show()

    tab.specs = dict(tab.specs, status="fully_loaded", displays=[panel.to_dict(), ext.to_dict()])
    tab.update_ui_with_specs()

    assert tab.lbl_disp_pnp.text() == "BOE095B"
    assert tab.lbl_disp_vendor.text() == "BOE Technology"
    assert tab.lbl_disp_model.text() == "NV156FHM-N4K"
    assert "144 Hz" in tab.lbl_disp_res.text()
    assert tab.lbl_disp_extra.isVisible()
    assert "XMI27B2" in tab.lbl_disp_extra.text()

    with mock.patch.object(QMessageBox, "information", side_effect=AssertionError("dialog modal dipakai")):
        tab.copy_panel_identity()
    clip = QApplication.clipboard().text()
    assert "BOE095B" in clip and "NV156FHM-N4K" in clip

    full_clip = about.generate_clipboard_text(tab.specs)
    assert "LAYAR & PANEL LCD" in full_clip
    assert "BOE095B" in full_clip and "NV156FHM-N4K" in full_clip


def test_about_laptop_tier2_fallback_when_edid_empty(qtbot):
    from unittest import mock
    import about_laptop_feature as about

    with mock.patch.object(about, "read_active_displays", return_value=[]):
        deep = about.LaptopSpecCollector.get_tier2_deep_specs()
    assert deep["displays"] == []

    with mock.patch.object(about.AboutLaptopTab, "load_specs_hybrid", lambda self: None):
        tab = about.AboutLaptopTab()
    qtbot.addWidget(tab)
    tab.specs = dict(tab.specs, status="fully_loaded", displays=[], display_mode="1920 x 1080 @ 60Hz")
    tab.update_ui_with_specs()
    assert tab.lbl_disp_pnp.text() == "Tidak tersedia"
    assert tab.lbl_disp_res.text() == "1920 x 1080 @ 60Hz"


def test_aspect_ratio_prefers_pixels_over_rounded_cm():
    # Panel 14" 16:9 melaporkan 31x17 cm; dulu tampil "31:17".
    raw = _make_edid(width_cm=31, height_cm=17, h_res=1920, v_res=1080)
    assert parse_edid(raw, video_output_tech=VOT_INTERNAL).aspect_ratio == "16:9"
    raw = _make_edid(width_cm=29, height_cm=17, h_res=1366, v_res=768)
    assert parse_edid(raw, video_output_tech=VOT_INTERNAL).aspect_ratio == "16:9"


def test_aspect_ratio_physical_cm_snaps_to_common_ratio():
    assert detect_aspect_ratio(31, 17, physical=True) == "16:9"
    assert detect_aspect_ratio(29, 17, physical=True) == "16:9"
    assert detect_aspect_ratio(31, 18, physical=True) == "16:9"
    assert detect_aspect_ratio(30, 19, physical=True) == "16:10"
    assert detect_aspect_ratio(29, 19, physical=True) == "3:2"
    assert detect_aspect_ratio(50, 10, physical=True) == ""
