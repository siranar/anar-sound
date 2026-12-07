"""Small windows: stem selection, progress."""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QFrame, QGridLayout, QHBoxLayout, QProgressBar, QPushButton, QRadioButton, QVBoxLayout,
    QWidget,
)

from .i18n import tr
from .model import ALL_PARTS, PRESET_4, PRESET_6
from .widgets import CheckBox, RadioButton, label, smooth_value, tab_focus_only, tabular

PART_HINT = {
    "vocals": tr("Vokal"), "drums": tr("Davul"), "bass": tr("Bas"), "guitar": tr("Gitar"), "piano": tr("Piyano"), "other": tr("Diğer"),
}
INDENT = 38


def buttons(primary: QPushButton, secondary: QPushButton | None = None, extra=None) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(10)
    row.addStretch(1)
    for w in (extra or []):
        row.addWidget(w)
    if secondary is not None:
        row.addWidget(secondary)
    row.addWidget(primary)
    return row


class Dialog(QDialog):
    """Common frame: serif title, 28/32 px padding."""

    def __init__(self, parent, title: str, width: int):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(width)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(32, 28, 32, 24)
        self.root.setSpacing(18)
        self.head = label(title, "WindowTitle")
        self.root.addWidget(self.head)

    def showEvent(self, ev):
        tab_focus_only(self)
        super().showEvent(ev)


class OptionRow(QFrame):
    def __init__(self, radio: QRadioButton, sub: str):
        super().__init__()
        self.setObjectName("OptionRow")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 12, 0, 12)
        lay.setSpacing(2)
        lay.addWidget(radio)
        s = label(sub, "Soft")
        s.setContentsMargins(24, 0, 0, 0)
        s.setWordWrap(True)
        lay.addWidget(s)
        self.radio = radio

    def mousePressEvent(self, ev):
        self.radio.setChecked(True)
        self.radio.setFocus()


class StemChoiceDialog(Dialog):
    """Asked after picking a song (and from the + button): which parts to split into."""

    def __init__(self, parent, title: str, files: list[str] | None = None, current: list[str] | None = None):
        super().__init__(parent, title, 560)
        self.settings = QSettings("StemStudio", "StemStudio")
        if files:
            names = ", ".join(Path(f).name if Path(f).suffix else f for f in files[:3])
            if len(files) > 3:
                names += tr(" ve {0} şarkı daha", len(files) - 3)
            fl = label(names, "Soft", wrap=True)
            self.root.addWidget(fl)
            self.root.setSpacing(18)

        self.r4 = RadioButton(tr("4 parça"))
        self.r6 = RadioButton(tr("6 parça"))
        self.rc = RadioButton(tr("Kendim seçeyim"))
        group = QButtonGroup(self)
        opts = QWidget()
        ol = QVBoxLayout(opts)
        ol.setContentsMargins(0, 0, 0, 0)
        ol.setSpacing(0)
        top = QFrame()
        top.setObjectName("Rule")
        top.setFixedHeight(1)
        ol.addWidget(top)
        for r, sub in ((self.r4, tr("vokal, davul, bas, diğer")),
                       (self.r6, tr("vokal, davul, bas, gitar, piyano, diğer")),
                       (self.rc, tr("istediğin parçalar, geri kalanı Diğer'de toplanır"))):
            group.addButton(r)
            ol.addWidget(OptionRow(r, sub))
        self.root.addWidget(opts)

        self.custom = QWidget()
        grid = QGridLayout(self.custom)
        grid.setContentsMargins(INDENT, 0, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)
        self.checks: dict[str, CheckBox] = {}
        for i, part in enumerate(ALL_PARTS):
            cb = CheckBox(PART_HINT[part])
            self.checks[part] = cb
            grid.addWidget(cb, i // 3, i % 3)
            cb.toggled.connect(self._update)
        self.root.addWidget(self.custom)

        self.note = label("", "Soft", wrap=True)
        self.note.setContentsMargins(INDENT, 0, 0, 0)
        self.note.setMinimumHeight(self.note.fontMetrics().lineSpacing() * 2 + 4)  # no jumping
        self.root.addWidget(self.note)
        self.root.addStretch(1)

        cancel = QPushButton(tr("Vazgeç"))
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton(tr("Ayır"))
        self.ok.setObjectName("Primary")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._accept)
        self.root.addLayout(buttons(self.ok, cancel))

        sel = current or (self.settings.value("last_selection", ",".join(PRESET_4)) or "").split(",")
        sel = [p for p in ALL_PARTS if p in sel] or PRESET_4
        self._custom_sel = sel[:]
        for p, cb in self.checks.items():
            cb.setChecked(p in sel)
        (self.r4 if sel == PRESET_4 else self.r6 if sel == PRESET_6 else self.rc).setChecked(True)
        for r in (self.r4, self.r6, self.rc):
            r.toggled.connect(lambda on: on and self._preset_changed())
        self._preset_changed()
        self.ok.setFocus()

    def _preset_changed(self):
        """The boxes always show what will be made: with 4 or 6 they show that preset (greyed),
        with 'Kendim seçeyim' they come back to what you picked."""
        custom = self.rc.isChecked()
        target = PRESET_4 if self.r4.isChecked() else PRESET_6 if self.r6.isChecked() else self._custom_sel
        for p, cb in self.checks.items():
            cb.blockSignals(True)
            cb.setEnabled(custom)
            cb.setChecked(p in target)
            cb.blockSignals(False)
            cb._mark_anim(p in target)
        self._update()

    def selection(self) -> list[str]:
        if self.r4.isChecked():
            return PRESET_4[:]
        if self.r6.isChecked():
            return PRESET_6[:]
        return [p for p in ALL_PARTS if self.checks[p].isChecked()]

    def _update(self, *_):
        custom = self.rc.isChecked()
        if custom:
            self._custom_sel = [p for p in ALL_PARTS if self.checks[p].isChecked()]
        sel = self.selection()
        missing = [PART_HINT[p] for p in ALL_PARTS if p not in sel and p != "other"]
        txt = ""
        if custom and missing and sel:
            joined = missing[0] if len(missing) == 1 else ", ".join(missing[:-1]) + tr(" ve ") + missing[-1]
            where = tr("Diğer kanalında") if "other" in sel else tr("ayrı bir Diğer kanalında")
            txt = tr("{0} {1} toplanır, hiçbir ses kaybolmaz.", joined, where)
            if "guitar" in sel or "piano" in sel:
                txt += tr(" Gitar ve piyano için 6 parçalık model kullanılır.")
        elif custom and not sel:
            txt = tr("En az bir parça seç.")
        if txt != self.note.text():
            self.note.setText(txt)
            if txt:
                from . import motion

                motion.fade_in(self.note, motion.NORMAL)
        self.ok.setEnabled(bool(sel))

    def _accept(self):
        self.settings.setValue("last_selection", ",".join(self.selection()))
        self.accept()


