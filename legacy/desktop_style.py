"""Tema terang/gelap, token warna, dan ikon vektor lokal untuk LokerDesk."""
import tempfile
from functools import lru_cache
from pathlib import Path
from string import Template

from PySide6.QtCore import QDir, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

PATHS = {
    "dashboard": "M4 3h6v8H4z M14 3h6v5h-6z M14 12h6v9h-6z M4 15h6v6H4z",
    "layout": "M3 4h18v16H3z M9 4v16",
    "filter": "M3 4h18l-7 9v6l-4 2v-8z",
    "columns": "M3 4h18v16H3z M9 4v16 M15 4v16",
    "rows": "M4 5h16M4 10h16M4 15h16M4 20h16",
    "bookmark": "M6 3h12a1 1 0 0 1 1 1v17l-7-5-7 5V4a1 1 0 0 1 1-1z",
    "history": "M4 10a9 9 0 1 1 1 7 M4 4v6h6 M12 7v5l4 2",
    "log": "M2 12h5l3-8 4 16 3-8h5",
    "cv": "M5 3h9l5 5v13H5z M14 3v5h5 M9 12h6M9 16h4",
    "check": "M4 12l5 5L20 6",
    "back": "M20 12H4l7-7M4 12l7 7",
    "trash": "M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3 M10 10v7M14 10v7",
    "refresh": "M5 9a8 8 0 1 1 0 7M5 3v6h6",
    "plus": "M12 4v16M4 12h16",
    "heart": "M12 21L4 13C-3 5 7 0 12 7C17 0 27 5 20 13Z",
    "track": "M5 4h14v17H5Z M9 3h6v3H9Z M9 13l2 2 4-5",
    "document": "M5 3h14v18H5Z M8 7h8 M8 12h8 M8 17h4",
    "case": "M5 7h14q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V9q0-2 2-2 M8 7V5q0-2 2-2h4q2 0 2 2v2 M3 12q9 4 18 0 M12 13v3",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
    "folder": "M3 19V6q0-2 2-2h5l2 3h7q2 0 2 2v2 M3 19l2-8h17l-2 8q0 1-2 1H5q-2 0-2-1",
    "download": "M12 3v12 M7 10l5 5 5-5 M4 15v4q0 2 2 2h12q2 0 2-2v-4",
    "open": "M14 4h6v6 M20 4L9 15 M11 5H6q-2 0-2 2v11q0 2 2 2h11q2 0 2-2v-5",
    "stop": "M6 6h12v12H6Z",
    "pin": "M20 10q0 5-8 12Q4 15 4 10a8 8 0 0 1 16 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "sliders": "M4 7h5m4 0h7M4 17h10m4 0h2 M13 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "list": "M4 5h16v14H4Z M4 10h16 M9 10v9",
    "sun": "M12 2.5v2 M12 19.5v2 M2.5 12h2 M19.5 12h2 M5.3 5.3l1.4 1.4 M17.3 17.3l1.4 1.4 "
           "M5.3 18.7l1.4-1.4 M17.3 6.7l1.4-1.4 M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "moon": "M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z",
    "chevron": "M6 9l6 6 6-6",
    "up": "M6 15l6-6 6 6",
}

