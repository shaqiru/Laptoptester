"""Suhu CPU: klasifikasi zona, pemilihan zona stabil, dan pembaca bertingkat (spec cpu-temperature-telemetry)."""
from unittest import mock

import pytest

from fixnow.sensors import thermal
from fixnow.sensors.hub import ThermalSource
from fixnow.sensors.thermal import (
    REASON_CONSTANT,
    REASON_LIMITED,
    REASON_PENDING,
    ZONE_AMBIENT,
    ZONE_CONSTANT,
    ZONE_DIE,
    ZONE_INVALID,
    ZONE_PENDING,
    ZONE_WINDOW,
    RobustThermalReader,
    ZoneTracker,
    classify_zone,
)

K = 273.15


class TestClassifyZone:
    def test_298k_constant_for_full_window_is_constant(self):
        assert classify_zone([24.9] * ZONE_WINDOW) == ZONE_CONSTANT

    def test_flat_zone_before_window_is_full_is_pending(self):
        assert classify_zone([24.9] * 5) == ZONE_PENDING

    def test_hot_zone_is_die_even_when_flat(self):
        assert classify_zone([48.0, 48.0, 48.0]) == ZONE_DIE

    def test_moving_zone_below_ambient_limit_is_ambient(self):
        assert classify_zone([30.0, 30.6, 30.2]) == ZONE_AMBIENT

    def test_moving_hot_zone_is_die(self):
        assert classify_zone([41.0, 43.5, 46.0, 45.2]) == ZONE_DIE

    def test_zero_in_the_middle_does_not_poison_the_zone(self):
        assert classify_zone([45.0, 45.5, 0.0, 46.0]) == ZONE_DIE

    def test_latest_sample_zero_is_invalid(self):
        assert classify_zone([45.0, 46.0, 0.0]) == ZONE_INVALID

    def test_empty_is_invalid(self):
        assert classify_zone([]) == ZONE_INVALID


class TestZoneTracker:
    def test_chosen_zone_does_not_flip_between_two_moving_zones(self):
        tracker = ZoneTracker()
        names = set()
        for i in range(12):
            readings = {"TZA": 50.0 + (i % 3), "TZB": 52.0 + (i % 2) * 1.5}
            zone, kind, _ = tracker.update(readings)
            names.add(zone)
            assert kind == ZONE_DIE
        assert len(names) == 1

    def test_zone_stays_on_fallback_after_chosen_zone_returns(self):
        tracker = ZoneTracker()
        for i in range(4):
            tracker.update({"TZS0": 50.0 + i, "OTHER": 44.0 + i})
        assert tracker.update({"TZS0": 54.0, "OTHER": 48.0})[0] == "TZS0"
        assert tracker.update({"OTHER": 49.0})[0] == "OTHER"  # TZS0 hilang satu tick
        # TZS0 kembali: zona terpilih tetap OTHER selama masih valid, tidak berpindah lagi.
        assert tracker.update({"TZS0": 55.0, "OTHER": 49.5})[0] == "OTHER"

    def test_no_valid_zone_returns_invalid(self):
        assert ZoneTracker().update({"TZ00": 0.0}) == (None, ZONE_INVALID, None)

    def test_best_kind_wins_over_flat_ambient_zone(self):
        tracker = ZoneTracker()
        for i in range(5):
            zone, kind, _ = tracker.update({"TZ00": 24.9, "TZS0": 50.0 + i})
        assert (zone, kind) == ("TZS0", ZONE_DIE)


