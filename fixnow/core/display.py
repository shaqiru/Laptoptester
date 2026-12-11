"""Pembaca identitas panel layar (EDID) dan tipe display aktif.

Logika parsing biner EDID murni tanpa Qt agar dapat diuji unit dengan fixture byte nyata.
Pembacaan hardware mengkorelasikan WMI ``root\\wmi`` (hanya monitor ``Active=True``) dengan
``HKLM\\SYSTEM\\CurrentControlSet\\Enum\\DISPLAY\\...\\Device Parameters\\EDID`` sehingga monitor
eksternal bekas yang tersimpan di cache Registry tidak ikut terbaca.
"""
from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Sequence

log = logging.getLogger("fixnow.sensors")

EDID_HEADER = b"\x00\xff\xff\xff\xff\xff\xff\x00"
DISPLAY_REG_ROOT = r"SYSTEM\CurrentControlSet\Enum"

# Pemetaan kode 3-huruf PNP ID pabrikan panel LCD dan OEM laptop.
PANEL_VENDORS = {
    "BOE": "BOE Technology",
    "AUO": "AU Optronics",
    "CMN": "Innolux (Chi Mei)",
    "CMO": "Innolux (Chi Mei)",
    "CSO": "CSOT (TCL China Star)",
    "CSW": "CSOT (TCL China Star)",
    "LGD": "LG Display",
    "SEC": "Samsung Display",
    "SDC": "Samsung Display",
    "SHP": "Sharp",
    "IVO": "InfoVision (IVO)",
    "NCP": "Panda (CEC Panda)",
    "JDI": "Japan Display",
    "TMX": "Tianma",
    "HKC": "HKC Display",
    "LEN": "Lenovo (OEM)",
    "DEL": "Dell (OEM)",
    "HPQ": "HP (OEM)",
    "ACR": "Acer (OEM)",
    "ASU": "ASUS (OEM)",
    "MSI": "MSI (OEM)",
    "TOS": "Toshiba (OEM)",
    "APP": "Apple (OEM)",
    "SAM": "Samsung",
    "GSM": "LG Electronics",
    "XMI": "Xiaomi",
    "PHL": "Philips",
    "BNQ": "BenQ",
    "AOC": "AOC",
    "VSC": "ViewSonic",
    "PNP": "Generic PnP",
}

OEM_LAPTOP_CODES = frozenset({"LEN", "DEL", "HPQ", "ACR", "ASU", "MSI", "TOS", "APP"})

_GENERIC_DESCRIPTORS = frozenset({
    "lenovo",
    "dell",
    "hp",
    "asus",
    "acer",
    "msi",
    "toshiba",
    "apple",
    "boe",
    "auo",
    "cmn",
    "lgd",
    "sec",
    "sdc",
    "sharp",
    "integrated monitor",
    "generic pnp monitor",
    "pnp monitor",
    "color lcd",
    "lcd",
    "wide viewing angle & high density flexview display",
})

# Pola umum part number pabrikan panel (mis. B140HAN04.0, NV156FHM-N48, N156HCE-EN1, LP156WFC-SPD1).
_RAW_PART_RE = re.compile(
    r"^(?:B1|NV|NT|NE|N1|LP|LM|LQ|LTN|ATNA|MNG|VVX|TM|LM\d|LQ\d)[A-Z0-9._-]{4,}$",
    re.IGNORECASE,
)

# Kode D3DKMDT_VIDEO_OUTPUT_TECHNOLOGY yang relevan di WmiMonitorConnectionParams.
VOT_INTERNAL = -2147483648  # 0x80000000
VOT_INTERNAL_UNSIGNED = 0x80000000
VOT_LVDS = 6
VOT_DISPLAYPORT_EXTERNAL = 10
VOT_DISPLAYPORT_EMBEDDED = 11  # eDP
VOT_HDMI = 5
VOT_DVI = 4
VOT_HD15_VGA = 0
VOT_UDI_EMBEDDED = 13

INTERNAL_VOT_VALUES = frozenset({VOT_INTERNAL, VOT_INTERNAL_UNSIGNED, VOT_LVDS, VOT_DISPLAYPORT_EMBEDDED, VOT_UDI_EMBEDDED})