LIGHT = {
    "bg": "#f4f6f9", "surface": "#ffffff", "surface_alt": "#f7f9fc", "raised": "#ffffff",
    "border": "#e3e8ef", "border_strong": "#cfd6e1", "divider": "#eef1f5",
    "text": "#101828", "text_2": "#344054", "muted": "#667085", "subtle": "#98a2b3",
    "icon": "#475467",
    "accent": "#2563eb", "accent_hover": "#1d4ed8", "accent_press": "#1e40af",
    "accent_soft": "#eef4ff", "accent_soft_border": "#c7d7fe", "accent_text": "#1d4ed8",
    "accent_line": "#2563eb", "on_accent": "#ffffff", "focus": "#84adff",
    "row_hover": "#f8fafc", "row_selected": "#eef4ff",
    "success": "#067647", "success_soft": "#ecfdf3", "success_border": "#abefc6",
    "warning": "#b54708", "warning_soft": "#fffaeb", "warning_border": "#fedf89",
    "danger": "#b42318", "danger_soft": "#fef3f2", "danger_border": "#fecdca",
    "violet": "#5925dc", "violet_soft": "#f4f3ff",
    "neutral": "#475467", "neutral_soft": "#f2f4f7",
    "scroll": "#d0d5dd", "scroll_hover": "#98a2b3",
    "chart_1": "#2563eb", "chart_2": "#0e9384", "chart_3": "#6172f3", "chart_4": "#079455",
    "art_bg": "#eef4ff", "art_base": "#d9e4f5", "art_back": "#c7d7fe", "art_back_2": "#e0eaff",
    "art_card": "#ffffff", "art_stroke": "#6b93f0", "art_line": "#c7d7fe", "art_handle": "#1e3a8a",
    "art_lens": "#e0eaff", "art_teal": "#14b8a6", "art_dot": "#6b93f0", "art_gold": "#f5b343",
}

DARK = {
    "bg": "#0c111b", "surface": "#131a26", "surface_alt": "#182131", "raised": "#182131",
    "border": "#243042", "border_strong": "#334155", "divider": "#1d2738",
    "text": "#e6eaf0", "text_2": "#c4cbd6", "muted": "#94a0b2", "subtle": "#667386",
    "icon": "#a8b3c4",
    "accent": "#2563eb", "accent_hover": "#3473f0", "accent_press": "#1d4ed8",
    "accent_soft": "#162544", "accent_soft_border": "#26457e", "accent_text": "#8ab4ff",
    "accent_line": "#5b8def", "on_accent": "#ffffff", "focus": "#5b8def",
    "row_hover": "#172031", "row_selected": "#1a2b4a",
    "success": "#47cd89", "success_soft": "#0f2a1f", "success_border": "#1d5a3c",
    "warning": "#fdb022", "warning_soft": "#2d2310", "warning_border": "#5c4515",
    "danger": "#f97066", "danger_soft": "#33171a", "danger_border": "#5c2328",
    "violet": "#a48afb", "violet_soft": "#241d3d",
    "neutral": "#b0bac8", "neutral_soft": "#1f2937",
    "scroll": "#2c3a4f", "scroll_hover": "#41526b",
    "chart_1": "#5b8def", "chart_2": "#2ed3b7", "chart_3": "#8098f9", "chart_4": "#47cd89",
    "art_bg": "#152036", "art_base": "#22314a", "art_back": "#1f3566", "art_back_2": "#1a2a4d",
    "art_card": "#131a26", "art_stroke": "#4f7fe6", "art_line": "#2a3f66", "art_handle": "#8ab4ff",
    "art_lens": "#1a2b4a", "art_teal": "#2dd4bf", "art_dot": "#5b8def", "art_gold": "#f5b343",
}

PALETTES = {"light": LIGHT, "dark": DARK}
_STATE = {"mode": "light"}
TONES = {  # pasangan warna teks dan isi untuk label status berbentuk pil
    "neutral": ("neutral", "neutral_soft"), "info": ("accent_text", "accent_soft"),
    "success": ("success", "success_soft"), "warning": ("warning", "warning_soft"),
    "danger": ("danger", "danger_soft"), "violet": ("violet", "violet_soft"),
}


def mode():
    return _STATE["mode"]


def color(token):
    """Nilai warna untuk token tema aktif. Nilai lain dikembalikan apa adanya."""
    return PALETTES[_STATE["mode"]].get(token, token)


