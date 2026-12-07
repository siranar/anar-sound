"""Installer back end. The setup program runs:

    python -m studio.setup_cli install core beats lyrics
    python -m studio.setup_cli models core beats lyrics vocal_tools

Each line of output appears in the setup window.
"""
from __future__ import annotations

import sys
import traceback


class _AsciiOut:
    """The setup window shows plain text; Turkish letters are spelled in ASCII so they never garble."""

    _MAP = str.maketrans({"ı": "i", "İ": "I", "ß": "ss", "œ": "oe", "Œ": "OE", "…": "...", "·": "-"})

    def __init__(self, raw):
        self.raw = raw

    def write(self, text):
        import unicodedata

        text = unicodedata.normalize("NFKD", text.translate(self._MAP))
        text = "".join(c for c in text if not unicodedata.combining(c))
        self.raw.write(text.encode("ascii", "replace").decode("ascii"))

    def flush(self):
        self.raw.flush()


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("install", "models"):
        print(__doc__)
        return 2
    action, ids = argv[0], argv[1:]
    from studio import components
    from studio.i18n import tr

    for i, cid in enumerate(ids, 1):
        if cid not in components.COMPONENTS:
            print(tr("Bilinmeyen bileşen: {0}", cid))
            return 2
        title = components.COMPONENTS[cid].title
        what = tr("Kuruluyor: {0}", title) if action == "install" else tr("Modeller: {0}", title)
        print(f"[{i}/{len(ids)}] {what}", flush=True)
        try:
            if action == "install":
                components.install(cid)
            else:
                components.download_models(cid)
        except Exception as exc:
            print(tr("HATA: {0}: {1}", title, exc))
            traceback.print_exc()
            if action == "install" and cid == "core":
                return 1
            print(tr("Bu bileşen atlandı; programın içinden Araç Paneli'nden sonra kurabilirsin."))
    print(tr("Tamam."), flush=True)
    return 0


if __name__ == "__main__":
    sys.stdout = _AsciiOut(sys.stdout)
    sys.stderr = sys.stdout
    sys.exit(main(sys.argv[1:]))
