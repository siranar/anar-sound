"""Emeği Geçenler: people and projects this program is built on."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .i18n import tr
from .appinfo import APP_NAME, VERSION
from .theme import P
from .widgets import Logo

APP_LICENSE = "GPL-3.0-or-later"

# (what, who, license, link)
CREDITS = [
    (tr("Ses ayırma"), [
        ("Demucs / HT-Demucs", "Alexandre Défossez, Meta AI Research", "MIT", "https://github.com/adefossez/demucs"),
        ("python-audio-separator", "Andrew Beveridge (nomadkaraoke)", "MIT", "https://github.com/nomadkaraoke/python-audio-separator"),
        (tr("Ultimate Vocal Remover (UVR) ve model arşivi"), "Anjok07, aufr33", "MIT", "https://github.com/Anjok07/ultimatevocalremovergui"),
        (tr("BS-RoFormer vokal modeli (ep 317)"), "viperx", tr("Hazırlayanın koşulları"), "https://github.com/TRvlvr/model_repo"),
        (tr("Mel-Band RoFormer Karaoke modeli"), "aufr33, viperx", tr("Hazırlayanın koşulları"), "https://github.com/TRvlvr/model_repo"),
        (tr("Mel-Band RoFormer De-Reverb modeli"), "anvuew", tr("Hazırlayanın koşulları"), "https://huggingface.co/anvuew"),
        (tr("Mel-Band RoFormer Bleed Suppressor modeli"), "unwa, 97chris", tr("Hazırlayanın koşulları"), "https://github.com/nomadkaraoke/python-audio-separator"),
        (tr("Mel-Band RoFormer Denoise modeli"), "aufr33", tr("Hazırlayanın koşulları"), "https://github.com/TRvlvr/model_repo"),
        ("Mel-Band RoFormer / BS-RoFormer mimarisi", tr("Wei-Tsung Lu, Ju-Chiang Wang ve ark. (ByteDance)"), tr("Makale"), "https://arxiv.org/abs/2309.02612"),
    ]),
    (tr("Analiz"), [
        (tr("Beat This! (vuruş ve ölçü tespiti)"), tr("Francesco Foscarin, Jan Schlüter, Gerhard Widmer (JKU Linz)"), "MIT", "https://github.com/CPJKU/beat_this"),
        (tr("Whisper (şarkı sözü yazımı)"), "OpenAI", "MIT", "https://github.com/openai/whisper"),
        (tr("librosa (ton tespiti)"), tr("librosa geliştiricileri"), "ISC", "https://github.com/librosa/librosa"),
    ]),
    (tr("Tempo ve ton"), [
        ("Rubber Band Library", "Chris Cannam, Particular Programs Ltd (Breakfast Quay)", "GPL-2.0-or-later", "https://breakfastquay.com/rubberband/"),
        ("pedalboard", "Peter Sobot, Spotify", "GPL-3.0", "https://github.com/spotify/pedalboard"),
        ("Signalsmith Stretch", "Geraint Luff, Signalsmith Audio", "MIT", "https://github.com/Signalsmith-Audio/signalsmith-stretch"),
        ("python-stretch", "Gregorio Andrea Giudici", "MIT", "https://github.com/gregogiudici/python-stretch"),
    ]),
    (tr("Ses giriş / çıkış"), [
        ("soundfile / libsndfile", "Bastian Bechtold / Erik de Castro Lopo", "BSD-3-Clause / LGPL-2.1", "https://github.com/bastibe/python-soundfile"),
        ("sounddevice / PortAudio", tr("Matthias Geier / PortAudio ekibi"), "MIT", "https://github.com/spatialaudio/python-sounddevice"),
        ("lameenc / LAME (MP3)", tr("Chris Staite / LAME ekibi"), "LGPL-3.0 / LGPL-2.0", "https://github.com/chrisstaite/lameenc"),
        (tr("FFmpeg (M4A, AAC, video dosyaları)"), tr("FFmpeg geliştiricileri"), "LGPL-2.1 / GPL-2.0", "https://ffmpeg.org"),
        ("imageio-ffmpeg", tr("imageio geliştiricileri (Almar Klein ve ark.)"), "BSD-2-Clause", "https://github.com/imageio/imageio-ffmpeg"),
        ("python-soxr / SoX Resampler", "KEUM Myungchul / Rob Sykes", "LGPL-2.1", "https://github.com/dofuuz/python-soxr"),
    ]),
    (tr("Altyapı ve arayüz"), [
        ("PyTorch", "PyTorch Foundation", "BSD-3-Clause", "https://pytorch.org"),
        ("NumPy", tr("NumPy geliştiricileri"), "BSD-3-Clause", "https://numpy.org"),
        ("Qt / PySide6", "The Qt Company", "LGPL-3.0", "https://www.qt.io/qt-for-python"),
        (tr("uv (kurulum)"), "Astral Software", "MIT / Apache-2.0", "https://github.com/astral-sh/uv"),
        (tr("NSIS (kurulum programı)"), tr("NSIS geliştiricileri"), "zlib/libpng", "https://nsis.sourceforge.io"),
        (tr("Outfit (yazı tipi)"), tr("Outfit Projesi yazarları"), "OFL-1.1", "https://github.com/Outfitio/Outfit-Fonts"),
        (tr("Figtree (yazı tipi)"), "Erik Kennedy", "OFL-1.1", "https://github.com/erikdkennedy/figtree"),
        ("Phosphor Icons", "Helena Zhang, Tobias Fried", "MIT", "https://phosphoricons.com"),
    ]),
]


def credits_html() -> str:
    rows = []
    for section, items in CREDITS:
        rows.append(f"<h3 style='margin:22px 0 6px 0; color:{P['ink']}; font-weight:600'>{section}</h3>")
        rows.append("<table width='100%' cellspacing='0' cellpadding='4'>")
        for what, who, lic, url in items:
            rows.append(
                f"<tr><td width='38%'><a style='color:{P['ink']}' href='{url}'>{what}</a></td>"
                f"<td width='40%' style='color:{P['ink']}'>{who}</td>"
                f"<td style='color:{P['soft']}'>{lic}</td></tr>")
        rows.append("</table>")
    return "".join(rows)


class CreditsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Emeği Geçenler"))
        self.setObjectName("Credits")
        self.resize(820, 640)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(32, 28, 32, 20)
        bl.setSpacing(6)
        app_row = QHBoxLayout()
        app_row.setSpacing(10)
        app_row.addWidget(Logo(24))
        app = QLabel(f"{APP_NAME} {VERSION}")
        app.setObjectName("AppName")
        app_row.addWidget(app)
        app_row.addStretch(1)
        owner = QLabel("ANAR")
        owner.setObjectName("Owner")
        role = QLabel(tr("Proje sahibi"))
        role.setObjectName("Soft")
        lic = QLabel(tr("Bu program {0} lisansıyla dağıtılır. Kaynak kodu serbestçe kullanılabilir, değiştirilebilir ve paylaşılabilir; değiştirilmiş sürümler de aynı lisansla açık kalmalıdır. Lisansın tam metni program klasöründeki LICENSE dosyasındadır.", APP_LICENSE))
        lic.setWordWrap(True)
        lic.setObjectName("FieldLabel")
        thanks = QLabel(tr("Bu program aşağıdaki açık kaynak projeler ve onları hazırlayan kişiler sayesinde var. "
                        "Model ağırlıkları programla birlikte dağıtılmaz; ilk kullanımda hazırlayanların "
                        "yayınladığı yerden indirilir ve onların koşullarına tabidir."))
        thanks.setWordWrap(True)
        table = QLabel(credits_html())
        table.setTextFormat(Qt.RichText)
        table.setOpenExternalLinks(True)
        table.setWordWrap(True)
        bl.addLayout(app_row)
        bl.addSpacing(12)
        bl.addWidget(owner)
        bl.addWidget(role)
        bl.addSpacing(10)
        bl.addWidget(lic)
        bl.addSpacing(10)
        bl.addWidget(thanks)
        bl.addWidget(table)
        bl.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        from . import motion

        motion.smooth_scroll(scroll)
        root.addWidget(scroll, 1)
        close = QPushButton(tr("Kapat"))
        close.clicked.connect(self.accept)
        close.setFixedWidth(100)
        root.addWidget(close, 0, Qt.AlignRight)
        root.setContentsMargins(0, 0, 16, 14)