_BIT_DEPTHS = {
    1: "6-bit",
    2: "8-bit",
    3: "10-bit",
    4: "12-bit",
    5: "14-bit",
    6: "16-bit",
}

_EDID_DIGITAL_IFACES = {
    1: "DVI",
    2: "HDMI-a",
    3: "HDMI-b",
    4: "MDDI",
    5: "DisplayPort",
}

_COMMON_ASPECTS = (
    (16 / 9, "16:9"),
    (16 / 10, "16:10"),
    (3 / 2, "3:2"),
    (4 / 3, "4:3"),
    (21 / 9, "21:9"),
    (32 / 9, "32:9"),
    (5 / 4, "5:4"),
)


@dataclass(frozen=True)
class DisplayPanelInfo:
    """Identitas dan spesifikasi ringkas satu layar aktif dari EDID dan WMI."""

    pnp_id: str
    vendor_code: str
    vendor_name: str
    panel_model: str
    is_oem_label: bool
    is_internal: bool
    connection_type: str
    bit_depth: str
    native_width: int
    native_height: int
    refresh_hz: int
    width_cm: int
    height_cm: int
    diagonal_inches: float
    aspect_ratio: str
    instance_name: str = ""
    edid_available: bool = True

    @property
    def resolution_text(self) -> str:
        if self.native_width > 0 and self.native_height > 0:
            if self.refresh_hz > 0:
                return f"{self.native_width} x {self.native_height} @ {self.refresh_hz} Hz"
            return f"{self.native_width} x {self.native_height}"
        return "-"

    @property
    def size_text(self) -> str:
        if self.diagonal_inches > 0:
            parts = [f'{self.diagonal_inches:.1f}"']
            if self.width_cm > 0 and self.height_cm > 0:
                parts.append(f"{self.width_cm} x {self.height_cm} cm")
            if self.aspect_ratio:
                parts.append(self.aspect_ratio)
            if len(parts) > 1:
                return f"{parts[0]} ({', '.join(parts[1:])})"
            return parts[0]
        if self.aspect_ratio:
            return self.aspect_ratio
        return "-"

    @property
    def signal_text(self) -> str:
        if self.connection_type and self.bit_depth:
            return f"{self.connection_type} • {self.bit_depth}"
        return self.connection_type or self.bit_depth or "-"

    @property
    def model_display_text(self) -> str:
        if self.panel_model:
            if self.is_oem_label:
                return f"{self.panel_model} (Kode OEM)"
            return self.panel_model
        if self.is_oem_label and self.pnp_id:
            return f"{self.pnp_id} (Kode OEM)"
        return "-"

    def to_dict(self) -> dict:
        return {
            "pnp_id": self.pnp_id,
            "vendor_code": self.vendor_code,
            "vendor_name": self.vendor_name,
            "panel_model": self.panel_model,
            "is_oem_label": self.is_oem_label,
            "is_internal": self.is_internal,
            "connection_type": self.connection_type,
            "bit_depth": self.bit_depth,
            "native_width": self.native_width,
            "native_height": self.native_height,
            "refresh_hz": self.refresh_hz,
            "width_cm": self.width_cm,
            "height_cm": self.height_cm,
            "diagonal_inches": self.diagonal_inches,
            "aspect_ratio": self.aspect_ratio,
            "instance_name": self.instance_name,
            "edid_available": self.edid_available,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DisplayPanelInfo":
        return cls(
            pnp_id=str(data.get("pnp_id") or "-"),
            vendor_code=str(data.get("vendor_code") or ""),
            vendor_name=str(data.get("vendor_name") or "Tidak diketahui"),
            panel_model=str(data.get("panel_model") or ""),
            is_oem_label=bool(data.get("is_oem_label", False)),
            is_internal=bool(data.get("is_internal", False)),
            connection_type=str(data.get("connection_type") or ""),
            bit_depth=str(data.get("bit_depth") or ""),
            native_width=int(data.get("native_width") or 0),
            native_height=int(data.get("native_height") or 0),
            refresh_hz=int(data.get("refresh_hz") or 0),
            width_cm=int(data.get("width_cm") or 0),
            height_cm=int(data.get("height_cm") or 0),
            diagonal_inches=float(data.get("diagonal_inches") or 0.0),
            aspect_ratio=str(data.get("aspect_ratio") or ""),
            instance_name=str(data.get("instance_name") or ""),
            edid_available=bool(data.get("edid_available", True)),
        )


def decode_vendor_code(raw_bytes: bytes) -> str:
    """Mengurai 2 byte ID pabrikan EDID (5-bit packed ASCII) menjadi kode 3 huruf."""
    if len(raw_bytes) < 2:
        return ""
    packed = (raw_bytes[0] << 8) | raw_bytes[1]
    chars = (
        ((packed >> 10) & 0x1F) + 64,
        ((packed >> 5) & 0x1F) + 64,
        (packed & 0x1F) + 64,
    )
    if all(65 <= c <= 90 for c in chars):
        return "".join(chr(c) for c in chars)
    return ""


def vendor_display_name(vendor_code: str) -> str:
    code = (vendor_code or "").strip().upper()
    if not code:
        return "Tidak diketahui"
    return PANEL_VENDORS.get(code, code)


def detect_aspect_ratio(width: int, height: int, physical: bool = False) -> str:
    """Label rasio layar. `physical=True` untuk ukuran cm EDID yang dibulatkan: toleransi
    dilonggarkan ke rasio umum terdekat dan tidak pernah menghasilkan rasio mentah seperti "31:17"."""
    if width <= 0 or height <= 0:
        return ""
    ratio = width / height
    if physical:
        # Pembulatan ±0,5 cm pada sisi ~17 cm menggeser rasio hingga ~0,08.
        target, label = min(_COMMON_ASPECTS, key=lambda item: abs(ratio - item[0]))
        return label if abs(ratio - target) <= 0.09 else ""
    for target, label in _COMMON_ASPECTS:
        if abs(ratio - target) <= 0.04:
            return label
    g = math.gcd(width, height)
    if g > 0:
        rw, rh = width // g, height // g
        if rw <= 32 and rh <= 20:
            return f"{rw}:{rh}"
    return ""


def _decode_descriptor_text(raw_text: bytes) -> str:
    text = raw_text.decode("ascii", errors="ignore")
    return " ".join(text.replace("\x00", " ").replace("\r", " ").replace("\n", " ").split()).strip()


def _pick_panel_model(candidates: Sequence[str], fallback_friendly: str = "") -> str:
    """Memilih string model/part terbaik dengan mengabaikan label merek generik."""
    cleaned = []
    for item in candidates:
        val = (item or "").strip()
        if not val:
            continue
        if val.lower() in _GENERIC_DESCRIPTORS:
            continue
        if val not in cleaned:
            cleaned.append(val)

    for item in cleaned:
        if _RAW_PART_RE.match(item):
            return item
    if cleaned:
        return cleaned[0]
    fb = (fallback_friendly or "").strip()
    if fb and fb.lower() not in _GENERIC_DESCRIPTORS:
        return fb
    return ""


def _parse_dtd_resolution(blk: bytes) -> tuple[int, int, int]:
    if len(blk) < 18 or blk[:2] == b"\x00\x00":
        return 0, 0, 0
    pixel_clock_hz = int.from_bytes(blk[0:2], "little") * 10_000
    if pixel_clock_hz <= 0:
        return 0, 0, 0
    h_active = blk[2] | ((blk[4] & 0xF0) << 4)
    h_blank = blk[3] | ((blk[4] & 0x0F) << 8)
    v_active = blk[5] | ((blk[7] & 0xF0) << 4)
    v_blank = blk[6] | ((blk[7] & 0x0F) << 8)
    total_px = (h_active + h_blank) * (v_active + v_blank)
    hz = int(round(pixel_clock_hz / total_px)) if total_px > 0 else 0
    return h_active, v_active, hz


def _classify_connection(video_output_tech: Optional[int], input_byte: int, instance_name: str = "") -> tuple[bool, str]:
    """Menentukan apakah layar internal laptop serta nama tipe koneksinya."""
    is_digital = bool(input_byte & 0x80)
    iface_code = input_byte & 0x0F

    if video_output_tech in INTERNAL_VOT_VALUES:
        if video_output_tech == VOT_LVDS:
            return True, "Internal LVDS"
        if video_output_tech == VOT_DISPLAYPORT_EMBEDDED or iface_code == 5 or is_digital:
            return True, "Internal eDP"
        return True, "Panel Internal"

    if video_output_tech == VOT_HDMI:
        return False, "HDMI"
    if video_output_tech == VOT_DISPLAYPORT_EXTERNAL:
        return False, "DisplayPort"
    if video_output_tech == VOT_DVI:
        return False, "DVI"
    if video_output_tech == VOT_HD15_VGA:
        return False, "VGA"

    if is_digital and iface_code in _EDID_DIGITAL_IFACES:
        return False, _EDID_DIGITAL_IFACES[iface_code]
    if not is_digital and input_byte > 0:
        return False, "Analog"
    if "internal" in (instance_name or "").lower():
        return True, "Panel Internal"
    return False, "Digital" if is_digital else "Display"


def _is_oem_masked(vendor_code: str, panel_model: str, is_internal: bool) -> bool:
    if not is_internal:
        return False
    code = (vendor_code or "").upper()
    if code not in OEM_LAPTOP_CODES:
        return False
    if panel_model and _RAW_PART_RE.match(panel_model):
        return False
    return True


def parse_edid(
    raw_bytes: bytes,
    instance_name: str = "",
    video_output_tech: Optional[int] = None,
    wmi_friendly_name: str = "",
    fallback_width_cm: int = 0,
    fallback_height_cm: int = 0,
) -> Optional[DisplayPanelInfo]:
    """Mengurai blok EDID 128+ byte menjadi `DisplayPanelInfo`, atau None bila header/ukuran tidak valid."""
    if not raw_bytes or len(raw_bytes) < 128:
        return None
    data = bytes(raw_bytes)
    if data[:8] != EDID_HEADER:
        return None

    vendor_code = decode_vendor_code(data[8:10])
    prod_code = int.from_bytes(data[10:12], "little")
    pnp_id = f"{vendor_code}{prod_code:04X}" if vendor_code else f"UNK{prod_code:04X}"

    input_byte = data[20]
    is_digital = bool(input_byte & 0x80)
    bit_depth = _BIT_DEPTHS.get((input_byte >> 4) & 0x07, "") if is_digital else ""

    width_cm = int(data[21]) or int(fallback_width_cm or 0)
    height_cm = int(data[22]) or int(fallback_height_cm or 0)
    diagonal = round(math.hypot(width_cm, height_cm) / 2.54, 1) if (width_cm > 0 and height_cm > 0) else 0.0

    native_w, native_h, refresh_hz = 0, 0, 0
    text_candidates: List[str] = []
    # Utamakan descriptor 0xFE (sering berisi part number panel) lalu 0xFC (nama monitor).
    fe_texts: List[str] = []
    fc_texts: List[str] = []

    for off in (54, 72, 90, 108):
        blk = data[off:off + 18]
        if blk[:3] == b"\x00\x00\x00":
            tag = blk[3]
            if tag == 0xFE:
                txt = _decode_descriptor_text(blk[5:])
                if txt:
                    fe_texts.append(txt)
            elif tag == 0xFC:
                txt = _decode_descriptor_text(blk[5:])
                if txt:
                    fc_texts.append(txt)
        elif native_w == 0:
            w, h, hz = _parse_dtd_resolution(blk)
            if w > 0 and h > 0:
                native_w, native_h, refresh_hz = w, h, hz

    text_candidates.extend(fe_texts)
    text_candidates.extend(fc_texts)
    panel_model = _pick_panel_model(text_candidates, fallback_friendly=wmi_friendly_name)

    is_internal, conn_type = _classify_connection(video_output_tech, input_byte, instance_name=instance_name)
    is_oem = _is_oem_masked(vendor_code, panel_model, is_internal)

    # Resolusi piksel lebih presisi; ukuran fisik EDID dibulatkan ke cm (mis. 31x17 cm untuk panel 14" 16:9).
    aspect = detect_aspect_ratio(native_w, native_h) or detect_aspect_ratio(width_cm, height_cm, physical=True)

    return DisplayPanelInfo(
        pnp_id=pnp_id,
        vendor_code=vendor_code,
        vendor_name=vendor_display_name(vendor_code),
        panel_model=panel_model,
        is_oem_label=is_oem,
        is_internal=is_internal,
        connection_type=conn_type,
        bit_depth=bit_depth,
        native_width=native_w,
        native_height=native_h,
        refresh_hz=refresh_hz,
        width_cm=width_cm,
        height_cm=height_cm,
        diagonal_inches=diagonal,
        aspect_ratio=aspect,
        instance_name=instance_name,
        edid_available=True,
    )


def _decode_wmi_uint16_str(values: Optional[Iterable[int]]) -> str:
    if not values:
        return ""
    chars = [chr(int(v)) for v in values if v and int(v) > 0]
    return "".join(chars).strip()


def _normalize_instance_key(instance_name: str) -> str:
    """Menghapus akhiran `_0` dari WMI InstanceName agar cocok dengan path Registry DISPLAY."""
    key = (instance_name or "").strip().upper()
    return re.sub(r"_\d+$", "", key)


def _read_edid_from_registry(instance_name: str) -> Optional[bytes]:
    try:
        import winreg
    except ImportError:
        return None

    clean_key = _normalize_instance_key(instance_name)
    if not clean_key:
        return None
    reg_path = rf"{DISPLAY_REG_ROOT}\{clean_key}\Device Parameters"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path) as dp:
            raw, _ = winreg.QueryValueEx(dp, "EDID")
            if isinstance(raw, (bytes, bytearray)):
                return bytes(raw)
            return bytes(raw)
    except OSError:
        return None


