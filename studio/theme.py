"""Kağıt design tokens, fonts and the Qt style sheet. Every colour in the program comes from here."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFontDatabase

FONT_DIR = Path(__file__).parent / "fonts"
SANS = "Figtree"
HEAD = "Outfit"  # headings and window titles

LIGHT = {
    "paper": "#F6F3EC", "sheet": "#FFFDF8", "ink": "#1C1B19", "soft": "#6E6A62", "faint": "#B9B1A1",
    "rule": "#DDD7CB", "accent": "#C2412D", "on_accent": "#FFFFFF", "hover": "#ECE7DC",
}
DARK = {
    "paper": "#171614", "sheet": "#1F1D1A", "ink": "#ECE8E0", "soft": "#A39E94", "faint": "#4A463F",
    "rule": "#34312C", "accent": "#E0644E", "on_accent": "#171614", "hover": "#2A2824",
}

# stem ink (light, dark)
STEM_INK = {
    "vocals": ("#B23A48", "#E07A86"), "lead": ("#B23A48", "#E07A86"), "backing": ("#8A4D63", "#CE98AB"),
    "drums": ("#94621B", "#D9A453"), "bass": ("#2E4C80", "#8FA8DA"), "guitar": ("#66651F", "#C2C06A"),
    "piano": ("#6B3F6A", "#C69BC4"), "other": ("#3F6B5C", "#86BBA7"),
}
# near-zoom lane: (tint, band, vivid) for light and dark; the rest are derived from the ink
LANE = {
    "vocals": (("#F3DCDD", "#EBC9CC", "#C8283F"), ("#3A1E22", "#4A252B", "#FF8A96")),
    "drums": (("#F1E3CC", "#E9D4B3", "#A86A0C"), ("#3A2B17", "#4A361D", "#F4B860")),
    "bass": (("#DCE4F1", "#C9D6EB", "#2148A0"), ("#1E2A40", "#26354F", "#9CB8F0")),
}
LANE["lead"] = LANE["vocals"]

P: dict = dict(LIGHT)
MODE = "light"
_listeners: list = []


def dark() -> bool:
    return MODE == "dark"


def stem_ink(source: str) -> str:
    pair = STEM_INK.get(source)
    return P["soft"] if pair is None else pair[1 if dark() else 0]


def _mix(a: str, b: str, t: float) -> str:
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


def lane(source: str) -> tuple[str, str, str]:
    """(tint, top band, vivid wave) for the zoomed-in lane."""
    if source in LANE:
        return LANE[source][1 if dark() else 0]
    ink = stem_ink(source)
    c = QColor(ink)
    h, s, l, _ = c.getHsl()
    vivid = QColor.fromHsl(max(0, h), min(255, int(s * 1.4)), int(l * (1.15 if dark() else 0.9))).name()
    return _mix(P["paper"], ink, 0.16), _mix(P["paper"], ink, 0.26), vivid


def on_change(fn) -> None:
    _listeners.append(fn)


def load_fonts() -> None:
    for f in sorted(FONT_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


def palette():
    from PySide6.QtGui import QPalette

    pal = QPalette()
    c = lambda k: QColor(P[k])  # noqa: E731
    for role, key in ((QPalette.Window, "paper"), (QPalette.WindowText, "ink"), (QPalette.Base, "sheet"),
                      (QPalette.AlternateBase, "paper"), (QPalette.Text, "ink"), (QPalette.Button, "paper"),
                      (QPalette.ButtonText, "ink"), (QPalette.Highlight, "ink"), (QPalette.HighlightedText, "paper"),
                      (QPalette.ToolTipBase, "sheet"), (QPalette.ToolTipText, "ink"), (QPalette.PlaceholderText, "soft"),
                      (QPalette.Link, "ink"), (QPalette.BrightText, "accent"), (QPalette.Mid, "rule"),
                      (QPalette.Dark, "faint"), (QPalette.Light, "sheet"), (QPalette.Midlight, "rule")):
        pal.setColor(role, c(key))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, c("faint"))
    return pal


def set_mode(mode: str, app=None) -> None:
    global MODE
    MODE = "dark" if mode == "dark" else "light"
    P.clear()
    P.update(DARK if dark() else LIGHT)
    if app is not None:
        app.setPalette(palette())
        app.setStyleSheet(qss())
    for fn in list(_listeners):
        try:
            fn()
        except RuntimeError:  # widget already deleted
            _listeners.remove(fn)


def _arrow(color: str) -> str:
    """Small chevron for drop-down lists, written once per colour (QSS needs a file)."""
    import tempfile

    f = Path(tempfile.gettempdir()) / f"anar-sound-arrow-{color.lstrip('#')}.svg"
    if not f.exists():
        f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
                     f'<path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="{color}" stroke-width="1.3"/></svg>', "utf-8")
    return f.as_posix()


def qss() -> str:
    p = P
    arrow = _arrow(p["soft"])
    return f"""