class ProgressDialog(Dialog):
    """Big percentage, remaining time, a thin line and what is being done now."""

    def __init__(self, parent, title: str):
        super().__init__(parent, title, 520)
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        self.setModal(True)
        row = QHBoxLayout()
        self.pct = label(tr("%{0}", 0), "BigPercent")
        tabular(self.pct)
        self.eta = label("", "Soft")
        tabular(self.eta)
        row.addWidget(self.pct)
        row.addStretch(1)
        row.addWidget(self.eta, 0, Qt.AlignBottom)
        self.root.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.root.addWidget(self.bar)
        self.status = label(tr("Başlıyor"), "FieldLabel", wrap=True)
        self.root.addWidget(self.status)
        self.root.addStretch(1)
        self.open_btn = QPushButton(tr("Klasörü aç"))
        self.open_btn.setObjectName("Primary")
        self.open_btn.hide()
        self.close_btn = QPushButton(tr("Kapat"))
        self.close_btn.setEnabled(False)
        self.close_btn.clicked.connect(self.accept)
        self.root.addLayout(buttons(self.open_btn, None, [self.close_btn]))
        self._t0 = time.time()
        self._done = False

    def allow_cancel(self, fn):
        """Show İptal while the work runs."""
        self._cancel_fn = fn
        self.close_btn.setText(tr("İptal"))
        self.close_btn.setEnabled(True)
        try:
            self.close_btn.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.close_btn.clicked.connect(self._cancel_clicked)

    def _cancel_clicked(self):
        if self._done:
            self.accept()
            return
        self._cancel_fn()
        self.close_btn.setEnabled(False)
        self.set_status(tr("Durduruluyor…"))

    def cancelled(self):
        self._done = True
        self.reject()

    def set_busy(self):
        """No percentage known (pip)."""
        self.bar.setRange(0, 0)
        self.pct.setText("")

    def set_progress(self, frac: float):
        frac = max(0.0, min(1.0, frac))
        self.bar.setRange(0, 1000)
        smooth_value(self.bar, int(frac * 1000))
        self.pct.setText(tr("%{0}", int(round(frac * 100))))
        el = time.time() - self._t0
        if 0.03 < frac < 1.0 and el > 2:
            left = el * (1 - frac) / frac
            self.eta.setText(tr("Kalan süre yaklaşık {0} dk {1} sn", int(left // 60), int(left % 60)) if left >= 60
                             else tr("Kalan süre yaklaşık {0} sn", int(left)))

    def set_status(self, text: str):
        self.status.setText(text)

    def finish(self, text: str, folder: Path | None = None, title: str | None = None):
        self._done = True
        self.set_progress(1.0)
        took = int(time.time() - self._t0)
        self.eta.setText(tr("{0} dk {1} sn sürdü", took // 60, took % 60) if took >= 60 else tr("{0} sn sürdü", took))
        self.status.setText(text)
        self.status.setObjectName("Body")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if title:
            self.head.setText(title)
            self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowCloseButtonHint, True)
        self.close_btn.setText(tr("Kapat"))
        self.close_btn.setEnabled(True)
        if folder is not None:
            self.open_btn.show()
            self.open_btn.setFocus()
            self.open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        else:
            self.close_btn.setObjectName("Primary")
            self.close_btn.style().unpolish(self.close_btn)
            self.close_btn.style().polish(self.close_btn)
            self.close_btn.setFocus()
        self.show()

    def fail(self):
        self._done = True
        self.reject()

    def closeEvent(self, ev):
        if self._done:
            super().closeEvent(ev)
        else:
            ev.ignore()

    def reject(self):
        if self._done:
            super().reject()
