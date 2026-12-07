"""Main window."""
from __future__ import annotations

import time
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QAbstractAnimation, QObject, QPoint, QRunnable, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QActionGroup, QColor, QIcon, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QMainWindow, QMenu,
    QMessageBox, QPushButton, QScrollArea, QScrollBar, QToolButton, QVBoxLayout, QWidget,
)

from .i18n import tr, tr_n
from . import components, dsp, i18n, jobs, model, motion, theme
from .appinfo import APP_NAME
from .credits import CreditsDialog
from .dialogs import ProgressDialog, StemChoiceDialog
from .dsp import SR
from .engine import Engine, is_audible, wants_audible
from .export_dialog import ExportDialog
from .model import Song, Stem
from .toolpanel import TOOL_IDS, ToolPanel
from .widgets import (
    DoubleSpinBox, Logo, PanKnob, Ruler, SeekLine, Segmented, StatusStrip, TimeEdit, View, VolumeControl, Waveform,
    fmt_num, hline, icon_button, label, lin_to_db, repolish, set_icon, tab_focus_only, tabular, vline,
)

AUDIO_EXT = dsp.AUDIO_EXT
CTRL_W = 260  # control column left of the waveforms
GAP = 28  # between the control column and the waveforms
MARGIN = 40  # window side margin
FORMATS_TEXT = tr("MP3, WAV, FLAC, M4A, OGG ya da video dosyası")
MONTHS = [tr("Oca"), tr("Şub"), tr("Mar"), tr("Nis"), tr("May"), tr("Haz"), tr("Tem"), tr("Ağu"), tr("Eyl"), tr("Eki"), tr("Kas"), tr("Ara")]


def fit_buttons(box: QMessageBox):
    """Message box buttons are sized before the style sheet padding: make room for the text."""
    for b in box.buttons():
        b.setMinimumWidth(b.fontMetrics().horizontalAdvance(b.text()) + 44)


def fmt_time(samples: int) -> str:
    s = max(0, samples) // SR
    return f"{s // 60:02d}:{s % 60:02d}"


def nice_date(ts: float) -> str:
    d = datetime.fromtimestamp(ts)
    today = datetime.now().date()
    if d.date() == today:
        return tr("Bugün {0:%H:%M}", d)
    if (today - d.date()).days == 1:
        return tr("Dün")
    return f"{d.day} {MONTHS[d.month - 1]}" + ("" if d.year == today.year else f" {d.year}")


# ---------------------------------------------------------------- background jobs

class JobSignals(QObject):
    progress = Signal(float)
    status = Signal(str)
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()


class JobCancelled(Exception):
    pass


class Job(QRunnable):
    """Background work. cancel() stops it at its next progress or status report: the work
    reports often (every model step, every stem), so it stops within a moment."""

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.signals = JobSignals()
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def _check(self):
        if self._cancel:
            raise JobCancelled()

    def run(self):
        def progress(v):
            self._check()
            self.signals.progress.emit(v)

        def status(t):
            self._check()
            self.signals.status.emit(t)

        try:
            self._check()
            result = self.fn(*self.args, progress=progress, status=status)
            self._check()
        except JobCancelled:
            self.signals.cancelled.emit()
        except Exception as exc:
            if self._cancel:
                self.signals.cancelled.emit()
            else:
                self.signals.failed.emit(f"{exc}\n\n{traceback.format_exc()}")
        else:
            self.signals.done.emit(result)


# ---------------------------------------------------------------- small pieces

class Mark(QWidget):
    """8 px square in the stem's ink."""

    def __init__(self, stem: Stem):
        super().__init__()
        self.stem = stem
        self.setFixedSize(8, 8)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(self.stem.color))
        p.end()


class Popup(QFrame):
    """Small editor that opens under a value card and closes when you click elsewhere."""

    closed = Signal()

    def __init__(self, parent: QWidget):
        super().__init__(parent, Qt.Popup)
        self.setObjectName("Popup")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 14)
        self.lay.setSpacing(10)

    def open_under(self, w: QWidget):
        self.closed.connect(lambda: _unhover(w))
        self.adjustSize()
        pt = w.mapToGlobal(QPoint(0, w.height() + 4))
        self.move(pt)
        self.show()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.closed.emit()

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self.close()
            return
        super().keyPressEvent(ev)


def _unhover(w: QWidget):
    """A popup takes the mouse, so the card under it never hears that the mouse left."""
    try:
        w.setAttribute(Qt.WA_UnderMouse, False)
        w.setDown(False) if hasattr(w, "setDown") else None
        repolish(w)
    except RuntimeError:
        pass


class ValueCard(QPushButton):
    """Label, big value, small note. Click to edit."""

    def __init__(self, title: str, width: int, tip: str):
        super().__init__()
        self.setObjectName("Card")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(width)
        self.setToolTip(tip)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 2, 12, 2)
        lay.setSpacing(2)
        self.t = label(title, "CardLabel")
        self.v = label("", "CardValue")
        tabular(self.v)
        self.n = label("", "CardLabel")
        tabular(self.n)
        for w in (self.t, self.v, self.n):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            lay.addWidget(w)
        self.setMinimumHeight(76)
        self.setAccessibleName(title)

    def set(self, value: str, note: str, changed: bool):
        if self.v.text() and self.v.text() != value:
            motion.fade_in(self.v, motion.NORMAL, 0.25)
        self.v.setText(value)
        self.n.setText(note)
        if self.v.property("changed") != changed:
            self.v.setProperty("changed", changed)
            repolish(self.v)
        self.setAccessibleDescription(f"{value}, {note}")


# ---------------------------------------------------------------- track row

class TrackRow(QFrame):
    def __init__(self, win: "MainWindow", song: Song, stem: Stem):
        super().__init__()
        self.setObjectName("TrackRow")
        self.win, self.song, self.stem = win, song, stem

        ctrl = QWidget()
        ctrl.setFixedWidth(CTRL_W)
        cl = QHBoxLayout(ctrl)
        cl.setContentsMargins(0, 8, 0, 8)
        cl.setSpacing(10)

        left = QVBoxLayout()
        left.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(Mark(stem))
        name = label(stem.label, "ChannelName")
        top.addWidget(name)
        top.addStretch(1)
        left.addLayout(top)
        self.vol = VolumeControl(stem.volume)
        left.addWidget(self.vol)
        cl.addLayout(left, 1)

        self.pan = PanKnob(int(stem.pan * 100))
        self.mute = QPushButton("M")
        self.mute.setObjectName("MS")
        self.mute.setProperty("kind", "m")
        self.mute.setCheckable(True)
        self.mute.setChecked(stem.muted)
        self.mute.setToolTip(tr("Sustur"))
        self.mute.setAccessibleName(f"{stem.label} sustur")
        self.solo = QPushButton("S")
        self.solo.setObjectName("MS")
        self.solo.setProperty("kind", "s")
        self.solo.setCheckable(True)
        self.solo.setChecked(stem.solo)
        self.solo.setToolTip(tr("Sadece bunu çal (yalnızca bu şarkının içinde)"))
        self.solo.setAccessibleName(f"{stem.label} solo")
        for w in (self.pan, self.mute, self.solo):
            cl.addWidget(w, 0, Qt.AlignVCenter)

        self.wave = Waveform(win, song, stem)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(GAP)
        lay.addWidget(ctrl)
        lay.addWidget(self.wave, 1)
        self.setFixedHeight(76)

        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        ctrl.setToolTip(tr("Sağ tık: bu kanalı dışa aktar, sesi ve pan'ı sıfırla"))

        self.mute.toggled.connect(self._on_mute)
        self.solo.toggled.connect(self._on_solo)
        for b in (self.mute, self.solo):
            b.toggled.connect(lambda _on, b=b: motion.fade_in(b, motion.NORMAL, 0.35))
        self.vol.changed.connect(self._on_vol)
        self.pan.valueChanged.connect(self._on_pan)

    def _menu(self, pos):
        m = QMenu(self)
        if not self.stem.is_click:
            m.addAction(tr("Bu kanalı dışa aktar..."), lambda: self.win.export_stem(self.song, self.stem))
            m.addSeparator()
        m.addAction(tr("Sesi 0 dB yap"), lambda: self.vol.set_db(0.0, emit=True))
        m.addAction(tr("Pan'ı ortala"), lambda: self.pan.setValue(0))
        m.exec(self.mapToGlobal(pos))

    def _on_mute(self, v):
        self.stem.muted = v
        self.win.stems_changed(self.song)

    def _on_solo(self, v):
        self.stem.solo = v
        self.win.stems_changed(self.song)

    def _on_vol(self, lin):
        redraw = self.stem.volume == 0 or lin == 0
        self.stem.volume = lin
        self.win.stems_changed(self.song, redraw=redraw)

    def _on_pan(self, v):
        self.stem.pan = v / 100
        self.win.stems_changed(self.song, redraw=False)


# ---------------------------------------------------------------- song panel

class PendingPanel(QFrame):
    """A song that is still being separated."""

    def __init__(self, path: str, label_text: str):
        super().__init__()
        self.setObjectName("CardRow")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 24, 0, 16)
        lay.setSpacing(0)
        col = QVBoxLayout()
        col.setSpacing(2)
        title = label(Path(path).stem, "SongTitle")
        title.setFixedWidth(CTRL_W)
        col.addWidget(title)
        col.addWidget(label(tr("{0}, ayrılıyor", label_text), "Soft"))
        lay.addLayout(col)
        lay.addStretch(1)
        self.status = StatusStrip(320)
        lay.addWidget(self.status)
        self.status.job_started(tr("Sırada"))