* {{ font-family: '{SANS}'; font-size: 14px; color: {p['ink']}; }}
QMainWindow, QDialog {{ background: {p['paper']}; }}
QScrollArea, QScrollArea > QWidget {{ background: {p['paper']}; }}
QToolTip {{ background: {p['sheet']}; color: {p['ink']}; border: 1px solid {p['rule']}; padding: 4px 6px; }}
QLabel {{ background: transparent; }}
QLabel#Soft, QLabel#Muted {{ color: {p['soft']}; font-size: 12px; }}
QLabel#Body {{ color: {p['ink']}; }}
QLabel#AppName {{ font-size: 15px; font-weight: 600; }}
QLabel#ProjectName {{ font-family: '{HEAD}'; font-size: 21px; font-weight: 600; }}
QLabel#ProjectName[empty="true"] {{ color: {p['soft']}; }}
QLabel#WindowTitle {{ font-family: '{HEAD}'; font-size: 22px; font-weight: 500; }}
QLabel#SectionTitle {{ font-family: '{HEAD}'; font-size: 18px; font-weight: 500; }}
QLabel#Hero {{ font-family: '{HEAD}'; font-size: 30px; font-weight: 500; }}
QLabel#SongTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#FieldLabel {{ color: {p['soft']}; }}
QLabel#CardLabel {{ color: {p['soft']}; font-size: 12px; }}
QLabel#CardValue {{ font-size: 24px; font-weight: 500; }}
QLabel#CardValue[changed="true"] {{ color: {p['accent']}; }}
QLabel#Pending {{ color: {p['accent']}; font-size: 12px; }}
QLabel#Status {{ color: {p['soft']}; font-size: 12px; }}
QLabel#TotalTime {{ color: {p['soft']}; font-size: 22px; }}
QLabel#BigPercent {{ font-size: 34px; font-weight: 500; }}
QLabel#LyricNow {{ font-size: 16px; }}
QLabel#LyricNext {{ color: {p['soft']}; }}
QLabel#Group {{ color: {p['soft']}; font-size: 12px; padding: 16px 16px 6px 16px; }}
QLabel#DetailHeading {{ font-weight: 600; }}
QLabel#WarnBox {{ background: {p['sheet']}; border: none; border-top: 1px solid {p['accent']}; padding: 12px 14px; }}
QLabel#ChannelName {{ font-weight: 600; }}
QLabel#Owner {{ font-family: '{HEAD}'; font-size: 30px; font-weight: 600; }}

QFrame#TopRow {{ background: transparent; border-bottom: 1px solid {p['rule']}; }}
QFrame#TransportRow {{ background: transparent; border-bottom: 1px solid {p['ink']}; }}
QFrame#VSep, QFrame#Rule {{ background: {p['rule']}; border: none; }}
QFrame#InkRule {{ background: {p['ink']}; border: none; }}
QFrame#CardRow {{ background: transparent; border-bottom: 1px solid {p['rule']}; }}
QFrame#TrackRow {{ background: transparent; border-bottom: 1px solid {p['rule']}; }}
QFrame#DropBox {{ background: {p['sheet']}; border: 1px solid {p['rule']}; }}
QFrame#DropOverlay {{ background: {p['sheet']}; border: 2px solid {p['accent']}; }}
QFrame#Popup {{ background: {p['sheet']}; border: 1px solid {p['ink']}; }}
QFrame#Popup QWidget {{ background: {p['sheet']}; }}
QFrame#ToolRow {{ background: transparent; border-bottom: 1px solid {p['rule']}; }}
QFrame#ToolRow[selected="true"] {{ background: {p['sheet']}; }}
QFrame#OptionRow {{ background: transparent; border-bottom: 1px solid {p['rule']}; }}
QFrame#Summary {{ background: transparent; border-top: 1px solid {p['rule']}; }}
QFrame#PanelHead {{ background: transparent; border-bottom: 1px solid {p['ink']}; }}