def _parse_pnp_id_from_instance(instance_name: str) -> tuple[str, str]:
    parts = _normalize_instance_key(instance_name).split("\\")
    if len(parts) >= 2 and len(parts[1]) >= 7:
        pnp = parts[1][:7]
        return pnp, pnp[:3]
    return "-", ""


def read_active_displays(
    wmi_conn=None,
    edid_reader: Optional[Callable[[str], Optional[bytes]]] = None,
) -> List[DisplayPanelInfo]:
    """Membaca daftar monitor yang sedang aktif (`Active=True`) lewat WMI ``root\\wmi`` + Registry EDID."""
    if wmi_conn is None:
        try:
            from fixnow.sensors import wmi_pool

            wmi_conn = wmi_pool.connection(r"root\wmi")
        except Exception:
            log.debug("read_active_displays: gagal menghubungkan root\\wmi", exc_info=True)
            return []

    reader = edid_reader or _read_edid_from_registry

    try:
        conn_rows = list(wmi_conn.WmiMonitorConnectionParams() or [])
    except Exception:
        log.debug("read_active_displays: WmiMonitorConnectionParams gagal", exc_info=True)
        return []

    active_conns = {}
    for row in conn_rows:
        if getattr(row, "Active", False):
            inst = str(getattr(row, "InstanceName", "") or "")
            if inst:
                active_conns[_normalize_instance_key(inst)] = (
                    inst,
                    getattr(row, "VideoOutputTechnology", None),
                )

    if not active_conns:
        return []

    id_by_key = {}
    try:
        for row in wmi_conn.WmiMonitorID() or []:
            inst = _normalize_instance_key(str(getattr(row, "InstanceName", "") or ""))
            if inst:
                id_by_key[inst] = row
    except Exception:
        log.debug("read_active_displays: WmiMonitorID gagal", exc_info=True)

    basic_by_key = {}
    try:
        for row in wmi_conn.WmiMonitorBasicDisplayParams() or []:
            inst = _normalize_instance_key(str(getattr(row, "InstanceName", "") or ""))
            if inst:
                basic_by_key[inst] = row
    except Exception:
        log.debug("read_active_displays: WmiMonitorBasicDisplayParams gagal", exc_info=True)

    panels: List[DisplayPanelInfo] = []
    for norm_key, (orig_inst, vot) in active_conns.items():
        id_row = id_by_key.get(norm_key)
        basic_row = basic_by_key.get(norm_key)

        friendly = _decode_wmi_uint16_str(getattr(id_row, "UserFriendlyName", None)) if id_row else ""
        w_cm = int(getattr(basic_row, "MaxHorizontalImageSize", 0) or 0) if basic_row else 0
        h_cm = int(getattr(basic_row, "MaxVerticalImageSize", 0) or 0) if basic_row else 0

        raw_edid = None
        try:
            raw_edid = reader(orig_inst)
        except Exception:
            log.debug("read_active_displays: pembacaan EDID gagal untuk %s", orig_inst, exc_info=True)

        info = parse_edid(
            raw_edid,
            instance_name=orig_inst,
            video_output_tech=vot,
            wmi_friendly_name=friendly,
            fallback_width_cm=w_cm,
            fallback_height_cm=h_cm,
        ) if raw_edid else None

        if info is None:
            # Fallback jika Registry EDID tidak tersedia tetapi monitor aktif di WMI.
            pnp_from_inst, v_from_inst = _parse_pnp_id_from_instance(orig_inst)
            wmi_mfg = _decode_wmi_uint16_str(getattr(id_row, "ManufacturerName", None)) if id_row else ""
            wmi_prod = _decode_wmi_uint16_str(getattr(id_row, "ProductCodeID", None)) if id_row else ""
            v_code = (wmi_mfg or v_from_inst).upper()
            pnp_id = f"{v_code}{wmi_prod.upper()}" if (v_code and wmi_prod) else pnp_from_inst
            is_internal, conn_type = _classify_connection(vot, 0x80 if (basic_row and getattr(basic_row, "VideoInputType", 0)) else 0, orig_inst)
            diagonal = round(math.hypot(w_cm, h_cm) / 2.54, 1) if (w_cm > 0 and h_cm > 0) else 0.0
            info = DisplayPanelInfo(
                pnp_id=pnp_id,
                vendor_code=v_code,
                vendor_name=vendor_display_name(v_code),
                panel_model=friendly,
                is_oem_label=_is_oem_masked(v_code, friendly, is_internal),
                is_internal=is_internal,
                connection_type=conn_type,
                bit_depth="",
                native_width=0,
                native_height=0,
                refresh_hz=0,
                width_cm=w_cm,
                height_cm=h_cm,
                diagonal_inches=diagonal,
                aspect_ratio=detect_aspect_ratio(w_cm, h_cm, physical=True),
                instance_name=orig_inst,
                edid_available=False,
            )

        panels.append(info)

    panels.sort(key=lambda d: (not d.is_internal, d.pnp_id, d.instance_name))
    return panels