class SongPanel(QFrame):
    def __init__(self, win: "MainWindow", song: Song):
        super().__init__()
        self.setObjectName("SongPanel")
        self.win, self.song = win, song
        self._busy = 0

        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)
        self.top_rule = hline("InkRule")
        self.lay.addWidget(self.top_rule)

        head = QFrame()
        head.setObjectName("CardRow")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(0, 24, 0, 16)
        hl.setSpacing(0)

        namecol = QVBoxLayout()
        namecol.setContentsMargins(0, 0, 0, 0)
        namecol.setSpacing(2)
        self.title = label(song.name, "SongTitle")
        self.title.setToolTip(song.name)
        self.sub = label("", "Soft")
        namecol.addStretch(1)
        namecol.addWidget(self.title)
        namecol.addWidget(self.sub)
        namecol.addStretch(1)
        name_w = QWidget()
        name_w.setLayout(namecol)
        name_w.setFixedWidth(CTRL_W + 8)
        hl.addWidget(name_w)

        self.c_tempo = ValueCard(tr("Tempo"), 190, tr("Tıkla: yeni tempo, algılanan tempoyu düzeltme, başka şarkıya eşitleme"))
        self.c_key = ValueCard(tr("Ton"), 230, tr("Tıkla: yeni ton"))
        self.c_start = ValueCard(tr("Başlangıç"), 170, tr("Tıkla: şarkı zaman çizelgesinde kaçıncı saniyede başlasın"))
        for c in (self.c_tempo, self.c_key, self.c_start):
            hl.addWidget(c)
        hl.addStretch(1)

        right = QVBoxLayout()
        right.setSpacing(8)
        self.status = StatusStrip(220)
        right.addWidget(self.status, 0, Qt.AlignRight)
        act = QHBoxLayout()
        act.setSpacing(8)
        self.pending = label("", "Pending")
        self.reset = QPushButton(tr("Sıfırla"))
        self.reset.setObjectName("Text")
        self.reset.setToolTip(tr("Orijinal tempo ve tona dön"))
        self.apply = QPushButton(tr("Uygula"))
        self.apply.setObjectName("Primary")
        self.apply.setToolTip(tr("Tempo ve ton değişikliğini duyulan kanallara uygula"))
        self.parts_btn = icon_button("plus", tr("Stem ekle / parçaları değiştir (ör. 4'ten 6 parçaya geç)"), 16)
        self.mute_song = icon_button("speaker-x", tr("Bu şarkının tüm sesini kapat / aç"), 16)
        self.mute_song.setCheckable(True)
        self.mute_song.setChecked(song.muted)
        export_all = icon_button("download", tr("Tüm stemleri dışa aktar"), 16)
        remove = icon_button("close", tr("Şarkıyı projeden çıkar (ayrılmış stemler silinmez)"), 14)
        for w in (self.pending, self.reset, self.apply):
            act.addWidget(w)
        act.addSpacing(4)
        for w in (self.parts_btn, self.mute_song, export_all, remove):
            act.addWidget(w)
        right.addLayout(act)
        hl.addLayout(right)
        self.lay.addWidget(head)

        # lyrics line (only with the lyrics tool)
        self.lyrics_w = QWidget()
        lyl = QHBoxLayout(self.lyrics_w)
        lyl.setContentsMargins(CTRL_W + GAP, 12, 0, 4)
        lyl.setSpacing(16)
        self.ly_now = label("", "LyricNow")
        self.ly_next = label("", "LyricNext")
        ly_save = icon_button("download", tr("Sözleri kaydet (.lrc ya da .txt)"), 15)
        ly_save.clicked.connect(lambda: win.save_lyrics(song))
        lyl.addWidget(self.ly_now)
        lyl.addWidget(self.ly_next, 1)
        lyl.addWidget(ly_save)
        self.lay.addWidget(self.lyrics_w)

        ruler_row = QWidget()
        rr = QHBoxLayout(ruler_row)
        rr.setContentsMargins(CTRL_W + GAP, 0, 0, 0)
        rr.setSpacing(0)
        self.ruler = Ruler(win, song)
        rr.addWidget(self.ruler, 1)
        self.lay.addWidget(ruler_row)

        self.rows: list[TrackRow] = []
        self.rows_w = QWidget()
        self.rows_l = QVBoxLayout(self.rows_w)
        self.rows_l.setContentsMargins(0, 0, 0, 0)
        self.rows_l.setSpacing(0)
        self.lay.addWidget(self.rows_w)
        self.rebuild_rows()

        self.c_tempo.clicked.connect(self._edit_tempo)
        self.c_key.clicked.connect(self._edit_key)
        self.c_start.clicked.connect(self._edit_start)
        self.apply.clicked.connect(lambda: win.render_song(song))
        self.reset.clicked.connect(self._on_reset)
        self.parts_btn.clicked.connect(lambda: win.change_parts(song))
        self.mute_song.toggled.connect(self._on_song_mute)
        export_all.clicked.connect(lambda: win.export_all_stems(song))
        remove.clicked.connect(lambda: win.remove_song(song))
        self._lyric_idx = None
        self.refresh()
        tab_focus_only(self)

    def rebuild_rows(self):
        for r in self.rows:
            r.setParent(None)
            r.deleteLater()
        self.rows = [TrackRow(self.win, self.song, st) for st in self.song.stems]
        for r in self.rows:
            self.rows_l.addWidget(r)
            tab_focus_only(r)

    # ---- editors

    def _edit_tempo(self):
        s = self.song
        pop = Popup(self)
        pop.lay.addWidget(label(tr("Yeni tempo"), "CardLabel"))
        row = QHBoxLayout()
        bpm = DoubleSpinBox()
        bpm.setRange(30, 300)
        bpm.setDecimals(1)
        bpm.setSuffix(" BPM")
        bpm.setValue(s.target_bpm)
        bpm.setFixedWidth(130)
        row.addWidget(bpm)
        row.addStretch(1)
        pop.lay.addLayout(row)
        others = [o for o in self.win.songs if o is not s]
        if others:
            pop.lay.addWidget(label(tr("Başka bir şarkıya eşitle"), "CardLabel"))
            for o in others:
                b = QPushButton(f"{o.name}  ({fmt_num(o.target_bpm)} BPM)")
                b.setObjectName("Link")
                b.clicked.connect(lambda _c=False, v=o.target_bpm: bpm.setValue(v))
                pop.lay.addWidget(b)
        pop.lay.addWidget(hline())
        pop.lay.addWidget(label(tr("Algılanan tempo"), "CardLabel"))
        orow = QHBoxLayout()
        orig = DoubleSpinBox()
        orig.setRange(30, 300)
        orig.setDecimals(1)
        orig.setSuffix(" BPM")
        orig.setValue(s.bpm)
        orig.setFixedWidth(130)
        half = QPushButton("÷ 2")
        dbl = QPushButton("× 2")
        for b in (half, dbl):
            b.setObjectName("Text")
        half.clicked.connect(lambda: orig.setValue(orig.value() / 2))
        dbl.clicked.connect(lambda: orig.setValue(orig.value() * 2))
        orow.addWidget(orig)
        orow.addWidget(half)
        orow.addWidget(dbl)
        orow.addStretch(1)
        pop.lay.addLayout(orow)
        pop.lay.addWidget(label(tr("Yanlış bulunduysa (yarısı ya da iki katı gibi) buradan düzelt."), "Soft", wrap=True))
        bpm.valueChanged.connect(self._set_target_bpm)
        orig.valueChanged.connect(lambda v: (self._on_orig_bpm(v), bpm.blockSignals(True),
                                             bpm.setValue(self.song.target_bpm), bpm.blockSignals(False)))
        pop.setFixedWidth(300)
        pop.open_under(self.c_tempo)
        bpm.setFocus()
        bpm.selectAll()

    def _edit_key(self):
        s = self.song
        pop = Popup(self)
        pop.lay.addWidget(label(tr("Yeni ton"), "CardLabel"))
        lst = QListWidget()
        for shift in range(12, -13, -1):
            name = dsp.key_name(s.key_tonic, s.key_mode, shift, full=True)
            text = tr("{0}   (orijinal)", name) if shift == 0 else tr("{0}   ({1:+d} yarım ton)", name, shift)
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, shift)
            lst.addItem(it)
            if shift == s.semitones:
                lst.setCurrentItem(it)
        lst.setFixedHeight(320)
        motion.smooth_scroll(lst)

        def pick(it):
            self._set_semitones(int(it.data(Qt.UserRole)))
            motion.window_out(pop, pop.close)

        lst.itemActivated.connect(pick)
        lst.itemClicked.connect(pick)
        pop.lay.addWidget(lst)
        pop.setFixedWidth(280)
        pop.open_under(self.c_key)
        lst.setFocus()
        lst.scrollToItem(lst.currentItem(), QListWidget.PositionAtCenter)

    def _edit_start(self):
        pop = Popup(self)
        pop.lay.addWidget(label(tr("Zaman çizelgesinde başlangıç"), "CardLabel"))
        off = DoubleSpinBox()
        off.setRange(0, 3600)
        off.setDecimals(2)
        off.setSuffix(tr(" sn"))
        off.setValue(self.song.offset_sec)
        off.setFixedWidth(130)
        off.valueChanged.connect(self._on_offset)
        pop.lay.addWidget(off)
        pop.setFixedWidth(240)
        pop.open_under(self.c_start)
        off.setFocus()
        off.selectAll()

    # ---- state changes

    def _set_target_bpm(self, v):
        self.song.target_bpm = v
        self.refresh()

    def _set_semitones(self, v):
        self.song.semitones = v
        self.refresh()

    def _on_orig_bpm(self, v):
        s = self.song
        ratio = s.applied_bpm / s.bpm if s.bpm else 1.0
        untouched = abs(s.target_bpm - s.bpm) < 1e-3
        s.bpm = v
        s.applied_bpm = v * ratio
        if untouched:
            s.target_bpm = v
        self.refresh()

    def _on_offset(self, v):
        self.song.offset_sec = v
        self.refresh()
        self.win.mix_changed()

    def _on_song_mute(self, on: bool):
        self.song.muted = on
        self.win.stems_changed(self.song)

    def _on_reset(self):
        self.song.target_bpm = self.song.bpm
        self.song.semitones = 0
        self.refresh()
        if self.song.dirty:
            self.win.render_song(self.song)

    def set_busy(self, busy: bool):
        self._busy = max(0, self._busy + (1 if busy else -1))
        self.refresh()

    def set_first(self, first: bool):
        self.top_rule.setVisible(not first)

    def refresh(self):
        s = self.song
        sub = s.mode_label
        if s.applied_fast and s.changed:
            sub += tr(", hızlı motorla dinleniyor")
        self.sub.setText(sub)
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(s.name, Qt.ElideRight, CTRL_W))

        pct = (s.stretch - 1) * 100
        t_changed = abs(s.target_bpm - s.bpm) > 1e-3
        note = tr("orijinal {0}", fmt_num(s.bpm)) + (f" · {pct:+.0f}%".replace("-", "−") if abs(pct) >= 0.5 else "")
        self.c_tempo.set(f"{fmt_num(s.target_bpm)} BPM", note if t_changed else tr("orijinal tempo"), t_changed)
        key_now = dsp.key_name(s.key_tonic, s.key_mode, s.semitones)
        if s.semitones:
            self.c_key.set(key_now, tr("orijinal {0} · {1:+d} yarım ton", s.key, s.semitones).replace("-", "−"), True)
        else:
            self.c_key.set(key_now, tr("orijinal ton"), False)
        self.c_start.set(tr("{0} sn", fmt_num(s.offset_sec, 2)), tr("zaman çizelgesinde"), False)

        n = int(abs(s.applied_bpm - s.target_bpm) > 1e-3) + int(s.applied_semitones != s.semitones)
        self.pending.setText(tr_n("{0} değişiklik uygulanmadı", n) if n else "")
        self.pending.setVisible(bool(n))
        self.mute_song.setVisible(len(self.win.songs) > 1)
        self.parts_btn.setEnabled(not self._busy)
        self.apply.setEnabled(s.dirty and not self._busy)
        self.reset.setEnabled(not self._busy and (s.changed or t_changed or s.semitones != 0))
        show = bool(self.win.tools.get("lyrics"))
        self.lyrics_w.setVisible(show)
        segs = (s.lyrics or {}).get("segments")
        if show and not segs:
            self.ly_now.setText(tr("Sözler hazırlanıyor…") if self._busy else tr("Söz bulunamadı."))
            self.ly_next.setText("")

    def update_lyrics(self, playback_sec: float):
        s = self.song
        segs = (s.lyrics or {}).get("segments") or []
        if not (self.win.tools.get("lyrics") and segs):
            return
        t = s.to_original_time(playback_sec) + 0.15  # show a line just before it is sung
        idx = None
        for i, seg in enumerate(segs):
            if seg["start"] <= t:
                idx = i
            else:
                break
        if idx == self._lyric_idx:
            return
        self._lyric_idx = idx
        cur = segs[idx]["text"] if idx is not None and t <= segs[idx]["end"] + 1.5 else ""
        nxt_i = 0 if idx is None else idx + 1
        nxt = segs[nxt_i]["text"] if nxt_i < len(segs) else ""
        self.ly_now.setText(cur or " ")
        self.ly_next.setText(nxt)

    def redraw(self):
        self.ruler.update()
        for r in self.rows:
            r.wave.update()


