"""wmi_pool: koneksi dipakai ulang per thread, dan namespace yang gagal tidak dicoba ulang tiap tick."""
import threading
import unittest
from unittest import mock

import wmi

from fixnow.sensors import wmi_pool


def _in_worker_thread(fn):
    """Jalankan fn di thread non-GUI (seperti SensorHub), kembalikan hasil atau lempar ulang galatnya."""
    box = {}

    def run():
        try:
            box["result"] = fn()
        except BaseException as exc:  # noqa: BLE001 - diteruskan ke thread uji
            box["error"] = exc
        finally:
            wmi_pool.release()

    t = threading.Thread(target=run, name="SensorHub-test")
    t.start()
    t.join(10)
    if "error" in box:
        raise box["error"]
    return box.get("result")


class FakeWmi:
    """Pengganti wmi.WMI: namespace di `missing` gagal seperti namespace OEM yang tidak terpasang."""

    def __init__(self, missing=()):
        self.missing = set(missing)
        self.calls = []

    def __call__(self, *args, namespace=wmi_pool.DEFAULT_NAMESPACE, **kwargs):
        self.calls.append(namespace)
        if namespace in self.missing:
            raise wmi.x_wmi("namespace tidak ada")
        return object()


class TestWmiPool(unittest.TestCase):
    def test_connection_is_reused_within_a_thread(self):
        fake = FakeWmi()
        with mock.patch.object(wmi, "WMI", fake):
            same = _in_worker_thread(lambda: wmi_pool.connection("root\\wmi") is wmi_pool.connection("root\\wmi"))
        self.assertTrue(same)
        self.assertEqual(fake.calls, ["root\\wmi"])

    def test_missing_namespace_is_not_reconnected_every_tick(self):
        fake = FakeWmi(missing={"root\\dcim\\sysman"})

        def ticks():
            errors = []
            for _ in range(5):
                try:
                    wmi_pool.connection("root\\dcim\\sysman")
                except Exception as exc:  # noqa: BLE001 - jenis galat diperiksa di bawah
                    errors.append(type(exc))
            return errors

        with mock.patch.object(wmi, "WMI", fake):
            errors = _in_worker_thread(ticks)
        self.assertEqual(fake.calls, ["root\\dcim\\sysman"], "namespace yang gagal dicoba ulang tiap tick")
        self.assertEqual(errors, [wmi.x_wmi] + [wmi_pool.NamespaceUnavailable] * 4)

    def test_failed_namespace_is_retried_after_the_backoff(self):
        fake = FakeWmi(missing={"root\\wmi"})
        clock = [1000.0]

        def scenario():
            with self.assertRaises(wmi.x_wmi):
                wmi_pool.connection("root\\wmi")
            clock[0] += wmi_pool.RETRY_FAILED_AFTER - 1
            with self.assertRaises(wmi_pool.NamespaceUnavailable):
                wmi_pool.connection("root\\wmi")
            fake.missing.clear()  # layanan WMI pulih
            clock[0] += 2
            conn = wmi_pool.connection("root\\wmi")
            return conn is wmi_pool.connection("root\\wmi")

        with mock.patch.object(wmi, "WMI", fake), mock.patch.object(wmi_pool.time, "monotonic", lambda: clock[0]):
            reused = _in_worker_thread(scenario)
        self.assertTrue(reused)
        self.assertEqual(fake.calls, ["root\\wmi", "root\\wmi"])

    def test_release_forgets_failures(self):
        fake = FakeWmi(missing={"root\\dcim\\sysman"})

        def scenario():
            with self.assertRaises(wmi.x_wmi):
                wmi_pool.connection("root\\dcim\\sysman")
            wmi_pool.release()
            with self.assertRaises(wmi.x_wmi):
                wmi_pool.connection("root\\dcim\\sysman")

        with mock.patch.object(wmi, "WMI", fake):
            _in_worker_thread(scenario)
        self.assertEqual(len(fake.calls), 2)


if __name__ == "__main__":
    unittest.main()