def _to_panel(item) -> DisplayPanelInfo:
    if isinstance(item, DisplayPanelInfo):
        return item
    return DisplayPanelInfo.from_dict(item)


def format_display_copy_text(item) -> str:
    """Ringkasan 1 baris untuk tombol Salin pada kartu Layar & Panel LCD."""
    panel = _to_panel(item)
    parts = [panel.pnp_id]
    if panel.panel_model:
        parts.append(panel.panel_model)
    spec_bits = []
    if panel.diagonal_inches > 0:
        spec_bits.append(f'{panel.diagonal_inches:.1f}"')
    if panel.resolution_text != "-":
        spec_bits.append(panel.resolution_text)
    if panel.connection_type:
        spec_bits.append(panel.connection_type)
    if spec_bits:
        parts.append(" ".join(spec_bits))
    return " | ".join(p for p in parts if p and p != "-")


def format_display_summary(displays: Sequence, fallback_mode: str = "") -> str:
    """Ringkasan singkat satu baris untuk tabel identitas PDF (tanpa serial number monitor)."""
    if not displays:
        return fallback_mode or "-"
    panel = _to_panel(displays[0])
    head_parts = []
    if panel.diagonal_inches > 0:
        head_parts.append(f'{panel.diagonal_inches:.1f}"')
    if panel.resolution_text != "-":
        head_parts.append(panel.resolution_text.replace(" Hz", "Hz"))
    elif fallback_mode and fallback_mode != "-":
        head_parts.append(fallback_mode)
    head = " ".join(head_parts).strip()

    id_bits = [b for b in (panel.pnp_id, panel.panel_model) if b and b != "-"]
    id_str = " / ".join(dict.fromkeys(id_bits))
    if head and id_str:
        summary = f"{head} ({id_str})"
    else:
        summary = head or id_str or fallback_mode or "-"

    if len(summary) > 64:
        return summary[:61] + "..."
    return summary