# ---------------------------------------------------------------- empty screen

class EmptyView(QWidget):
    """Drop area with the add button, recent projects under it."""

    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 56, 0, 40)
        col = QWidget()
        col.setFixedWidth(760)
        cl = QVBoxLayout(col)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(44)

        box = QFrame()
        box.setObjectName("DropBox")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(48, 56, 48, 56)
        bl.setSpacing(14)
        hero = label(tr("Şarkıyı buraya sürükle"), "Hero")
        hero.setAlignment(Qt.AlignCenter)
        txt = label(tr("{0}. Ekledikten sonra kaç parçaya ayrılacağını seçersin.", FORMATS_TEXT), "FieldLabel")
        txt.setAlignment(Qt.AlignCenter)
        txt.setWordWrap(True)
        self._txt = txt
        add = QPushButton(tr("Şarkı ekle"))
        add.setObjectName("Primary")
        add.setMinimumHeight(38)
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(win.add_songs_dialog)
        bl.addWidget(hero)
        bl.addWidget(txt)
        bl.addSpacing(10)
        bl.addWidget(add, 0, Qt.AlignCenter)
        cl.addWidget(box)

        self.recent = QWidget()
        rl = QVBoxLayout(self.recent)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(label(tr("Son projeler"), "SectionTitle"))
        rl.addSpacing(4)
        rl.addWidget(hline("InkRule"))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(0)
        rl.addLayout(self.rows)
        rl.addSpacing(12)
        other = QPushButton(tr("Başka bir proje aç"))
        other.setObjectName("Link")
        other.setCursor(Qt.PointingHandCursor)
        other.clicked.connect(win.open_project)
        rl.addWidget(other, 0, Qt.AlignLeft)
        cl.addWidget(self.recent)
        cl.addStretch(1)

        outer.addStretch(1)
        outer.addWidget(col)
        outer.addStretch(1)

    def refresh(self):
        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w:
                w.deleteLater()
        items = self.win.recent_projects()[:5]
        self.recent.setVisible(bool(items))
        for path in items:
            try:
                n = len(model.load_project_file(path).get("songs", []))
            except Exception:
                continue
            b = QPushButton()
            b.setObjectName("Recent")
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(str(path))
            row = QHBoxLayout(b)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(16)
            name = label(path.stem)
            cnt = label(tr_n("{0} şarkı", n), "Soft")
            cnt.setFixedWidth(90)
            when = label(nice_date(path.stat().st_mtime), "Soft")
            when.setFixedWidth(100)
            when.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for w in (name, cnt, when):
                w.setAttribute(Qt.WA_TransparentForMouseEvents)
            row.addWidget(name, 1)
            row.addWidget(cnt)
            row.addWidget(when)
            b.clicked.connect(lambda _c=False, p=path: self.win.open_project(p))
            b.setFocusPolicy(Qt.TabFocus)
            self.rows.addWidget(b)


