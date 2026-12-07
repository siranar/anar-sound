"""Araç Paneli: feature list with on/off switches on the left, explanation on the right."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from . import i18n
from .i18n import tr
from . import components, motion
from .widgets import ComboBox, ToggleSwitch, label, repolish, tab_focus_only, vline


@dataclass
class Tool:
    id: str
    title: str
    summary: str
    description: str
    usage: str
    warning: str = ""


TOOLS = [
    Tool(
        "recover", tr("Kaçan vokali geri al"),
        tr("Vokal ayırmanın kaçırdığı küçük vokal parçalarını bulup Vokal kanalına ekler."),
        tr("Vokal modeli (BS-RoFormer) şarkıdan vokali ayırırken özellikle yankı kuyruklarını, fısıltıları ve "
        "arka vokalleri tam alamayabilir. Bu araç aynı modeli kalan enstrümantal üzerinde ikinci kez "
        "çalıştırır ve bulduğu vokali Vokal kanalına ekler. Diğer kanalı her zaman vokal sızıntısı "
        "temizleyiciden geçtiği için orada vokal kalmaz; bu araç o vokali kaybetmek yerine Vokal'e geri kazandırır."),
        tr("Anahtarı aç. Tüm şarkıların vokaline uygulanır, sonradan eklediklerine de. Kapatınca ilk geçişteki "
        "vokale dönersin. Yankı silme, temizleme ve ana/arka vokal ayırma açıksa bu vokal üzerinde çalışırlar."),
        tr("Vokal ayırma süresi yaklaşık iki katına çıkar (sonuç saklandığı için şarkı başına bir kez). "
        "Çok yoğun düzenlemelerde vokale az miktarda enstrüman kırıntısı karışabilir."),
    ),
    Tool(
        "dereverb", tr("Yankı silme"),
        tr("Vokaldeki oda yankısını ve reverb efektini azaltır."),
        tr("Vokal kanalı Mel-Band RoFormer De-Reverb modelinden geçirilir. Model sesin kendisini "
        "yankısından ayırır ve yalnızca kuru (yankısız) vokali bırakır. Vokali başka bir "
        "şarkıda kullanacaksan ya da üzerine kendi efektini koyacaksan işe yarar."),
        tr("Anahtarı aç. Projedeki tüm şarkıların vokali işlenir, sonradan eklediğin şarkılara da "
        "kendiliğinden uygulanır. Kapatınca orijinal vokale dönersin; işlenmiş hali saklandığı için "
        "tekrar açmak anında olur."),
        tr("İlk kullanımda model internetten indirilir (birkaç yüz MB). Yankı şarkının bilinçli bir "
        "parçasıysa (koro, ambiyans) silmek vokali kuru ve yakın duyurabilir."),
    ),
    Tool(
        "cleanup", tr("Vokal temizleme"),
        tr("Vokaldeki hışırtıyı, gürültüyü ve ayırmadan kalan kırıntıları temizler."),
        tr("Vokal kanalı Mel-Band RoFormer Denoise modelinden geçirilir. Kayıt gürültüsü, hışırtı ve "
        "ayırma sırasında vokale karışmış küçük enstrüman kırıntıları azaltılır. Yankı silme de "
        "açıksa önce yankı silinir, sonra temizlenir."),
        tr("Anahtarı aç. Tüm şarkıların vokaline uygulanır. Kapatınca orijinal vokale dönersin."),
        tr("İlk kullanımda model indirilir (birkaç yüz MB). Çok temiz stüdyo kayıtlarında fark az olur."),
    ),
    Tool(
        "karaoke", tr("Ana / arka vokal ayırma"),
        tr("Vokali ana vokal ve arka vokaller (koro, armoni) olarak ikiye böler."),
        tr("Vokal kanalı Mel-Band RoFormer Karaoke modelinden geçirilir. Sonuçta Vokal kanalının yerini "
        "iki kanal alır: Ana vokal ve Arka vokal. İkisinin toplamı orijinal vokale eşittir, yani hiçbir "
        "şey kaybolmaz."),
        tr("Anahtarı aç. Şarkıların Vokal kanalı ikiye ayrılır. Kapatınca tek Vokal kanalına dönersin. "
        "Yankı silme ve vokal temizleme açıksa ayırma, temizlenmiş vokal üzerinde yapılır."),
        tr("İlk kullanımda model indirilir (birkaç yüz MB). Ana ve arka vokalin aynı notada, aynı anda "
        "söylendiği yerlerde ayrım kusursuz olmayabilir."),
    ),
    Tool(
        "lyrics", tr("Şarkı sözleri"),
        tr("Sözleri otomatik yazar ve şarkı çalarken o anki satırı gösterir."),
        tr("Ayrılmış vokal OpenAI Whisper (large-v3-turbo) ile yazıya dökülür. Dil kendiliğinden tanınır, "
        "Türkçe dahil çok sayıda dil desteklenir. Sözler zamanlı olduğu için tempo değiştirsen de doğru "
        "satır gösterilir."),
        tr("Anahtarı aç. Her şarkının başlığının altında o anki ve sıradaki satır görünür. Satırın yanındaki "
           "indirme tuşuyla sözleri .lrc (zamanlı) ya da .txt olarak kaydedebilirsin."),
        tr("İlk kullanımda yaklaşık 1.6 GB model indirilir. Ekran kartıyla şarkı başına birkaç dakika, "
        "ekran kartı olmadan çok daha uzun sürer. Otomatik yazım hatasız değildir; özellikle "
        "efektli ya da üst üste binen vokallerde kelime hataları olabilir."),
    ),
    Tool(
        "metronome", tr("Metronom"),
        tr("Şarkının vuruşlarına oturan bir tık sesi kanalı ekler."),
        tr("Vuruşlar şarkı eklenirken Beat This! modeliyle bulunur. Metronom bu vuruşlara göre tık sesi "
        "üretir; ölçünün ilk vuruşu daha tiz çalar. Tempo değiştirdiğinde tıklar yeni tempoya göre "
        "yeniden üretilir, yani esneyip bozulmaz."),
        tr("Anahtarı aç. Her şarkıya Metronom kanalı eklenir; sesi, sustur ve solo tuşları diğer kanallar "
        "gibi çalışır. Tüm stemleri dışa aktarırken metronom dahil edilmez, mix'e ise duyuluyorsa girer."),
        tr("Tempo boyunca değişen (canlı kayıt gibi) şarkılarda tıklar şarkıyı takip eder; tamamen sabit "
        "bir tık beklemeyin."),
    ),
    Tool(
        "beatgrid", tr("Vuruş çizgileri"),
        tr("Dalga formlarına vuruş ve ölçü çizgileri, cetvele ölçü numaraları ekler."),
        tr("Beat This! modelinin bulduğu vuruşlar dalga formlarının arkasına ince çizgiler olarak çizilir. "
        "Ölçü başları daha belirgin görünür ve cetvelde ölçü numarası yazar. İki şarkıyı hizalarken ya da "
        "bir bölümün başını bulurken işe yarar."),
        tr("Anahtarı aç. Yakınlaştırdıkça her vuruş çizgisi görünür hale gelir."),
    ),
]

TOOL_IDS = [t.id for t in TOOLS]
DARK = Tool(
    "dark", tr("Koyu tema"),
    tr("Programın renklerini koyu zemine çevirir."),
    tr("Bütün pencereler koyu zemin ve açık renkli yazıyla görünür. Renkler aynı kurallarla seçildiği için "
    "stemlerin renkleri ve okunabilirlik korunur. Karanlık bir odada uzun süre çalışırken gözü daha az yorar."),
    tr("Anahtarı aç ya da kapat. Seçimin saklanır; program bir sonraki açılışta da aynı temayla açılır."),
)
VOCAL = ("recover", "dereverb", "cleanup", "karaoke")
LANGUAGE = Tool(
    "language", tr("Dil"),
    tr("Programın dilini seçer."),
    tr("Menüler, düğmeler, açıklamalar ve uyarılar seçtiğin dilde görünür. Kurulum programında seçtiğin dil "
       "burada da seçili gelir."),
    tr("Listeden bir dil seç. Yeni dil program yeniden açılınca geçerli olur."),
)
GROUPS = [(tr("Vokal"), VOCAL), (tr("Analiz ve çalma"), ("lyrics", "metronome", "beatgrid")),
          (tr("Görünüm"), ("dark",))]


class ToolRow(QFrame):
    clicked = Signal(str)

    def __init__(self, tool: Tool, on: bool):
        super().__init__()
        self.tool = tool
        self.setObjectName("ToolRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("selected", False)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = label(tool.title)
        self.title.setStyleSheet("font-weight: 500;")
        self.state = label("", "Soft")
        text.addWidget(self.title)
        text.addWidget(self.state)
        self.switch = ToggleSwitch()
        self.switch.setChecked(on)
        self.switch.setAccessibleName(tr("{0} aç / kapat", tool.title))
        lay.addLayout(text, 1)
        lay.addWidget(self.switch, 0, Qt.AlignVCenter)
        self.update_state(True)

    def update_state(self, installed: bool):
        if not installed:
            txt = tr("Kurulu değil")
        else:
            txt = tr("Açık") if self.switch.isChecked() else tr("Kapalı")
            if self.tool.id in VOCAL:
                txt += tr(", vokal kanalına uygulanır")
        self.state.setText(txt)

    def mousePressEvent(self, ev):
        self.clicked.emit(self.tool.id)
        super().mousePressEvent(ev)

    def set_selected(self, sel: bool):
        self.setProperty("selected", sel)
        self.title.setStyleSheet(f"font-weight: {600 if sel else 500};")
        repolish(self)


class ToolPanel(QDialog):
    toggled = Signal(str, bool)
    install_requested = Signal(str)
    lyrics_language = Signal(str)
    lyrics_redo = Signal()
    dark_toggled = Signal(bool)

    def __init__(self, parent, states: dict, lyrics_lang: str = "auto"):
        super().__init__(parent)
        self.setWindowTitle(tr("Araç Paneli"))
        self.resize(920, 700)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        head = QFrame()
        head.setObjectName("PanelHead")
        head.setFixedHeight(48)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(24, 0, 24, 0)
        hl.addWidget(label(tr("Araç Paneli"), "SectionTitle"))
        hl.addStretch(1)
        outer.addWidget(head)

        root = QHBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        outer.addLayout(root, 1)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 16)
        ll.setSpacing(0)
        self.rows: dict[str, ToolRow] = {}
        from . import theme

        by_id = {t.id: t for t in (*TOOLS, DARK, LANGUAGE)}
        self._by_id = by_id
        states = {**states, "dark": theme.dark()}
        for gname, ids in GROUPS:
            ll.addWidget(label(gname, "Group"))
            for tid in ids:
                t = by_id[tid]
                row = ToolRow(t, bool(states.get(t.id)))
                row.clicked.connect(self.select)
                if t.id == "language":
                    row.switch.hide()
                    row.state.setText(i18n.name(QSettings("StemStudio", "StemStudio").value("language", i18n.LANG)))
                elif t.id == "dark":
                    row.switch.toggled.connect(lambda on: (self.select("dark"), self.dark_toggled.emit(on)))
                else:
                    row.switch.toggled.connect(lambda on, tid=t.id: self._on_toggle(tid, on))
                ll.addWidget(row)
                self.rows[t.id] = row
        ll.addStretch(1)
        scroll_l = QScrollArea()
        scroll_l.setWidget(left)
        scroll_l.setWidgetResizable(True)
        scroll_l.setFixedWidth(320)
        scroll_l.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        motion.smooth_scroll(scroll_l)

        right = QWidget()
        self._detail = right
        rl = QVBoxLayout(right)
        rl.setContentsMargins(32, 28, 32, 28)
        rl.setSpacing(12)
        self.d_title = label("", "WindowTitle")
        self.d_desc = label("", wrap=True)
        self.d_desc.setTextInteractionFlags(Qt.TextSelectableByMouse)
        how = label(tr("Nasıl kullanılır"), "DetailHeading")
        self.d_usage = label("", wrap=True)
        self.warn = label("", "WarnBox", wrap=True)
        self.warn.setTextFormat(Qt.RichText)
        rl.addWidget(self.d_title)
        rl.addSpacing(4)
        rl.addWidget(self.d_desc)
        rl.addSpacing(8)
        rl.addWidget(how)
        rl.addWidget(self.d_usage)

        # component not installed
        self.missing = QWidget()
        ml = QHBoxLayout(self.missing)
        ml.setContentsMargins(0, 8, 0, 0)
        ml.setSpacing(16)
        self.missing_lbl = label("", wrap=True)
        self.install_btn = QPushButton(tr("Kur"))
        self.install_btn.setObjectName("Primary")
        self.install_btn.clicked.connect(lambda: self.install_requested.emit(components.TOOL_NEEDS[self._current]))
        ml.addWidget(self.missing_lbl, 1)
        ml.addWidget(self.install_btn, 0, Qt.AlignTop)
        rl.addWidget(self.missing)

        # lyrics options
        from .separation_langs import LANGUAGES
        self.lyr_opts = QWidget()
        lo = QHBoxLayout(self.lyr_opts)
        lo.setContentsMargins(0, 8, 0, 0)
        lo.setSpacing(12)
        lang_l = label(tr("Dil"), "DetailHeading")
        self.lang_box = ComboBox()
        self.lang_box.setFixedWidth(220)
        for code, name in LANGUAGES:
            self.lang_box.addItem(name, code)
        self.lang_box.setCurrentIndex(max(0, self.lang_box.findData(lyrics_lang)))
        self.lang_box.setToolTip(tr("Otomatik: dil, şarkının en çok söylenen bölümünden bulunur. "
                                 "Yanlış çıkarsa dili buradan seç."))
        self.lang_box.currentIndexChanged.connect(lambda _i: self.lyrics_language.emit(self.lang_box.currentData()))
        redo = QPushButton(tr("Sözleri yeniden yaz"))
        redo.setToolTip(tr("Seçili dil ile bütün şarkıların sözlerini baştan yazar"))
        redo.clicked.connect(self.lyrics_redo.emit)
        lo.addWidget(lang_l)
        lo.addWidget(self.lang_box)
        lo.addStretch(1)
        lo.addWidget(redo)
        rl.addWidget(self.lyr_opts)

        # program language
        self.lang_opts = QWidget()
        lg = QVBoxLayout(self.lang_opts)
        lg.setContentsMargins(0, 8, 0, 0)
        lg.setSpacing(8)
        lrow = QHBoxLayout()
        lrow.setSpacing(12)
        lrow.addWidget(label(tr("Dil"), "DetailHeading"))
        self.ui_lang = ComboBox()
        self.ui_lang.setFixedWidth(220)
        for code, name in i18n.LANGUAGES:
            self.ui_lang.addItem(name, code)
        current = QSettings("StemStudio", "StemStudio").value("language", i18n.LANG)
        self.ui_lang.setCurrentIndex(max(0, self.ui_lang.findData(current)))
        lrow.addWidget(self.ui_lang)
        lrow.addStretch(1)
        lg.addLayout(lrow)
        self.lang_note = label("", "Soft", wrap=True)
        lg.addWidget(self.lang_note)
        self.ui_lang.currentIndexChanged.connect(self._ui_lang_changed)
        rl.addWidget(self.lang_opts)
        rl.addSpacing(8)
        rl.addWidget(self.warn)
        rl.addStretch(1)
        for lbl in (self.d_desc, self.d_usage, self.warn):
            lbl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

        root.addWidget(scroll_l)
        root.addWidget(vline())
        root.addWidget(right, 1)
        self._current = None
        self.select(TOOLS[0].id)
        tab_focus_only(self)

    def _ui_lang_changed(self, _i):
        code = self.ui_lang.currentData()
        QSettings("StemStudio", "StemStudio").setValue("language", code)
        self.rows["language"].state.setText(i18n.name(code))
        self.lang_note.setText(tr("Yeni dil program yeniden açılınca geçerli olur.") if code != i18n.LANG else "")

    def _on_toggle(self, tid: str, on: bool):
        self.select(tid)
        self.toggled.emit(tid, on)
        self.refresh_installed()

    def set_state(self, tid: str, on: bool):
        sw = self.rows[tid].switch
        sw.blockSignals(True)
        sw.setChecked(on)
        sw.blockSignals(False)
        self.refresh_installed()

    def select(self, tid: str):
        from . import motion

        if self._current is not None and self._current != tid:
            motion.reveal(self._detail, motion.NORMAL)
        self._current = tid
        tool = self._by_id[tid]
        for k, r in self.rows.items():
            r.set_selected(k == tid)
        self.d_title.setText(tool.title)
        self.d_desc.setText(tool.description)
        self.d_usage.setText(tool.usage)
        self.warn.setText(tr("<b>Dikkat:</b> {0}", tool.warning))
        self.warn.setVisible(bool(tool.warning))
        self.lyr_opts.setVisible(tid == "lyrics")
        self.lang_opts.setVisible(tid == "language")
        self.refresh_installed()

    def refresh_installed(self):
        for tid, row in self.rows.items():
            if tid == "language":
                continue
            need = components.TOOL_NEEDS.get(tid)
            ok = need is None or components.installed(need)
            row.switch.setEnabled(ok)
            if not ok and row.switch.isChecked():
                row.switch.blockSignals(True)
                row.switch.setChecked(False)
                row.switch.blockSignals(False)
            row.update_state(ok)
        need = components.TOOL_NEEDS.get(self._current)
        missing = need is not None and not components.installed(need)
        self.missing.setVisible(missing)
        if missing:
            comp = components.COMPONENTS[need]
            self.missing_lbl.setText(tr("Bu araç kurulu değil ({0}, {1}). Kur'a basınca indirilip kurulur, sonra anahtarı açabilirsin.", comp.title, comp.size))