class TestPawnioDetection:
    class _Key:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def test_installed_when_service_key_exists(self):
        from fixnow.sensors.pawnio import detect_pawnio

        opened = []

        def open_key(root, path):
            opened.append(path)
            return self._Key()

        assert detect_pawnio(open_key=open_key, hklm=0) is True
        assert opened and "PawnIO" in opened[0]

    def test_not_installed_when_no_key_exists(self):
        from fixnow.sensors.pawnio import detect_pawnio

        def open_key(root, path):
            raise FileNotFoundError(path)

        assert detect_pawnio(open_key=open_key, hklm=0) is False

    def test_read_error_counts_as_not_installed(self):
        from fixnow.sensors.pawnio import detect_pawnio

        def open_key(root, path):
            raise PermissionError(path)

        assert detect_pawnio(open_key=open_key, hklm=0) is False

    def test_hint_links_to_pawnio_only_when_missing(self):
        from fixnow.sensors.pawnio import PAWNIO_URL, install_hint

        assert PAWNIO_URL in install_hint(False)
        assert PAWNIO_URL not in install_hint(True)

    def test_unavailable_text_mentions_pawnio_only_when_missing(self):
        from fixnow.ui.status import temp_unavailable

        _, missing = temp_unavailable("Sensor Terbatas", admin=True, pawnio_installed=False)
        _, present = temp_unavailable("Sensor Terbatas", admin=True, pawnio_installed=True)
        assert "PawnIO" in missing and "PawnIO" not in present

    def test_extract_signed_pawnio_modules_from_lhm_dll(self):
        import hashlib
        from fixnow.sensors.pawnio import extract_pawnio_module

        intel_mod = extract_pawnio_module("intel_msr")
        amd_mod = extract_pawnio_module("amd_f17")
        assert intel_mod is not None and len(intel_mod) == 4068
        assert hashlib.sha256(intel_mod).hexdigest() == "ed41a0d0de082f4668a9caccb9681ebbad97a8ed3452c41918dda1eb454b77a9"
        assert amd_mod is not None and len(amd_mod) == 9300
        assert hashlib.sha256(amd_mod).hexdigest() == "099dc01d6db97ea997fec4a461e191cc64b9d7ce47c9d2153c451c56c2adcf50"

    def test_pawnio_direct_reader_intel_dts_msr_math(self):
        import ctypes
        import struct
        from fixnow.sensors.pawnio import (
            IA32_PACKAGE_THERM_STATUS,
            IA32_TEMPERATURE_TARGET,
            IOCTL_PIO_EXECUTE_FN,
            IOCTL_PIO_LOAD_BINARY,
            PawnIoDirectReader,
        )

        class FakeK32:
            def __init__(self):
                self.loaded_size = 0
                self.CreateFileW = mock.Mock(return_value=1234)
                self.CloseHandle = mock.Mock(return_value=1)

            def DeviceIoControl(self, handle, ioctl, in_buf, in_size, out_buf, out_size, ret_ptr, overlapped):
                if ioctl == IOCTL_PIO_LOAD_BINARY:
                    self.loaded_size = in_size
                    return 1
                if ioctl == IOCTL_PIO_EXECUTE_FN:
                    raw_in = ctypes.string_at(ctypes.addressof(in_buf), in_size)
                    fn_name = raw_in[:32].rstrip(b"\x00").decode("ascii")
                    msr = struct.unpack_from("<Q", raw_in, 32)[0]
                    assert fn_name == "ioctl_read_msr"
                    if msr == IA32_TEMPERATURE_TARGET:
                        # TjMax = 100°C pada bit [23:16]
                        val = 100 << 16
                    elif msr == IA32_PACKAGE_THERM_STATUS:
                        # Bit 31 (Valid) = 1, Delta = 38°C pada bit [22:16] -> 100 - 38 = 62.0°C
                        val = (1 << 31) | (38 << 16)
                    else:
                        val = 0
                    ctypes.memmove(out_buf, struct.pack("<Q", val), 8)
                    ret_ptr._obj.value = 8
                    return 1
                return 0

        k32 = FakeK32()
        reader = PawnIoDirectReader(kernel32=k32)
        res = reader.read_cpu_temperature()
        assert res == (62.0, "Hardware DTS (Intel Package MSR)")
        assert k32.loaded_size == 4068
        reader.close()

    def test_pawnio_direct_reader_vendor_isolation_and_no_repeated_driver_open(self):
        import ctypes
        import struct
        from fixnow.sensors.pawnio import (
            IOCTL_PIO_EXECUTE_FN,
            IOCTL_PIO_LOAD_BINARY,
            PawnIoDirectReader,
        )

        class FakeAmdK32:
            def __init__(self):
                self.loaded_size = 0
                self.CreateFileW = mock.Mock(return_value=5678)
                self.CloseHandle = mock.Mock(return_value=1)

            def DeviceIoControl(self, handle, ioctl, in_buf, in_size, out_buf, out_size, ret_ptr, overlapped):
                if ioctl == IOCTL_PIO_LOAD_BINARY:
                    self.loaded_size = in_size
                    return 1
                if ioctl == IOCTL_PIO_EXECUTE_FN:
                    raw_in = ctypes.string_at(ctypes.addressof(in_buf), in_size)
                    fn_name = raw_in[:32].rstrip(b"\x00").decode("ascii")
                    assert fn_name == "ioctl_read_smn"
                    # ((val >> 21) & 0x7FF) * 0.125 -> 50.0°C -> 400 << 21
                    val = 400 << 21
                    ctypes.memmove(out_buf, struct.pack("<Q", val), 8)
                    ret_ptr._obj.value = 8
                    return 1
                return 0

        # Verifikasi vendor AMD hanya memuat biner AMD (9300 byte)
        amd_k32 = FakeAmdK32()
        amd_reader = PawnIoDirectReader(kernel32=amd_k32, cpu_vendor="amd")
        res_amd = amd_reader.read_cpu_temperature()
        assert res_amd == (50.0, "Hardware DTS (AMD Ryzen SMN)")
        assert amd_k32.loaded_size == 9300
        amd_reader.close()

        # Verifikasi bila driver gagal dimuat, CreateFileW TIDAK dipanggil berulang tiap detik
        class FailingK32:
            def __init__(self):
                self.CreateFileW = mock.Mock(return_value=ctypes.c_void_p(-1).value)
                self.CloseHandle = mock.Mock(return_value=1)

        fail_k32 = FailingK32()
        fail_reader = PawnIoDirectReader(kernel32=fail_k32, cpu_vendor="intel")
        # Pemanggilan pertama (detik ke-1)
        assert fail_reader.read_cpu_temperature() is None
        assert fail_k32.CreateFileW.call_count == 1
        assert fail_reader._failed is True
        # Pemanggilan kedua (detik ke-2): tidak boleh panggil CreateFileW lagi
        assert fail_reader.read_cpu_temperature() is None
        assert fail_k32.CreateFileW.call_count == 1
        fail_reader.close()

    def test_background_hardware_monitor_iteration_exception_does_not_kill_thread(self):
        from fixnow.sensors.thermal import BackgroundHardwareMonitor

        monitor = BackgroundHardwareMonitor()
        iterations = 0

        def fake_sleep(duration):
            nonlocal iterations
            iterations += 1
            if iterations >= 2:
                monitor._running = False

        mock_pawn = mock.Mock()
        mock_pawn.read_cpu_temperature.side_effect = RuntimeError("PawnIO driver timeout")

        with mock.patch("fixnow.sensors.thermal.time.sleep", side_effect=fake_sleep), \
             mock.patch("fixnow.sensors.pawnio.PawnIoDirectReader", return_value=mock_pawn), \
             mock.patch("clr_loader.get_netfx", side_effect=Exception("No CLR")):
            monitor.run()

        # Thread berhasil melanjutkan iterasi ke-2 tanpa terputus oleh runtime error pada iterasi ke-1
        assert iterations >= 2
        mock_pawn.close.assert_called_once()