class DropOverlay(QWidget):
    """'Bırak, eklensin' over the window while a file is dragged. Painted directly so it can fade
    cheaply."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.op = 0.0
        self.names = ""
        self._anim = None
        self.hide()

    def show_for(self, names: list[str]):
        more = tr(" ve {0} dosya daha", len(names) - 1) if len(names) > 1 else ""
        self.names = names[0] + more
        p = self.parentWidget()
        self.setGeometry(MARGIN, 20, p.width() - 2 * MARGIN, p.height() - 60)
        self.raise_()
        self.show()
        self._go(1.0, motion.NORMAL)

    def leave(self):
        if self.isVisible():
            self._go(0.0, motion.FAST, self.hide)

    def _go(self, to, duration, then=None):
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass

        def step(v):
            self.op = v
            self.update()

        self._anim = motion.tween(self, self.op, to, duration, step, then)

    def paintEvent(self, _ev):
        from PySide6.QtGui import QFont, QPen

        p = QPainter(self)
        p.setOpacity(self.op)
        r = self.rect().adjusted(1, 1, -1, -1)
        p.fillRect(r, QColor(theme.P["sheet"]))
        p.setPen(QPen(QColor(theme.P["accent"]), 2))
        p.drawRect(r)
        f = QFont(theme.SERIF)
        f.setPixelSize(30)
        f.setWeight(QFont.Medium)
        p.setFont(f)
        p.setPen(QColor(theme.P["ink"]))
        mid = self.height() // 2
        p.drawText(0, mid - 40, self.width(), 40, Qt.AlignHCenter | Qt.AlignBottom, tr("Bırak, eklensin"))
        f2 = QFont(theme.SANS)
        f2.setPixelSize(14)
        p.setFont(f2)
        p.setPen(QColor(theme.P["soft"]))
        p.drawText(0, mid + 6, self.width(), 24, Qt.AlignHCenter | Qt.AlignTop, self.names)
        p.end()


# ---------------------------------------------------------------- main window

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1440, 900)
        self.setMinimumSize(1100, 640)
        self.setAcceptDrops(True)
        self.settings = QSettings("StemStudio", "StemStudio")
        self.engine = Engine()
        self.view = View()
        self.songs: list[Song] = []
        self.panels: dict[str, SongPanel] = {}
        self.project_path: Path | None = None
        self.tools = {t: self.settings.value(f"tool_{t}", "false") == "true" for t in TOOL_IDS}
        self.fast_mode = self.settings.value("listen_mode", "quality") == "performance"
        self.sep_pool = QThreadPool()
        self.sep_pool.setMaxThreadCount(1)  # GPU models one at a time
        self.work_pool = QThreadPool()
        self.work_pool.setMaxThreadCount(2)
        self._jobs: set[Job] = set()
        self._last_pos = -1
        self._was_playing = None
        self._toolpanel: ToolPanel | None = None
        self._follow = True  # page the view along with the playhead
        self._watch = (0, 0.0)  # (callbacks, time) to notice a stalled audio stream
        self._audio_warned = False
        self._unsaved = False
        self.lyrics_lang = self.settings.value("lyrics_lang", "auto")

        root = QWidget()
        root.setFocusPolicy(Qt.ClickFocus)  # clicking an empty spot takes focus off inputs
        self.setCentralWidget(root)
        rl = QVBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self._build_top_row())
        rl.addWidget(self._build_transport_row())

        self.body = QWidget()
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_w = QWidget()
        self.list_l = QVBoxLayout(self.list_w)
        self.list_l.setContentsMargins(MARGIN, 0, MARGIN, 32)
        self.list_l.setSpacing(32)
        self.empty = EmptyView(self)
        self.list_l.addWidget(self.empty)
        self.list_l.addStretch(1)
        self.scroll.setWidget(self.list_w)
        motion.smooth_scroll(self.scroll)
        bl.addWidget(self.scroll, 1)

        hrow = QWidget()
        hl = QHBoxLayout(hrow)
        hl.setContentsMargins(MARGIN + CTRL_W + GAP, 0, MARGIN, 6)
        self.hbar = QScrollBar(Qt.Horizontal)
        self.hbar.setToolTip(tr("Yakınlaştırılmış görünümü kaydır"))
        self.hbar.valueChanged.connect(self._on_hbar)
        hl.addWidget(self.hbar)
        self.hrow = hrow
        hrow.hide()
        bl.addWidget(hrow)
        rl.addWidget(self.body, 1)
        self.overlay = DropOverlay(self.body)

        QShortcut(QKeySequence(Qt.Key_Space), self, self.toggle_play)
        QShortcut(QKeySequence(Qt.Key_Home), self, lambda: self.seek(0))
        QShortcut(QKeySequence.Open, self, self.open_project)
        QShortcut(QKeySequence.Save, self, self.save_project)
        QShortcut(QKeySequence("Ctrl++"), self, lambda: self.zoom(2.0))
        QShortcut(QKeySequence("Ctrl+="), self, lambda: self.zoom(2.0))
        QShortcut(QKeySequence("Ctrl+-"), self, lambda: self.zoom(0.5))
        QShortcut(QKeySequence("Ctrl+0"), self, self.zoom_fit)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)

        self._update_project_name()
        self._update_enabled()
        self.empty.refresh()
        tab_focus_only(self)
        theme.on_change(self._theme_changed)

        QTimer.singleShot(600, self._check_gpu)
        if self.engine.error:
            QTimer.singleShot(300, lambda: QMessageBox.warning(
                self, tr("Ses çıkışı yok"),
                tr("Ses cihazı açılamadı, çalma çalışmayacak. Ayırma ve dışa aktarma çalışır.\n\n{0}", self.engine.error)))

    def _check_gpu(self):
        """An NVIDIA card is present but PyTorch cannot use it: separation would take hours."""
        import shutil

        try:
            import torch

            cuda = torch.cuda.is_available()
            ver = torch.__version__
        except Exception as exc:
            cuda, ver = False, tr("yüklenemedi ({0})", exc)
        if not cuda and shutil.which("nvidia-smi"):
            QMessageBox.warning(
                self, tr("Ekran kartı kullanılamıyor"),
                tr("Bilgisayarında NVIDIA ekran kartı var ama PyTorch onu kullanamıyor (kurulu sürüm: {0}).\n\nBu durumda ayırma işlemcide çalışır ve bir şarkı saatler sürebilir.\n\nKurulum programını tekrar çalıştır; doğru sürüm kendiliğinden kurulur.", ver))

    # ------------------------------------------------ top bar

    def _build_top_row(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopRow")
        bar.setFixedHeight(52)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(MARGIN, 0, MARGIN, 0)
        bl.setSpacing(28)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.addWidget(Logo(24))
        brand.addWidget(label(APP_NAME, "AppName"))
        bl.addLayout(brand)

        nav = QHBoxLayout()
        nav.setSpacing(22)
        add = QPushButton(tr("Şarkı ekle"))
        add.setObjectName("Nav")
        add.setProperty("strong", True)
        add.setToolTip(tr("Bir veya birden fazla şarkı seç; her biri stemlere ayrılır"))
        add.clicked.connect(self.add_songs_dialog)
        proj = QToolButton()
        proj.setObjectName("Nav")
        proj.setText(tr("Proje"))
        proj.setPopupMode(QToolButton.InstantPopup)
        proj.setCursor(Qt.PointingHandCursor)
        self.proj_menu = QMenu(proj)
        self.proj_menu.aboutToShow.connect(self._fill_project_menu)
        proj.setMenu(self.proj_menu)
        self.mix_b = QPushButton(tr("Dışa aktar"))
        self.mix_b.setObjectName("Nav")
        self.mix_b.setToolTip(tr("Duyulan tüm kanalları tek dosyada birleştir (mix)"))
        self.mix_b.clicked.connect(self.export_mix)
        tools_b = QPushButton(tr("Araç Paneli"))
        tools_b.setObjectName("Nav")
        tools_b.setToolTip(tr("Yankı silme, vokal temizleme, ana/arka vokal, şarkı sözleri, metronom, vuruş çizgileri"))
        tools_b.clicked.connect(self.show_tools)
        for w in (add, proj, self.mix_b, tools_b):
            w.setCursor(Qt.PointingHandCursor)
            nav.addWidget(w)
        bl.addLayout(nav)
        sep = vline()
        sep.setFixedHeight(20)
        bl.addWidget(sep, 0, Qt.AlignVCenter)
        self.proj_name = label("", "ProjectName")
        self.proj_name.setMaximumWidth(460)
        self.proj_name.setMinimumWidth(80)
        bl.addWidget(self.proj_name)
        bl.addStretch(1)
        self.top_status = StatusStrip(220)
        bl.addWidget(self.top_status)
        self.mode_seg = Segmented([("quality", tr("Kalite")), ("performance", tr("Performans"))], small=True, tips={
            "quality": tr("Dinlerken de en yüksek kalite (Rubber Band R3). Tempo/ton değişimi daha uzun sürer."),
            "performance": tr("Dinlerken hızlı motor, çok küçük kalite farkı. Dışa aktarma yine en yüksek kalitede."),
        })
        self.mode_seg.set_value("performance" if self.fast_mode else "quality")
        self.mode_seg.changed.connect(self._on_mode)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        mode_row.addWidget(self.mode_seg)
        self.mode_info = icon_button("info", tr("Kalite ve Performans ne işe yarar?"), 16)
        self.mode_info.clicked.connect(self._mode_help)
        mode_row.addWidget(self.mode_info)
        bl.addLayout(mode_row)

        self.lang_btn = QToolButton()
        self.lang_btn.setObjectName("Nav")
        self.lang_btn.setText(i18n.LANG.upper())
        self.lang_btn.setToolTip(tr("Programın dili"))
        self.lang_btn.setAccessibleName(tr("Dil"))
        self.lang_btn.setPopupMode(QToolButton.InstantPopup)
        self.lang_btn.setCursor(Qt.PointingHandCursor)
        menu = QMenu(self.lang_btn)
        grp = QActionGroup(menu)
        chosen = self.settings.value("language", i18n.LANG)
        for code, name in i18n.LANGUAGES:
            act = menu.addAction(name, lambda c=code: self.change_language(c))
            act.setCheckable(True)
            act.setChecked(code == chosen)
            grp.addAction(act)
        self.lang_btn.setMenu(menu)
        bl.addWidget(self.lang_btn)
        return bar

    def change_language(self, code: str):
        """Ask in the chosen language, save it, and restart now or later."""
        if code == self.settings.value("language", i18n.LANG):
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle(i18n.tr_in(code, "Dil değişikliği"))
        box.setText(i18n.tr_in(code, "Program dili {0} olacak.", i18n.name(code)))
        box.setInformativeText(i18n.tr_in(code, "Değişiklik program yeniden başlatılınca geçerli olur. "
                                                "Şimdi yeniden başlatabilir ya da bir sonraki açılışa bırakabilirsin."))
        now = box.addButton(i18n.tr_in(code, "Şimdi yeniden başlat"), QMessageBox.AcceptRole)
        later = box.addButton(i18n.tr_in(code, "Sonra"), QMessageBox.ActionRole)
        box.addButton(i18n.tr_in(code, "Vazgeç"), QMessageBox.RejectRole)
        box.setDefaultButton(now)
        fit_buttons(box)
        box.exec()
        clicked = box.clickedButton()
        if clicked not in (now, later):
            for act in self.lang_btn.menu().actions():
                act.setChecked(act.text() == i18n.name(self.settings.value("language", i18n.LANG)))
            return
        self.settings.setValue("language", code)
        self.settings.sync()
        if clicked is now:
            self.restart()

    def restart(self):
        import subprocess
        import sys

        if not self._confirm_discard(tr("Yeniden başlatmadan")):
            return
        self._unsaved = False
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen([sys.executable, str(Path(__file__).resolve().parent.parent / "main.py")],
                         creationflags=flags, cwd=str(Path(__file__).resolve().parent.parent))
        self.close()

    def _mode_help(self):
        pop = Popup(self)
        pop.lay.addWidget(label(tr("Kalite ve Performans"), "DetailHeading"))
        for text in (
            tr("Bu seçim yalnızca dinlerken tempo ve ton değişikliğinin nasıl işlendiğini belirler."),
            tr("Kalite: En iyi ses (Rubber Band R3). Değişikliği uygulamak daha uzun sürer."),
            tr("Performans: Daha hızlı bir motor kullanılır, ses farkı çok azdır. Uzun şarkılarda ya da çok "
            "kanal açıkken bekleme süresini kısaltır."),
            tr("Dışa aktarırken her zaman en yüksek kalite kullanılır."),
        ):
            pop.lay.addWidget(label(text, "Body", wrap=True))
        pop.setFixedWidth(320)
        pop.adjustSize()
        pt = self.mode_info.mapToGlobal(QPoint(self.mode_info.width() - pop.width(), self.mode_info.height() + 6))
        pop.closed.connect(lambda: _unhover(self.mode_info))
        pop.move(pt)
        pop.show()

    def _build_transport_row(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TransportRow")
        bar.setFixedHeight(84)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(MARGIN, 0, MARGIN, 0)
        bl.setSpacing(16)

        trow = QHBoxLayout()
        trow.setSpacing(10)
        self.btn_start = icon_button("skip-back", tr("Başa dön (Home)"), 16, "Transport")
        self.btn_start.clicked.connect(lambda: self.seek(0))
        self.btn_play = icon_button("play", tr("Oynat / duraklat (Boşluk)"), 16, "Play")
        set_icon(self.btn_play, "play", 16, "paper")
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_stop = icon_button("stop", tr("Durdur"), 14, "Transport")
        self.btn_stop.clicked.connect(self.stop)
        for w in (self.btn_start, self.btn_play, self.btn_stop):
            trow.addWidget(w)
        bl.addLayout(trow)

        tl = QHBoxLayout()
        tl.setSpacing(6)
        self.time_edit = TimeEdit()
        self.time_edit.seek_requested.connect(lambda sec: self.seek(int(sec * SR)))
        self.time_total = label("/ 00:00", "TotalTime")
        tabular(self.time_total)
        tl.addWidget(self.time_edit)
        tl.addWidget(self.time_total)
        bl.addLayout(tl)

        self.seekline = SeekLine()
        self.seekline.seek.connect(lambda f: self.seek(int(f * self.engine.length)))
        bl.addSpacing(8)
        bl.addWidget(self.seekline, 1)
        bl.addSpacing(8)

        zl = QHBoxLayout()
        zl.setSpacing(2)
        self.z_out = icon_button("zoom-out", tr("Uzaklaştır (Ctrl -)"), 16)
        self.z_out.clicked.connect(lambda: self.zoom(0.5))
        self.z_in = icon_button("zoom-in", tr("Yakınlaştır (Ctrl +). Dalga formu üstünde Ctrl + tekerlek de çalışır."), 16)
        self.z_in.clicked.connect(lambda: self.zoom(2.0))
        self.z_fit = icon_button("zoom-fit", tr("Tamamını göster (Ctrl 0)"), 16)
        self.z_fit.clicked.connect(self.zoom_fit)
        for w in (self.z_out, self.z_in, self.z_fit):
            zl.addWidget(w)
        bl.addLayout(zl)

        ml = QHBoxLayout()
        ml.setSpacing(8)
        ml.addWidget(label(tr("Ana ses"), "Soft"))
        self.master = VolumeControl(self.engine.master, master=True, slider_width=120)
        self.master.changed.connect(lambda v: setattr(self.engine, "master", v))
        ml.addWidget(self.master)
        bl.addLayout(ml)
        return bar

    def _fill_project_menu(self):
        m = self.proj_menu
        m.clear()
        m.addAction(tr("Yeni proje"), self.new_project)
        a = m.addAction(tr("Proje aç..."), self.open_project)
        a.setShortcut(QKeySequence.Open)
        recent = self.recent_projects()
        sub = m.addMenu(tr("Son projeler"))
        sub.setEnabled(bool(recent))
        for p in recent:
            sub.addAction(p.stem, lambda p=p: self.open_project(p)).setToolTip(str(p))
        m.addSeparator()
        a = m.addAction(tr("Kaydet"), self.save_project)
        a.setShortcut(QKeySequence.Save)
        m.addAction(tr("Farklı kaydet..."), lambda: self.save_project(ask=True))
        m.addSeparator()
        m.addAction(tr("Emeği geçenler"), self.show_credits)

    def showEvent(self, ev):
        super().showEvent(ev)
        QTimer.singleShot(0, self.centralWidget().setFocus)

    def set_theme(self, mode: str):
        if mode == theme.MODE:
            return
        self.settings.setValue("theme", mode)
        motion.crossfade([self, self._toolpanel], lambda: theme.set_mode(mode, QApplication.instance()))

    def _theme_changed(self):
        for w in self.findChildren(QWidget):
            w.update()
        self._redraw_all()

    def _update_project_name(self):
        if self.project_path is not None:
            name = self.project_path.stem
        elif self.songs:
            name = " + ".join(s.name for s in self.songs)
        else:
            name = tr("Yeni proje")
        fm = self.proj_name.fontMetrics()
        self.proj_name.setText(fm.elidedText(name, Qt.ElideRight, 460))
        self.proj_name.setToolTip(name)
        empty = not self.songs and self.project_path is None
        if self.proj_name.property("empty") != empty:
            self.proj_name.setProperty("empty", empty)
            repolish(self.proj_name)
        self.setWindowTitle(APP_NAME)

    def _update_enabled(self):
        has = bool(self.songs)
        for w in (self.btn_start, self.btn_play, self.btn_stop, self.z_out, self.z_in, self.z_fit, self.mix_b,
                  self.seekline, self.time_edit):
            w.setEnabled(has)
        set_icon(self.btn_play, "pause" if self.engine.playing else "play", 16, "paper" if has else "faint")
        for b, n, s in ((self.btn_start, "skip-back", 16), (self.btn_stop, "stop", 14), (self.z_out, "zoom-out", 16),
                        (self.z_in, "zoom-in", 16), (self.z_fit, "zoom-fit", 16)):
            set_icon(b, n, s, "ink" if has else "faint")
        first = True
        for i in range(self.list_l.count()):
            w = self.list_l.itemAt(i).widget()
            if isinstance(w, SongPanel):
                w.set_first(first)
                first = False
            elif isinstance(w, PendingPanel):
                first = False

    def recent_projects(self) -> list[Path]:
        raw = self.settings.value("recent_projects", []) or []
        if isinstance(raw, str):
            raw = [raw]
        return [Path(p) for p in raw if Path(p).exists()]

    def _remember(self, path: Path):
        items = [str(path)] + [str(p) for p in self.recent_projects() if p != path]
        self.settings.setValue("recent_projects", items[:8])

    # ------------------------------------------------ transport / view

    def toggle_play(self):
        if self.engine.playing:
            self.engine.pause()
        elif self.engine.length:
            self.engine.play()

    def stop(self):
        self.engine.stop()

    def seek(self, sample: int):
        self.engine.seek(sample)
        self._follow = True
        start, length = self.view.span(self.engine.length)
        if 0 < length < self.engine.length and not (start <= self.engine.pos < start + length):
            self._animate_view(self.engine.pos - length // 10, length, 240)
        self._last_pos = -1
        self._redraw_all()

    def seek_from_x(self, x: float, width: int):
        start, length = self.view.span(self.engine.length)
        if self.engine.length:
            self.seek(int(start + x / max(1, width) * length))

    def timeline_wheel(self, ev, width: int):
        mods = ev.modifiers()
        dy = ev.angleDelta().y() or ev.angleDelta().x()
        if mods & Qt.ControlModifier:
            start, length = self._view_goal()
            anchor = int(start + ev.position().x() / max(1, width) * length)
            self.zoom(1.25 if dy > 0 else 0.8, anchor)
            ev.accept()
        elif mods & Qt.ShiftModifier:
            total = self.engine.length
            start, length = self._view_goal()
            if 0 < length < total:
                goal = max(0, min(total - length, int(start - dy / 120 * length * 0.15)))
                self._animate_view(goal, length, 200)
            self._follow = False  # the user is looking somewhere else; stop dragging the view back
            ev.accept()
        else:
            ev.ignore()

    # The view glides to where it is going: zoom keeps the point under the mouse still,
    # panning slides. Wheel turns during a glide add up from where it is heading.

    def _view_goal(self) -> tuple[int, int]:
        goal = getattr(self, "_vgoal", None)
        if goal is not None and self._view_moving():
            return goal
        return self.view.span(self.engine.length)

    def _view_moving(self) -> bool:
        anim = getattr(self, "_vanim", None)
        try:
            return anim is not None and anim.state() == QAbstractAnimation.State.Running
        except RuntimeError:  # finished and deleted
            return False

    def _animate_view(self, start: int, length: int, duration: int = 220):
        total = self.engine.length
        if not total:
            return
        length = int(max(SR * 2, min(total, length)))
        start = int(max(0, min(total - length, start)))
        s0, l0 = self.view.span(total)
        old = getattr(self, "_vanim", None)
        if old is not None:
            try:
                old.stop()
            except RuntimeError:
                pass
        self._vgoal = (start, length)
        if abs(l0 - length) > 1:  # zoom: the one point both views agree on stays put
            anchor = (s0 * length - start * l0) / (length - l0)
        else:
            anchor = None

        def step(t):
            ln = l0 * (length / l0) ** t
            if anchor is None:
                st = s0 + (start - s0) * t
            else:
                st = anchor - (anchor - s0) / l0 * ln
            self.view.length = int(ln) if int(ln) < total else 0
            self.view.start = int(max(0, min(total - ln, st)))
            self._view_changed()

        self._vanim = motion.tween(self, 0.0, 1.0, duration, step)

    def zoom(self, factor: float, anchor: int | None = None):
        total = self.engine.length
        if not total:
            return
        start, length = self._view_goal()
        if anchor is None:
            pos = self.engine.pos
            anchor = pos if start <= pos <= start + length else start + length // 2
        new_len = int(max(SR * 2, min(total, length / factor)))
        rel = (anchor - start) / max(1, length)
        self._animate_view(int(anchor - rel * new_len), new_len)

    def zoom_fit(self):
        total = self.engine.length
        if total:
            self._animate_view(0, total)
        else:
            self.view.start, self.view.length = 0, 0
            self._view_changed()

    def _view_changed(self):
        total = self.engine.length
        start, length = self.view.span(total)
        zoomed = 0 < length < total
        self.hrow.setVisible(zoomed)
        if zoomed:
            self.hbar.blockSignals(True)
            self.hbar.setRange(0, total - length)
            self.hbar.setPageStep(length)
            self.hbar.setSingleStep(max(1, length // 20))
            self.hbar.setValue(start)
            self.hbar.blockSignals(False)
        self._redraw_all()

    def _on_hbar(self, v):
        anim = getattr(self, "_vanim", None)
        if anim is not None:
            try:
                anim.stop()
            except RuntimeError:
                pass
        self.view.start = v
        self._follow = False
        self._redraw_all()

    def _check_audio(self):
        """Playing but no audio callbacks for 1.5 s: the device went away or stalled. Reopen it."""
        e = self.engine
        now = time.time()
        if e.callback_error and not self._audio_warned:
            self._audio_warned = True
            box = QMessageBox(QMessageBox.Warning, tr("Çalma hatası"),
                              tr("Ses çalınırken bir hata oldu. Ayrıntılar logs\\app.log dosyasında."), parent=self)
            box.setDetailedText(e.callback_error)
            box.show()
        if not e.playing:
            self._watch = (e.callbacks, now)
            return
        cb, t0 = self._watch
        if e.callbacks != cb:
            self._watch = (e.callbacks, now)
        elif now - t0 > 1.5:
            self._watch = (e.callbacks, now)
            print("[ses] akış durmuş görünüyor, yeniden açılıyor", flush=True)
            if not e.open_stream():
                e.pause()
                QMessageBox.warning(self, tr("Ses çıkışı yok"),
                                    tr("Ses cihazı açılamadı. Hoparlör/kulaklık bağlantısını kontrol et.\n\n{0}", e.error))
            else:
                self.top_status.message(tr("Ses çıkışı yeniden başlatıldı"))

    def _tick(self):
        self._check_audio()
        e = self.engine
        if e.playing != self._was_playing:
            self._was_playing = e.playing
            set_icon(self.btn_play, "pause" if e.playing else "play", 16, "paper" if self.songs else "faint")
            self.btn_play.setToolTip((tr("Duraklat") if e.playing else tr("Oynat")) + tr(" (Boşluk)"))
        if e.pos != self._last_pos:
            prev = self._last_pos
            self._last_pos = e.pos
            self.time_edit.show_time(e.pos / SR)
            self.time_total.setText(f"/ {fmt_time(e.length)}")
            self.seekline.set_frac(e.pos / e.length if e.length else 0.0)
            start, length = self.view.span(e.length)
            inside = start <= e.pos < start + length
            if not self._follow and inside and prev >= 0 and start <= prev < start + length:
                self._follow = True  # playhead came into the part the user is looking at
            gs, gl = self._view_goal()
            heading_there = gs <= e.pos < gs + gl
            if e.playing and self._follow and 0 < length < e.length and not inside and not heading_there:
                self._animate_view(e.pos - length // 20, length, 260)  # next page
            else:
                self._redraw_all()
            if self.tools.get("lyrics"):
                for p in self.panels.values():
                    p.update_lyrics(e.pos / SR)

    def _redraw_all(self):
        for p in self.panels.values():
            p.redraw()

    # ------------------------------------------------ mix state

    def is_audible(self, song: Song, stem: Stem) -> bool:
        return is_audible(song, stem)

    def mix_changed(self, redraw: bool = True):
        self.engine.update(self.songs)
        self._last_pos = -1
        self._unsaved = True
        if redraw:
            self._view_changed()

    def stems_changed(self, song: Song, redraw: bool = True):
        """Mute/solo/volume changed. A stem that becomes audible but still has the old tempo/key
        is processed now (only that one)."""
        self.mix_changed(redraw)
        panel = self.panels.get(song.id)
        if panel and panel._busy:
            return
        stale = [st.source for st in song.stems if wants_audible(song, st) and song.is_stale(st)]
        if stale:
            self.render_song(song, target=False, sources=stale)

    # ------------------------------------------------ jobs

    def _run(self, pool: QThreadPool, job: Job, on_done, label_text: str, strip: StatusStrip, on_fail=None,
             on_cancel=None):
        self._jobs.add(job)
        strip.job_started(label_text, cancel=job.cancel)

        def done(res):
            self._jobs.discard(job)
            strip.job_finished()
            on_done(res)

        def failed(msg):
            self._jobs.discard(job)
            strip.job_finished()
            if on_fail:
                on_fail()
            self.on_job_failed(label_text, msg)

        def cancelled():
            self._jobs.discard(job)
            strip.job_finished()
            if on_fail:
                on_fail()
            if on_cancel:
                on_cancel()
            strip.message(tr("{0}: iptal edildi", label_text), 4000)

        job.signals.progress.connect(strip.set_progress)
        job.signals.status.connect(strip.set_text)
        job.signals.done.connect(done)
        job.signals.failed.connect(failed)
        job.signals.cancelled.connect(cancelled)
        pool.start(job)

    def on_job_failed(self, label_text: str, msg: str):
        first = msg.split("\n", 1)[0]
        box = QMessageBox(QMessageBox.Critical, tr("İşlem başarısız"), f"{label_text}\n\n{first}", parent=self)
        box.setDetailedText(msg)
        box.exec()

    def _strip_for(self, song: Song) -> StatusStrip:
        panel = self.panels.get(song.id)
        return panel.status if panel else self.top_status

    # ------------------------------------------------ songs

    def add_songs_dialog(self):
        start = self.settings.value("last_open_dir", str(Path.home() / "Music"))
        files, _ = QFileDialog.getOpenFileNames(
            self, tr("Şarkı seç"), start,
            tr("Ses ve video dosyaları (") + " ".join("*" + e for e in sorted(AUDIO_EXT)) + tr(");;Tüm dosyalar (*)"))
        if files:
            self.settings.setValue("last_open_dir", str(Path(files[0]).parent))
            self.add_files(files)

    def add_files(self, files: list[str]):
        dlg = StemChoiceDialog(self, tr("Kaç parçaya ayrılsın?"), files=files)
        if not dlg.exec():
            return
        sel = dlg.selection()
        for f in files:
            self.add_song(f, sel)

    def _show_empty(self, show: bool):
        self.empty.setVisible(show)
        if show:
            self.empty.refresh()

    def add_song(self, path: str, selection: list[str] | None = None):
        selection = selection or model.PRESET_4
        text = {tuple(model.PRESET_4): tr("4 stem"), tuple(model.PRESET_6): tr("6 stem")}.get(
            tuple(p for p in model.ALL_PARTS if p in selection), tr("özel seçim"))
        pending = PendingPanel(path, text)
        self._show_empty(False)
        self.list_l.insertWidget(self.list_l.count() - 1, pending)
        self._update_enabled()

        def failed(msg):
            self._jobs.discard(job)
            pending.setParent(None)
            pending.deleteLater()
            if not self.songs and not self.list_w.findChildren(PendingPanel):
                self._show_empty(True)
            self.on_job_failed(tr("{0} ayrılamadı", Path(path).name), msg)

        def done(song):
            self._jobs.discard(job)
            self._song_ready(song, replace=pending)

        def cancelled():
            self._jobs.discard(job)
            pending.setParent(None)
            pending.deleteLater()
            if not self.songs and not self.list_w.findChildren(PendingPanel):
                self._show_empty(True)
            self._update_enabled()
            self.top_status.message(tr("{0}: ayırma iptal edildi", Path(path).stem), 4000)

        job = Job(jobs.separate, path, selection)
        self._jobs.add(job)
        pending.status.set_cancel(job.cancel)
        job.signals.progress.connect(pending.status.set_progress)
        job.signals.status.connect(pending.status.set_text)
        job.signals.done.connect(done)
        job.signals.failed.connect(failed)
        job.signals.cancelled.connect(cancelled)
        self.sep_pool.start(job)

    def _song_ready(self, song: Song, replace: QWidget | None = None, mixer: dict | None = None):
        self.songs.append(song)
        panel = SongPanel(self, song)
        self.panels[song.id] = panel
        self._show_empty(False)
        if replace is not None:
            idx = self.list_l.indexOf(replace)
            replace.setParent(None)
            replace.deleteLater()
            self.list_l.insertWidget(idx, panel)
        else:
            self.list_l.insertWidget(self.list_l.count() - 1, panel)
        motion.reveal(panel, motion.SLOW)
        self.mix_changed()
        for p in self.panels.values():
            p.refresh()  # song mute buttons appear once there are two songs
        self._update_project_name()
        self._update_enabled()
        needs_tools = any(self.tools.get(t) for t in (*jobs.VOCAL_TOOLS, "metronome"))
        if song.dirty or needs_tools or mixer:
            self.render_song(song, rebuild=True, target=True, mixer=mixer)
        if self.tools.get("lyrics"):
            self.make_lyrics(song)

    def remove_song(self, song: Song):
        if song not in self.songs:
            return
        self.songs.remove(song)
        panel = self.panels.pop(song.id)
        panel.setParent(None)
        panel.deleteLater()
        if not self.songs:
            self.engine.stop()
            self.zoom_fit()
            if not self.list_w.findChildren(PendingPanel):
                self._show_empty(True)
        self.mix_changed()
        for p in self.panels.values():
            p.refresh()
        self._update_project_name()
        self._update_enabled()

    def render_song(self, song: Song, rebuild: bool = False, target: bool = True, mixer: dict | None = None,
                    sources: list[str] | None | str = "audible", selection: list[str] | None = None):
        """target=True: apply the BPM/key the user set; False: keep what is playing.
        sources='audible': only stems that are heard now get the tempo/key change; the others
        are processed when they are turned on."""
        bpm = song.target_bpm if target else song.applied_bpm
        semi = song.semitones if target else song.applied_semitones
        selection = list(selection or song.selection)
        if sources == "audible":
            if mixer:
                sources = None
            else:
                sources = [st.source for st in song.stems if wants_audible(song, st)]
                if rebuild:  # stems the tools create inherit the vocal's state
                    if "vocals" in sources:
                        sources += ["lead", "backing"]
                    if "lead" in sources or "backing" in sources:
                        sources += ["vocals"]
                    known = {st.source for st in song.stems}
                    sources += [p for p in model.ALL_PARTS if p not in known]
        panel = self.panels.get(song.id)
        if panel:
            panel.set_busy(True)
        pool = self.sep_pool if rebuild and any(self.tools.get(t) for t in jobs.VOCAL_TOOLS) else self.work_pool

        def done(res):
            self._rendered(res, mixer)

        def undo():
            if target and not rebuild:  # cancelled change: back to what is playing
                song.target_bpm, song.semitones = song.applied_bpm, song.applied_semitones
                if panel:
                    panel.refresh()

        self._run(pool, Job(jobs.render, song, dict(self.tools), selection, bpm, semi, self.fast_mode, rebuild, sources),
                  done, tr("Tempo/ton işleniyor") if not rebuild else tr("Hazırlanıyor"), self._strip_for(song),
                  on_fail=lambda: panel and panel.set_busy(False), on_cancel=undo)

    def _rendered(self, res, mixer: dict | None = None):
        song, originals, audios, selection, bpm, semi, fast = res
        if song not in self.songs:
            return
        key = (round(bpm, 3), semi)
        untouched = abs(bpm - song.bpm) < 1e-3 and semi == 0
        old = {st.source: st for st in song.stems}
        inherit = {"lead": "vocals", "backing": "vocals", "vocals": "lead"}
        new_stems, changed = [], list(old) != list(originals)
        for src, orig in originals.items():
            st = old.get(src)
            if st is None:
                st = Stem(src, orig, orig, rendered=None)
                ref = old.get(inherit.get(src, ""))
                if ref is not None:
                    st.volume, st.pan, st.muted, st.solo = ref.volume, ref.pan, ref.muted, ref.solo
            replaced = st.original is not orig
            st.original = orig
            if src in audios:
                st.set_audio(audios[src], key)
            elif untouched:
                st.set_audio(orig, key)
            elif replaced:
                st.set_audio(orig, None)  # needs processing before it can play
            if mixer and src in mixer:
                e = mixer[src]
                st.volume, st.pan, st.muted, st.solo = e["volume"], e["pan"], e["muted"], e["solo"]
                changed = True
            new_stems.append(st)
        song.stems = new_stems
        song.selection = selection
        song.applied_bpm, song.applied_semitones = bpm, semi
        song.applied_fast = fast and song.changed
        panel = self.panels.get(song.id)
        if panel:
            if changed:
                panel.rebuild_rows()
            panel.set_busy(False)
        self.mix_changed()
        stale = [st.source for st in song.stems if wants_audible(song, st) and song.is_stale(st)]
        if stale:  # turned on while this job was running
            self.render_song(song, target=False, sources=stale)

    def change_parts(self, song: Song):
        dlg = StemChoiceDialog(self, tr("Parçaları değiştir"), files=[song.name], current=song.selection)
        dlg.ok.setText(tr("Uygula"))
        if not dlg.exec():
            return
        sel = dlg.selection()
        if sel == song.selection:
            return
        panel = self.panels.get(song.id)
        if panel:
            panel.set_busy(True)

        def done(res):
            s, selection = res
            if panel:
                panel.set_busy(False)
            self.render_song(s, rebuild=True, target=False, selection=selection)

        self._run(self.sep_pool, Job(jobs.change_selection, song, sel), done, tr("Parçalar hazırlanıyor"),
                  self._strip_for(song), on_fail=lambda: panel and panel.set_busy(False))

    def _on_mode(self, key: str):
        self.fast_mode = key == "performance"
        self.settings.setValue("listen_mode", key)
        if not self.fast_mode:  # bring fast-engine audio up to full quality
            for s in self.songs:
                if s.applied_fast and s.changed:
                    self.render_song(s, target=False)

    # ------------------------------------------------ tools

    def show_tools(self):
        if self._toolpanel is None:
            self._toolpanel = ToolPanel(self, self.tools, self.lyrics_lang)
            self._toolpanel.toggled.connect(self.set_tool)
            self._toolpanel.install_requested.connect(self.install_component)
            self._toolpanel.lyrics_language.connect(self._set_lyrics_lang)
            self._toolpanel.lyrics_redo.connect(lambda: self._redo_lyrics(force=True))
            self._toolpanel.dark_toggled.connect(lambda on: self.set_theme("dark" if on else "light"))
        self._toolpanel.show()
        self._toolpanel.raise_()
        self._toolpanel.activateWindow()

    def set_tool(self, tid: str, on: bool):
        self.tools[tid] = on
        self.settings.setValue(f"tool_{tid}", "true" if on else "false")
        if tid in jobs.VOCAL_TOOLS or tid == "metronome":
            for s in self.songs:
                self.render_song(s, rebuild=True, target=False)
        elif tid == "lyrics":
            for s in self.songs:
                p = self.panels.get(s.id)
                if p:
                    p._lyric_idx = -1
                    p.refresh()
                if on:
                    self.make_lyrics(s)
        self._unsaved = True
        self._view_changed()

    def _set_lyrics_lang(self, code: str):
        self.lyrics_lang = code
        self.settings.setValue("lyrics_lang", code)
        self._redo_lyrics()

    def _redo_lyrics(self, force: bool = False):
        if not self.tools.get("lyrics"):
            return
        for s in self.songs:
            if force:
                s.lyrics = {}
            self.make_lyrics(s)

    def install_component(self, cid: str):
        comp = components.COMPONENTS[cid]
        dlg = ProgressDialog(self, tr("Kuruluyor: {0}", comp.title))
        dlg.set_busy()
        dlg.show()

        def work(progress, status):
            components.install(cid, log=status)
            status(tr("Model indiriliyor"))
            components.download_models(cid, log=status)
            return cid

        def done(_):
            dlg.finish(f"{comp.title} kuruldu.")
            if self._toolpanel:
                self._toolpanel.refresh_installed()

        job = Job(work)
        self._jobs.add(job)
        job.signals.status.connect(lambda t: dlg.set_status(t[-160:]))
        job.signals.done.connect(lambda r: (self._jobs.discard(job), done(r)))
        job.signals.failed.connect(lambda m: (self._jobs.discard(job), dlg.fail(), self.on_job_failed(tr("Kurulum"), m)))
        self.work_pool.start(job)

    def make_lyrics(self, song: Song):
        if not components.installed("lyrics"):
            self._strip_for(song).message(tr("Şarkı sözleri aracı kurulu değil: Araç Paneli > Şarkı sözleri > Kur"))
            return
        panel = self.panels.get(song.id)
        if panel:
            panel.set_busy(True)

        def done(res):
            s, _segs = res
            p = self.panels.get(s.id)
            if p:
                p.set_busy(False)
                p._lyric_idx = -1
                p.update_lyrics(self.engine.pos / SR)

        tag = ((f"_rc{song.part_set}" if self.tools.get("recover") else "")
               + ("_dr" if self.tools.get("dereverb") else "") + ("_cl" if self.tools.get("cleanup") else ""))
        hint = ("lead" + tag) if self.tools.get("karaoke") else (("vocals" + tag) if tag else None)
        self._run(self.sep_pool, Job(jobs.lyrics, song, self.lyrics_lang, hint), done, tr("Şarkı sözleri"),
                  self._strip_for(song), on_fail=lambda: panel and panel.set_busy(False))

    def save_lyrics(self, song: Song):
        segs = (song.lyrics or {}).get("segments") or []
        if not segs:
            QMessageBox.information(self, tr("Şarkı sözleri"), tr("Bu şarkı için henüz söz yok."))
            return
        start = Path(self.settings.value("last_export_dir", str(model.APP_DIR / "Exports")))
        path, chosen = QFileDialog.getSaveFileName(
            self, tr("Sözleri kaydet"), str(start / f"{model.safe_name(song.name)}.lrc"),
            tr("Zamanlı sözler (*.lrc);;Düz metin (*.txt)"))
        if not path:
            return
        if path.lower().endswith(".txt"):
            text = "\n".join(seg["text"] for seg in segs)
        else:
            lines = []
            for seg in segs:
                m, s = divmod(seg["start"], 60)
                lines.append(f"[{int(m):02d}:{s:05.2f}]{seg['text']}")
            text = "\n".join(lines)
        Path(path).write_text(text + "\n", "utf-8")
        self._strip_for(song).message(tr("Sözler kaydedildi: {0}", Path(path).name))

    def show_credits(self):
        CreditsDialog(self).exec()

    # ------------------------------------------------ export

    def _warn_dirty(self, songs) -> bool:
        dirty = [s for s in songs if s.dirty]
        if not dirty:
            return True
        names = ", ".join(s.name for s in dirty)
        r = QMessageBox.question(
            self, tr("Uygulanmamış değişiklik"),
            tr("{0} için ayarladığın tempo/ton henüz uygulanmadı.\nŞu an çalan hal kaydedilecek. Devam edilsin mi?", names))
        return r == QMessageBox.Yes

    @staticmethod
    def _hq_note(songs) -> str:
        if any((s.applied_fast and s.changed) or any(s.is_stale(st) for st in s.stems) for s in songs):
            return (tr("Dinlediğin ses hızlı motorla hazırlandı ya da bazı kanallar henüz işlenmedi; "
                    "dışa aktarırken en yüksek kalitede yeniden işlenecek."))
        return ""

    def _export_run(self, title: str, job: Job, folder: Path, done_text, done_title: str):
        dlg = ProgressDialog(self, title)
        dlg.allow_cancel(job.cancel)
        job.signals.cancelled.connect(lambda: (self._jobs.discard(job), dlg.cancelled()))
        self._jobs.add(job)
        job.signals.progress.connect(dlg.set_progress)
        job.signals.status.connect(dlg.set_status)

        def done(res):
            self._jobs.discard(job)
            dlg.finish(done_text(res), folder, done_title)

        def failed(msg):
            self._jobs.discard(job)
            dlg.fail()
            self.on_job_failed(title, msg)

        job.signals.done.connect(done)
        job.signals.failed.connect(failed)
        dlg.show()
        self.work_pool.start(job)

    def export_stem(self, song: Song, stem: Stem):
        if not self._warn_dirty([song]):
            return
        dlg = ExportDialog(self, "stem", song.export_name(stem.file_label), 1,
                           stem.original.shape[1] / SR / song.applied_stretch, self._hq_note([song]))
        if not dlg.exec():
            return
        st = dlg.result_settings()
        path = st.path()
        self._export_run(tr("Stem dışa aktarılıyor"), Job(jobs.export, [(path, song, stem)], st.quality, st.rate),
                         path.parent, lambda _r: tr("Kaydedildi: {0}", path.name), tr("Stem dışa aktarıldı"))

    def export_all_stems(self, song: Song):
        if not self._warn_dirty([song]):
            return
        stems = [s for s in song.stems if not s.is_click]
        dlg = ExportDialog(self, "stems", song.export_name(), len(stems),
                           max(s.original.shape[1] for s in stems) / SR / song.applied_stretch, self._hq_note([song]))
        if not dlg.exec():
            return
        st = dlg.result_settings()
        folder = st.folder / model.safe_name(st.name)
        items = [(folder / f"{song.export_name(s.file_label)}.{st.fmt}", song, s) for s in stems]
        self._export_run(tr("Stemler dışa aktarılıyor"), Job(jobs.export, items, st.quality, st.rate),
                         folder, lambda _r: tr_n("{0} stem kaydedildi: {1}", len(items), folder.name), tr("Stemler dışa aktarıldı"))

    def mix_name(self) -> str:
        audible = [(s, [st for st in s.stems if not st.is_click and wants_audible(s, st)]) for s in self.songs]
        audible = [(s, sts) for s, sts in audible if sts]
        if not audible:
            return "Mix"
        if len(audible) == 1:
            song, sts = audible[0]
            all_real = [st for st in song.stems if not st.is_click]
            name = "mix" if len(sts) == len(all_real) else " + ".join(st.file_label for st in sts)
            return song.export_name(name)
        return model.safe_name(" + ".join(s.name for s, _ in audible) + tr(" (mix)"))

    def export_mix(self):
        if not self.songs:
            return
        if not self._warn_dirty(self.songs):
            return
        dlg = ExportDialog(self, "mix", self.mix_name(), 1, self.engine.length / SR, self._hq_note(self.songs))
        if not dlg.exec():
            return
        st = dlg.result_settings()
        path = st.path()
        songs = list(self.songs)
        self._export_run(tr("Mix dışa aktarılıyor"),
                         Job(jobs.export_mix, songs, self.engine.master, path, st.quality, st.rate, wants_audible),
                         path.parent, lambda p: tr("Mix kaydedildi: {0}", Path(p).name), tr("Mix dışa aktarıldı"))

    # ------------------------------------------------ project

    def _confirm_discard(self, action: str) -> bool:
        """Unsaved project: ask before it is lost. True = go on."""
        if not self.songs or not self._unsaved:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(tr("Kaydedilmemiş proje"))
        box.setText(tr("Projede kaydedilmemiş değişiklikler var."))
        box.setInformativeText(tr("{0} önce projeyi kaydetmek ister misin? Dışa aktarmadığın stemler ve ayarlar kaydetmezsen kaybolur (ayrılmış stemler önbellekte kalır).", action))
        save = box.addButton(tr("Kaydet"), QMessageBox.AcceptRole)
        discard = box.addButton(tr("Kaydetmeden devam et"), QMessageBox.DestructiveRole)
        box.addButton(tr("Vazgeç"), QMessageBox.RejectRole)
        box.setDefaultButton(save)
        fit_buttons(box)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return self.save_project()
        return clicked is discard

    def new_project(self, ask: bool = True):
        if ask and not self._confirm_discard(tr("Yeni projeye geçmeden")):
            return
        for s in list(self.songs):
            self.remove_song(s)
        self.project_path = None
        self._unsaved = False
        self._update_project_name()

    def save_project(self, ask: bool = False) -> bool:
        if not self.songs:
            QMessageBox.information(self, tr("Kaydet"), tr("Kaydedilecek şarkı yok."))
            return False
        if ask or self.project_path is None:
            base = model.APP_DIR / "Projects"
            base.mkdir(parents=True, exist_ok=True)
            default = self.songs[0].name if len(self.songs) == 1 else tr("Proje")
            path, _ = QFileDialog.getSaveFileName(self, tr("Projeyi kaydet"),
                                                  str(base / f"{model.safe_name(default)}.stemproj"),
                                                  f"{APP_NAME} projesi (*.stemproj)")
            if not path:
                return False
            self.project_path = Path(path)
        model.save_project(self.project_path, self.songs, self.engine.master, self.tools)
        self._unsaved = False
        self._remember(self.project_path)
        self._update_project_name()
        self.top_status.message(tr("Proje kaydedildi: {0}", self.project_path.name))
        return True

    def open_project(self, path: Path | str | None = None):
        if not self._confirm_discard(tr("Başka proje açmadan")):
            return
        if not path:
            base = model.APP_DIR / "Projects"
            base.mkdir(parents=True, exist_ok=True)
            path, _ = QFileDialog.getOpenFileName(self, tr("Proje aç"), str(base), f"{APP_NAME} projesi (*.stemproj)")
            if not path:
                return
        path = Path(path)
        try:
            data = model.load_project_file(path)
        except Exception as exc:
            QMessageBox.critical(self, tr("Proje açılamadı"), str(exc))
            return
        self.new_project(ask=False)
        self.project_path = path
        self._remember(path)
        self._update_project_name()
        self.master.set_db(lin_to_db(data.get("master", 1.0)), emit=True)
        for tid, on in data.get("tools", {}).items():
            if tid in self.tools:
                self.tools[tid] = bool(on)
                if self._toolpanel:
                    self._toolpanel.set_state(tid, bool(on))

        def load(entries, progress, status):
            out = []
            for i, e in enumerate(entries):
                status(tr("Yükleniyor: {0}", e.get('name', '')))
                song, mixer = model.song_from_project_entry(e)
                jobs.ensure_clean(song, status)
                out.append((song, mixer))
                progress((i + 1) / len(entries))
            return out

        def loaded(items):
            for song, mixer in items:
                self._song_ready(song, mixer=mixer)
            self._unsaved = False

        self._run(self.work_pool, Job(load, data.get("songs", [])), loaded, tr("Proje açılıyor"), self.top_status)

    # ------------------------------------------------ drag & drop

    @staticmethod
    def _audio_files(ev) -> list[str]:
        if not ev.mimeData().hasUrls():
            return []
        return [u.toLocalFile() for u in ev.mimeData().urls() if Path(u.toLocalFile()).suffix.lower() in AUDIO_EXT]

    def dragEnterEvent(self, ev):
        files = self._audio_files(ev)
        if files:
            ev.acceptProposedAction()
            self.overlay.show_for([Path(f).name for f in files])

    def dragLeaveEvent(self, ev):
        self.overlay.leave()

    def dropEvent(self, ev):
        self.overlay.leave()
        files = self._audio_files(ev)
        if files:
            self.add_files(files)

    def closeEvent(self, ev):
        if not self._confirm_discard(tr("Çıkmadan")):
            ev.ignore()
            return
        self.engine.close()
        if self._toolpanel:
            self._toolpanel.close()
        super().closeEvent(ev)


def run(on_step=None):
    """on_step(n, text): reports start-up steps to the splash window."""
    import sys

    if sys.platform == "win32":
        try:  # own taskbar entry with our icon instead of Python's
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ANAR.Sound")
        except Exception:
            pass
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "icons" / "app.ico")))
    app.setStyle("Fusion")
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    qt_tr = QTranslator(app)
    from . import i18n

    if qt_tr.load(QLocale(i18n.LANG), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_tr)
    motion.install(app)
    theme.load_fonts()
    settings = QSettings("StemStudio", "StemStudio")
    theme.set_mode(settings.value("theme", "light"), app)
    if on_step:
        on_step(4, tr("Açılıyor"))
    win = MainWindow()
    win.show()
    if on_step:
        QTimer.singleShot(0, lambda: on_step(0, ""))
    files = [a for a in sys.argv[1:] if Path(a).suffix.lower() in AUDIO_EXT]
    if files:
        QTimer.singleShot(300, lambda: win.add_files(files))
    sys.exit(app.exec())
