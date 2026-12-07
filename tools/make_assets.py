"""Builds the image files from the logo: app icon, splash screens, installer bitmaps.

Run on a machine with rsvg-convert and Pillow, with IBM Plex installed as a system font:
    python tools/make_assets.py
The results are committed, so this is only needed when the logo or the splash changes.
"""
from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio.appinfo import VERSION  # noqa: E402
from studio.theme import DARK, LIGHT  # noqa: E402

ICONS = ROOT / "studio" / "icons"
SPLASH = ROOT / "studio" / "splash"
INST = ROOT / "installer"
STEPS = {
    "tr": (["Program başlatılıyor", "Ses motoru yükleniyor", "Arayüz hazırlanıyor", "Açılıyor"], "Sürüm {0}, ANAR"),
    "en": (["Starting the program", "Loading the audio engine", "Preparing the interface", "Opening"], "Version {0}, ANAR"),
    "de": (["Programm wird gestartet", "Audio-Engine wird geladen", "Oberfläche wird vorbereitet", "Wird geöffnet"],
           "Version {0}, ANAR"),
    "es": (["Iniciando el programa", "Cargando el motor de audio", "Preparando la interfaz", "Abriendo"],
           "Versión {0}, ANAR"),
    "fr": (["Démarrage du programme", "Chargement du moteur audio", "Préparation de l'interface", "Ouverture"],
           "Version {0}, ANAR"),
}


def mark(ink: str, accent: str) -> str:
    """The logo (four bands of a circle, the second one pulled out) in a 120 × 120 box."""
    return (f'<defs><clipPath id="c"><circle cx="60" cy="60" r="48"/></clipPath>'
            f'<clipPath id="d"><circle cx="60" cy="60" r="48"/></clipPath></defs>'
            f'<rect x="0" y="12" width="120" height="18" fill="{ink}" clip-path="url(#c)"/>'
            f'<g transform="translate(14 0)"><rect x="0" y="38" width="120" height="18" fill="{accent}" clip-path="url(#d)"/></g>'
            f'<rect x="0" y="64" width="120" height="18" fill="{ink}" clip-path="url(#c)"/>'
            f'<rect x="0" y="90" width="120" height="18" fill="{ink}" clip-path="url(#c)"/>')


def render(svg: str, width: int) -> Image.Image:
    png = subprocess.run(["rsvg-convert", "-w", str(width)], input=svg.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


def icon_svg(size: int) -> str:
    """Paper tile with a thin edge, at every size: on a dark Windows title bar or taskbar the
    black bands would vanish without it. Small sizes get a tighter margin."""
    p = LIGHT
    if size < 32:
        r = 2 * 120 / size
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
                f'<rect x="0" y="0" width="120" height="120" rx="{r:.1f}" fill="{p["paper"]}"/>'
                f'<g transform="translate(3 3) scale(0.95)">{mark(p["ink"], p["accent"])}</g></svg>')
    r = max(2, size // 8) * 120 / size
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            f'<rect x="1" y="1" width="118" height="118" rx="{r:.1f}" fill="{p["paper"]}" stroke="{p["rule"]}" stroke-width="{max(1.0, 120 / size):.2f}"/>'
            f'<g transform="translate(13 13) scale(0.783)">{mark(p["ink"], p["accent"])}</g></svg>')


def make_icons():
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    imgs = {s: render(icon_svg(s), s) for s in sizes}
    imgs[256].save(ICONS / "app.png")
    imgs[256].save(ICONS / "app.ico", sizes=[(s, s) for s in sizes], append_images=[imgs[s] for s in sizes[:-1]])
    print("icons", ICONS / "app.ico")


def splash_svg(p: dict, step: int, lang: str) -> str:
    from xml.sax.saxutils import escape

    w, h = 520, 300
    steps, version = STEPS[lang]
    frac = step / len(steps)
    text = escape(steps[step - 1])
    version = escape(version.format(VERSION))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="{p["paper"]}" stroke="{p["ink"]}"/>
<g transform="translate(40 36) scale(0.3333)">{mark(p["ink"], p["accent"])}</g>
<text x="94" y="68" font-family="IBM Plex Serif" font-weight="600" font-size="30" fill="{p["ink"]}">ANAR Sound</text>
<text x="40" y="112" font-family="IBM Plex Sans" font-size="14" fill="{p["soft"]}">{version}</text>
<text x="40" y="250" font-family="IBM Plex Sans" font-size="12" fill="{p["soft"]}">{text}</text>
<text x="{w - 40}" y="250" text-anchor="end" font-family="IBM Plex Sans" font-size="12" fill="{p["soft"]}">{step} / {len(steps)}</text>
<rect x="40" y="259" width="{w - 80}" height="2" fill="{p["rule"]}"/>
<rect x="40" y="259" width="{(w - 80) * frac:.1f}" height="2" fill="{p["ink"]}"/>
</svg>'''


def make_splash():
    SPLASH.mkdir(exist_ok=True)
    for old in SPLASH.glob("*.png"):
        old.unlink()
    for lang in STEPS:
        for mode, p in (("light", LIGHT), ("dark", DARK)):
            for step in range(1, 5):
                for scale in (1, 2):
                    img = render(splash_svg(p, step, lang), 520 * scale)
                    img.convert("P", palette=1, colors=64).save(SPLASH / f"{lang}-{mode}-{step}@{scale}x.png",
                                                                optimize=True)
    print("splash", SPLASH)


def make_installer():
    p = LIGHT
    side = (f'<svg xmlns="http://www.w3.org/2000/svg" width="164" height="314" viewBox="0 0 164 314">'
            f'<rect width="164" height="314" fill="{p["paper"]}"/><rect x="163" width="1" height="314" fill="{p["rule"]}"/>'
            f'<g transform="translate(40 64) scale(0.7)">{mark(p["ink"], p["accent"])}</g>'
            f'<text x="82" y="182" text-anchor="middle" font-family="IBM Plex Serif" font-weight="600" font-size="20" fill="{p["ink"]}">ANAR Sound</text>'
            f'<rect x="22" y="288" width="120" height="1" fill="{p["rule"]}"/></svg>')
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="150" height="57" viewBox="0 0 150 57">'
            f'<rect width="150" height="57" fill="{p["paper"]}"/>'
            f'<g transform="translate(98 10.5) scale(0.3)">{mark(p["ink"], p["accent"])}</g></svg>')
    for name, svg, w in (("welcome", side, 164), ("header", head, 150)):
        for scale in (1, 2):
            img = render(svg, w * scale).convert("RGB")
            suffix = "" if scale == 1 else "@2x"
            img.save(INST / f"{name}{suffix}.bmp")
    print("installer bitmaps", INST)


if __name__ == "__main__":
    make_icons()
    make_splash()
    make_installer()
