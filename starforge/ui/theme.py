"""Colors, stylesheet and the StarForge mark."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

BG = "#17142f"
SURFACE = "#1f1b3a"
CARD = "rgba(40, 34, 72, 205)"
CARD_HOVER = "rgba(58, 48, 94, 225)"
BORDER = "#463c6b"
TEXT = "#fdf3e6"
MUTED = "#cfc1d6"
FAINT = "#a294b4"
ACCENT = "#ffc978"
ACCENT_HOVER = "#ffdba3"
GOOD = "#5fe3a6"
WARN = "#ffc65c"
BAD = "#ff7d8b"
KIND = {"satellite": "#86ccff", "aurora": "#5fe3a6", "meteor": "#ffc65c", "launch": "#ff8f6b"}
SKY = {"clear": GOOD, "partly": WARN, "cloudy": "#c0b3cf", "unknown": "#c0b3cf"}

STYLESHEET = f"""
* {{ color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#body, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 6px; }}

QFrame#header {{ background: rgba(23, 20, 47, 150); border-bottom: 1px solid rgba(255, 226, 190, 26); }}
QLabel#title {{ font-size: 18px; font-weight: 700; letter-spacing: 0.3px; }}
QLabel#muted, QLabel.muted {{ color: {MUTED}; }}
QLabel#faint {{ color: {FAINT}; }}
QLabel#section {{ color: {MUTED}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}

QLineEdit {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 7px 10px; selection-background-color: {ACCENT};
}}
QLineEdit:focus {{ border-color: {ACCENT}; }}

QPushButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px;
    padding: 8px 16px; font-weight: 600;
}}
QPushButton:hover {{ background: {CARD_HOVER}; border-color: #3d4884; }}
QPushButton:pressed {{ background: {SURFACE}; }}
QPushButton:disabled {{ color: {FAINT}; border-color: {BORDER}; background: {SURFACE}; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: #241803; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: #5c4a26; border-color: #5c4a26; color: #b9a67d; }}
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

QFrame#card {{ background: {CARD}; border: 1px solid rgba(255, 226, 190, 30); border-radius: 18px; }}
QFrame#card:hover {{ background: {CARD_HOVER}; border-color: #3d4884; }}
QFrame#card[selected="true"] {{ border: 1px solid {ACCENT}; }}

QFrame#details {{ background: {SURFACE}; border-left: 1px solid {BORDER}; }}
QFrame#details QScrollArea, QFrame#details QScrollArea > QWidget > QWidget {{ background: {SURFACE}; }}
QFrame#banner {{ background: rgba(82, 58, 88, 225); border: 1px solid rgba(255, 201, 120, 90); border-radius: 16px; }}
QFrame#errorBox {{ background: #2d1830; border: 1px solid #5f2f4d; border-radius: 8px; }}

QLabel#chip {{ border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 700; }}

QProgressBar {{ background: {BG}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}

QTextBrowser {{ background: transparent; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #5a4d80; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #7566a0; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid #4a5594; background: {SURFACE}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QComboBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 10px; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; border: 1px solid {BORDER}; selection-background-color: {ACCENT}; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {CARD_HOVER}; }}
QMessageBox {{ background: {SURFACE}; }}
"""


_CHECK_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3.5 8.5l3 3 6-7" '
              'fill="none" stroke="#241803" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
_ARROW_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12"><path d="M3 4.5l3 3 3-3" '
              'fill="none" stroke="#99a2cd" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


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
    """A four-point star struck on an anvil-dark tile, with a spark trail."""
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    s = float(size)
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(s * 0.02, s * 0.02, s * 0.96, s * 0.96), s * 0.24, s * 0.24)
    g = QLinearGradient(0, 0, 0, s)
    g.setColorAt(0, QColor("#141a42"))
    g.setColorAt(0.6, QColor("#33307a"))
    g.setColorAt(1, QColor("#d9694a"))
    p.fillPath(tile, g)
    p.setClipPath(tile)

    hill = QPainterPath(QPointF(0, s))
    hill.lineTo(0, s * 0.83)
    hill.quadTo(s * 0.5, s * 0.70, s, s * 0.83)
    hill.lineTo(s, s)
    p.fillPath(hill, QColor("#0c1022"))

    c, r, w = QPointF(s * 0.5, s * 0.43), s * 0.32, s * 0.075
    star = QPainterPath()
    for i in range(8):
        a = math.radians(45 * i - 90)
        rad = r if i % 2 == 0 else w * 1.25
        q = QPointF(c.x() + rad * math.cos(a), c.y() + rad * math.sin(a))
        star.moveTo(q) if i == 0 else star.lineTo(q)
    star.closeSubpath()
    p.setPen(QPen(QColor("#ffe9bd"), max(0.6, s * 0.02), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.fillPath(star, QColor("#ffd37a"))
    p.drawPath(star)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffffff"))
    for x, y, d in ((0.20, 0.24, 0.022), (0.80, 0.22, 0.028), (0.78, 0.60, 0.02), (0.22, 0.58, 0.026)):
        p.drawEllipse(QPointF(s * x, s * y), s * d, s * d)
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
