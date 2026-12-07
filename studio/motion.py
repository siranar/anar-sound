"""Short, light animations. Everything here is cheap: window opacity (done by the compositor),
small opacity effects that are removed when they finish, value tweens for custom-painted widgets,
and a thin tint layer on buttons that fades in on hover and press."""
from __future__ import annotations

from PySide6.QtCore import (
    QAbstractAnimation, QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QVariantAnimation,
)
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QDialog, QGraphicsOpacityEffect, QMenu, QWidget,
)

FAST = 120
NORMAL = 180
SLOW = 280
EASE = QEasingCurve.OutCubic

def enabled() -> bool:
    return True


def ms(duration: int) -> int:
    return duration if enabled() else 0


def _keep(owner: QObject, anim: QAbstractAnimation):
    """Animations need a Python reference until they finish."""
    lst = owner.__dict__.setdefault("_anims", []) if hasattr(owner, "__dict__") else []
    lst.append(anim)
    anim.finished.connect(lambda: anim in lst and lst.remove(anim))


def tween(owner: QObject, start: float, end: float, duration: int, on_value, on_done=None,
          easing=EASE) -> QVariantAnimation:
    a = QVariantAnimation(owner)
    a.setStartValue(float(start))
    a.setEndValue(float(end))
    a.setDuration(ms(duration))
    a.setEasingCurve(easing)
    a.valueChanged.connect(on_value)
    if on_done:
        a.finished.connect(on_done)
    _keep(owner, a)
    a.start(QAbstractAnimation.DeleteWhenStopped)
    if not enabled():
        on_value(float(end))
    return a


def fade_in(w: QWidget, duration: int = NORMAL, start: float = 0.0):
    """Opacity effect 0 → 1, removed at the end so the widget paints normally afterwards."""
    if not enabled():
        return
    old = getattr(w, "_fade_anim", None)
    if old is not None:
        try:
            old.stop()
        except RuntimeError:
            pass
    eff = QGraphicsOpacityEffect(w)
    eff.setOpacity(start)
    w.setGraphicsEffect(eff)

    def done():
        try:
            w.setGraphicsEffect(None)
        except RuntimeError:
            pass

    w._fade_anim = tween(w, start, 1.0, duration, eff.setOpacity, done)


def slide_in(w: QWidget, duration: int = NORMAL, dx: int = 14):
    """Content of a panel: fades in while moving the last few pixels from the right."""
    lay = w.layout()
    if lay is None:
        fade_in(w, duration)
        return
    base = getattr(w, "_base_margins", None)
    if base is None:
        m = lay.contentsMargins()
        base = (m.left(), m.top(), m.right(), m.bottom())
        w._base_margins = base
    eff = QGraphicsOpacityEffect(w)
    eff.setOpacity(0.0)
    w.setGraphicsEffect(eff)
    l, t, r, b = base

    def step(v):
        try:
            eff.setOpacity(v)
            off = int(round(dx * (1 - v)))
            lay.setContentsMargins(l + off, t, r - off, b)
        except RuntimeError:
            pass

    def done():
        try:
            lay.setContentsMargins(l, t, r, b)
            w.setGraphicsEffect(None)
        except RuntimeError:
            pass

    tween(w, 0.0, 1.0, duration, step, done)


def fade_out(w: QWidget, duration: int = FAST, on_done=None):
    if not enabled():
        if on_done:
            on_done()
        return
    eff = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(eff)

    def done():
        try:
            w.setGraphicsEffect(None)
        except RuntimeError:
            pass
        if on_done:
            on_done()

    tween(w, 1.0, 0.0, duration, eff.setOpacity, done)


def window_in(w: QWidget, rise: int = 0, duration: int = NORMAL):
    """Top-level window: opacity 0 → 1, optionally sliding a few pixels into place."""
    if not enabled():
        return
    w.setWindowOpacity(0.0)
    end = w.pos()
    if rise:
        w.move(end + QPoint(0, -rise))
    op = QPropertyAnimation(w, b"windowOpacity", w)
    op.setStartValue(0.0)
    op.setEndValue(1.0)
    op.setDuration(duration)
    op.setEasingCurve(EASE)
    _keep(w, op)
    op.start(QAbstractAnimation.DeleteWhenStopped)
    if rise:
        mv = QPropertyAnimation(w, b"pos", w)
        mv.setStartValue(end + QPoint(0, -rise))
        mv.setEndValue(end)
        mv.setDuration(duration)
        mv.setEasingCurve(EASE)
        _keep(w, mv)
        mv.start(QAbstractAnimation.DeleteWhenStopped)


