"""Kapasitas dan siklus baterai dari WMI (`root\\wmi`). Hanya boleh dipanggil dari thread SensorHub."""
import logging
from dataclasses import dataclass
from typing import Optional

from fixnow.sensors import wmi_pool

try:
    import wmi
except ImportError:
    wmi = None

log = logging.getLogger("fixnow.sensors")


@dataclass(frozen=True)
class BatteryData:
    design_capacity: int  # mWh
    full_charge_capacity: int  # mWh
    cycle_count: int

    @property
    def health_pct(self) -> float:
        return (self.full_charge_capacity / self.design_capacity) * 100.0

    @property
    def wear_pct(self) -> float:
        return max(0.0, 100.0 - self.health_pct)


def read_battery_wmi() -> Optional[BatteryData]:
    """Kapasitas desain, kapasitas penuh, dan siklus. None bila tidak ada baterai atau WMI tidak dapat diakses.

    Logika dipindah dari `BatteryHealthTab.update_battery_data` tanpa perubahan.
    """
    if not wmi:
        return None
    try:
        w_wmi = wmi_pool.connection("root\\wmi")
        static_list = w_wmi.BatteryStaticData()
        full_list = w_wmi.BatteryFullChargedCapacity()

        # Siklus hanya ada bila BIOS/BMS mendukung.
        cycle_count = 0
        try:
            cycle_list = getattr(w_wmi, "BatteryCycleCount", lambda: [])()
            if cycle_list and hasattr(cycle_list[0], "CycleCount"):
                cycle_count = int(cycle_list[0].CycleCount or 0)
        except Exception:
            log.debug("read_battery_wmi: siklus tidak terbaca", exc_info=True)
            cycle_count = 0

        if static_list and full_list:
            design_cap = int(static_list[0].DesignedCapacity or 0)
            full_cap = int(full_list[0].FullChargedCapacity or 0)
            if design_cap > 0 and full_cap > 0:
                return BatteryData(design_cap, full_cap, cycle_count)
    except Exception:
        log.warning("read_battery_wmi gagal", exc_info=True)
    return None