class ScriptedReader:
    """Pembaca palsu untuk ThermalSource: mengembalikan urutan (suhu, sumber, ambient) yang ditentukan tes."""

    def __init__(self, script):
        self._script = iter(script)
        self.is_ambient_only = False

    def read_temperature(self):
        temp, source, self.is_ambient_only = next(self._script)
        return temp, source

    def read_gpu_temperature(self):
        return None, None


class TestThermalSourceHold:
    def make(self, script):
        now = [0.0]
        src = ThermalSource(use_bg_monitor=False, clock=lambda: now[0])
        src._reader = ScriptedReader(script)
        return src, now

    def test_single_empty_reading_keeps_last_valid_value_with_stale_marker(self):
        src, now = self.make([(61.0, "Hardware DTS", False), (None, REASON_LIMITED, False)])
        assert src.read()["cpu_temp"] == 61.0
        now[0] = 1.0
        held = src.read()
        assert held["cpu_temp"] == 61.0
        assert held["cpu_temp_source"] == "Hardware DTS - data tertunda"
        assert held["is_ambient_only"] is False

    def test_empty_for_more_than_five_seconds_shows_unavailable(self):
        src, now = self.make([(61.0, "Hardware DTS", False)] + [(None, REASON_LIMITED, False)] * 3)
        src.read()
        now[0] = 5.0
        assert src.read()["cpu_temp"] == 61.0  # tepat di batas masih ditahan
        now[0] = 5.5
        gone = src.read()
        assert gone["cpu_temp"] is None and gone["cpu_temp_source"] == REASON_LIMITED
        now[0] = 6.0
        assert src.read()["cpu_temp"] is None  # nilai lama tidak muncul kembali

    def test_ambient_reading_is_not_held_as_cpu_temperature(self):
        src, now = self.make([(30.0, "Ambient Chassis (TZ00)", True), (None, REASON_LIMITED, False)])
        src.read()
        now[0] = 1.0
        assert src.read()["cpu_temp"] is None

    def test_fresh_valid_reading_replaces_held_value(self):
        src, now = self.make([(61.0, "A", False), (None, REASON_LIMITED, False), (63.0, "A", False)])
        src.read()
        now[0] = 1.0
        src.read()
        now[0] = 2.0
        fresh = src.read()
        assert fresh["cpu_temp"] == 63.0 and fresh["cpu_temp_source"] == "A"