QPushButton, QToolButton {{
    background: transparent; border: 1px solid {p['ink']}; border-radius: 2px;
    padding: 0 16px; min-height: 32px; font-weight: 500;
}}
QPushButton:focus, QToolButton:focus {{ border: 2px solid {p['accent']}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {p['faint']}; border-color: {p['rule']}; }}
QPushButton#Primary {{ background: {p['accent']}; color: {p['on_accent']}; border: 1px solid {p['accent']}; padding: 0 18px; }}
QPushButton#Primary:focus {{ border: 2px solid {p['ink']}; }}
QPushButton#Primary:disabled {{ background: transparent; color: {p['faint']}; border-color: {p['rule']}; }}
QPushButton#Nav, QToolButton#Nav {{ border: none; padding: 6px 0; min-height: 0; color: {p['soft']}; font-weight: 400; }}
QPushButton#Nav[strong="true"] {{ color: {p['ink']}; font-weight: 600; }}
QPushButton#Nav:focus, QToolButton#Nav:focus {{ border: none; color: {p['ink']}; text-decoration: underline; }}
QPushButton#Nav:disabled {{ color: {p['faint']}; }}
QToolButton#Nav::menu-indicator {{ image: none; width: 0; }}
QPushButton#Text {{ border: none; padding: 0 6px; color: {p['soft']}; font-weight: 400; }}
QPushButton#Text:disabled {{ color: {p['faint']}; }}
QPushButton#Text:focus {{ border: none; color: {p['ink']}; text-decoration: underline; }}
QPushButton#StripCancel {{ border: none; padding: 0 2px; min-height: 0; font-size: 12px; font-weight: 400;
    color: {p['soft']}; text-decoration: underline; }}
QPushButton#StripCancel:disabled {{ color: {p['faint']}; }}
QPushButton#Link {{ border: none; padding: 4px 0; min-height: 0; text-decoration: underline; font-weight: 400; text-align: left; }}
QPushButton#Link:focus {{ border: none; color: {p['accent']}; }}
QPushButton#Recent {{ border: none; border-bottom: 1px solid {p['rule']}; padding: 0; min-height: 44px; text-align: left; font-weight: 400; }}
QPushButton#Recent:focus {{ border: none; border-bottom: 2px solid {p['accent']}; }}
QPushButton#Card {{ min-height: 76px; border: none; border-left: 1px solid {p['rule']}; padding: 2px 20px; text-align: left; font-weight: 400; }}
QPushButton#Card:focus {{ border: none; border-left: 2px solid {p['accent']}; }}
QPushButton#Card:disabled {{ background: transparent; }}
QPushButton#Seg {{ background: transparent; border: none; border-radius: 0; min-height: 30px; padding: 0 14px; font-weight: 400; }}
QPushButton#Seg[on="true"] {{ color: {p['paper']}; }}
QPushButton#Seg:focus {{ border: 2px solid {p['accent']}; }}
QFrame#SegGroup {{ border: 1px solid {p['rule']}; border-radius: 2px; }}
QPushButton#SegSmall {{ background: transparent; border: none; border-radius: 0; min-height: 24px; padding: 0 10px; font-size: 12px; font-weight: 400; color: {p['soft']}; }}
QPushButton#SegSmall[on="true"] {{ color: {p['paper']}; }}
QPushButton#SegSmall:focus {{ border: 2px solid {p['accent']}; }}
QPushButton#MS {{ min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; padding: 0;
    border: 1px solid {p['rule']}; font-size: 12px; font-weight: 500; }}
QPushButton#MS:focus {{ border: 2px solid {p['accent']}; }}
QPushButton#MS[kind="m"]:checked {{ background: {p['accent']}; border-color: {p['accent']}; color: {p['on_accent']}; }}
QPushButton#MS[kind="s"]:checked {{ background: {p['ink']}; border-color: {p['ink']}; color: {p['paper']}; }}
QToolButton#Icon {{ border: none; padding: 0; min-height: 30px; min-width: 30px; max-width: 30px; max-height: 30px; }}
QToolButton#Icon:focus {{ border: 2px solid {p['accent']}; }}
QToolButton#Icon:checked {{ background: {p['accent']}; }}
QToolButton#Icon:disabled {{ background: transparent; }}
QToolButton#Transport {{ border: none; padding: 0; min-width: 36px; min-height: 36px; max-width: 36px; max-height: 36px; border-radius: 2px; }}
QToolButton#Transport:focus {{ border: 2px solid {p['accent']}; }}
QToolButton#Play {{ border: none; padding: 0; min-width: 44px; min-height: 44px; max-width: 44px; max-height: 44px;
    border-radius: 22px; background: {p['ink']}; }}
