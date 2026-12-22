"""Painted widgets: tonight's sky strip, the pass dome and the Kp chart."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..astro import Observer
from ..places import clock, day, place_time
from . import theme


def _mix(a: QColor, b: QColor, f: float) -> QColor:
    f = max(0.0, min(1.0, f))
    return QColor(*(round(x + (y - x) * f) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


_SKY = [(-18, QColor("#0a0e24")), (-12, QColor("#151b47")), (-6, QColor("#3a3a86")), (-1, QColor("#c4685f")), (3, QColor("#e8a56a"))]


def sky_color(sun_alt: float) -> QColor:
    if sun_alt <= _SKY[0][0]:
        return _SKY[0][1]
    for (a, ca), (b, cb) in zip(_SKY, _SKY[1:]):
        if sun_alt <= b:
            return _mix(ca, cb, (sun_alt - a) / (b - a))
    return _SKY[-1][1]


class Cached(QWidget):
    """A chart painted once and reused, because the moving background repaints everything on top of it."""

    def __init__(self):
        super().__init__()
        self._pic: QPixmap | None = None

    def redraw(self) -> None:
        self._pic = None
        self.update()

    def resizeEvent(self, e):
        self._pic = None
        super().resizeEvent(e)

    def paintEvent(self, _):
        dpr = self.devicePixelRatioF()
        if self._pic is None or self._pic.devicePixelRatio() != dpr:
            self._pic = QPixmap(self.size() * dpr)
            self._pic.setDevicePixelRatio(dpr)
            self._pic.fill(Qt.transparent)
            p = QPainter(self._pic)
            p.setRenderHint(QPainter.Antialiasing)
            self.paint(p)
            p.end()
        QPainter(self).drawPixmap(0, 0, self._pic)


class NightStrip(Cached):
    """The whole night in one picture: twilight colors, cloud cover, the Moon's path and what's on."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(230)
        self.sky = None
        self.tz, self.h24 = "", False
        rnd = random.Random(7)
        self._stars = [(rnd.random(), rnd.random() ** 1.3, rnd.choice((0.7, 0.9, 1.3)), rnd.randint(90, 230)) for _ in range(150)]

    def show_sky(self, sky, tz: str, h24: bool) -> None:
        self.sky, self.tz, self.h24 = sky, tz, h24
        self.redraw()

    def paint(self, p: QPainter) -> None:
        area = QRectF(0, 0, self.width(), self.height() - 24)
        clip = QPainterPath()
        clip.addRoundedRect(area, 14, 14)
        if not self.sky or not self.sky.night:
            p.fillPath(clip, QColor(theme.SURFACE))
            return
        sky, n = self.sky, self.sky.night
        t0, t1 = n.sunset - 2400, n.sunrise + 2400
        w, h = area.width(), area.height()

        def x(t): return (t - t0) / (t1 - t0) * w

        obs: Observer = sky.obs
        p.save()
        p.setClipPath(clip)
        g = QLinearGradient(0, 0, w, 0)
        alts = []
        for i in range(41):
            f = i / 40
            alts.append(obs.sun_alt(t0 + (t1 - t0) * f))
            g.setColorAt(f, sky_color(alts[-1]))
        p.fillRect(area, g)
        ground = QLinearGradient(0, 0, 0, h)
        ground.setColorAt(0, QColor(6, 9, 26, 90))
        ground.setColorAt(1, QColor(6, 9, 26, 0))
        p.fillRect(area, ground)

        p.setPen(Qt.NoPen)
        for sx, sy, r, a in self._stars:
            dark = max(0.0, min(1.0, (-alts[int(sx * 40)] - 7) / 8))
            p.setBrush(QColor(255, 255, 255, int(a * dark)))
            p.drawEllipse(QPointF(sx * w, sy * (h - 60)), r, r)

        # The Moon's height through the night
        base, top = h - 46, 20
        path, on = QPainterPath(), False
        best = None
        for i in range(121):
            t = t0 + (t1 - t0) * i / 120
            alt = obs.moon_alt(t)
            if alt > 0:
                q = QPointF(x(t), base - (base - top) * min(alt, 90) / 90)
                path.lineTo(q) if on else path.moveTo(q)
                on = True
                if best is None or alt > best[0]:
                    best = (alt, q)
            else:
                on = False
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 244, 214, 110), 1.4, Qt.DashLine))
        p.drawPath(path)

        # Clouds hang from the top: the lower they reach, the more cover
        if sky.clouds:
            pts = [(x(t0 + (t1 - t0) * i / 96), sky.clouds.at(t0 + (t1 - t0) * i / 96)) for i in range(97)]
            shape, last = QPainterPath(), None
            for px, c in pts:
                if c is None:
                    continue
                y = c / 100 * (h - 46)
                if last is None:
                    shape.moveTo(px, -2)
                shape.lineTo(px, y)
                last = px
            if last is not None:
                shape.lineTo(last, -2)
                fill = QLinearGradient(0, 0, 0, h - 40)
                fill.setColorAt(0, QColor(176, 184, 214, 165))
                fill.setColorAt(1, QColor(150, 160, 200, 105))
                p.fillPath(shape, fill)

        if best:
            self._moon(p, best[1], 9, sky.moon[0], sky.moon[1], obs.lat)

        # Events along the bottom
        lane = QRectF(0, h - 36, w, 36)
        p.fillRect(lane, QColor(8, 11, 28, 190))
        for e in sky.events:
            if e.end < t0 or e.start > t1:
                continue
            col = QColor(theme.KIND[e.kind])
            a, b = max(4.0, x(e.start)), min(w - 4, x(e.end))
            if b - a > 14:
                soft = QColor(col)
                soft.setAlpha(70 if e.sky == "cloudy" else 130)
                p.setPen(Qt.NoPen)
                p.setBrush(soft)
                y = h - 14 if e.kind == "meteor" else h - 26
                p.drawRoundedRect(QRectF(a, y, b - a, 8), 4, 4)
            else:
                m = min(max((a + b) / 2, 8), w - 8)
                p.setPen(QPen(QColor(8, 11, 28), 2))
                p.setBrush(col if e.sky != "cloudy" else QColor(theme.BG))
                if e.sky == "cloudy":
                    p.setPen(QPen(col, 1.8))
                p.drawEllipse(QPointF(m, h - 22), 6, 6)

        if t0 < sky.now < t1:
            p.setPen(QPen(QColor(theme.ACCENT), 2))
            p.drawLine(QPointF(x(sky.now), 0), QPointF(x(sky.now), h))
        p.restore()

        # Hours
        f = QFont(self.font())
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        step = 2 if (t1 - t0) / 3600 * 62 < w * 2 else 3
        t = math.ceil(t0 / 3600) * 3600
        while t < t1:
            local = place_time(t, self.tz)
            if local.hour % step == 0 and local.minute < 1 and 26 < x(t) < w - 26:
                text = clock(t, self.tz, self.h24).replace(":00 ", " ")
                p.drawText(QRectF(x(t) - 40, self.height() - 20, 80, 18), Qt.AlignCenter, text)
            t += 3600

    @staticmethod
    def _moon(p: QPainter, c: QPointF, r: float, phase: float, lit: float, lat: float) -> None:
        glow = QRadialGradient(c, r * 3)
        glow.setColorAt(0, QColor(255, 244, 214, int(110 * lit)))
        glow.setColorAt(1, QColor(255, 244, 214, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, r * 3, r * 3)
        p.setBrush(QColor("#3b4170"))
        p.drawEllipse(c, r, r)
        right = (phase < 180) == (lat >= 0)  # which side is lit
        box = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
        half = QPainterPath(QPointF(c.x(), c.y() - r))
        half.arcTo(box, 90, -180 if right else 180)
        squash = abs(1 - 2 * lit) * r
        oval = QPainterPath()
        oval.addEllipse(c, squash, r)
        p.setBrush(QColor("#fff4d6"))
        p.drawPath(half.united(oval) if lit > 0.5 else half.subtracted(oval))


class SkyDome(Cached):
    """The path of a pass as you'd see it looking straight up: north at the top, east on the left."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 320)
        self.item, self.tz, self.h24 = None, "", False

    def show_pass(self, item, tz: str, h24: bool) -> None:
        self.item, self.tz, self.h24 = item, tz, h24
        self.redraw()

    def paint(self, p: QPainter) -> None:
        c = QPointF(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 26
        g = QRadialGradient(c, r)
        g.setColorAt(0, QColor("#0a0e24"))
        g.setColorAt(0.75, QColor("#161c48"))
        g.setColorAt(1, QColor("#33357c"))
        p.setPen(QPen(QColor(theme.BORDER), 1.5))
        p.setBrush(g)
        p.drawEllipse(c, r, r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 34), 1, Qt.DashLine))
        for alt in (30, 60):
            p.drawEllipse(c, r * (90 - alt) / 90, r * (90 - alt) / 90)
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        for name, dx, dy in (("N", 0, -1), ("E", -1, 0), ("S", 0, 1), ("W", 1, 0)):
            p.drawText(QRectF(c.x() + dx * (r + 14) - 12, c.y() + dy * (r + 14) - 10, 24, 20), Qt.AlignCenter, name)
        if not self.item:
            return

        def at(alt, az):
            d = r * (90 - alt) / 90
            return QPointF(c.x() - d * math.sin(math.radians(az)), c.y() - d * math.cos(math.radians(az)))

        pts = [at(alt, az) for _, alt, az in self.item.track]
        path = QPainterPath(pts[0])
        for q in pts[1:]:
            path.lineTo(q)
        col = QColor(theme.KIND["satellite"])
        soft = QColor(col)
        soft.setAlpha(60)
        p.setPen(QPen(soft, 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(col, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        # arrow head at the end
        a, b = pts[-3], pts[-1]
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        head = QPainterPath(QPointF(b.x() + 9 * math.cos(ang), b.y() + 9 * math.sin(ang)))
        for d in (2.5, -2.5):
            head.lineTo(b.x() + 8 * math.cos(ang + d), b.y() + 8 * math.sin(ang + d))
        head.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPath(head)
        f.setPixelSize(12)
        f.setBold(False)
        p.setFont(f)
        peak = at(self.item.max_alt, self.item.peak_az)
        for q, t in ((pts[0], self.item.start), (peak, self.item.peak)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.TEXT))
            p.drawEllipse(q, 3.5, 3.5)
            p.setPen(QColor(theme.TEXT))
            left = q.x() > c.x()
            box = QRectF(q.x() - 98 if left else q.x() + 10, q.y() - 20, 88, 18)
            p.drawText(box, (Qt.AlignRight if left else Qt.AlignLeft) | Qt.AlignVCenter, clock(t, self.tz, self.h24))


class KpChart(Cached):
    """Kp bars, past and forecast, with the level this place needs."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(250)
        self.sky, self.tz = None, ""

    def show_sky(self, sky, tz: str) -> None:
        self.sky, self.tz = sky, tz
        self.redraw()

    def paint(self, p: QPainter) -> None:
        if not self.sky or not self.sky.kp:
            return
        now = self.sky.now
        slots = [s for s in self.sky.kp if now - 86400 <= s.start]
        left, bottom, top = 30, self.height() - 26, 16
        w = self.width() - left
        bw = w / (round((slots[-1].start - slots[0].start) / 10800) + 1) if slots else w

        def y(kp): return bottom - (bottom - top) * min(kp, 9) / 9

        f = QFont(self.font())
        f.setPixelSize(12)
        p.setFont(f)
        for k in (0, 3, 6, 9):
            p.setPen(QPen(QColor(255, 226, 190, 40), 1))
            p.drawLine(QPointF(left, y(k)), QPointF(self.width(), y(k)))
            p.setPen(QColor(theme.FAINT))
            p.drawText(QRectF(0, y(k) - 9, 22, 18), Qt.AlignRight | Qt.AlignVCenter, str(k))
        last_day = None
        for s in slots:  # placed by time, since the forecast can have gaps
            i = round((s.start - slots[0].start) / 10800)
            col = QColor(theme.KIND["aurora"] if s.kp < 5 else "#ffc65c" if s.kp < 7 else theme.BAD)
            if s.start + 10800 <= now:
                col.setAlpha(95)
            bx = left + i * bw
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(bx + 1.5, y(s.kp), max(2, bw - 3), max(2, bottom - y(s.kp))), 3, 3)
            d = day(s.start, self.tz, now)
            if d != last_day and (last_day is not None or bw * 8 > 60):
                if place_time(s.start, self.tz).hour < 6 and self.width() - bx > 80:
                    p.setPen(QColor(theme.MUTED))
                    p.drawText(QRectF(bx, bottom + 6, 110, 18), Qt.AlignLeft, d)
            last_day = d
        need = self.sky.kp_needed
        if need <= 9:
            p.setPen(QPen(QColor(theme.TEXT), 1.4, Qt.DashLine))
            p.drawLine(QPointF(left, y(need)), QPointF(self.width(), y(need)))
            p.drawText(QRectF(left + 6, y(need) - 20, 300, 18), Qt.AlignLeft, f"What you need: about Kp {max(1, round(need))}")