def render(svg, width, height):
    pixmap = QPixmap(width * 2, height * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return pixmap


def _glyph(name, value, width=1.9):
    return (f'<svg viewBox="0 0 24 24"><path d="{PATHS[name]}" stroke="{value}" stroke-width="{width}" '
            'fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>')


@lru_cache(maxsize=512)
def _icon(name, value, checked):
    result = QIcon()
    result.addPixmap(render(_glyph(name, value), 24, 24), QIcon.Normal, QIcon.Off)
    if checked:
        result.addPixmap(render(_glyph(name, checked), 24, 24), QIcon.Normal, QIcon.On)
    return result


def icon(name, tone="icon", checked_tone=None):
    """Ikon garis. tone boleh berupa token tema atau warna literal."""
    return _icon(name, color(tone), color(checked_tone) if checked_tone else "")


def tint(widget, symbol, tone="icon", checked_tone=None):
    """Pasang ikon yang diwarnai ulang otomatis saat tema berganti."""
    widget.setProperty("symbol", symbol)
    widget.setProperty("iconTone", tone)
    widget.setProperty("iconChecked", checked_tone or "")
    widget.setIcon(icon(symbol, tone, checked_tone))


def glyph(widget, symbol, size, tone="icon"):
    """Gambar ikon pada QLabel dan perbarui saat tema berganti."""
    widget.setProperty("glyph", symbol)
    widget.setProperty("glyphSize", size)
    widget.setProperty("iconTone", tone)
    widget.setPixmap(icon(symbol, tone).pixmap(size, size))


def set_tone(widget, tone):
    """Ubah varian warna berbasis properti QSS lalu terapkan ulang gayanya."""
    if widget.property("tone") == tone:
        return
    widget.setProperty("tone", tone)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def illustration():
    return render(Template("""<svg viewBox="0 0 240 156">
    <ellipse cx="120" cy="78" rx="103" ry="65" fill="$art_bg"/>
    <path d="M23 123h192" stroke="$art_base" stroke-width="2"/>
    <g transform="rotate(-12 92 76)">
      <rect x="49" y="26" width="95" height="97" rx="9" fill="$art_back"/>
      <rect x="57" y="34" width="79" height="81" rx="5" fill="$art_back_2"/>
    </g>
    <rect x="77" y="20" width="95" height="103" rx="9" fill="$art_card" stroke="$art_stroke" stroke-width="2.5"/>
    <rect x="91" y="35" width="27" height="24" rx="5" fill="$accent"/>
    <path d="M98 43h13v10H98z M102 43v-3h5v3 M98 47h13" stroke="white" stroke-width="1.4" fill="none"/>
    <path d="M128 41h28M128 52h18M94 75h60M94 87h45M94 99h29" stroke="$art_line" stroke-linecap="round" stroke-width="5"/>
    <g stroke-linecap="round">
    <path d="M174 106l23 23" stroke="$art_handle" stroke-width="11"/>
    <circle cx="158" cy="90" r="26" stroke="$accent" stroke-width="7" fill="$art_lens" fill-opacity=".92"/>
    <path d="M145 86q2-8 10-9" stroke="white" stroke-opacity=".85" stroke-width="5" fill="none"/>
    <path d="M36 42h12m-6-6v12m147-10h14m-7-7v14" stroke="$art_teal" stroke-width="3"/>
    </g><circle cx="47" cy="96" r="4" fill="$art_dot"/><circle cx="213" cy="80" r="4" fill="$art_gold"/>
    </svg>""").substitute(PALETTES[_STATE["mode"]]), 218, 142)


def _assets():
    """Tulis gambar indikator ke folder sementara, dipanggil lewat prefix theme:."""
    folder = Path(tempfile.gettempdir()) / "lokerdesk-ui"
    folder.mkdir(exist_ok=True)
    files = {"check.svg": _glyph("check", "#ffffff", 3)}
    for name, palette in PALETTES.items():
        files[f"chevron-{name}.svg"] = _glyph("chevron", palette["muted"], 2.2)
        files[f"chevron-up-{name}.svg"] = _glyph("chevron", palette["muted"], 2.2).replace(
            "<path", '<path transform="rotate(180 12 12)"')
        files[f"tick-{name}.svg"] = _glyph("check", palette["accent_text"], 2.6)
    for name, svg in files.items():
        target = folder / name
        if not target.exists() or target.read_text(encoding="utf-8") != svg:
            target.write_text(svg, encoding="utf-8")
    QDir.setSearchPaths("theme", [str(folder)])


STYLE = Template("""
QWidget { font-family:'Segoe UI'; font-size:13px; color:$text; }
QMainWindow, QWidget#workspace, QScrollArea#page { background:$bg; }
QDialog, QMessageBox { background:$raised; }
QWidget#side { background:$surface; }
QFrame#sidePanel { background:$surface; border:0; border-right:1px solid $border; }
QScrollArea#sidebar { border:0; background:$surface; }
QScrollArea { border:0; background:transparent; }

QFrame#bar { background:$surface; border:0; border-bottom:1px solid $border; }
QLabel#mark { background:$accent; border-radius:9px; }
QLabel#brand { font-size:16px; font-weight:700; color:$text; }
QLabel#brandTag { font-size:11px; font-weight:600; color:$muted; background:$neutral_soft;
    border-radius:6px; padding:2px 7px; }
QPushButton#nav { background:transparent; border:1px solid transparent; color:$muted;
    padding:7px 12px; border-radius:8px; font-weight:600; }
QPushButton#nav:hover { background:$surface_alt; color:$text; }
QPushButton#nav:checked { background:$accent_soft; color:$accent_text; }
QPushButton#nav:focus { border-color:$focus; }
QPushButton#iconButton { padding:7px; min-width:18px; border-radius:8px; }
QPushButton#profile:checked { background:$success_soft; color:$success; border-color:$success_border; }

QLabel#title { font-size:22px; font-weight:700; color:$text; }
QLabel#heading { font-size:16px; font-weight:700; color:$text; }
QLabel#subtitle, QLabel#hint, QLabel#status { color:$muted; }
QLabel#caption { font-weight:600; color:$text_2; }
QLabel#kicker { color:$muted; font-size:11px; font-weight:700; letter-spacing:0.6px; }
QLabel#muted { color:$muted; font-size:12px; }
QLabel#metric { font-size:26px; font-weight:700; color:$text; }
QLabel#note { color:$accent_text; background:$accent_soft; border:1px solid $accent_soft_border;
    padding:9px 11px; border-radius:8px; font-size:12px; }
QLabel#note[tone="danger"] { color:$danger; background:$danger_soft; border-color:$danger_border; }
QLabel#note[tone="warning"] { color:$warning; background:$warning_soft; border-color:$warning_border; }
QLabel#count { background:$accent_soft; color:$accent_text; border-radius:10px; padding:2px 9px;
    font-weight:700; font-size:12px; }
QLabel#portalState { font-size:12px; color:$muted; }
QLabel#portalState[tone="ok"] { color:$success; font-weight:600; }
QLabel#portalState[tone="bad"] { color:$danger; font-weight:600; }
QLabel#portalState[tone="busy"] { color:$accent_text; }
QLabel#pill { border-radius:6px; padding:3px 9px; font-size:12px; font-weight:600;
    color:$neutral; background:$neutral_soft; }
QLabel#pill[tone="info"] { color:$accent_text; background:$accent_soft; }
QLabel#pill[tone="success"] { color:$success; background:$success_soft; }
QLabel#pill[tone="warning"] { color:$warning; background:$warning_soft; }
QLabel#pill[tone="danger"] { color:$danger; background:$danger_soft; }
QLabel#dot { border-radius:4px; background:$neutral; }
QLabel#dot[tone="1"] { background:$accent; }
QLabel#dot[tone="2"] { background:$warning; }
QLabel#dot[tone="3"] { background:$danger; }
QLabel#dot[tone="4"] { background:$subtle; }

QFrame#card { background:$surface; border:1px solid $border; border-radius:12px; }
QFrame#rule { background:$border; max-height:1px; min-height:1px; border:0; }
QFrame#track { background:$divider; border-radius:4px; border:0; }
QFrame#fill { background:$chart_1; border-radius:4px; border:0; }
QFrame#fill[tone="2"] { background:$chart_2; }
QFrame#fill[tone="3"] { background:$chart_3; }
QFrame#fill[tone="4"] { background:$chart_4; }
QFrame#segment { background:$surface_alt; border:1px solid $border; border-radius:9px; }
QFrame#entry { background:$surface_alt; border:1px solid $border; border-radius:10px; }
QScrollArea#canvas { background:$divider; border:1px solid $border; border-radius:12px; }
QWidget#canvasBody { background:$divider; }
QLabel#sheet { background:#ffffff; border:1px solid $border_strong; }
QPushButton#iconMini { padding:4px; min-width:16px; border-radius:6px; background:transparent;
    border:1px solid transparent; }
QPushButton#iconMini:hover { background:$surface; border-color:$border_strong; }
QPushButton#iconMini:disabled { background:transparent; border-color:transparent; }

QPushButton { background:$surface; color:$text_2; border:1px solid $border_strong; border-radius:8px;
    padding:7px 13px; font-weight:600; }
QPushButton:hover { background:$surface_alt; color:$text; border-color:$subtle; }
QPushButton:pressed { background:$divider; }
QPushButton:focus { border-color:$focus; }
QPushButton:disabled { background:$surface_alt; color:$subtle; border-color:$border; }
QPushButton#primary { background:$accent; color:$on_accent; border:1px solid $accent; }
QPushButton#primary:hover { background:$accent_hover; border-color:$accent_hover; }
QPushButton#primary:pressed { background:$accent_press; }
QPushButton#primary:focus { border-color:$focus; }
QPushButton#primary:disabled { background:$neutral_soft; color:$subtle; border-color:$border; }
QPushButton#cancel { color:$danger; background:$danger_soft; border:1px solid $danger_border; }
QPushButton#cancel:hover { border-color:$danger; }
QPushButton#link { padding:4px 6px; background:transparent; border:1px solid transparent; color:$accent_text; }
QPushButton#link:hover { text-decoration:underline; background:transparent; }
QPushButton#link:focus { border-color:$focus; }
QPushButton#link:disabled { color:$subtle; background:transparent; }
QPushButton#chip { color:$text_2; background:$surface; border:1px solid $border_strong; border-radius:15px;
    padding:6px 14px; font-weight:500; }
QPushButton#chip:hover { color:$accent_text; background:$accent_soft; border-color:$accent_soft_border; }
QPushButton#tool { padding:7px 11px; }
QPushButton#tool:checked { background:$accent_soft; color:$accent_text; border-color:$accent_soft_border; }
QPushButton#tool::menu-indicator { image:none; width:0; }
QPushButton#mini { padding:5px 10px; font-size:12px; }
QPushButton#step { padding:3px; min-width:24px; min-height:22px; font-size:15px; }
QPushButton#seg { background:transparent; border:1px solid transparent; color:$muted; padding:5px 12px;
    border-radius:7px; font-weight:600; }
QPushButton#seg:hover { color:$text; }
QPushButton#seg:checked { background:$surface; color:$text; border-color:$border_strong; }
QPushButton#seg:focus { border-color:$focus; }
QPushButton#rank, QPushButton#total { border:0; background:transparent; border-radius:6px; padding:0;
    text-align:left; color:$text; }
QPushButton#total { font-size:28px; font-weight:700; padding:0 4px; }
QPushButton#rank:hover, QPushButton#total:hover, QPushButton#rank:focus, QPushButton#total:focus {
    background:$row_hover; }
QPushButton#total[tone="1"] { color:$accent_text; }
QPushButton#total[tone="2"] { color:$warning; }
QPushButton#total[tone="3"] { color:$danger; }
QPushButton#total[tone="4"] { color:$text_2; }

QLineEdit, QSpinBox, QComboBox, QPlainTextEdit { background:$surface; color:$text;
    border:1px solid $border_strong; border-radius:8px; selection-background-color:$accent;
    selection-color:#ffffff; }
QLineEdit, QSpinBox, QComboBox { padding:6px 10px; min-height:22px; }
QComboBox { padding-right:28px; }
QLineEdit:hover, QSpinBox:hover, QComboBox:hover, QPlainTextEdit:hover { border-color:$subtle; }
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus { border-color:$accent; }
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled { background:$surface_alt; color:$subtle;
    border-color:$border; }
QComboBox:editable { padding:3px 28px 3px 6px; min-height:28px; }
QComboBox QLineEdit, QComboBox QLineEdit:hover, QComboBox QLineEdit:focus, QComboBox QLineEdit:disabled {
    border:none; background:transparent; padding:0; }
QComboBox::drop-down { subcontrol-origin:padding; subcontrol-position:center right; width:28px; border:0; }
QComboBox::down-arrow { image:url(theme:chevron-$mode.svg); width:12px; height:12px; }
QComboBox QAbstractItemView, QListView#completer { background:$raised; color:$text; border:1px solid $border;
    padding:4px; outline:0; selection-background-color:$accent_soft; selection-color:$accent_text; }
QComboBox QAbstractItemView::item { min-height:26px; padding:0 6px; }
QAbstractItemView { selection-background-color:$accent_soft; selection-color:$accent_text; }
QSpinBox::up-button, QSpinBox::down-button { subcontrol-origin:border; width:22px; border:0;
    background:transparent; }
QSpinBox::up-button { subcontrol-position:top right; margin-top:2px; }
QSpinBox::down-button { subcontrol-position:bottom right; margin-bottom:2px; }
QSpinBox::up-arrow { image:url(theme:chevron-up-$mode.svg); width:10px; height:10px; }
QSpinBox::down-arrow { image:url(theme:chevron-$mode.svg); width:10px; height:10px; }
QPlainTextEdit { padding:8px; }

QCheckBox, QRadioButton { spacing:9px; padding:3px 0; color:$text_2; background:transparent; }
QCheckBox:disabled, QRadioButton:disabled { color:$subtle; }
QCheckBox::indicator, QTableWidget::indicator { width:16px; height:16px; border:1px solid $border_strong;
    border-radius:5px; background:$surface; }
QCheckBox::indicator:hover, QTableWidget::indicator:hover { border-color:$accent; }
QCheckBox::indicator:checked, QTableWidget::indicator:checked { background:$accent; border-color:$accent;
    image:url(theme:check.svg); }
QCheckBox::indicator:disabled { background:$surface_alt; border-color:$border; }
QCheckBox::indicator:checked:disabled { background:$subtle; border-color:$subtle; }
QRadioButton::indicator { width:16px; height:16px; border:1px solid $border_strong; border-radius:9px;
    background:$surface; }
QRadioButton::indicator:hover { border-color:$accent; }
QRadioButton::indicator:checked { border:5px solid $accent; width:8px; height:8px; }
QRadioButton::indicator:disabled { background:$surface_alt; border-color:$border; }

QTableWidget { background:$surface; alternate-background-color:$surface; border:0; color:$text;
    gridline-color:$divider; outline:0; selection-background-color:$row_selected; selection-color:$text; }
QTableWidget::item { border:0; padding:0; background:transparent; }
QHeaderView { background:$surface; border:0; }
QHeaderView::section { background:$surface_alt; color:$muted; padding:9px 10px; font-size:12px;
    font-weight:600; border:0; border-bottom:1px solid $border; }
QHeaderView::section:hover { color:$text; }
QHeaderView::down-arrow { image:url(theme:chevron-$mode.svg); width:10px; height:10px; padding-right:6px; }
QHeaderView::up-arrow { image:url(theme:chevron-up-$mode.svg); width:10px; height:10px; padding-right:6px; }
QTableCornerButton::section { background:$surface_alt; border:0; }
QTextBrowser { border:1px solid $border; border-radius:10px; padding:6px 10px; background:$surface_alt;
    color:$text; }

QProgressBar { background:$divider; border:none; border-radius:2px; max-height:4px; }
QProgressBar::chunk { background:$accent; border-radius:2px; }
QScrollBar:vertical { background:transparent; width:12px; margin:2px; }
QScrollBar:horizontal { background:transparent; height:12px; margin:2px; }
QScrollBar::handle:vertical { background:$scroll; min-height:28px; border-radius:4px; }
QScrollBar::handle:horizontal { background:$scroll; min-width:28px; border-radius:4px; }
QScrollBar::handle:hover { background:$scroll_hover; }
QScrollBar::add-line, QScrollBar::sub-line { width:0; height:0; border:0; background:none; }
QScrollBar::add-page, QScrollBar::sub-page { background:none; }
QAbstractScrollArea::corner { background:transparent; border:0; }
QMenu { background:$raised; color:$text; border:1px solid $border; padding:6px; }
QMenu::item { padding:7px 22px 7px 30px; border-radius:6px; }
QMenu::item:selected { background:$accent_soft; color:$accent_text; }
QMenu::separator { height:1px; background:$border; margin:5px 8px; }
QMenu::indicator { width:14px; height:14px; left:9px; }
QMenu::indicator:checked { image:url(theme:tick-$mode.svg); }
QToolTip { background:$raised; color:$text; border:1px solid $border; padding:6px 8px; border-radius:6px; }
QStatusBar { background:$surface; color:$warning; border-top:1px solid $border; }
QStatusBar::item { border:0; }
""")


def stylesheet(name=None):
    tokens = dict(PALETTES[name or _STATE["mode"]], mode=name or _STATE["mode"])
    return STYLE.substitute(tokens)


def palette(name=None):
    tokens = PALETTES[name or _STATE["mode"]]
    result = QPalette()
    roles = {
        QPalette.Window: "bg", QPalette.WindowText: "text", QPalette.Base: "surface",
        QPalette.AlternateBase: "surface_alt", QPalette.Text: "text", QPalette.Button: "surface",
        QPalette.ButtonText: "text", QPalette.BrightText: "on_accent", QPalette.Highlight: "accent",
        QPalette.HighlightedText: "on_accent", QPalette.ToolTipBase: "raised",
        QPalette.ToolTipText: "text", QPalette.PlaceholderText: "subtle", QPalette.Link: "accent_text",
        QPalette.Light: "surface", QPalette.Midlight: "divider", QPalette.Mid: "border",
        QPalette.Dark: "border_strong", QPalette.Shadow: "border_strong",
    }
    for role, token in roles.items():
        result.setColor(role, QColor(tokens[token]))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        result.setColor(QPalette.Disabled, role, QColor(tokens["subtle"]))
    return result


def retint(app):
    """Perbarui ikon dan ilustrasi yang sudah terpasang sesuai tema aktif."""
    for widget in app.allWidgets():
        symbol = widget.property("symbol")
        if symbol and hasattr(widget, "setIcon"):
            widget.setIcon(icon(symbol, widget.property("iconTone") or "icon",
                                widget.property("iconChecked") or None))
        name = widget.property("glyph")
        if name:
            size = int(widget.property("glyphSize") or 20)
            widget.setPixmap(icon(name, widget.property("iconTone") or "icon").pixmap(size, size))
        if widget.property("art"):
            widget.setPixmap(illustration())
        for action in QWidget.actions(widget):
            symbol = action.property("symbol")
            if symbol:
                action.setIcon(icon(symbol, action.property("iconTone") or "muted"))


def apply_theme(app, name):
    """Terapkan tema terang atau gelap ke seluruh aplikasi."""
    _STATE["mode"] = name if name in PALETTES else "light"
    _assets()
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):
        hints.setColorScheme(Qt.ColorScheme.Dark if _STATE["mode"] == "dark" else Qt.ColorScheme.Light)
    app.setPalette(palette())
    app.setStyleSheet(stylesheet())
    retint(app)


def system_mode(app):
    hints = app.styleHints()
    return "dark" if hasattr(hints, "colorScheme") and hints.colorScheme() == Qt.ColorScheme.Dark else "light"