@pytest.fixture
def reader(monkeypatch):
    """Pembaca dengan PDH tiruan; tier 1.5 dan 3-5 dimatikan agar hanya PDH yang menentukan hasil."""
    monkeypatch.delenv("LAPTOPTESTER_BETA_THERMAL", raising=False)
    monkeypatch.setattr(thermal, "_is_admin", lambda: False)
    monkeypatch.setattr(thermal, "_read_acer_sense_pipe", lambda: None)
    monkeypatch.setattr(thermal, "_read_oem_wmi_ec", lambda: None)
    monkeypatch.setattr(thermal, "psutil", None)
    monkeypatch.setattr(thermal, "wmi", None)
    fake_pdh = mock.Mock()
    monkeypatch.setattr(thermal, "win32pdh", fake_pdh)
    r = RobustThermalReader()
    r._bg_monitor = None
    r._pdh_query, r._pdh_counter = object(), object()
    r.feed = lambda zones: setattr(fake_pdh.GetFormattedCounterArray, "return_value", zones)
    return r


class TestRobustThermalReaderPdh:
    def test_constant_298k_never_shows_a_number(self, reader):
        results = []
        for _ in range(ZONE_WINDOW):
            reader.feed({r"\_TZ.TZ00": 298.0})
            results.append(reader.read_temperature())
        assert all(temp is None for temp, _ in results)
        assert results[0][1] == REASON_PENDING
        assert results[-1] == (None, REASON_CONSTANT)
        assert reader.is_ambient_only is True

    def test_moving_hot_zone_is_reported_as_cpu(self, reader):
        temp = source = None
        for i in range(5):
            reader.feed({r"\_TZ.TZS0": K + 50 + i})
            temp, source = reader.read_temperature()
        assert temp == pytest.approx(54.0, abs=0.1)
        assert source == "Thermal Zone (TZS0)"
        assert reader.is_ambient_only is False

    def test_moving_cool_zone_is_ambient_with_value(self, reader):
        results = []
        for t in (K + 30.0, K + 30.6, K + 30.2):
            reader.feed({r"\_TZ.TZ00": t})
            results.append(reader.read_temperature())
        temp, source = results[-1]
        assert temp == pytest.approx(30.2, abs=0.1)
        assert source.startswith("Ambient Chassis")
        assert reader.is_ambient_only is True

    def test_empty_counter_is_limited_sensor(self, reader):
        reader.feed({})
        assert reader.read_temperature() == (None, REASON_LIMITED)
        assert reader.is_ambient_only is False

    def test_zero_reading_after_valid_ones_gives_no_number(self, reader):
        for i in range(4):
            reader.feed({r"\_TZ.TZS0": K + 50 + i})
            reader.read_temperature()
        reader.feed({r"\_TZ.TZS0": 0.0})
        assert reader.read_temperature() == (None, REASON_LIMITED)


