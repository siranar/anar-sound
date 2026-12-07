"""Export window: name, format, quality, sample rate, destination."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout

from .i18n import tr, tr_n
from . import dsp, model
from .dialogs import Dialog, buttons
from .widgets import DEC, ComboBox, Segmented, label, tabular

FORMATS = [("wav", "WAV"), ("flac", "FLAC"), ("mp3", "MP3")]
FORMAT_TIPS = {"wav": tr("Kayıpsız, her programda açılır"), "flac": tr("Kayıpsız ve daha küçük"),
               "mp3": tr("Küçük dosya, paylaşmak için")}
RATES = [(44100, "44.1 kHz"), (48000, "48 kHz")]
RATE_TIPS = {44100: tr("Müzik ve dijital platformlar"), 48000: tr("Video projeleri")}


@dataclass
class ExportSettings:
    name: str
    folder: Path
    fmt: str
    quality: str
    rate: int

    def path(self, name: str | None = None) -> Path:
        return self.folder / f"{model.safe_name(name or self.name)}.{self.fmt}"


class ExportDialog(Dialog):
    """kind: 'stem' (one file), 'stems' (one folder of files) or 'mix' (one file)."""

    def __init__(self, parent, kind: str, default_name: str, file_count: int, seconds: float, note: str = ""):
        title = {"stem": tr("Stemi dışa aktar"), "stems": tr("Tüm stemleri dışa aktar"), "mix": tr("Mix'i dışa aktar")}[kind]
        super().__init__(parent, title, 600)
        self.kind = kind
        self.file_count = file_count
        self.seconds = seconds
        self.note = note
        self.settings = QSettings("StemStudio", "StemStudio")

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(14)
        grid.setColumnMinimumWidth(0, 120)

        def row(i, text, w):
            l = label(text, "FieldLabel")
            grid.addWidget(l, i, 0, Qt.AlignVCenter)
            if isinstance(w, QHBoxLayout):
                grid.addLayout(w, i, 1)
            else:
                grid.addWidget(w, i, 1, Qt.AlignLeft if not isinstance(w, QLineEdit) else Qt.Alignment())

        self.name = QLineEdit(default_name)
        self.name.setPlaceholderText(tr("Dosya adı"))
        self.fmt = Segmented(FORMATS, tips=FORMAT_TIPS)
        self.quality = ComboBox()
        self.quality.setFixedWidth(260)
        self.rate = Segmented(RATES, tips=RATE_TIPS)
        dest = QHBoxLayout()
        dest.setSpacing(8)
        self.folder = QLineEdit(self._default_folder())
        browse = QPushButton(tr("Gözat"))
        browse.clicked.connect(self._browse)
        dest.addWidget(self.folder, 1)
        dest.addWidget(browse)
        row(0, tr("Klasör adı") if kind == "stems" else tr("Dosya adı"), self.name)
        row(1, tr("Biçim"), self.fmt)
        row(2, tr("Kalite"), self.quality)
        row(3, tr("Örnekleme"), self.rate)
        row(4, tr("Kayıt yeri"), dest)
        self.root.addLayout(grid)

        sumf = QFrame()
        sumf.setObjectName("Summary")
        sl = QVBoxLayout(sumf)
        sl.setContentsMargins(0, 12, 0, 0)
        self.summary = label("", "Soft", wrap=True)
        tabular(self.summary)
        sl.addWidget(self.summary)
        self.root.addWidget(sumf)
        self.root.addStretch(1)

        cancel = QPushButton(tr("Vazgeç"))
        cancel.clicked.connect(self.reject)
        ok = QPushButton(tr("Dışa aktar"))
        ok.setObjectName("Primary")
        ok.setDefault(True)
        ok.clicked.connect(self._accept)
        self.root.addLayout(buttons(ok, cancel))

        last_fmt = self.settings.value("export_fmt", "wav")
        self.fmt.set_value(last_fmt if last_fmt in dict(FORMATS) else "wav")
        self._fill_quality()
        last_q = self.settings.value(f"export_quality_{self.fmt.value()}", None)
        if last_q is not None and self.quality.findData(last_q) >= 0:
            self.quality.setCurrentIndex(self.quality.findData(last_q))
        rate = int(self.settings.value("export_rate", 44100))
        self.rate.set_value(rate if rate in dict(RATES) else 44100)
        self.fmt.changed.connect(lambda _k: self._fill_quality())
        self.quality.currentIndexChanged.connect(self._update_summary)
        self.rate.changed.connect(lambda _k: self._update_summary())
        self.name.textChanged.connect(self._update_summary)
        self.folder.textChanged.connect(self._update_summary)
        self._update_summary()

    def _default_folder(self) -> str:
        d = Path(self.settings.value("last_export_dir", str(model.APP_DIR / "Exports")))
        if not d.exists():
            d = model.APP_DIR / "Exports"
            d.mkdir(parents=True, exist_ok=True)
        return str(d)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, tr("Kayıt yeri"), self.folder.text())
        if d:
            self.folder.setText(d)

    def _fill_quality(self):
        fmt = self.fmt.value()
        self.quality.blockSignals(True)
        self.quality.clear()
        for k, text in dsp.EXPORT_QUALITY[fmt]:
            self.quality.addItem(text, k)
        default = "24" if fmt in ("wav", "flac") else "320"
        self.quality.setCurrentIndex(max(0, self.quality.findData(default)))
        self.quality.blockSignals(False)
        self._update_summary()

    def _bytes_per_file(self) -> float:
        fmt, q, rate = self.fmt.value(), self.quality.currentData(), self.rate.value()
        if fmt == "mp3":
            return int(q) * 1000 / 8 * self.seconds
        bits = 32 if q == "float" else int(q)
        size = rate * 2 * bits / 8 * self.seconds
        return size * (0.6 if fmt == "flac" else 1.0)

    def _update_summary(self):
        if self.quality.currentData() is None or self.rate.value() is None:
            return
        total = self._bytes_per_file() * self.file_count / 1e6
        folder = Path(self.folder.text() or ".")
        name = model.safe_name(self.name.text() or "adsiz")
        where = folder / name if self.kind == "stems" else folder / f"{name}.{self.fmt.value()}"
        size = f"{total / 1000:.1f} GB".replace(".", DEC) if total >= 1000 else f"{total:.0f} MB"
        txt = tr_n("{0} dosya, yaklaşık {1}.", self.file_count, size)
        if self.note:
            txt += " " + self.note
        self.summary.setText(txt)
        self.summary.setToolTip(str(where))

    def _accept(self):
        if not self.name.text().strip():
            self.name.setFocus()
            return
        folder = Path(self.folder.text())
        folder.mkdir(parents=True, exist_ok=True)
        fmt = self.fmt.value()
        self.settings.setValue("export_fmt", fmt)
        self.settings.setValue(f"export_quality_{fmt}", self.quality.currentData())
        self.settings.setValue("export_rate", self.rate.value())
        self.settings.setValue("last_export_dir", str(folder))
        self.accept()

    def result_settings(self) -> ExportSettings:
        return ExportSettings(self.name.text().strip(), Path(self.folder.text()), self.fmt.value(),
                              self.quality.currentData(), self.rate.value())
