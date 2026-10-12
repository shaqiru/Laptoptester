"""Koneksi WMI per thread.

Objek WMI/COM hanya boleh dipakai di thread tempat ia dibuat (apartment COM). Modul ini menjamin
`CoInitialize` dipanggil sekali per thread dan menyimpan satu koneksi per namespace, sehingga loop
sensor tidak membuat koneksi baru (50-300 ms) di setiap tick.
"""
import logging
import threading

log = logging.getLogger("fixnow.sensors")

DEFAULT_NAMESPACE = r"root\cimv2"

_local = threading.local()


def _state():
    if not hasattr(_local, "conns"):
        _local.conns = {}
        _local.com_initialized = False
    return _local


def _on_gui_thread() -> bool:
    return threading.current_thread() is threading.main_thread()


def ensure_com() -> None:
    """Panggil `CoInitialize` untuk thread ini bila belum. Thread utama sudah diinisialisasi oleh Qt."""
    st = _state()
    if st.com_initialized or _on_gui_thread():
        return
    import pythoncom

    pythoncom.CoInitialize()
    st.com_initialized = True


def connection(namespace: str = DEFAULT_NAMESPACE):
    """Koneksi WMI untuk namespace di thread pemanggil (dibuat sekali, lalu dipakai ulang)."""
    import wmi

    if _on_gui_thread():
        # Thread utama (uji, pustaka): objek COM tidak disimpan, dilepas segera seperti pemakaian wmi.WMI() biasa.
        return wmi.WMI() if namespace == DEFAULT_NAMESPACE else wmi.WMI(namespace=namespace)
    st = _state()
    ensure_com()
    conn = st.conns.get(namespace)
    if conn is None:
        conn = wmi.WMI() if namespace == DEFAULT_NAMESPACE else wmi.WMI(namespace=namespace)
        st.conns[namespace] = conn
    return conn


def release() -> None:
    """Lepas semua koneksi thread ini dan `CoUninitialize` bila kita yang menginisialisasi."""
    st = _state()
    st.conns.clear()
    if st.com_initialized:
        try:
            import pythoncom

            pythoncom.CoUninitialize()
        except Exception:  # noqa: BLE001 - penutupan thread tidak boleh melempar
            log.debug("CoUninitialize gagal", exc_info=True)
        st.com_initialized = False
