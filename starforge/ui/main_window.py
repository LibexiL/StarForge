"""The window: Tonight, Satellites, Aurora, Meteors, Launches."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMenu,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

from .. import aurora, updater
from ..astro import compass
from ..config import Settings
from ..engine import Engine
from ..places import clock, countdown, day
from ..planner import headline, sky_state
from ..system import is_frozen, set_start_with_windows
from ..workers import Worker, start
from . import theme
from . import scenes
from .charts import KpChart, NightStrip, SkyDome
from .settings_dialog import PlacePicker, SettingsDialog

SKY_WORDS = {"clear": "Clear", "partly": "Some cloud", "cloudy": "Cloudy", "unknown": "No forecast yet"}


def label(text="", name="", wrap=False) -> QLabel:
    lb = QLabel(text, objectName=name, wordWrap=wrap)
    lb.setTextFormat(Qt.PlainText)
    return lb


def chip(text: str, color: str) -> QLabel:
    lb = label(text, "chip")
    lb.setStyleSheet(f"color: {color}; background: #26{color[1:]};")
    lb.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Maximum)
    return lb


def clear_layout(lay) -> None:
    while lay.count():
        it = lay.takeAt(0)
        if w := it.widget():
            w.hide()
            w.deleteLater()


class Row(QFrame):
    """One thing in a list: a time, a title with a detail line, and a chip."""

    def __init__(self, when: str, sub: str, title: str, detail: str, color: str, chips=(), on_click=None):
        super().__init__(objectName="card")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(16)
        dot = QFrame()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(f"background: {color}; border-radius: 5px;")
        lay.addWidget(dot)
        times = QVBoxLayout()
        times.setSpacing(1)
        times.addWidget(label(when, "strong"))
        times.addWidget(label(sub, "muted"))
        holder = QWidget()
        holder.setFixedWidth(112)
        times.setContentsMargins(0, 0, 0, 0)
        holder.setLayout(times)
        holder.setStyleSheet("background: transparent;")
        lay.addWidget(holder)
        text = QVBoxLayout()
        text.setSpacing(1)
        text.addWidget(label(title, "strong", True))
        text.addWidget(label(detail, "muted", True))
        lay.addLayout(text, 1)
        for c in chips:
            lay.addWidget(c)
        self.on_click = on_click
        if on_click:
            self.setCursor(Qt.PointingHandCursor)
            self.setFocusPolicy(Qt.StrongFocus)
            self.setAccessibleName(f"{title}, {when}")

    def mousePressEvent(self, e):
        if self.on_click and e.button() == Qt.LeftButton:
            self.on_click()

    def keyPressEvent(self, e):
        if self.on_click and e.key() in (Qt.Key_Return, Qt.Key_Space):
            self.on_click()
        else:
            super().keyPressEvent(e)

    def select(self, on: bool) -> None:
        self.setProperty("selected", on)
        self.style().unpolish(self)
        self.style().polish(self)


class Page(QScrollArea):
    def __init__(self):
        super().__init__(widgetResizable=True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(objectName="body")
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(26, 20, 26, 24)
        self.lay.setSpacing(10)
        self.setWidget(body)


class MainWindow(QMainWindow):
    TABS = ["Tonight", "Satellites", "Aurora", "Meteors", "Launches"]

    def __init__(self, engine: Engine):
        super().__init__()
        self.engine, self.s = engine, engine.settings
        self.setWindowTitle("StarForge")
        self.resize(1080, 780)
        self.setMinimumSize(900, 580)
        self.update_info: updater.Update | None = None
        self.update_file = None
        self._update_job = None
        self._quitting = False
        self._pick = 0
        self._shown = None

        body = self.backdrop = scenes.Backdrop()
        self.setCentralWidget(body)
        root = QVBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._header())
        root.addWidget(self._banner())
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.setup = self._setup_page()
        self.pages = [self._tonight(), self._satellites(), self._aurora(), self._meteors(), self._launches()]
        self.stack.addWidget(self.setup)
        for p in self.pages:
            self.stack.addWidget(p)
        foot = QHBoxLayout()
        foot.setContentsMargins(26, 6, 26, 8)
        self.status = label("", "faint", True)
        foot.addWidget(self.status, 1)
        root.addLayout(foot)

        self.tray = self._tray() if QSystemTrayIcon.isSystemTrayAvailable() else None
        engine.changed.connect(self.show_all)
        engine.busy_changed.connect(lambda _: self._show_status())
        engine.alert.connect(lambda a: self.show_notification(a.title, a.body))
        self._minute = QTimer(self, interval=30_000, timeout=self._each_minute)
        self._minute.start()
        self._updates = QTimer(self, interval=6 * 3600 * 1000, timeout=self.check_updates)
        self._updates.start()
        self.go(0)
        self.show_all()

    # -- frame ---------------------------------------------------------------
    def _header(self) -> QWidget:
        head = QFrame(objectName="header")
        lay = QHBoxLayout(head)
        lay.setContentsMargins(26, 12, 20, 0)
        logo = QLabel()
        logo.setPixmap(theme.mark(30, 2))
        lay.addWidget(logo)
        lay.addWidget(label("StarForge", "title"))
        lay.addSpacing(26)
        self.tabs = QButtonGroup(self)
        for i, name in enumerate(self.TABS):
            b = QPushButton(name, objectName="tab", checkable=True)
            self.tabs.addButton(b, i)
            lay.addWidget(b)
        self.tabs.idClicked.connect(self.go)
        lay.addStretch()
        self.place = QPushButton("", objectName="link")
        self.place.clicked.connect(self.open_settings)
        self.gear = QPushButton("Settings", objectName="link")
        self.gear.clicked.connect(self.open_settings)
        self.look = QPushButton("Background", objectName="link")
        self.look.clicked.connect(self._scene_menu)
        lay.addWidget(self.look)
        lay.addWidget(self.place)
        lay.addWidget(self.gear)
        return head

    def _banner(self) -> QWidget:
        self.banner_wrap = QWidget(objectName="body")
        outer = QVBoxLayout(self.banner_wrap)
        outer.setContentsMargins(26, 12, 26, 0)
        box = QFrame(objectName="banner")
        outer.addWidget(box)
        lay = QHBoxLayout(box)
        lay.setContentsMargins(14, 9, 10, 9)
        self.banner_text = label("", "strong", True)
        self.banner_bar = QProgressBar(textVisible=False, maximum=1000)
        self.banner_bar.setFixedWidth(160)
        self.banner_notes = QPushButton("What's new", objectName="link")
        self.banner_notes.clicked.connect(lambda: self.update_info and QDesktopServices.openUrl(QUrl(self.update_info.page)))
        self.banner_go = QPushButton("Restart to update", objectName="primary")
        self.banner_go.clicked.connect(self._banner_clicked)
        lay.addWidget(self.banner_text, 1)
        for w in (self.banner_bar, self.banner_notes, self.banner_go):
            lay.addWidget(w)
        self.banner_wrap.hide()
        return self.banner_wrap

    def _setup_page(self) -> QWidget:
        page = QWidget(objectName="body")
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignCenter)
        box = QWidget()
        box.setFixedWidth(460)
        v = QVBoxLayout(box)
        v.setSpacing(12)
        v.addWidget(label("Where do you watch the sky?", "big"))
        v.addWidget(label("StarForge works out passes, darkness and cloud for this spot. It's only sent to the weather service, to get your cloud forecast.", "muted", True))
        self.setup_pick = PlacePicker()
        v.addWidget(self.setup_pick)
        go = QPushButton("Use this place", objectName="primary")
        go.clicked.connect(self._setup_done)
        v.addWidget(go)
        lay.addWidget(box)
        return page

    def _setup_done(self) -> None:
        c = self.setup_pick.choice
        if not c:
            self.setup_pick._say("Search for a town first, then pick it from the list.")
            return
        self.s.place, self.s.lat, self.s.lon, self.s.tz = c["name"], c["lat"], c["lon"], c["tz"]
        self.s.save()
        self.engine.place_changed()
        self.go(0)

    def go(self, i: int) -> None:
        self.tab = i
        self.tabs.button(i).setChecked(True)
        ready = self.s.has_place
        for b in self.tabs.buttons():
            b.setEnabled(ready)
        self.stack.setCurrentWidget(self.pages[i] if ready else self.setup)
        self._show_scene()

    def _show_scene(self) -> None:
        pick = self.s.scene if self.s.scene in scenes.SCENES else scenes.FOR_TAB[self.tab]
        self.backdrop.set_scene(pick, self.s.motion)

    def _scene_menu(self) -> None:
        m = QMenu(self)
        for key, name in {"match": "Match the category", **scenes.SCENES}.items():
            a = m.addAction(name, lambda key=key: self._set_look(scene=key))
            a.setCheckable(True)
            a.setChecked(self.s.scene == key)
            if key == "match":
                m.addSeparator()
        m.addSeparator()
        a = m.addAction("Moving", lambda: self._set_look(motion=not self.s.motion))
        a.setCheckable(True)
        a.setChecked(self.s.motion)
        m.exec(self.look.mapToGlobal(self.look.rect().bottomLeft()))

    def _set_look(self, **kw) -> None:
        for k, v in kw.items():
            setattr(self.s, k, v)
        self.s.save()
        self._show_scene()

    # -- pages ----------------------------------------------------------------
    def _tonight(self) -> QWidget:
        p = Page()
        self.hero, self.hero_sub = label("", "hero"), label("", "muted")
        self.strip = NightStrip()
        self.facts = label("", "muted", True)
        self.night_list = QVBoxLayout()
        self.night_list.setSpacing(8)
        self.soon_head = label("Coming up", "h2")
        self.soon_list = QVBoxLayout()
        self.soon_list.setSpacing(8)
        p.lay.addWidget(self.hero)
        p.lay.addWidget(self.hero_sub)
        p.lay.addSpacing(4)
        p.lay.addWidget(self.strip)
        p.lay.addWidget(self.facts)
        p.lay.addSpacing(8)
        p.lay.addLayout(self.night_list)
        p.lay.addSpacing(8)
        p.lay.addWidget(self.soon_head)
        p.lay.addLayout(self.soon_list)
        p.lay.addStretch()
        return p

    def _satellites(self) -> QWidget:
        page = QWidget(objectName="body")
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 26, 0)
        lay.setSpacing(6)
        left = Page()
        left.lay.addWidget(label("Passes you can see this week", "big"))
        self.sat_note = label("", "muted", True)
        left.lay.addWidget(self.sat_note)
        self.sat_list = QVBoxLayout()
        self.sat_list.setSpacing(8)
        left.lay.addLayout(self.sat_list)
        left.lay.addStretch()
        lay.addWidget(left, 1)
        side = QVBoxLayout()
        side.setContentsMargins(0, 24, 0, 24)
        self.dome = SkyDome()
        self.dome.setFixedSize(330, 340)
        self.dome_title, self.dome_text = label("", "h2"), label("", "muted", True)
        self.dome_text.setFixedWidth(330)
        side.addWidget(self.dome_title)
        side.addWidget(self.dome)
        side.addWidget(self.dome_text)
        side.addStretch()
        lay.addLayout(side)
        return page

    def _aurora(self) -> QWidget:
        p = Page()
        self.au_head, self.au_sub = label("", "big", True), label("", "muted", True)
        grid = QGridLayout()
        grid.setHorizontalSpacing(34)
        self.au_vals = []
        for i, name in enumerate(("Kp right now", "Kp you need", "Chance within sight", "Chance overhead")):
            v = label("–", "big")
            grid.addWidget(v, 0, i)
            grid.addWidget(label(name, "muted"), 1, i)
            self.au_vals.append(v)
        grid.setColumnStretch(4, 1)
        self.kp_chart = KpChart()
        p.lay.addWidget(self.au_head)
        p.lay.addWidget(self.au_sub)
        p.lay.addSpacing(10)
        p.lay.addLayout(grid)
        p.lay.addSpacing(14)
        p.lay.addWidget(label("Yesterday to the end of the forecast", "h2"))
        p.lay.addWidget(self.kp_chart)
        p.lay.addWidget(label("Kp measures how stirred up the Earth's magnetic field is, from 0 to 9. \"Chance within sight\" is NOAA's model for the "
                              "sky up to 700 km from you, because aurora that far off still shows low on the horizon.", "muted", True))
        p.lay.addStretch()
        return p

    def _meteors(self) -> QWidget:
        p = Page()
        p.lay.addWidget(label("Meteor showers, next peak first", "big"))
        p.lay.addWidget(label("Rates are for a dark spot with a clear sky, and already count the Moon. Near a city you'll see far fewer.", "muted", True))
        self.met_list = QVBoxLayout()
        self.met_list.setSpacing(8)
        p.lay.addLayout(self.met_list)
        p.lay.addStretch()
        return p

    def _launches(self) -> QWidget:
        p = Page()
        p.lay.addWidget(label("Upcoming launches", "big"))
        p.lay.addWidget(label("\"In sight\" means close enough to spot from your place if the sky is clear.", "muted", True))
        self.lau_list = QVBoxLayout()
        self.lau_list.setSpacing(8)
        p.lay.addLayout(self.lau_list)
        p.lay.addStretch()
        return p

    # -- filling them in --------------------------------------------------------
    def clock(self, t: float) -> str:
        return clock(t, self.s.tz, self.s.clock_24h)

    def day(self, t: float) -> str:
        return day(t, self.s.tz, self.engine.sky.now)

    def _event_row(self, e, dated: bool) -> Row:
        now = self.engine.sky.now
        when = self.clock(e.start)
        sub = self.day(e.start) if dated else ("happening now" if e.start <= now else f"in {countdown(e.start - now)}")
        chips = [chip(SKY_WORDS[e.sky], theme.SKY[e.sky])] if e.cloud is not None or not dated else []
        on = {"satellite": 1, "aurora": 2, "meteor": 3, "launch": 4}[e.kind]
        return Row(when, sub, e.title, e.detail, theme.KIND[e.kind], chips, lambda: self.go(on))

    def show_all(self) -> None:
        self.place.setText(self.s.place.split(",")[0] if self.s.place else "")
        self.place.setToolTip(self.s.place)
        self.go(self.tab)
        self._show_status()
        sky = self.engine.sky
        if not sky:
            if self.s.has_place:
                self.hero.setText("Getting your sky ready…")
                self.hero_sub.setText("")
            return
        s = self.s
        verdict, line = headline(sky, s, self.clock)
        self.hero.setText(verdict)
        self.hero_sub.setText(line)
        self.strip.show_sky(sky, s.tz, s.clock_24h)
        self.strip.setVisible(sky.night is not None)
        n = sky.night
        if n:
            dark = f"dark {self.clock(n.dark_start)} to {self.clock(n.dark_end)}" if n.dark_start is not None else "never fully dark"
            self.facts.setText(f"Sunset {self.clock(n.sunset)}, {dark}, sunrise {self.clock(n.sunrise)}. {sky.moon_text}. "
                               "Grey is cloud: the lower it hangs, the more there is. The dashed line is the Moon.")
        clear_layout(self.night_list)
        tonight = sky.tonight
        for e in tonight:
            self.night_list.addWidget(self._event_row(e, False))
        clear_layout(self.soon_list)
        shown = {e.id for e in tonight}
        soon = [e for e in sky.events if e.id not in shown and e.start > sky.now]
        # A week of satellite passes would drown the rest, so only the next two clear ones go here.
        sats = [e for e in soon if e.kind == "satellite" and e.sky == "clear"][:2]
        soon = sorted(sats + [e for e in soon if e.kind != "satellite"][:4], key=lambda e: e.start)
        self.soon_head.setVisible(bool(soon))
        for e in soon:
            self.soon_list.addWidget(self._event_row(e, True))
        self._fill_satellites(sky)
        self._fill_aurora(sky)
        self._fill_meteors(sky)
        self._fill_launches(sky)

    def _fill_satellites(self, sky) -> None:
        clear_layout(self.sat_list)
        self.sat_rows = []
        for i, p in enumerate(sky.passes):
            c = sky.clouds.at(p.peak) if sky.clouds else None
            state = sky_state(c, self.s.max_cloud)
            r = Row(self.clock(p.start), self.day(p.start), p.sat.name, f"{p.max_alt:.0f}° high in the {compass(p.peak_az)} · about magnitude {p.magnitude:.0f}".replace("-0", "0").replace("magnitude -", "magnitude −"),
                    theme.KIND["satellite"], [chip(SKY_WORDS[state] + (f" {c:.0f}%" if c is not None else ""), theme.SKY[state])],
                    lambda i=i: self._select_pass(i))
            self.sat_rows.append(r)
            self.sat_list.addWidget(r)
        self.sat_note.setText(f"At least {self.s.min_pass_alt}° up, in sunlight, with a dark sky below." if sky.passes else
                              "No visible passes this week. They come in runs of a week or two, so more will show up soon."
                              if any(k.startswith("tle-") for k in self.engine.store.items) else "Waiting for orbit data.")
        self._select_pass(min(self._pick, max(0, len(sky.passes) - 1)))

    def _select_pass(self, i: int) -> None:
        sky = self.engine.sky
        self._pick = i
        for j, r in enumerate(self.sat_rows):
            r.select(j == i)
        p = sky.passes[i] if i < len(sky.passes) else None
        self.dome.show_pass(p, self.s.tz, self.s.clock_24h)
        self.dome_title.setText(f"{p.sat.name}, {self.day(p.start)}" if p else "")
        self.dome_text.setText(
            f"Appears in the {compass(p.start_az)} at {self.clock(p.start)}, highest at {self.clock(p.peak)}, "
            f"{'fades into shadow' if p.fades else 'gone'} in the {compass(p.end_az)} at {self.clock(p.end)}.\n\n"
            "Hold the circle over your head with N facing north. The edge is the horizon and the middle is straight up." if p else "")

    def _fill_aurora(self, sky) -> None:
        slot, now, need = aurora.kp_at(sky.kp, sky.now), sky.aurora_now, sky.kp_needed
        ahead = [e for e in sky.events if e.kind == "aurora"]
        if ahead:
            e = ahead[0]
            text = "Aurora is possible right now" if e.start <= sky.now else f"Aurora is possible {self.day(e.start).lower() if self.day(e.start) in ('Today', 'Tomorrow') else self.day(e.start)} from {self.clock(e.start)}"
        elif not sky.kp:
            text = "Waiting for NOAA's forecast"
        else:
            text = "No aurora expected here in the next few nights"
        self.au_head.setText(text)
        top = max((s.kp for s in sky.kp if s.start + 10800 > sky.now), default=None)
        self.au_sub.setText(ahead[0].detail if ahead else
                            f"The forecast tops out at Kp {top:.1f}." + (" Your place is so far from the pole that even the biggest storms rarely reach it." if need > 9 else "") if top is not None else "")
        for v, t in zip(self.au_vals, (f"{slot.kp:.1f}" if slot else "–", "Over 9" if need > 9 else f"{max(1, round(need))}",
                                       f"{now.nearby}%" if now else "–", f"{now.overhead}%" if now else "–")):
            v.setText(t)
        self.kp_chart.show_sky(sky, self.s.tz)

    def _fill_meteors(self, sky) -> None:
        clear_layout(self.met_list)
        for m in sky.showers:
            if not m.night or m.rate < 1:
                detail = "Doesn't get high enough to see from here" if m.night or m.rate < 1 else ""
                chips = []
            else:
                moon = "no Moon in the way" if not m.moon_up else f"{m.moon_lit * 100:.0f}% Moon in the sky"
                detail = f"Best around {self.clock(m.best)}, {moon} · {m.shower.speed} km/s · from {m.shower.parent}"
                chips = [chip(f"up to {m.rate:.0f} an hour", theme.GOOD if m.rate >= 40 else theme.WARN if m.rate >= 10 else theme.MUTED)]
            when = m.night.sunset if m.night else m.peak
            left = when - sky.now
            sub = "tonight" if left < 43200 and m.night and m.night.sunrise > sky.now else f"in {countdown(left)}"
            d = self.day(when)
            self.met_list.addWidget(Row("Tonight" if sub == "tonight" else d, "peak night" if sub == "tonight" else sub, m.shower.name, detail, theme.KIND["meteor"], chips))

    def _fill_launches(self, sky) -> None:
        clear_layout(self.lau_list)
        if not sky.launches:
            self.lau_list.addWidget(label("Waiting for the launch list.", "muted"))
        for x in sky.launches:
            chips = []
            if x.in_sight:
                c = sky.clouds.at(x.net) if sky.clouds else None
                chips.append(chip("In sight" + ("" if c is None else f", {c:.0f}% cloud"), theme.SKY[sky_state(c, self.s.max_cloud)]))
            chips.append(chip(x.status or "?", theme.GOOD if x.go else theme.MUTED))
            left = x.net - sky.now
            sub = (countdown(left) + " to go") if x.exact and left > 0 else "lifting off" if x.exact else "time not set"
            far = f" · {x.distance:,.0f} km {compass(x.bearing)}" if x.distance is not None else ""
            self.lau_list.addWidget(Row(f"{self.day(x.net)}" + (f" {self.clock(x.net)}" if x.exact and self.day(x.net) in ("Today",) else ""), sub, x.name,
                                        (f"{self.clock(x.net)} · " if x.exact and self.day(x.net) != "Today" else "") + f"{x.provider} · {x.location}{far}", theme.KIND["launch"], chips))

    def _show_status(self) -> None:
        errs = self.engine.store.errors
        if self.engine.busy and not self.engine.sky:
            self.status.setText("Downloading the latest data…")
        elif errs:
            from ..sources import ALL
            names = [f"{x.label}: {errs[x.key]}" for x in ALL if x.key in errs]
            if len(names) > 2 and all("connect" in n for n in names):
                self.status.setText("Offline, showing saved data. StarForge keeps retrying.")
            else:
                self.status.setText("Having trouble with " + "; ".join(names) + ". Retrying in a few minutes.")
        elif self.engine.sky:
            self.status.setText(f"Updated {self.clock(self.engine.sky.now)}. Clouds: Open-Meteo. Aurora: NOAA SWPC. Launches: The Space Devs. Orbits: CelesTrak.")

    def _each_minute(self) -> None:
        if self.tray and self.engine.sky:
            verdict, _ = headline(self.engine.sky, self.s, self.clock)
            self.tray.setToolTip(f"StarForge: {verdict}")
        if not self.isVisible():
            self._auto_install()

    # -- settings, tray, closing ------------------------------------------------
    def open_settings(self) -> None:
        d = SettingsDialog(self.s, self)
        if not d.exec():
            return
        moved = d.apply()
        if is_frozen():
            try:
                set_start_with_windows(self.s.start_with_windows)
            except OSError:
                pass
        self.engine.place_changed() if moved else self.engine.rebuild()
        self.show_all()
        if self.s.update_mode != "off" and not self.update_info:
            self.check_updates()

    def _tray(self) -> QSystemTrayIcon:
        t = QSystemTrayIcon(theme.icon(), self)
        t.setToolTip("StarForge")
        m = QMenu(self)
        for text, fn in (("Open StarForge", self.bring_to_front), ("Refresh now", lambda: self.engine.refresh(True)),
                         ("Check for updates", lambda: self.check_updates(manual=True)), ("Settings", lambda: (self.bring_to_front(), self.open_settings())),
                         (None, None), ("Quit", self.quit)):
            if text is None:
                m.addSeparator()
            else:
                a = QAction(text, self)
                a.triggered.connect(lambda _=False, fn=fn: fn())
                m.addAction(a)
        t.setContextMenu(m)
        t.activated.connect(lambda r: self.bring_to_front() if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        t.messageClicked.connect(self.bring_to_front)
        t.show()
        return t

    def show_notification(self, title: str, body: str) -> None:
        if self.tray:
            self.tray.showMessage(title, body, theme.icon(), 15000)

    def bring_to_front(self) -> None:
        self.showNormal() if self.isMinimized() else self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e) -> None:
        if self.tray and self.s.close_to_tray and not self._quitting:
            e.ignore()
            self.hide()
            QTimer.singleShot(5000, self._auto_install)
        else:
            self.quit()

    def quit(self) -> None:
        self._quitting = True
        if self.s.update_mode == "auto" and self.update_file and updater.tries(self.update_info.version) < updater.MAX_TRIES:
            try:
                updater.install(self.update_info, self.update_file, "no")
            except (updater.UpdateError, OSError):
                pass
        QApplication.quit()

    # -- updates ------------------------------------------------------------------
    def check_updates(self, manual: bool = False) -> None:
        if self._update_job or (self.s.update_mode == "off" and not manual):
            return
        if self.update_file:
            if manual:
                self.bring_to_front()
            return
        self._manual = manual
        w = Worker(updater.check)
        w.signals.finished.connect(self._checked)
        w.signals.failed.connect(self._update_failed)
        self._update_job = w
        start(w)

    def _checked(self, info) -> None:
        self._update_job = None
        if not info:
            if self._manual:
                self.show_notification("StarForge is up to date", "You have the newest version.")
            return
        fresh = not self.update_info or self.update_info.version != info.version
        self.update_info = info
        if updater.can_install() and self.s.update_mode == "auto":
            self._download()
        else:
            self._banner_show(f"StarForge {info.version} is out", "Update now" if updater.can_install() else "Download")
            if fresh:
                self.show_notification(f"StarForge {info.version} is out", "Open StarForge to update.")

    def _download(self) -> None:
        self._banner_show(f"Downloading StarForge {self.update_info.version}", None, True)
        w = Worker(updater.download, self.update_info, with_progress=True)
        w.signals.progress.connect(lambda _s, d, t: self.banner_bar.setValue(int(1000 * d / t) if t else 0))
        w.signals.finished.connect(self._downloaded)
        w.signals.failed.connect(self._update_failed)
        self._update_job = w
        start(w)

    def _downloaded(self, path) -> None:
        self._update_job = None
        self.update_file = path
        self._banner_show(f"StarForge {self.update_info.version} is ready", "Restart to update")
        if getattr(self, "_install_now", False):
            self._install_now = False
            self._install("window")
        elif not self.isVisible():
            self._auto_install()

    def _update_failed(self, error) -> None:
        self._update_job = None
        self._install_now = False
        if self.update_info:
            self._banner_show(f"StarForge {self.update_info.version} didn't download. {error}", "Try again")
        elif getattr(self, "_manual", False):
            self.show_notification("Couldn't check for updates", str(error))

    def _banner_show(self, text: str, button: str | None, bar: bool = False) -> None:
        self.banner_text.setText(text)
        self.banner_bar.setVisible(bar)
        self.banner_bar.setValue(0)
        self.banner_go.setVisible(button is not None)
        self.banner_go.setText(button or "")
        self.banner_wrap.show()

    def _banner_clicked(self) -> None:
        if not updater.can_install():
            QDesktopServices.openUrl(QUrl(self.update_info.page))
        elif self.update_file:
            self._install("window")
        else:
            self._install_now = True
            self._download()

    def _auto_install(self) -> None:
        """Installs while the window is hidden, so it never interrupts. Skipped if an alert is about to be due."""
        if self.s.update_mode != "auto" or not self.update_file or self.isVisible() or not updater.can_install():
            return
        if updater.tries(self.update_info.version) >= updater.MAX_TRIES:
            return
        sky, now = self.engine.sky, time.time()
        if sky and any(0 < e.start - now < 20 * 60 for e in sky.events):
            return
        self._install("tray")

    def _install(self, relaunch: str) -> None:
        try:
            updater.install(self.update_info, self.update_file, relaunch)
        except (updater.UpdateError, OSError) as e:
            self.update_file = None
            self._banner_show(f"The update didn't start. {e}", "Try again")
            return
        self._quitting = True
        QApplication.quit()
