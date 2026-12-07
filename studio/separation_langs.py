"""Lyrics languages offered in the tool panel (kept separate so the panel does not import torch)."""
from .i18n import tr

LANGUAGES = [
    ("auto", tr("Otomatik")), ("tr", tr("Türkçe")), ("en", tr("İngilizce")), ("az", tr("Azerbaycan Türkçesi")),
    ("de", tr("Almanca")), ("fr", tr("Fransızca")), ("es", tr("İspanyolca")), ("it", tr("İtalyanca")),
    ("pt", tr("Portekizce")), ("ru", tr("Rusça")), ("ar", tr("Arapça")), ("fa", tr("Farsça")), ("ku", tr("Kürtçe")),
    ("el", tr("Yunanca")), ("ko", tr("Korece")), ("ja", tr("Japonca")),
]
