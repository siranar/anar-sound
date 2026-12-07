"""Reusable widgets: icons, logo, faders, pan knob, switches, status, ruler, waveform."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QByteArray, QLocale, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QProgressBar, QPushButton, QRadioButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from . import i18n
from .i18n import tr
from . import theme
from .dsp import SR
from .theme import P

DEC = "." if i18n.LANG == "en" else ","  # decimal separator

ICON_DIR = Path(__file__).parent / "icons"
DB_MIN = -60.0
DB_MAX = 12.0
FADER_MAX = 1000
FADER_ZERO = 500  # 0 dB sits in the middle of the fader
NEAR_SECONDS = 40  # at or below this much timeline on screen the lanes switch to the close-up look


# ---------------------------------------------------------------- dB helpers

def lin_to_db(v: float) -> float:
    return DB_MIN if v <= 10 ** (DB_MIN / 20) else max(DB_MIN, min(DB_MAX, 20 * math.log10(v)))


def db_to_lin(db: float) -> float:
    return 0.0 if db <= DB_MIN else 10 ** (db / 20)


def fader_to_db(pos: int) -> float:
    """Mixer-style taper: upper half is 0..+12 dB (fine steps), lower half -60..0 dB."""
    if pos <= 0:
        return DB_MIN
    if pos >= FADER_ZERO:
        return DB_MAX * (pos - FADER_ZERO) / (FADER_MAX - FADER_ZERO)
    return -DB_MIN * ((pos / FADER_ZERO) ** 0.5 - 1)


def db_to_fader(db: float) -> int:
    if db <= DB_MIN:
        return 0
    if db >= 0:
        return int(round(FADER_ZERO + db / DB_MAX * (FADER_MAX - FADER_ZERO)))
    return int(round(FADER_ZERO * (db / -DB_MIN + 1) ** 2))


def fmt_db(db: float) -> str:
    if db <= DB_MIN:
        return "−∞ dB"
    sign = "+" if db > 0.04 else ("−" if db < -0.04 else "")
    return f"{sign}{abs(db):.1f}".replace(".", DEC) + " dB"


def parse_db(text: str) -> float | None:
    t = text.lower().replace("db", "").replace("−", "-").replace(",", ".").replace(" ", "")
    if t in ("-∞", "-inf", "∞", "inf", "-"):
        return DB_MIN
    try:
        return float(t)
    except ValueError:
        return None


def fmt_num(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}".replace(".", DEC)


# ---------------------------------------------------------------- icons

_icon_cache: dict = {}


def icon(name: str, color: str | None = None, size: int = 18) -> QIcon:
    color = color or P["ink"]
    key = (name, color, size)
    if key not in _icon_cache:
        svg = (ICON_DIR / f"{name}.svg").read_text("utf-8").replace("currentColor", color)
        renderer = QSvgRenderer(QByteArray(svg.encode()))
        ic = QIcon()
        for scale in (1, 2):
            pm = QPixmap(size * scale, size * scale)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            renderer.render(p)
            p.end()
            pm.setDevicePixelRatio(scale)
            ic.addPixmap(pm)
        _icon_cache[key] = ic
    return _icon_cache[key]


def set_icon(b: QAbstractButton, name: str, size: int, role: str = "ink") -> None:
    """Icon that follows the theme. role: a palette key."""
    b._icon_spec = (name, size, role)
    b.setIcon(icon(name, P[role], size))
    b.setIconSize(QSize(size, size))
    if not getattr(b, "_icon_hooked", False):
        b._icon_hooked = True
        theme.on_change(lambda: set_icon(b, *b._icon_spec))


def icon_button(name: str, tip: str, size: int = 16, obj: str = "Icon") -> QToolButton:
    b = QToolButton()
    b.setObjectName(obj)
    set_icon(b, name, size)
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def logo_pixmap(size: int, ink: str | None = None, accent: str | None = None, scale: int = 2) -> QPixmap:
    """The mark drawn with paths: a circle cut into four bands, the second one in accent and
    pulled to the right. (Qt's SVG renderer ignores clip paths, so it is not drawn from SVG.)"""
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(scale)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 120, size / 120)
    circle = QPainterPath()
    circle.addEllipse(QPointF(60, 60), 48, 48)
    p.setPen(Qt.NoPen)
    for i in range(4):
        band = QPainterPath()
        band.addRect(QRectF(0, 12 + i * 26, 120, 18))
        shape = band.intersected(circle)
        if i == 1:
            shape.translate(14, 0)
            p.setBrush(QColor(accent or P["accent"]))
        else:
            p.setBrush(QColor(ink or P["ink"]))
        p.drawPath(shape)
    p.end()
    return pm


class Logo(QLabel):
    def __init__(self, size: int = 24):
        super().__init__()
        self._size = size
        self.setFixedSize(size, size)
        self.setAccessibleName("ANAR Sound")
        self.refresh()
        theme.on_change(self.refresh)

    def refresh(self):
        self.setPixmap(logo_pixmap(self._size))


