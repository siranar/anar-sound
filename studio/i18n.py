"""Interface language. Source strings are Turkish; tr() returns the chosen language.

The language is read once, at import, so module-level texts (tool descriptions, quality names)
are translated too. Changing it takes effect after a restart.
Translations live in studio/locales/<code>.json as {"Türkçe metin": "translation"}.
"""
from __future__ import annotations

import json
import locale
import sys
from pathlib import Path

LANGUAGES = [("tr", "Türkçe"), ("en", "English"), ("de", "Deutsch"), ("es", "Español"), ("fr", "Français")]
CODES = [c for c, _ in LANGUAGES]
LOCALE_DIR = Path(__file__).parent / "locales"


def _saved() -> str | None:
    """Language stored by the program (or the setup) in its settings, read without Qt."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\\StemStudio\\StemStudio") as k:
                return str(winreg.QueryValueEx(k, "language")[0])
        except OSError:
            return None
    try:
        from PySide6.QtCore import QSettings

        v = QSettings("StemStudio", "StemStudio").value("language")
        return str(v) if v else None
    except Exception:
        return None


def _system() -> str:
    code = ""
    if sys.platform == "win32":
        try:
            import ctypes

            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            code = locale.windows_locale.get(lcid, "")
        except Exception:
            code = ""
    if not code:
        code = (locale.getlocale()[0] or "")
    code = code.split("_")[0].lower()
    return code if code in CODES else "en"


def _pick() -> str:
    import os

    forced = os.environ.get("ANAR_LANG")  # for testing
    if forced in CODES:
        return forced
    saved = _saved()
    return saved if saved in CODES else _system()


LANG = _pick()
_table: dict[str, str] = {}
if LANG != "tr":
    try:
        _table = json.loads((LOCALE_DIR / f"{LANG}.json").read_text("utf-8"))
    except (OSError, ValueError):
        _table = {}


def tr(text: str, *args) -> str:
    s = _table.get(text) or text
    return s.format(*args) if args else s


def tr_in(code: str, text: str, *args) -> str:
    """Text in another language than the current one (used to ask before switching)."""
    table = _table if code == LANG else {}
    if code != LANG and code != "tr":
        try:
            table = json.loads((LOCALE_DIR / f"{code}.json").read_text("utf-8"))
        except (OSError, ValueError):
            table = {}
    s = table.get(text) or text
    return s.format(*args) if args else s


def tr_n(text: str, n: int, *args) -> str:
    """Like tr(), with n as {0}; languages with a singular form use the 'text|1' entry when n is 1."""
    if n == 1 and (text + "|1") in _table:
        return _table[text + "|1"].format(n, *args)
    return tr(text, n, *args)


def name(code: str) -> str:
    return dict(LANGUAGES).get(code, code)
