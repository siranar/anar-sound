"""Program name, version and where its files live."""
from __future__ import annotations

from pathlib import Path

APP_NAME = "ANAR Sound"
VERSION = "0.6.0"
DOCS = Path.home() / "Documents"
_NEW = DOCS / APP_NAME
_OLD = DOCS / "StemStudio"  # before the rename


def _data_dir() -> Path:
    """Documents\\ANAR Sound. An older Documents\\StemStudio is moved there once; if it cannot be
    moved (open in another program) it keeps being used, so nothing is lost."""
    if _OLD.exists() and not _NEW.exists():
        try:
            _OLD.rename(_NEW)
        except OSError:
            return _OLD
    return _NEW


APP_DIR = _data_dir()
MODEL_DIR = APP_DIR / "models"
