"""The moving backgrounds: a cabin in the woods under a different sky for each category."""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QWidget

SCENES = {"starry": "Starry night", "satellites": "Satellites", "aurora": "Aurora", "meteors": "Falling stars", "launches": "Rocket launch"}
FOR_TAB = ["starry", "satellites", "aurora", "meteors", "launches"]

_SKIES = {  # top, middle, horizon
    "starry": ("#12112b", "#27234f", "#6b4568"),
    "satellites": ("#0f1430", "#1f2a58", "#4f5486"),
    "aurora": ("#0c1530", "#15304a", "#2c5a62"),
    "meteors": ("#130f2c", "#2f2357", "#8a5064"),
    "launches": ("#17112e", "#3f2a57", "#c26a55"),
}
FPS = 24
FADE = 0.8


def _c(hex_color: str, alpha: int = 255) -> QColor:
    q = QColor(hex_color)
    q.setAlpha(alpha)
    return q


class Scenery:
    """Draws any scene at any moment. The parts that don't move are painted once per size."""

    def __init__(self, w: int, h: int, dpr: float = 1.0):
        self.w, self.h, self.dpr = max(1, w), max(1, h), dpr
        rnd = random.Random(11)
        self.stars = [(rnd.random(), rnd.random() ** 1.25 * 0.86, rnd.choice((0.7, 0.9, 1.1, 1.6)), rnd.uniform(0.5, 2.2), rnd.uniform(0, 6.3))
                      for _ in range(170)]
        self.clouds = [(rnd.random(), rnd.uniform(0.10, 0.62), rnd.uniform(0.7, 1.35), rnd.uniform(0.004, 0.009)) for _ in range(6)]
        self._still: dict[str, QPixmap] = {}
        self._land: QPixmap | None = None
        self._lights: tuple[int, QImage] | None = None
        self._puff = self._make_puff()

    def _blank(self) -> QPixmap:
        px = QPixmap(int(self.w * self.dpr), int(self.h * self.dpr))
        px.setDevicePixelRatio(self.dpr)
        px.fill(Qt.transparent)
        return px

    @staticmethod
    def _make_puff() -> QPixmap:
        px = QPixmap(240, 90)
        px.fill(Qt.transparent)
        p = QPainter(px)
        p.setPen(Qt.NoPen)
        for x, y, r in ((60, 56, 42), (105, 42, 46), (150, 50, 44), (188, 60, 34)):
            g = QRadialGradient(x, y, r)
            g.setColorAt(0, QColor(214, 200, 232, 34))
            g.setColorAt(1, QColor(214, 200, 232, 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(x, y), r, r)
        p.end()
        return px

    # -- the parts that hold still ---------------------------------------------
    def still(self, scene: str) -> QPixmap:
        if scene not in self._still:
            px = self._blank()
            p = QPainter(px)
            top, mid, low = _SKIES[scene]
            g = QLinearGradient(0, 0, 0, self.h)
            g.setColorAt(0, QColor(top))
            g.setColorAt(0.55, QColor(mid))
            g.setColorAt(0.93, QColor(low))
            p.fillRect(0, 0, self.w, self.h, g)
            p.end()
            self._still[scene] = px
        return self._still[scene]

    def cabin_at(self) -> tuple[float, float, float]:
        """x, ground y and scale."""
        return self.w * 0.80, self.h * 0.945, max(0.75, min(1.25, self.h / 780))

    def _ridge(self, x: float, base: float, size: float, phase: float) -> float:
        f = x / self.w
        return self.h * (base - size * (0.5 * math.sin(f * 5.1 + phase) + 0.32 * math.sin(f * 11.3 + phase * 2) + 0.18 * math.sin(f * 23 + phase)))

    def land(self) -> QPixmap:
        if self._land is None:
            px = self._blank()
            p = QPainter(px)
            p.setRenderHint(QPainter.Antialiasing)
            for base, size, phase, color in ((0.86, 0.030, 0.4, "#2a2450"), (0.905, 0.024, 2.2, "#1e1a3c"), (0.955, 0.014, 4.0, "#141129")):
                hill = QPainterPath(QPointF(0, self.h))
                for i in range(61):
                    x = self.w * i / 60
                    hill.lineTo(x, self._ridge(x, base, size, phase))
                hill.lineTo(self.w, self.h)
                if base == 0.955:
                    self._cabin(p)
                p.fillPath(hill, QColor(color))
                if base == 0.905:
                    rnd = random.Random(5)
                    for _ in range(int(self.w / 26)):
                        x = rnd.random() * self.w
                        self._pine(p, x, self._ridge(x, base, size, phase) + 4, rnd.uniform(16, 34), "#1e1a3c")
            cx, cy, s = self.cabin_at()
            for dx, tall in ((-128, 70), (-98, 96), (84, 104), (118, 78), (150, 92)):
                self._pine(p, cx + dx * s, cy + 14 * s, tall * s, "#110e24")
            p.end()
            self._land = px
        return self._land

    @staticmethod
    def _pine(p: QPainter, x: float, y: float, tall: float, color: str) -> None:
        path = QPainterPath()
        for i in range(3):
            top, half = y - tall * (1 - 0.27 * i), tall * (0.13 + 0.07 * i)
            path.addPolygon(QPolygonF([QPointF(x, top), QPointF(x + half, top + tall * 0.46), QPointF(x - half, top + tall * 0.46), QPointF(x, top)]))
        path.setFillRule(Qt.WindingFill)
        p.fillPath(path, QColor(color))

    def _cabin(self, p: QPainter) -> None:
        x, y, s = self.cabin_at()
        p.save()
        p.translate(x, y)
        p.scale(s, s)
        p.fillRect(QRectF(22, -86, 11, 30), QColor("#0f0c20"))          # chimney
        p.fillRect(QRectF(-44, -46, 88, 56), QColor("#231a30"))         # walls
        p.setPen(QPen(QColor(12, 9, 24, 120), 1))
        for i in range(1, 6):
            p.drawLine(QPointF(-44, -46 + i * 9), QPointF(44, -46 + i * 9))
        roof = QPolygonF([QPointF(-56, -42), QPointF(0, -84), QPointF(56, -42)])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#110d22"))
        p.drawPolygon(roof)
        p.setBrush(QColor("#17112a"))
        p.drawRect(QRectF(12, -30, 18, 40))                              # door
        p.restore()

    # -- a whole frame ----------------------------------------------------------
    def draw(self, p: QPainter, scene: str, t: float) -> None:
        p.drawPixmap(0, 0, self.still(scene))
        p.setRenderHint(QPainter.Antialiasing)
        dim = {"aurora": 0.7, "launches": 0.75}.get(scene, 1.0)
        p.setPen(Qt.NoPen)
        for x, y, r, speed, phase in self.stars:
            glow = 0.62 + 0.38 * math.sin(t * speed + phase)
            p.setBrush(QColor(255, 246, 228, int(215 * glow * dim * (1 - y * 0.55))))
            p.drawEllipse(QPointF(x * self.w, y * self.h), r, r)
        getattr(self, f"_{scene}")(p, t)
        if scene in ("starry", "launches"):
            for x, y, size, speed in self.clouds:
                w = 520 * size
                px = ((x + t * speed) % 1.0) * (self.w + 2 * w) - w
                p.drawPixmap(QRectF(px, y * self.h, w, w * 0.3), self._puff, QRectF(self._puff.rect()))
        p.drawPixmap(0, 0, self.land())
        self._home(p, t)

    def _home(self, p: QPainter, t: float) -> None:
        """The lit window, its glow on the ground and the chimney smoke."""
        x, y, s = self.cabin_at()
        f = 0.90 + 0.06 * math.sin(t * 2.3) + 0.04 * math.sin(t * 5.9 + 1)
        c = QPointF(x - 18 * s, y - 21 * s)
        g = QRadialGradient(c, 120 * s)
        g.setColorAt(0, QColor(255, 186, 96, int(120 * f)))
        g.setColorAt(0.35, QColor(255, 160, 80, int(38 * f)))
        g.setColorAt(1, QColor(255, 160, 80, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(c, 120 * s, 120 * s)
        pane = QRectF(c.x() - 11 * s, c.y() - 10 * s, 22 * s, 20 * s)
        p.fillRect(pane, QColor(255, int(206 * f), int(126 * f)))
        p.setPen(QPen(QColor("#231a30"), 1.8 * s))
        p.drawLine(QPointF(c.x(), pane.top()), QPointF(c.x(), pane.bottom()))
        p.drawLine(QPointF(pane.left(), c.y()), QPointF(pane.right(), c.y()))
        p.setPen(Qt.NoPen)
        for i in range(7):
            age = (t * 0.11 + i / 7) % 1
            q = QPointF(x + (27 + 26 * age * age + 5 * math.sin(age * 7 + i)) * s, y - (88 + 105 * age) * s)
            p.setBrush(QColor(220, 208, 232, int(52 * math.sin(math.pi * min(1, age * 1.08)) + 0.5)))
            r = (4 + 13 * age) * s
            p.drawEllipse(q, r, r)

    def _starry(self, p: QPainter, t: float) -> None:
        c = QPointF(self.w * 0.87, self.h * 0.19)
        breath = 1 + 0.04 * math.sin(t * 0.6)
        g = QRadialGradient(c, 130 * breath)
        g.setColorAt(0, QColor(255, 236, 200, 86))
        g.setColorAt(1, QColor(255, 236, 200, 0))
        p.setBrush(g)
        p.drawEllipse(c, 130 * breath, 130 * breath)
        moon = QPainterPath()
        moon.addEllipse(c, 25, 25)
        bite = QPainterPath()
        bite.addEllipse(QPointF(c.x() - 11, c.y() - 6), 22, 22)
        p.fillPath(moon.subtracted(bite), QColor("#ffeccb"))

    def _satellites(self, p: QPainter, t: float) -> None:
        for i, (period, y0, bow, size) in enumerate(((34, 0.42, 0.30, 1.0), (47, 0.22, 0.12, 0.7), (61, 0.62, 0.42, 0.55))):
            f = (t / period + i * 0.37) % 1
            back = i == 1
            u = 1 - f if back else f
            x = (u * 1.2 - 0.1) * self.w
            y = (y0 - bow * math.sin(math.pi * f)) * self.h
            trail = QLinearGradient(x, y, x + (1 if back else -1) * 150 * size, y)
            trail.setColorAt(0, QColor(150, 208, 255, 100))
            trail.setColorAt(1, QColor(150, 208, 255, 0))
            path = QPainterPath(QPointF(x, y))
            for k in range(1, 9):
                g = f - k * 0.016 * size
                v = 1 - g if back else g
                path.lineTo((v * 1.2 - 0.1) * self.w, (y0 - bow * math.sin(math.pi * g)) * self.h)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(trail, 2 * size))
            p.drawPath(path)
            p.save()
            p.translate(x, y)
            p.rotate(-18 + 8 * math.sin(t * 0.3 + i))
            p.scale(size, size)
            p.setPen(Qt.NoPen)
            p.fillRect(QRectF(-24, -5.5, 16, 11), QColor("#5f86d8"))
            p.fillRect(QRectF(8, -5.5, 16, 11), QColor("#5f86d8"))
            p.setPen(QPen(QColor("#a9c4f5"), 1))
            for gx in (-16, 16):
                p.drawLine(QPointF(gx, -5.5), QPointF(gx, 5.5))
            p.drawLine(QPointF(-8, 0), QPointF(8, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f4e6d0"))
            p.drawRoundedRect(QRectF(-6, -7, 12, 14), 3, 3)
            glint = max(0.0, math.sin(t * 0.8 + i * 2)) ** 12
            if glint > 0.02:
                g = QRadialGradient(QPointF(0, 0), 26)
                g.setColorAt(0, QColor(255, 255, 255, int(230 * glint)))
                g.setColorAt(1, QColor(255, 255, 255, 0))
                p.setBrush(g)
                p.drawEllipse(QPointF(0, 0), 26, 26)
            p.restore()

    def _aurora(self, p: QPainter, t: float) -> None:
        # Painted small and stretched, which is both quick and what makes it soft.
        tick = int(t * 10)  # ten new pictures a second is plenty for something this slow
        if self._lights is None or self._lights[0] != tick:
            self._lights = (tick, self._curtains(t))
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, self.w, self.h), self._lights[1])

    @staticmethod
    def _curtains(t: float) -> QImage:
        w, h = 120, 60
        img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        q = QPainter(img)
        q.setCompositionMode(QPainter.CompositionMode_Plus)
        for k, (base, tall, col, speed) in enumerate(((0.60, 0.46, (72, 232, 158), 0.16), (0.48, 0.36, (92, 200, 214), -0.11), (0.70, 0.52, (176, 112, 226), 0.08))):
            for x in range(w):
                f = x / w
                foot = h * (base + 0.09 * math.sin(f * 6.3 + t * speed + k * 2) + 0.045 * math.sin(f * 15 - t * speed * 1.7 + k))
                shine = 0.50 + 0.28 * math.sin(f * 19 + t * speed * 3 + k) + 0.22 * math.sin(f * 43 - t * speed * 4)
                if shine <= 0.03:
                    continue
                top = foot - h * tall * (0.72 + 0.28 * math.sin(f * 9 + t * 0.2 + k))
                g = QLinearGradient(0, top, 0, foot + 2)
                g.setColorAt(0, QColor(*col, 0))
                g.setColorAt(0.75, QColor(*col, int(112 * shine)))
                g.setColorAt(1, QColor(*col, 0))
                q.fillRect(QRectF(x, top, 1, foot + 2 - top), g)
        q.end()
        return img

    def _meteors(self, p: QPainter, t: float) -> None:
        for slot in range(5):
            every = 3.1 + slot * 0.83
            n, age = divmod(t + slot * 1.7, every)
            rnd = random.Random(int(n) * 31 + slot)
            life = rnd.uniform(0.8, 1.5)
            if age > life:
                continue
            f = age / life
            x0, y0 = rnd.uniform(0.15, 1.15) * self.w, rnd.uniform(-0.05, 0.42) * self.h
            ang = math.radians(rnd.uniform(142, 154))
            far = rnd.uniform(0.34, 0.62) * self.w
            x, y = x0 + math.cos(ang) * far * f, y0 + math.sin(ang) * far * f
            tail = min(far * f, rnd.uniform(110, 210))
            tx, ty = x - math.cos(ang) * tail, y - math.sin(ang) * tail
            a = math.sin(math.pi * min(1, f * 1.02)) ** 0.6 if 0 < f < 0.98 else 0
            g = QLinearGradient(x, y, tx, ty)
            g.setColorAt(0, QColor(255, 244, 214, int(245 * a)))
            g.setColorAt(0.3, QColor(255, 206, 140, int(120 * a)))
            g.setColorAt(1, QColor(255, 180, 130, 0))
            p.setPen(QPen(g, rnd.uniform(1.8, 3.2), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, y), QPointF(tx, ty))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 250, 235, int(255 * a)))
            p.drawEllipse(QPointF(x, y), 2.4, 2.4)

    def _launches(self, p: QPainter, t: float) -> None:
        cycle = 22.0
        f = (t % cycle) / 15.0
        x0, y0 = self.w * 0.30, self.h * 0.88
        if f > 1.4:
            return
        fade = 1.0 if f < 1 else max(0.0, 1 - (f - 1) / 0.4)

        def at(u):
            return QPointF(x0 + self.w * 0.34 * u ** 2.1, y0 - self.h * 1.0 * u ** 1.35)

        near = max(0.0, 1 - f * 1.8)
        g = QRadialGradient(QPointF(x0, y0), self.w * 0.24)
        g.setColorAt(0, QColor(255, 170, 90, int(150 * near)))
        g.setColorAt(1, QColor(255, 140, 80, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(x0, y0), self.w * 0.24, self.h * 0.22)
        u = min(f, 1.0)
        for i in range(46):  # the smoke it leaves behind
            v = u * i / 45
            old = u - v
            q = at(v)
            drift = 9 * math.sin(i * 1.9) * old * 3
            r = 3 + 22 * old
            hot = max(0.0, 1 - old * 9)
            p.setBrush(QColor(255, int(196 + 30 * (1 - hot)), int(150 + 72 * (1 - hot)), int((74 * (1 - old * 0.75) + 90 * hot) * fade)))
            p.drawEllipse(QPointF(q.x() + drift, q.y()), r, r * 0.9)
        if f < 1.02:
            a, b = at(u), at(max(0, u - 0.01))
            ang = math.degrees(math.atan2(a.y() - b.y(), a.x() - b.x())) + 90 if u > 0.01 else 0
            p.save()
            p.translate(a)
            p.rotate(ang)
            flick = 1 + 0.18 * math.sin(t * 41)
            p.setBrush(QColor(255, 214, 130, 235))
            p.drawPolygon(QPolygonF([QPointF(-4, 12), QPointF(4, 12), QPointF(0, 12 + 24 * flick)]))
            body = QPainterPath(QPointF(0, -20))
            body.quadTo(6.5, -11, 5.5, 2)
            body.lineTo(5.5, 13)
            body.lineTo(-5.5, 13)
            body.lineTo(-5.5, 2)
            body.quadTo(-6.5, -11, 0, -20)
            p.fillPath(body, QColor("#fbf1e4"))
            p.setBrush(QColor("#ff8f6b"))
            p.drawPolygon(QPolygonF([QPointF(-5.5, 5), QPointF(-11, 15), QPointF(-5.5, 13)]))
            p.drawPolygon(QPolygonF([QPointF(5.5, 5), QPointF(11, 15), QPointF(5.5, 13)]))
            p.setBrush(QColor("#5f86d8"))
            p.drawEllipse(QPointF(0, -5), 2.4, 2.4)
            p.restore()


class Backdrop(QWidget):
    """Fills the window with a scene. Stops drawing whenever nobody can see it."""

    def __init__(self):
        super().__init__(objectName="backdrop")
        self.scene, self._old, self._since = "starry", None, 0.0
        self.moving = True
        self._scenery: Scenery | None = None
        self._t0 = time.monotonic()
        self._held = 8.0  # the moment shown when motion is off
        self._timer = QTimer(self, interval=1000 // FPS, timeout=self._step)

    def set_scene(self, scene: str, moving: bool) -> None:
        if scene != self.scene:
            self._old, self._since = self.scene if moving and self.isVisible() else None, time.monotonic()
            self.scene = scene
        self.moving = moving
        self._run()
        self.update()

    def _run(self) -> None:
        on = self.moving and self.isVisible() and not self.window().isMinimized()
        self._timer.start() if on and not self._timer.isActive() else None if on else self._timer.stop()

    def _step(self) -> None:
        if self.window().isMinimized():
            return
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._run()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()

    def paintEvent(self, _):
        w, h, dpr = self.width(), self.height(), self.devicePixelRatioF()
        s = self._scenery
        if s is None or (s.w, s.h, s.dpr) != (w, h, dpr):
            s = self._scenery = Scenery(w, h, dpr)
        t = time.monotonic() - self._t0 + 8 if self.moving else self._held
        p = QPainter(self)
        fade = (time.monotonic() - self._since) / FADE
        if self._old and fade < 1:
            s.draw(p, self._old, t)
            p.setOpacity(fade)
        else:
            self._old = None
        s.draw(p, self.scene, t)
        p.setOpacity(1)
        p.fillRect(self.rect(), QColor(18, 15, 40, 46))  # keeps the words easy to read