QToolButton#Play:focus {{ border: 2px solid {p['accent']}; }}
QToolButton#Play:disabled {{ background: transparent; border: 1px solid {p['rule']}; }}

QLineEdit, QDoubleSpinBox, QComboBox {{
    background: {p['sheet']}; border: 1px solid {p['rule']}; border-radius: 2px; padding: 0 8px; min-height: 30px;
    selection-background-color: {p['ink']}; selection-color: {p['paper']};
}}
QLineEdit:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {p['accent']}; }}
QLineEdit:disabled {{ color: {p['faint']}; }}
QLineEdit#TimeEdit {{ background: transparent; border: none; border-bottom: 1px solid {p['rule']}; border-radius: 0;
    font-size: 26px; font-weight: 500; padding: 0 2px; min-height: 36px; }}
QLineEdit#TimeEdit:focus {{ border-bottom: 2px solid {p['accent']}; }}
QLineEdit#DbText {{ background: transparent; border: none; padding: 0; min-height: 18px; font-size: 12px; }}
QLineEdit#DbText:hover {{ border-bottom: 1px solid {p['rule']}; }}
QLineEdit#DbText:focus {{ background: {p['sheet']}; border: 1px solid {p['accent']}; }}
QLineEdit#DbBox {{ font-size: 13px; min-height: 28px; max-height: 28px; padding: 0 8px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ image: url("{arrow}"); width: 10px; height: 10px; }}
QComboBox QAbstractItemView, QListWidget {{ background: {p['sheet']}; border: 1px solid {p['rule']}; outline: none;
    selection-background-color: {p['ink']}; selection-color: {p['paper']}; }}
QListWidget::item {{ padding: 6px 8px; }}
QListWidget::item:hover {{ background: {p['hover']}; }}
QListWidget::item:selected {{ background: {p['ink']}; color: {p['paper']}; }}

QRadioButton, QCheckBox {{ spacing: 10px; background: transparent; }}
QRadioButton::indicator, QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {p['soft']}; background: transparent; image: none; }}
QRadioButton::indicator {{ border-radius: 7px; }}
QCheckBox::indicator {{ border-radius: 0; }}
QRadioButton::indicator:checked {{ border: 1px solid {p['ink']};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 {p['ink']}, stop:0.42 {p['ink']}, stop:0.48 transparent, stop:1 transparent); }}
QCheckBox::indicator:checked {{ background: {p['ink']}; border: 1px solid {p['ink']}; }}
QRadioButton::indicator:focus, QCheckBox::indicator:focus {{ border: 1px solid {p['accent']}; }}
QRadioButton:disabled, QCheckBox:disabled {{ color: {p['faint']}; }}
QRadioButton::indicator:disabled, QCheckBox::indicator:disabled {{ border-color: {p['faint']}; }}
QCheckBox::indicator:checked:disabled {{ background: {p['faint']}; }}

QProgressBar {{ background: {p['rule']}; border: none; border-radius: 0; min-height: 2px; max-height: 2px; }}
QProgressBar::chunk {{ background: {p['ink']}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ width: 10px; background: {p['paper']}; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['rule']}; min-height: 40px; margin: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {p['faint']}; }}
QScrollBar:horizontal {{ height: 10px; background: {p['paper']}; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {p['rule']}; min-width: 40px; margin: 2px; }}
QScrollBar::handle:horizontal:hover {{ background: {p['faint']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {p['sheet']}; border: 1px solid {p['ink']}; padding: 4px 0; }}
QMenu::item {{ padding: 7px 28px 7px 16px; background: transparent; }}
QMenu::item:selected {{ background: {p['hover']}; }}
QMenu::item:disabled {{ color: {p['faint']}; }}
QMenu::separator {{ height: 1px; background: {p['rule']}; margin: 4px 0; }}
QMenu::indicator {{ width: 12px; height: 12px; margin-left: 4px; }}
QMessageBox {{ background: {p['paper']}; }}
QMessageBox QPushButton {{ min-width: 80px; }}
QTextBrowser {{ background: {p['paper']}; border: none; }}
"""