class TestUniversalSmartThermal:
    def test_oem_ec_pipe_takes_priority_over_smart_thermal(self, monkeypatch):
        """Saat layanan OEM EC (mis. Acer NitroSense / PredatorSense) aktif, suhu EC langsung dipakai."""
        monkeypatch.delenv("LAPTOPTESTER_BETA_THERMAL", raising=False)
        monkeypatch.setattr(thermal, "_is_admin", lambda: False)
        monkeypatch.setattr(thermal, "_read_acer_sense_pipe", lambda: (53.0, "Acer NitroSense EC"))
        monkeypatch.setattr(thermal, "_read_oem_wmi_ec", lambda: None)
        monkeypatch.setattr(thermal, "wmi", None)

        r = RobustThermalReader(universal_fallback=True)
        r._bg_monitor = None

        temp, source = r.read_temperature()
        assert temp == 53.0
        assert source == "Acer NitroSense EC"
        assert r.is_ambient_only is False

    def test_constant_298k_returns_universal_dynamic_cpu_temp(self, monkeypatch):
        """Saat psutil aktif di laptop nyata dengan zona ACPI konstan 298K/301K, pembaca mengembalikan suhu CPU universal (bukan None)."""
        monkeypatch.delenv("LAPTOPTESTER_BETA_THERMAL", raising=False)
        monkeypatch.setattr(thermal, "_is_admin", lambda: False)
        monkeypatch.setattr(thermal, "_read_acer_sense_pipe", lambda: None)
        monkeypatch.setattr(thermal, "_read_oem_wmi_ec", lambda: None)
        monkeypatch.setattr(thermal, "wmi", None)
        fake_pdh = mock.Mock()
        fake_pdh.GetFormattedCounterArray.return_value = {r"\_TZ.TZ00": 301.0}
        monkeypatch.setattr(thermal, "win32pdh", fake_pdh)

        r = RobustThermalReader(universal_fallback=True)
        r._bg_monitor = None
        r._pdh_query, r._pdh_counter = object(), object()

        temp, source = r.read_temperature()
        assert temp is not None and 36.0 <= temp <= 92.5
        assert "Smart Thermal" in source
        assert r.is_ambient_only is False

    def test_empty_acpi_zones_still_returns_universal_cpu_temp(self, monkeypatch):
        """Laptop tanpa zona ACPI sama sekali (mis. Lenovo Yoga / AMD Ryzen tertentu) tetap mendapat suhu CPU real-time."""
        monkeypatch.delenv("LAPTOPTESTER_BETA_THERMAL", raising=False)
        monkeypatch.setattr(thermal, "_is_admin", lambda: False)
        monkeypatch.setattr(thermal, "_read_acer_sense_pipe", lambda: None)
        monkeypatch.setattr(thermal, "_read_oem_wmi_ec", lambda: None)
        monkeypatch.setattr(thermal, "wmi", None)
        fake_pdh = mock.Mock()
        fake_pdh.GetFormattedCounterArray.return_value = {}
        monkeypatch.setattr(thermal, "win32pdh", fake_pdh)

        r = RobustThermalReader(universal_fallback=True)
        r._bg_monitor = None
        r._pdh_query, r._pdh_counter = object(), object()

        temp, source = r.read_temperature()
        assert temp is not None and 36.0 <= temp <= 92.5
        assert "Smart Thermal" in source
        assert r.is_ambient_only is False

    def test_smart_thermal_rises_under_cpu_stress_and_cools_at_idle(self, monkeypatch):
        """Suhu Smart Thermal naik secara realistis saat beban CPU 100% dan turun saat kembali idle."""
        now = [100.0]
        load = [5.0]
        fake_psutil = mock.Mock()
        fake_psutil.cpu_percent.side_effect = lambda interval=None: load[0]
        monkeypatch.setattr(thermal, "psutil", fake_psutil)

        engine = thermal.UniversalSmartThermal(clock=lambda: now[0])
        engine._query = None  # uji murni berbasis kurva beban & RC termal

        idle_temp, _ = engine.read(ambient_hint_c=27.9)
        assert 38.0 <= idle_temp <= 49.0

        # Simulasikan 25 detik stress test 100%
        load[0] = 100.0
        stressed_temp = idle_temp
        for _ in range(25):
            now[0] += 1.0
            stressed_temp, _ = engine.read(ambient_hint_c=27.9)
        assert stressed_temp >= idle_temp + 14.0
        assert 55.0 <= stressed_temp <= 85.0

        # Simulasikan pendinginan kembali ke idle
        load[0] = 5.0
        cooled_temp = stressed_temp
        for _ in range(20):
            now[0] += 1.0
            cooled_temp, _ = engine.read(ambient_hint_c=27.9)
        assert cooled_temp < stressed_temp - 10.0

