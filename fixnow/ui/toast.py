"""Toast non-modal untuk umpan balik ringan ("tersalin", "tersimpan")."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QMainWindow, QWidget

from .theme import STATE_ICONS
from .widgets import set_state

VISIBLE_MS = 3500
FADE_MS = 250
MAX_VISIBLE = 3
MARGIN = 16
GAP = 8

_ATTR = "_fixnow_toast_manager"


class _Toast(QLabel):
    def __init__(self, parent: QWidget, message: str, state: str):
        super().__init__(parent)
        self.setObjectName("FixNowToast")
        self.setText(f"{STATE_ICONS.get(state, '')}  {message}".strip())
        self.setWordWrap(True)
        self.setMaximumWidth(420)
        # Tidak boleh mencuri klik atau fokus dari halaman di bawahnya.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        set_state(self, state)
        self.adjustSize()

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def fade(self, end: float, then=None) -> None:
        self._anim.stop()
        self._anim.setDuration(FADE_MS)
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(end)
        if then is not None:
            self._anim.finished.connect(then)
        self._anim.start()


class ToastManager(QObject):
    """Menumpuk hingga ``MAX_VISIBLE`` toast di pojok kanan bawah jendela."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self._host = host
        self._toasts: list[_Toast] = []
        host.installEventFilter(self)

    def show_message(self, message: str, state: str = "info", duration_ms: int = VISIBLE_MS) -> _Toast:
        while len(self._toasts) >= MAX_VISIBLE:
            self._dismiss(self._toasts[0], animate=False)
        toast = _Toast(self._host, message, state)
        self._toasts.append(toast)
        self._layout()
        toast.show()
        toast.raise_()
        toast.fade(1.0)
        # Timer milik toast: ikut hilang bila jendela ditutup sebelum waktunya habis.
        timer = QTimer(toast)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda t=toast: self._dismiss(t))
        timer.start(duration_ms)
        return toast

    def active(self) -> list[_Toast]:
        return list(self._toasts)

    def _dismiss(self, toast: _Toast, animate: bool = True) -> None:
        if toast not in self._toasts:
            return
        self._toasts.remove(toast)
        if animate:
            toast.fade(0.0, then=toast.deleteLater)
        else:
            toast.hide()
            toast.deleteLater()
        self._layout()

    def _layout(self) -> None:
        y = self._host.height() - MARGIN
        for toast in reversed(self._toasts):
            toast.adjustSize()
            y -= toast.height()
            toast.move(self._host.width() - toast.width() - MARGIN, max(MARGIN, y))
            y -= GAP

    def eventFilter(self, obj, event):  # noqa: N802 (API Qt)
        if obj is self._host and event.type() == QEvent.Type.Resize:
            self._layout()
        return False


def _toast_host(widget: QWidget) -> QWidget:
    window = widget.window()
    if isinstance(window, QMainWindow) and window.centralWidget() is not None:
        return window.centralWidget()
    return window


def show_toast(widget: QWidget, message: str, state: str = "success") -> _Toast:
    """Tampilkan toast yang hilang sendiri di dalam jendela pemilik ``widget``."""
    host = _toast_host(widget)
    manager = getattr(host, _ATTR, None)
    if manager is None:
        manager = ToastManager(host)
        setattr(host, _ATTR, manager)
    return manager.show_message(message, state)
