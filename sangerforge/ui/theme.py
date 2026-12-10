"""Colour tokens and the Qt style sheet for the dark and light themes."""
from string import Template

THEMES = {
    "dark": dict(bg="#17212e", panel="#1d2938", field="#131c28", button="#2a384a", hover="#36485f",
                 border="#3a4a5e", text="#e6edf5", muted="#9db0c5", accent="#3d8bfd", sel="#2f4f7a",
                 trimmed="#243040", base_a="#35c48a", base_c="#5aa2ff", base_g="#e5a91f", base_t="#ff6b82"),
    "light": dict(bg="#eef2f7", panel="#ffffff", field="#ffffff", button="#e4eaf2", hover="#d3deeb",
                  border="#bcc8d8", text="#16212f", muted="#53657a", accent="#1f6fe0", sel="#c4dcff",
                  trimmed="#e6e9ee", base_a="#118a5b", base_c="#1b62c9", base_g="#9a6b00", base_t="#c82742"),
}
OVERRIDE = {"A": "#16875d", "C": "#2563c9", "G": "#996d00", "T": "#c3304a"}
FLAG = {"disagreement": "#d64545", "gap": "#c27c0e", "low": "#a38a00"}

_QSS = Template("""
QWidget { background: $bg; color: $text; font-size: 13px; }
QFrame#pane, QFrame#pane QWidget { background: $panel; }
QLabel#title { font-size: 22px; font-weight: 700; }
QLabel#step { font-weight: 700; }
QLabel#muted { color: $muted; }
QPushButton, QComboBox { background: $button; border: 1px solid $border; border-radius: 4px; padding: 5px 12px; }
QFrame#pane QPushButton, QFrame#pane QComboBox { background: $button; }
QPushButton:hover, QFrame#pane QPushButton:hover, QComboBox:hover { background: $hover; }
QPushButton:focus { border: 1px solid $accent; }
QPushButton:disabled { color: $muted; }
QFrame#pane QPushButton#primary { background: $accent; color: white; border: none; font-weight: 700; padding: 7px; }
QFrame#pane QPushButton#primary:hover { background: $accent; }
QFrame#pane QPlainTextEdit, QFrame#pane QLineEdit, QFrame#pane QSpinBox, QFrame#pane QTableWidget {
  background: $field; border: 1px solid $border; border-radius: 4px; selection-background-color: $sel; selection-color: $text; }
QHeaderView::section { background: $button; border: none; border-right: 1px solid $border; padding: 4px 8px; }
QTabBar::tab { background: $bg; border: 1px solid $border; padding: 4px 12px; }
QTabBar::tab:selected { background: $button; border-bottom: 2px solid $accent; }
QSplitter::handle:vertical { height: 9px; background: $bg; image: url($grip); }
QScrollArea { border: none; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 9px; margin: 0; }
QScrollBar::handle { background: $border; border-radius: 4px; min-height: 24px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
""")


def mix(colour: str, other: str, share: float) -> str:
    """`share` of `colour` blended into `other`, as an opaque #rrggbb."""
    a, b = (int(c[1:], 16) for c in (colour, other))
    return "#" + "".join(f"{round((a >> s & 255) * share + (b >> s & 255) * (1 - share)):02x}" for s in (16, 8, 0))


def override_style(base: str, theme: str) -> str:
    """Solid colour when a base is selected; a readable tint of it when not."""
    colour, panel = OVERRIDE[base], THEMES[theme]["panel"]
    if theme == "light":
        tint, text = mix(colour, panel, 0.16), mix(colour, "#000000", 0.75)
    else:
        tint, text = mix(colour, panel, 0.30), mix(colour, "#ffffff", 0.35)
    # The selector must outrank "QFrame#pane QPushButton" in the window style sheet.
    rule = "QFrame#pane QPushButton"
    return (f"{rule} {{ background:{colour}; color:#ffffff; border:1px solid {colour}; font-weight:700 }}"
            f"{rule}:disabled {{ background:{tint}; color:{text}; border:1px solid {colour} }}")


def stylesheet(name: str, grip: str) -> str:
    return _QSS.substitute(THEMES[name], grip=grip)