def hline(name: str = "Rule") -> QFrame:
    f = QFrame()
    f.setObjectName(name)
    f.setFixedHeight(1)
    return f


def vline() -> QFrame:
    f = QFrame()
    f.setObjectName("VSep")
    f.setFixedWidth(1)
    return f


def label(text: str, obj: str = "", wrap: bool = False) -> QLabel:
    l = QLabel(text)
    if obj:
        l.setObjectName(obj)
    l.setWordWrap(wrap)
    return l


def tabular(w: QWidget) -> QWidget:
    f = QFont(w.font())
    f.setFeature(QFont.Tag("tnum"), 1)
    w.setFont(f)
    return w


def tab_focus_only(root: QWidget) -> None:
    """Buttons take focus from the keyboard (Tab) but not from a mouse click, so no focus ring
    is left behind after clicking."""
    for b in root.findChildren(QAbstractButton):
        if b.focusPolicy() == Qt.StrongFocus:
            b.setFocusPolicy(Qt.TabFocus)
    if isinstance(root, QAbstractButton) and root.focusPolicy() == Qt.StrongFocus:
        root.setFocusPolicy(Qt.TabFocus)


def repolish(w: QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


# ---------------------------------------------------------------- inputs

class DoubleSpinBox(QDoubleSpinBox):
    """Changes on mouse wheel only when focused, so scrolling the list is safe."""

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setLocale(QLocale(i18n.LANG))

    def wheelEvent(self, ev):
        if self.hasFocus():
            super().wheelEvent(ev)
        else:
            ev.ignore()


class ComboBox(QComboBox):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        from . import motion

        motion.smooth_scroll(self.view())

    def wheelEvent(self, ev):
        if self.hasFocus():
            super().wheelEvent(ev)
        else:
            ev.ignore()


class Segmented(QFrame):
    """A row of mutually exclusive buttons (WAV | FLAC | MP3). The ink block slides to the choice."""

    changed = Signal(object)

    def __init__(self, items: list[tuple[object, str]], small: bool = False, tips: dict | None = None):
        super().__init__()
        self.setObjectName("SegGroup")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict = {}
        self._rect = None  # QRectF of the ink block, animated
        for key, text in items:
            b = QPushButton(text)
            b.setObjectName("SegSmall" if small else "Seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setProperty("on", False)
            if tips and key in tips:
                b.setToolTip(tips[key])
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
            b.toggled.connect(lambda on, k=key: on and self._picked(k))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def value(self):
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return None

    def set_value(self, key, emit: bool = False):
        b = self.buttons.get(key)
        if b is None:
            return
        if not emit:
            b.blockSignals(True)
        b.setChecked(True)
        b.blockSignals(False)
        self._mark(key)
        self._rect = None
        self.update()

    def _mark(self, key):
        for k, b in self.buttons.items():
            on = k == key
            if b.property("on") != on:
                b.setProperty("on", on)
                repolish(b)

    def _target(self, key) -> QRectF:
        return QRectF(self.buttons[key].geometry())

    def _picked(self, key):
        from . import motion

        start = self._rect or (self._target(self._last) if getattr(self, "_last", None) in self.buttons else None)
        end = self._target(key)
        self._last = key
        if start is None or not self.isVisible():
            self._mark(key)
            self._rect = None
            self.update()
        else:
            switched = [False]

            def step(t):
                self._rect = QRectF(start.x() + (end.x() - start.x()) * t, end.y(),
                                    start.width() + (end.width() - start.width()) * t, end.height())
                if t >= 0.5 and not switched[0]:
                    switched[0] = True
                    self._mark(key)
                self.update()

            def done():
                self._mark(key)
                self._rect = None
                self.update()

            old = getattr(self, "_seg_anim", None)
            if old is not None:
                try:
                    old.stop()
                except RuntimeError:
                    pass
            self._seg_anim = motion.tween(self, 0.0, 1.0, motion.NORMAL, step, done)
        self.changed.emit(key)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        key = self.value()
        if key is None:
            return
        self._last = key
        r = self._rect or self._target(key)
        p = QPainter(self)
        p.fillRect(r, QColor(P["ink"]))
        p.end()


class Fader(QWidget):
    """2 px line, ink fill, 10 px square handle, a small notch at 0 dB."""

    valueChanged = Signal(int)

    def __init__(self, width: int | None = None):
        super().__init__()
        self._v = FADER_ZERO
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(48)
        self.setFixedHeight(20)
        if width:
            self.setFixedWidth(width)
        self.setSizePolicy(QSizePolicy.Expanding if not width else QSizePolicy.Fixed, QSizePolicy.Fixed)

    def value(self) -> int:
        return self._v

    def setValue(self, v: int):
        v = int(max(0, min(FADER_MAX, v)))
        if v != self._v:
            self._v = v
            self.update()
            if not self.signalsBlocked():
                self.valueChanged.emit(v)

    def _x(self, v):
        return 5 + (self.width() - 10) * v / FADER_MAX

    def _from_x(self, x):
        return int(round((x - 5) / max(1, self.width() - 10) * FADER_MAX))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, False)
        y = self.height() // 2
        x = self._x(self._v)
        p.fillRect(QRectF(5, y - 1, self.width() - 10, 2), QColor(P["rule"]))
        p.fillRect(QRectF(5, y - 1, x - 5, 2), QColor(P["ink"]))
        zx = self._x(FADER_ZERO)
        p.fillRect(QRectF(zx, y - 4, 1, 8), QColor(P["soft"]))
        p.fillRect(QRectF(x - 5, y - 5, 10, 10), QColor(P["ink"]))
        if self.hasFocus():
            p.setPen(QPen(QColor(P["accent"]), 1.5))
            p.drawRect(QRectF(x - 7, y - 7, 14, 14))
        p.end()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.setFocus()
            self.setValue(self._from_x(ev.position().x()))

    def mouseMoveEvent(self, ev):
        if ev.buttons() & Qt.LeftButton:
            v = self._from_x(ev.position().x())
            if abs(v - FADER_ZERO) < 12:  # small magnet at 0 dB
                v = FADER_ZERO
            self.setValue(v)

    def mouseDoubleClickEvent(self, _ev):
        self.setValue(FADER_ZERO)

    def wheelEvent(self, ev):
        if self.hasFocus():
            self.setValue(self._v + (20 if ev.angleDelta().y() > 0 else -20))
            ev.accept()
        else:
            ev.ignore()

    def keyPressEvent(self, ev):
        k = ev.key()
        if k in (Qt.Key_Right, Qt.Key_Up):
            self.setValue(self._v + 10)
        elif k in (Qt.Key_Left, Qt.Key_Down):
            self.setValue(self._v - 10)
        elif k == Qt.Key_Home:
            self.setValue(FADER_ZERO)
        else:
            super().keyPressEvent(ev)

    def focusInEvent(self, ev):
        self.update()
        super().focusInEvent(ev)

    def focusOutEvent(self, ev):
        self.update()
        super().focusOutEvent(ev)


class PanKnob(QWidget):
    """Round pan knob. Drag up/down or left/right, wheel when focused, double click: centre."""

    valueChanged = Signal(int)  # -100 .. 100

    def __init__(self, value: int = 0):
        super().__init__()
        self._v = value
        self._drag = None
        self.setFixedSize(30, 30)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.SizeVerCursor)
        self._tip()

    def value(self) -> int:
        return self._v

    def setValue(self, v: int):
        v = int(max(-100, min(100, v)))
        if v != self._v:
            self._v = v
            self._tip()
            self.update()
            self.valueChanged.emit(v)

    def _tip(self):
        v = self._v
        side = tr("orta") if v == 0 else (tr("sol {0}", abs(v)) if v < 0 else tr("sağ {0}", v))
        self.setToolTip(tr("Pan: {0}. Sürükle ya da ok tuşları; çift tık ortalar.", side))
        self.setAccessibleName(f"Pan {side}")

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(2.5, 2.5, 25, 25)
        p.setPen(QPen(QColor(P["accent"] if self.hasFocus() else P["rule"]), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r)
        ang = math.radians(-90 + self._v * 1.35)
        c = r.center()
        p.setPen(QPen(QColor(P["ink"]), 1.6, Qt.SolidLine, Qt.FlatCap))
        p.drawLine(QPointF(c.x() + math.cos(ang) * 3, c.y() + math.sin(ang) * 3),
                   QPointF(c.x() + math.cos(ang) * 10.5, c.y() + math.sin(ang) * 10.5))
        p.end()

    def mousePressEvent(self, ev):
        self.setFocus()
        self._drag = (ev.position(), self._v)

    def mouseMoveEvent(self, ev):
        if self._drag:
            start, v0 = self._drag
            d = (ev.position().x() - start.x()) - (ev.position().y() - start.y())
            self.setValue(round(v0 + d * 1.5))

    def mouseReleaseEvent(self, _ev):
        self._drag = None

    def mouseDoubleClickEvent(self, _ev):
        self.setValue(0)

    def wheelEvent(self, ev):
        if self.hasFocus():
            self.setValue(self._v + (5 if ev.angleDelta().y() > 0 else -5))
            ev.accept()
        else:
            ev.ignore()

    def keyPressEvent(self, ev):
        k = ev.key()
        if k in (Qt.Key_Right, Qt.Key_Up):
            self.setValue(self._v + 5)
        elif k in (Qt.Key_Left, Qt.Key_Down):
            self.setValue(self._v - 5)
        elif k in (Qt.Key_Home, Qt.Key_0):
            self.setValue(0)
        else:
            super().keyPressEvent(ev)

    def focusInEvent(self, ev):
        self.update()
        super().focusInEvent(ev)

    def focusOutEvent(self, ev):
        self.update()
        super().focusOutEvent(ev)


class DbEdit(QLineEdit):
    """Shows '−3,0 dB'; click, type a value and press Enter."""

    committed = Signal(float)

    def __init__(self, boxed: bool = False, width: int = 58):
        super().__init__()
        self.setObjectName("DbBox" if boxed else "DbText")
        self.setFixedWidth(width)
        self.setAlignment((Qt.AlignRight if boxed else Qt.AlignLeft) | Qt.AlignVCenter)
        self.setToolTip(tr("Ses seviyesi (dB). Tıkla, değer yaz, Enter'a bas."))
        tabular(self)
        self.returnPressed.connect(self._commit)
        self.editingFinished.connect(self._commit)
        self._db = 0.0

    def show_db(self, db: float):
        self._db = db
        if not self.hasFocus():
            self.setText(fmt_db(db))

    def _commit(self):
        v = parse_db(self.text())
        self.clearFocus()
        if v is not None:
            self.committed.emit(v)
        self.setText(fmt_db(self._db if v is None else max(DB_MIN, min(DB_MAX, v))))

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        QTimer.singleShot(0, self.selectAll)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.setText(fmt_db(self._db))
            self.clearFocus()
            return
        super().keyPressEvent(ev)


class VolumeControl(QWidget):
    """dB value + fader. master=True adds a boxed dB field and 'silence' / '0 dB' buttons."""

    changed = Signal(float)

    def __init__(self, value: float = 1.0, master: bool = False, slider_width: int | None = None):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.box = DbEdit(boxed=master, width=68 if master else 54)
        self.slider = Fader(slider_width)
        self.slider.setToolTip(tr("Ses seviyesi. Ortadaki çentik 0 dB, en sağ +12 dB. Çift tık: 0 dB"))
        lay.addWidget(self.box)
        lay.addWidget(self.slider, 0 if slider_width else 1)
        if master:
            self.btn_off = icon_button("speaker-x", tr("Sesi tamamen kapat"), 15)
            self.btn_reset = icon_button("reset", tr("0 dB'ye döndür"), 15)
            lay.addWidget(self.btn_off)
            lay.addWidget(self.btn_reset)
            self.btn_off.clicked.connect(lambda: self.set_db(DB_MIN, emit=True))
            self.btn_reset.clicked.connect(lambda: self.set_db(0.0, emit=True))
        self.box.committed.connect(lambda db: self.set_db(db, emit=True))
        self.slider.valueChanged.connect(lambda v: self.set_db(fader_to_db(v), emit=True, from_fader=True))
        self._db = None
        self.set_db(lin_to_db(value), emit=False)

    @property
    def db(self) -> float:
        return self._db

    def set_db(self, db: float, emit: bool = False, from_fader: bool = False):
        db = round(max(DB_MIN, min(DB_MAX, db)), 1)
        if db == self._db and not from_fader:
            return
        changed = db != self._db
        self._db = db
        self.box.show_db(db)
        if not from_fader:
            self.slider.blockSignals(True)
            self.slider.setValue(db_to_fader(db))
            self.slider.blockSignals(False)
            self.slider.update()
        if emit and changed:
            self.changed.emit(db_to_lin(db))


class ToggleSwitch(QAbstractButton):
    """36 × 20 switch: off rule, on ink. The knob slides."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(40, 24)
        self.setFocusPolicy(Qt.StrongFocus)
        self._t = 0.0  # 0 off .. 1 on
        self.toggled.connect(self._animate)

    def sizeHint(self):
        return QSize(40, 24)

    def setChecked(self, on: bool):
        self._instant = True  # set from code: no animation
        super().setChecked(on)
        self._instant = False
        self._t = 1.0 if on else 0.0
        self.update()

    def _animate(self, on: bool):
        from . import motion

        if getattr(self, "_instant", False) or not self.isVisible():
            self._t = 1.0 if on else 0.0
            self.update()
            return

        def step(v):
            self._t = v
            self.update()

        old = getattr(self, "_sw_anim", None)
        if old is not None:
            try:
                old.stop()
            except RuntimeError:
                pass
        self._sw_anim = motion.tween(self, self._t, 1.0 if on else 0.0, motion.NORMAL, step)

    @staticmethod
    def _mix(a: str, b: str, t: float) -> QColor:
        ca, cb = QColor(a), QColor(b)
        return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                      round(ca.blue() + (cb.blue() - ca.blue()) * t))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._t
        track = self._mix(P["rule"], P["ink"] if self.isEnabled() else P["faint"], t)
        r = QRectF(2, 2, 36, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, 10, 10)
        p.setBrush(QColor(P["sheet"]))
        p.drawEllipse(QRectF(4 + 16 * t, 4, 16, 16))
        if self.hasFocus():
            p.setPen(QPen(QColor(P["accent"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(1, 1, 38, 22), 11, 11)
        p.end()


class _AnimMark:
    """Shared drawing for the animated radio button and check box: text, a 14 px mark,
    border that darkens on hover, fill that grows when checked."""

    def _init_mark(self):
        self._t = 1.0 if self.isChecked() else 0.0
        self._h = 0.0
        self._kb_focus = False
        self.setCursor(Qt.PointingHandCursor)
        self.toggled.connect(self._mark_anim)

    def _run(self, slot: str, start, end, duration, step):
        """One animation per slot: a new one stops the old, so two never fight over the value."""
        from . import motion

        old = self.__dict__.get(slot)
        if old is not None:
            try:
                old.stop()
            except RuntimeError:
                pass
        self.__dict__[slot] = motion.tween(self, start, end, duration, step)

    def _mark_anim(self, on):
        def step(v):
            self._t = v
            self.update()

        self._run("_mk_anim", self._t, 1.0 if on else 0.0, 150, step)

    def _hover(self, to):
        def step(v):
            self._h = v
            self.update()

        self._run("_hv_anim", self._h, to, 120, step)

    def enterEvent(self, ev):
        if self.isEnabled():
            self._hover(1.0)
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._hover(0.0)
        super().leaveEvent(ev)

    def focusInEvent(self, ev):
        self._kb_focus = ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        super().focusInEvent(ev)

    def focusOutEvent(self, ev):
        self._kb_focus = False
        super().focusOutEvent(ev)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(24 + fm.horizontalAdvance(self.text()) + 2, max(22, fm.height() + 4))

    def minimumSizeHint(self):
        return self.sizeHint()

    @staticmethod
    def _mix(a, b, t):
        ca, cb = QColor(a), QColor(b)
        return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                      round(ca.blue() + (cb.blue() - ca.blue()) * t))

    def _paint(self, round_mark: bool):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        en = self.isEnabled()
        y = (self.height() - 14) / 2
        box = QRectF(0.5, y + 0.5, 13, 13)
        ink = P["ink"] if en else P["faint"]
        border = self._mix(P["soft"] if en else P["faint"], ink, max(self._t, self._h))
        if self._kb_focus and self.hasFocus():
            border = QColor(P["accent"])
        p.setPen(QPen(border, 1))
        p.setBrush(Qt.NoBrush)
        if round_mark:
            p.drawEllipse(box)
            r = 3.6 * self._t
            if r > 0.05:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(ink))
                p.drawEllipse(box.center(), r, r)
        else:
            p.drawRect(box)
            s = 14 * (0.35 + 0.65 * self._t)
            if self._t > 0.01:
                c = QColor(ink)
                c.setAlphaF(min(1.0, self._t * 1.4))
                p.setPen(Qt.NoPen)
                p.setBrush(c)
                p.drawRect(QRectF(box.center().x() - s / 2 + 0.5, box.center().y() - s / 2 + 0.5, s - 1, s - 1))
        p.setPen(QColor(P["ink"] if en else P["faint"]))
        p.setFont(self.font())
        p.drawText(QRectF(24, 0, self.width() - 24, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        p.end()


class RadioButton(_AnimMark, QRadioButton):
    def __init__(self, text: str):
        QRadioButton.__init__(self, text)
        self._init_mark()

    def paintEvent(self, _ev):
        self._paint(True)


class CheckBox(_AnimMark, QCheckBox):
    def __init__(self, text: str):
        QCheckBox.__init__(self, text)
        self._init_mark()

    def paintEvent(self, _ev):
        self._paint(False)


class TimeEdit(QLineEdit):
    """Shows the play position; click, type a time (1:23, 83, 1:23.5) and press Enter to jump there."""

    seek_requested = Signal(float)

    def __init__(self):
        super().__init__()
        self.setObjectName("TimeEdit")
        self.setFixedWidth(96)
        self.setAlignment(Qt.AlignCenter)
        self.setToolTip(tr("Tıkla, süre yaz (ör. 1:23 ya da 83) ve Enter'a bas: o noktadan devam eder"))
        self.setAccessibleName(tr("Konum"))
        tabular(self)
        self.returnPressed.connect(self._commit)
        self.setText("00:00")

    def show_time(self, seconds: float):
        if not self.hasFocus():
            s = int(max(0, seconds))
            self.setText(f"{s // 60:02d}:{s % 60:02d}")

    @staticmethod
    def parse(text: str) -> float | None:
        text = text.strip().replace(",", ".")
        if not text:
            return None
        try:
            parts = [float(p) for p in text.split(":")]
        except ValueError:
            return None
        sec = 0.0
        for p in parts:
            sec = sec * 60 + p
        return sec if sec >= 0 else None

    def _commit(self):
        sec = self.parse(self.text())
        self.clearFocus()
        if sec is not None:
            self.seek_requested.emit(sec)

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        QTimer.singleShot(0, self.selectAll)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.clearFocus()
            return
        super().keyPressEvent(ev)


class SeekLine(QWidget):
    """Thin line with a round knob: where we are in the whole project. Click or drag to jump."""

    seek = Signal(float)  # 0..1

    def __init__(self):
        super().__init__()
        self._frac = 0.0
        self.setFixedHeight(24)
        self.setMinimumWidth(80)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr("Tıkla ya da sürükle: o noktaya git"))
        self.setEnabled(False)

    def set_frac(self, f: float):
        f = max(0.0, min(1.0, f))
        if abs(f - self._frac) > 1e-4:
            self._frac = f
            self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, y = self.width(), self.height() / 2
        p.fillRect(QRectF(6, y - 1, w - 12, 2), QColor(P["rule"]))
        if self.isEnabled():
            x = 6 + (w - 12) * self._frac
            p.fillRect(QRectF(6, y - 1, x - 6, 2), QColor(P["ink"]))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(P["ink"]))
            p.drawEllipse(QPointF(x, y), 6, 6)
        p.end()

    def _emit(self, x):
        self.seek.emit(max(0.0, min(1.0, (x - 6) / max(1, self.width() - 12))))

    def mousePressEvent(self, ev):
        self._emit(ev.position().x())

    def mouseMoveEvent(self, ev):
        if ev.buttons() & Qt.LeftButton:
            self._emit(ev.position().x())


# ---------------------------------------------------------------- status

def smooth_value(bar: QProgressBar, value: int, duration: int = 260):
    """Progress lines glide to the new value instead of jumping."""
    from . import motion

    old = getattr(bar, "_glide", None)
    if old is not None:
        try:
            old.stop()
        except RuntimeError:
            pass
    if value < bar.value() or not bar.isVisible() or bar.maximum() == 0:
        bar.setValue(value)
        return
    bar._glide = motion.tween(bar, bar.value(), value, duration, lambda v: bar.setValue(int(v)))

class StatusStrip(QWidget):
    """'%42 · text' in a small line, with a 2 px progress line under it."""

    def __init__(self, width: int = 200):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        self.label = QLabel("")
        self.label.setObjectName("Status")
        tabular(self.label)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.setFixedWidth(width)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        row.addWidget(self.label, 1)
        self.cancel_btn = QPushButton(tr("İptal"))
        self.cancel_btn.setObjectName("StripCancel")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setToolTip(tr("Bu işlemi durdur"))
        self.cancel_btn.setFixedHeight(18)
        self.cancel_btn.hide()
        self.cancel_btn.clicked.connect(self._cancel_clicked)
        row.addWidget(self.cancel_btn)
        lay.addLayout(row)
        lay.addWidget(self.bar)
        self._cancel_fns: list = []
        self._jobs = 0
        self._text = ""
        self._frac = None
        self._msg_timer = QTimer(self)
        self._msg_timer.setSingleShot(True)
        self._msg_timer.timeout.connect(self._clear_message)
        self.setVisible(False)

    def set_cancel(self, fn):
        self._cancel_fns.append(fn)
        self.cancel_btn.show()
        self.cancel_btn.setEnabled(True)

    def _cancel_clicked(self):
        for fn in self._cancel_fns:
            fn()
        self._cancel_fns = []
        self.cancel_btn.setEnabled(False)
        self.set_text(tr("Durduruluyor"))

    def job_started(self, text: str, cancel=None):
        if cancel is not None:
            self.set_cancel(cancel)
        self._jobs += 1
        self._msg_timer.stop()
        self.bar.show()
        self.bar.setValue(0)
        self._frac = 0.0
        self.set_text(text)
        self.setVisible(True)

    def job_finished(self):
        self._jobs = max(0, self._jobs - 1)
        if self._jobs == 0:
            self._cancel_fns = []
            self.cancel_btn.hide()
            self.bar.hide()
            self._frac = None
            self.setVisible(False)

    def set_text(self, text: str):
        self._text = text
        shown = tr("%{0}", int(round(self._frac * 100))) + f" · {text}" if self._frac is not None else text
        fm = self.label.fontMetrics()
        room = self.width() - (self.cancel_btn.sizeHint().width() + 4 if self.cancel_btn.isVisible() else 0)
        self.label.setText(fm.elidedText(shown, Qt.ElideRight, max(40, room)))
        self.label.setToolTip(shown)

    def set_progress(self, frac: float):
        self._frac = max(0.0, min(1.0, frac))
        smooth_value(self.bar, int(self._frac * 1000))
        self.set_text(self._text)

    def message(self, text: str, ms: int = 6000):
        if self._jobs:
            return
        self.bar.hide()
        self._frac = None
        self.set_text(text)
        self.setVisible(True)
        self._msg_timer.start(ms)

    def _clear_message(self):
        if not self._jobs:
            self.setVisible(False)


# ---------------------------------------------------------------- timeline view

class View:
    """Visible part of the timeline, shared by all rulers and waveforms."""

    def __init__(self):
        self.start = 0  # samples
        self.length = 0  # 0 = whole project

    def span(self, total: int) -> tuple[int, int]:
        total = max(1, total)
        if self.length <= 0 or self.length >= total:
            return 0, total
        start = max(0, min(self.start, total - self.length))
        return start, self.length

    def zoom(self, factor: float, anchor: int, total: int):
        start, length = self.span(total)
        new_len = int(max(SR * 2, min(total, length / factor)))
        if new_len >= total:
            self.start, self.length = 0, 0
            return
        rel = (anchor - start) / max(1, length)
        self.start = int(anchor - rel * new_len)
        self.length = new_len
        self.start = max(0, min(self.start, total - new_len))

    def pan(self, delta: int, total: int):
        start, length = self.span(total)
        if self.length <= 0:
            return
        self.start = max(0, min(start + delta, total - length))


def _nice_step(seconds_per_px: float, min_px: int = 90) -> float:
    target = seconds_per_px * min_px
    for step in (0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600):
        if step >= target:
            return step
    return 1200


class Ruler(QWidget):
    """Time ruler; bar numbers too when the beat grid tool is on."""

    def __init__(self, win, song):
        super().__init__()
        self.win, self.song = win, song
        self.setFixedHeight(24)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr("Tıkla: bu noktaya git · Ctrl + tekerlek: yakınlaştır · Shift + tekerlek: kaydır"))

    def paintEvent(self, _ev):
        p = QPainter(self)
        w, h = self.width(), self.height()
        start, length = self.win.view.span(self.win.engine.length)
        p.setPen(QPen(QColor(P["rule"]), 1))
        p.drawLine(0, h - 1, w, h - 1)
        if length <= 0 or w <= 0:
            return
        sec_per_px = length / SR / w
        step = _nice_step(sec_per_px)
        f = QFont(self.font())
        f.setPixelSize(11)
        f.setFeature(QFont.Tag("tnum"), 1)
        p.setFont(f)
        t = math.floor(start / SR / step) * step
        end_sec = (start + length) / SR
        while t <= end_sec:
            x = int((t * SR - start) / length * w)
            if x >= 0:
                p.setPen(QPen(QColor(P["rule"]), 1))
                p.drawLine(x, h - 6, x, h)
                p.setPen(QColor(P["soft"]))
                m, s = divmod(t, 60)
                txt = f"{int(m)}:{s:04.1f}".replace(".", DEC) if step < 1 else f"{int(m)}:{int(s):02d}"
                p.drawText(x + 3, h - 8, txt)
            t += step
        if self.win.tools.get("beatgrid") and len(self.song.downbeats):
            times = self.song.to_playback_time(self.song.downbeats)
            min_gap = 26 * sec_per_px
            last = -1e9
            p.setPen(QColor(P["ink"]))
            for i, bt in enumerate(times, 1):
                x = int((bt * SR - start) / length * w)
                if 0 <= x <= w and bt - last >= min_gap:
                    p.drawText(x + 2, 10, str(i))
                    last = bt
        if self.win.engine.length:
            x = int((self.win.engine.pos - start) / length * w)
            if 0 <= x <= w:
                p.setPen(QPen(QColor(P["ink"]), 1))
                p.drawLine(x, 0, x, h)
        p.end()

    def mousePressEvent(self, ev):
        self.win.seek_from_x(ev.position().x(), self.width())

    def wheelEvent(self, ev):
        self.win.timeline_wheel(ev, self.width())


class Waveform(QWidget):
    """Far: one smooth filled envelope in the stem ink on paper.
    Near (≤ NEAR_SECONDS on screen): the lane takes a light stem tint with a darker top band, the wave is
    drawn from the samples in a vivid shade, with a thin centre line."""

    BAND = 14

    def __init__(self, win, song, stem):
        super().__init__()
        self.win, self.song, self.stem = win, song, stem
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)
        self._pix: QPixmap | None = None
        self._key = None
        self._mono = None

    def _cache_key(self):
        v = self.win.view.span(self.win.engine.length)
        return (self.width(), self.height(), self.devicePixelRatioF(), v, id(self.stem.audio), self.song.offset_sec,
                self.win.is_audible(self.song, self.stem), bool(self.win.tools.get("beatgrid")),
                self.song.applied_bpm, self.song.is_stale(self.stem), theme.MODE)

    def _columns(self, start: float, length: float, cols: int):
        """Per output column: (low, high) in -1..1, plus whether this came from raw samples."""
        spp = length / max(1, cols)
        song_start = self.song.offset_sec * SR
        edges = start - song_start + np.arange(cols + 1) * spp
        if spp >= SR / 100 * 2:  # far: precomputed max-abs envelope, 100 per second
            pk = self.stem.peaks
            idx = np.floor(edges / (SR / 100.0)).astype(np.int64)
            hi = self._reduce_max(pk, idx)
            return -hi, hi, False
        if self._mono is None or self._mono[0] is not self.stem.audio:
            self._mono = (self.stem.audio, self.stem.audio.mean(axis=0).astype(np.float32))
        mono = self._mono[1]
        idx = np.floor(edges).astype(np.int64)
        return self._reduce(mono, idx, np.minimum), self._reduce(mono, idx, np.maximum), True

    @staticmethod
    def _reduce_max(arr, idx):
        return Waveform._reduce(arr, idx, np.maximum)

    @staticmethod
    def _reduce(arr, idx, fn):
        n = len(arr)
        cols = len(idx) - 1
        out = np.zeros(cols, dtype=np.float32)
        if n == 0:
            return out
        a = idx[:-1]
        b = np.maximum(idx[1:], a + 1)
        ok = (b > 0) & (a < n)
        if not ok.any():
            return out
        a2 = np.clip(a[ok], 0, n - 1)
        b2 = np.clip(b[ok], 1, n)
        # reduceat over sorted, non-decreasing starts; each bucket is [a2[i], a2[i+1]) so we
        # reduce on the concatenation of explicit slices when buckets overlap or skip
        if np.all(b2[:-1] == a2[1:]):
            out[ok] = fn.reduceat(arr[a2[0]:b2[-1]], a2 - a2[0])
        else:
            out[ok] = [fn.reduce(arr[x:y]) for x, y in zip(a2, b2)]
        return out

    def _render(self):
        dpr = self.devicePixelRatioF()
        w, h = self.width(), self.height()
        pw, ph = max(1, int(w * dpr)), max(1, int(h * dpr))
        pix = QPixmap(pw, ph)
        pix.setDevicePixelRatio(dpr)
        start, length = self.win.view.span(self.win.engine.length)
        audible = self.win.is_audible(self.song, self.stem)
        stale = self.song.is_stale(self.stem)
        near = length / SR <= NEAR_SECONDS and audible and not stale
        tint, band, vivid = theme.lane(self.stem.source) if not self.stem.is_click else (P["paper"], P["rule"], P["soft"])
        pix.fill(QColor(tint if near else P["paper"]))
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        top = self.BAND if near else 0
        if near:
            p.fillRect(QRectF(0, 0, w, self.BAND), QColor(band))
        mid = top + (h - top) / 2
        amp = (h - top) / 2 - 4
        # beat grid behind the wave
        if self.win.tools.get("beatgrid") and len(self.song.beats):
            down = set(np.round(self.song.downbeats, 3).tolist())
            px_per_beat = w / max(1e-9, length / SR) * (60 / max(1.0, self.song.applied_bpm))
            for b in self.song.beats:
                t = self.song.to_playback_time(b) * SR
                x = (t - start) / length * w
                if 0 <= x < w:
                    is_down = round(float(b), 3) in down
                    if is_down or px_per_beat > 6:
                        p.setPen(QPen(QColor(P["faint"] if is_down else P["rule"]), 1))
                        p.drawLine(QPointF(x, top), QPointF(x, h))
        cols = max(1, int(w * dpr))
        lo, hi, raw = self._columns(start, length, cols)
        xs = np.arange(cols, dtype=np.float32) / dpr
        if raw:
            lo_y, hi_y = mid - hi * amp * 1.0, mid - lo * amp * 1.0
        else:
            env = np.minimum(1.0, hi) ** 0.7  # gentle curve: quiet parts stay visible
            if not near and len(env) > 2:  # smooth: [1 2 1] / 4
                env = np.convolve(np.pad(env, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
            lo_y, hi_y = mid - env * amp, mid + env * amp * 0.97
        if near:
            p.setPen(QPen(QColor(band), 1))
            p.drawLine(QPointF(0, mid), QPointF(w, mid))
        color = QColor(vivid if near else (self.stem.color if audible and not stale else P["faint"]))
        path = QPainterPath()
        path.moveTo(float(xs[0]), float(lo_y[0]))
        for x, y in zip(xs[1:], lo_y[1:]):
            path.lineTo(float(x), float(y))
        for x, y in zip(xs[::-1], hi_y[::-1]):
            path.lineTo(float(x), float(y))
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawPath(path)
        p.setPen(QPen(QColor(P["rule"]), 1))
        p.drawLine(QPointF(0, h - 0.5), QPointF(w, h - 0.5))
        if stale:
            p.setPen(QColor(P["soft"]))
            f = QFont(self.font())
            f.setPixelSize(13)
            p.setFont(f)
            p.drawText(QRectF(16, 0, w - 32, h), Qt.AlignVCenter | Qt.AlignLeft,
                       tr("Yeni tempo/ton bu kanala uygulanmadı · sesini açınca işlenir"))
        p.end()
        self._pix = pix

    def paintEvent(self, _ev):
        key = self._cache_key()
        if key != self._key or self._pix is None:
            self._render()
            self._key = key
        p = QPainter(self)
        p.drawPixmap(0, 0, self._pix)
        start, length = self.win.view.span(self.win.engine.length)
        if self.win.engine.length:
            x = (self.win.engine.pos - start) / length * self.width()
            if 0 <= x <= self.width():
                p.setPen(QPen(QColor(P["ink"]), 1))
                p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        p.end()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.win.seek_from_x(ev.position().x(), self.width())

    def wheelEvent(self, ev):
        self.win.timeline_wheel(ev, self.width())