def window_out(w: QWidget, then, duration: int = FAST):
    if not enabled():
        then()
        return
    op = QPropertyAnimation(w, b"windowOpacity", w)
    op.setStartValue(w.windowOpacity())
    op.setEndValue(0.0)
    op.setDuration(duration)
    op.setEasingCurve(QEasingCurve.InCubic)
    op.finished.connect(then)
    _keep(w, op)
    op.start(QAbstractAnimation.DeleteWhenStopped)


class _Shot(QWidget):
    """A still picture of a window that fades away; painted directly (cheaper than an effect)."""

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.pm = window.grab()
        self.op = 1.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(window.rect())
        self.show()
        self.raise_()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setOpacity(self.op)
        p.drawPixmap(0, 0, self.pm)
        p.end()


def crossfade(windows, change, duration: int = SLOW):
    """Picture of each window on top, make the change underneath and let it finish painting,
    then fade the pictures away."""
    windows = [w for w in (windows if isinstance(windows, (list, tuple)) else [windows]) if w is not None]
    visible = [w for w in windows if w.isVisible()]
    if not visible:
        change()
        return
    shots = [_Shot(w) for w in visible]
    QApplication.processEvents()
    change()
    QApplication.processEvents()  # new theme is painted under the pictures before they fade

    def step(v):
        for s in shots:
            s.op = v
            s.update()

    def done():
        for s in shots:
            s.deleteLater()

    tween(shots[0], 1.0, 0.0, duration, step, done, QEasingCurve.InOutQuad)


class _Cover(QWidget):
    """Paper-coloured layer over a widget, fading out: the widget appears without an opacity effect
    (an effect would redraw the whole widget, waveforms included, on every frame)."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.op = 1.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(host.rect())
        self.show()
        self.raise_()

    def paintEvent(self, _ev):
        from .theme import P

        c = QColor(P["paper"])
        c.setAlphaF(self.op)
        p = QPainter(self)
        p.fillRect(self.rect(), c)
        p.end()


def reveal(w: QWidget, duration: int = NORMAL):
    old = getattr(w, "_cover", None)
    if old is not None:
        try:
            old.deleteLater()
        except RuntimeError:
            pass
    cover = _Cover(w)
    w._cover = cover

    def step(v):
        try:
            cover.op = v
            cover.setGeometry(w.rect())
            cover.update()
        except RuntimeError:
            pass

    def done():
        try:
            cover.deleteLater()
        except RuntimeError:
            pass

    tween(cover, 1.0, 0.0, duration, step, done)


class _SmoothWheel(QObject):
    """Mouse wheel scrolls glide instead of jumping a notch at a time. Touchpads (pixel deltas)
    are already smooth and are left alone; Ctrl / Shift + wheel keep their own meaning."""

    def __init__(self, area):
        super().__init__(area)
        self.area = area
        self.target = None
        self.anim = None
        area.viewport().installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.Wheel:
            return False
        if ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier) or not ev.pixelDelta().isNull():
            return False
        dy = ev.angleDelta().y()
        bar = self.area.verticalScrollBar()
        if not dy or bar.maximum() <= 0:
            return False
        running = self.anim is not None and self.anim.state() == QAbstractAnimation.Running
        base = self.target if (running and self.target is not None) else bar.value()
        step = max(40, min(120, self.area.viewport().height() // 5))
        self.target = int(max(bar.minimum(), min(bar.maximum(), base - dy / 120 * step)))
        if self.anim is not None:
            try:
                self.anim.stop()
            except RuntimeError:
                pass
        self.anim = tween(bar, bar.value(), self.target, 200, lambda v: bar.setValue(int(round(v))))
        return True


def smooth_scroll(area):
    from PySide6.QtWidgets import QAbstractItemView

    if isinstance(area, QAbstractItemView):
        area.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    area._smooth = _SmoothWheel(area)


TEXT_BUTTONS = {"Nav", "Text", "Link", "StripCancel"}  # no box: the text colour changes instead
TINT_ROWS = {"ToolRow", "Recent", "OptionRow", "DbText", "TimeEdit"}


class _Tint(QWidget):
    """Transparent layer over a button: ink at a few percent, faded in on hover and press."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.level = 0.0
        self._anim = None
        self.setGeometry(host.rect())
        self.show()

    def go(self, level: float, duration: int):
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass

        def step(v):
            self.level = v
            self.update()

        self._anim = tween(self, self.level, level, duration, step)

    def paintEvent(self, _ev):
        if self.level <= 0.001:
            return
        from .theme import P

        host = self.parentWidget()
        c = QColor(P["ink"])
        c.setAlphaF(self.level)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        r = QRectF(self.rect())
        name = host.objectName()
        if name == "Play":
            p.drawEllipse(r)
        else:
            radius = 0 if name in ("Seg", "SegSmall", "Recent", "ToolRow", "OptionRow") else 2
            p.drawRoundedRect(r, radius, radius)
        p.end()


