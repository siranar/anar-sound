import sys
import traceback
from datetime import datetime
from pathlib import Path


def _excepthook(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    log = Path(__file__).resolve().parent / "logs" / "crash.log"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
    except OSError:
        pass
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance():
            box = QMessageBox(QMessageBox.Critical, "Beklenmeyen hata",
                              f"{exc}\n\nAyrıntılar şu dosyaya yazıldı:\n{log}")
            box.setDetailedText(text)
            box.exec()
    except Exception:
        print(text, file=sys.stderr)


sys.excepthook = _excepthook

# pythonw.exe (desktop shortcut) has no console: sys.stdout/stderr are None and any
# library that prints (download progress bars, warnings) crashes. Send them to a log.
if sys.stdout is None or sys.stderr is None:
    _log_dir = Path(__file__).resolve().parent / "logs"
    try:
        _log_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        _log_dir = Path.home() / "Documents" / "ANAR Sound"
        _log_dir.mkdir(parents=True, exist_ok=True)
    _log = open(_log_dir / "app.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log
    if sys.stderr is None:
        sys.stderr = _log
print(f"\n=== ANAR Sound açıldı {datetime.now():%Y-%m-%d %H:%M:%S} ===", flush=True)


def _theme_setting() -> str:
    """Light or dark, read without Qt (registry on Windows) so the splash can match it."""
    if sys.platform != "win32":
        return "light"
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\StemStudio\StemStudio") as k:
            return str(winreg.QueryValueEx(k, "theme")[0])
    except OSError:
        return "light"


class Splash:
    """The start-up window runs in its own process; this side only tells it the step."""

    def __init__(self):
        import subprocess

        self.proc = None
        if "--no-splash" in sys.argv:
            return
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            from studio import i18n  # light: no Qt on Windows

            self.proc = subprocess.Popen([sys.executable, "-m", "studio.splash", _theme_setting(), i18n.LANG],
                                         stdin=subprocess.PIPE, text=True, creationflags=flags,
                                         cwd=str(Path(__file__).resolve().parent))
        except Exception as exc:
            print(f"[açılış] pencere açılamadı: {exc}", flush=True)

    def step(self, n: int, _text: str = ""):
        if self.proc is None or self.proc.poll() is not None:
            return
        try:
            self.proc.stdin.write(f"{n}\n")
            self.proc.stdin.flush()
            if n == 0:
                self.proc.stdin.close()
        except OSError:
            pass


if __name__ == "__main__":
    splash = Splash()
    splash.step(1)
    splash.step(2)
    # torch must load before Qt on Windows, otherwise its DLLs can fail to initialise.
    try:
        import torch  # noqa: F401
    except Exception:
        pass
    splash.step(3)
    from studio.ui import run

    run(on_step=splash.step)
