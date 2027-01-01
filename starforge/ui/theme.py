"""Colors, stylesheet and the StarGazer mark."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPen, QPixmap

BG = "#0b0b0c"
SURFACE = "#161618"
CARD = "rgba(22, 22, 24, 215)"
CARD_HOVER = "rgba(40, 40, 43, 230)"
BORDER = "#343438"
TEXT = "#e8e6e1"
MUTED = "#b5b3ad"
FAINT = "#8a8883"
ACCENT = "#9b83ff"
ACCENT_HOVER = "#b5a3ff"
GOOD = "#5fe3a6"
WARN = "#ffc65c"
BAD = "#ff6d62"
KIND = {"satellite": "#86ccff", "aurora": "#5fe3a6", "meteor": "#ffc65c", "launch": "#ff8f6b"}
SKY = {"clear": GOOD, "partly": WARN, "cloudy": "#b5b3ad", "unknown": "#b5b3ad"}

STYLESHEET = f"""
* {{ color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#body, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 6px; }}

QFrame#header {{ background: rgba(11, 11, 12, 165); border-bottom: 1px solid rgba(232, 230, 225, 26); }}
QLabel#title {{ font-size: 18px; font-weight: 700; letter-spacing: 0.3px; }}
QLabel#muted, QLabel.muted {{ color: {MUTED}; }}
QLabel#faint {{ color: {FAINT}; }}
QLabel#section {{ color: {MUTED}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}

QLineEdit {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 7px 10px; selection-background-color: #45454a;
}}
QLineEdit:focus {{ border-color: {FAINT}; }}

QPushButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px;
    padding: 8px 16px; font-weight: 600;
}}
QPushButton:hover {{ background: {CARD_HOVER}; border-color: #5a5a60; }}
QPushButton:pressed {{ background: {SURFACE}; }}
QPushButton:disabled {{ color: {FAINT}; border-color: {BORDER}; background: {SURFACE}; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: #0b0b0c; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: #2f2850; border-color: #2f2850; color: #8f86b5; }}
QPushButton#play {{ background: {GOOD}; border: 1px solid {GOOD}; color: #04170e; }}
QPushButton#play:hover {{ background: #5fe0a5; border-color: #5fe0a5; }}
QPushButton#danger {{ color: {BAD}; }}
QPushButton#danger:hover {{ border-color: {BAD}; }}
QPushButton#link {{ background: transparent; border: none; color: {MUTED}; padding: 4px 6px; }}
QPushButton#link:hover {{ color: {TEXT}; }}

QLabel#hero {{ font-size: 30px; font-weight: 700; }}
QLabel#big {{ font-size: 24px; font-weight: 700; }}
QLabel#strong {{ font-weight: 700; }}
QLabel#h2 {{ font-size: 15px; font-weight: 700; }}
QSpinBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px; }}
QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; outline: none; }}
QListWidget::item {{ padding: 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {CARD_HOVER}; color: {TEXT}; }}

QPushButton#tab {{
    background: transparent; border: none; border-radius: 0; color: {MUTED};
    padding: 8px 2px; margin-right: 18px; border-bottom: 2px solid transparent;
}}
QPushButton#tab:hover {{ color: {TEXT}; }}
QPushButton#tab:checked {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}

QFrame#card {{ background: {CARD}; border: 1px solid rgba(232, 230, 225, 30); border-radius: 18px; }}
QFrame#card:hover {{ background: {CARD_HOVER}; border-color: #5a5a60; }}
QFrame#card[selected="true"] {{ border: 1px solid {TEXT}; }}

QFrame#details {{ background: {SURFACE}; border-left: 1px solid {BORDER}; }}
QFrame#details QScrollArea, QFrame#details QScrollArea > QWidget > QWidget {{ background: {SURFACE}; }}
QFrame#banner {{ background: rgba(36, 36, 39, 235); border: 1px solid rgba(155, 131, 255, 130); border-radius: 16px; }}
QFrame#errorBox {{ background: #2a1412; border: 1px solid #6b2a24; border-radius: 8px; }}

QLabel#chip {{ border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 700; }}

QProgressBar {{ background: {BG}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}

QTextBrowser {{ background: transparent; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #45454a; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #5a5a60; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid #5a5a60; background: {SURFACE}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QComboBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 10px; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; border: 1px solid {BORDER}; selection-background-color: #45454a; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {CARD_HOVER}; }}
QMessageBox {{ background: {SURFACE}; }}
"""


_CHECK_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3.5 8.5l3 3 6-7" '
              'fill="none" stroke="#0b0b0c" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
_ARROW_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12"><path d="M3 4.5l3 3 3-3" '
              'fill="none" stroke="#a5a39e" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def stylesheet() -> str:
    """The stylesheet plus rules that need small image files (check mark, combo arrow)."""
    from ..config import cache_dir
    folder = cache_dir() / "ui"
    folder.mkdir(parents=True, exist_ok=True)
    check, arrow = folder / "check.svg", folder / "arrow.svg"
    for path, svg in ((check, _CHECK_SVG), (arrow, _ARROW_SVG)):
        if not path.exists() or path.read_text() != svg:
            path.write_text(svg)
    c, a = check.as_posix(), arrow.as_posix()
    return STYLESHEET + f"""
QCheckBox::indicator:checked {{ image: url("{c}"); }}
QComboBox {{ padding-right: 28px; }}
QComboBox::drop-down {{ border: none; width: 26px; subcontrol-origin: padding; subcontrol-position: center right; }}
QComboBox::down-arrow {{ image: url("{a}"); width: 12px; height: 12px; }}
"""


def mark(size: int, dpr: float = 1.0) -> QPixmap:
    """The app mark: a violet planet with a light ring, tilted, on a near-black tile."""
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 100, size / 100)
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(0, 0, 100, 100), 22, 22)
    p.fillPath(tile, QColor("#1a1a1c"))
    p.translate(50, 50)
    p.rotate(-24)
    if size <= 24:                       # a little bigger, so it still reads in the taskbar and tray
        p.scale(1.18, 1.18)
    ring = QRectF(-40, -10, 80, 20)
    light, dark = QColor("#e8e6e1"), QColor("#1a1a1c")
    p.setPen(QPen(light, 6.5))
    p.drawEllipse(ring)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#9b83ff"))
    p.drawEllipse(QPointF(0, 0), 26, 26)
    p.setBrush(Qt.NoBrush)
    for color, width, start, sweep in ((dark, 13.5, 221.4, 97.2), (light, 6.5, 198.2, 143.6)):
        arc = QPainterPath()
        arc.arcMoveTo(ring, start)
        arc.arcTo(ring, start, sweep)
        p.setPen(QPen(color, width, Qt.SolidLine, Qt.FlatCap))
        p.drawPath(arc)
    p.end()
    return px


def icon() -> QIcon:
    out = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        out.addPixmap(mark(size))
    return out


def load_font() -> QFont:
    """Nunito, bundled in assets/fonts. Falls back to the system font if it's missing."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    for f in sorted((root / "assets" / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    font = QFont("Nunito" if "Nunito" in QFontDatabase.families() else "Segoe UI")
    font.setPixelSize(14)
    return font