class _TextGlow:
    """Text-only buttons: the colour slides between its rest and hover colour."""

    @staticmethod
    def go(btn: QWidget, to_hover: bool, duration: int):
        from .theme import P

        rest = P["ink"] if btn.property("strong") else (P["ink"] if btn.objectName() == "Link" else P["soft"])
        hover = P["accent"] if btn.objectName() == "Link" else P["ink"]
        a, b = (rest, hover) if to_hover else (hover, rest)
        ca, cb = QColor(a), QColor(b)

        def step(t):
            c = QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                       round(ca.blue() + (cb.blue() - ca.blue()) * t))
            try:
                btn.setStyleSheet(f"color: {c.name()};")
            except RuntimeError:
                pass

        def done():
            if not to_hover:
                try:
                    btn.setStyleSheet("")
                except RuntimeError:
                    pass

        tween(btn, 0.0, 1.0, duration, step, done)


def _tint_of(w: QWidget) -> _Tint:
    t = getattr(w, "_tint", None)
    if t is None:
        t = _Tint(w)
        w._tint = t
    return t


class _WindowAnimator(QObject):
    """Fades in every menu, drop-down list, small popup and dialog when it appears."""

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Enter, QEvent.Leave, QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.Resize):
            self._button(obj, t)
        if t == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
            name = obj.metaObject().className()
            if isinstance(obj, QMenu) or name == "QComboBoxPrivateContainer" or obj.objectName() == "Popup":
                _safe(window_in, obj, 0, FAST + 20)
            elif isinstance(obj, QDialog) and not obj.property("no_anim"):
                _safe(window_in, obj, 0, NORMAL)
        return False


    @staticmethod
    def _button(obj, t):
        if not isinstance(obj, QWidget):
            return
        name = obj.objectName()
        is_button = isinstance(obj, QAbstractButton) and obj.metaObject().className() in ("QPushButton", "QToolButton")
        if not (is_button or name in TINT_ROWS):
            return
        if t == QEvent.Resize:
            tint = getattr(obj, "_tint", None)
            if tint is not None:
                tint.setGeometry(obj.rect())
            return
        if name in TEXT_BUTTONS:
            if t == QEvent.Enter and obj.isEnabled():
                _TextGlow.go(obj, True, FAST)
            elif t == QEvent.Leave:
                _TextGlow.go(obj, False, NORMAL)
            return
        if not obj.isEnabled():
            return
        if name in ("Seg", "SegSmall") and obj.property("on"):
            return
        tint = _tint_of(obj)
        tint.setGeometry(obj.rect())
        tint.raise_()
        hover = 0.09 if name in ("Card", "DbText", "TimeEdit") else 0.06
        if t == QEvent.Enter:
            tint.go(hover, FAST)
        elif t == QEvent.Leave:
            tint.go(0.0, NORMAL)
        elif t == QEvent.MouseButtonPress:
            tint.go(0.13, 60)
        elif t == QEvent.MouseButtonRelease:
            tint.go(hover if obj.underMouse() else 0.0, NORMAL)


def _safe(fn, *args):
    try:
        fn(*args)
    except RuntimeError:
        pass


_animator = None


def install(app: QApplication):
    global _animator
    from PySide6.QtCore import Qt

    app.setEffectEnabled(Qt.UI_AnimateMenu, False)
    app.setEffectEnabled(Qt.UI_FadeMenu, False)
    app.setEffectEnabled(Qt.UI_AnimateCombo, False)
    _animator = _WindowAnimator(app)
    app.installEventFilter(_animator)
