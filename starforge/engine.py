"""Keeps the data fresh, rebuilds the sky and sends alerts. Lives on the UI thread; downloads don't."""

from __future__ import annotations

import time
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal

from . import aurora, launches, sources, weather
from .astro import Observer
from .config import Settings, data_dir, read_json, write_json
from .places import place_time
from .planner import Alert, Sky, build, due_alerts
from .satellites import SATELLITES, find_passes, parse_tle
from .workers import Worker, start


class Engine(QObject):
    changed = Signal()        # a new Sky is ready
    busy_changed = Signal(bool)
    alert = Signal(object)    # planner.Alert

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.store = sources.Store()
        self.sky: Sky | None = None
        self.busy = False
        self._again = False
        self._job = None
        self._passes: tuple = ((), 0.0, [])   # (what they were worked out from, when, passes)
        sent = read_json(data_dir() / "sent.json", {})
        self.sent: dict[str, float] = sent if isinstance(sent, dict) else {}
        self._refresh = QTimer(self, interval=60_000, timeout=self.refresh)
        self._tick = QTimer(self, interval=20_000, timeout=self.check_alerts)

    def begin(self) -> None:
        self._refresh.start()
        self._tick.start()
        if self.settings.has_place:
            self.sky = self._assemble(self.settings.lat, self.settings.lon)  # saved data, shown right away
            self.changed.emit()
        self.refresh()

    def refresh(self, force: bool = False) -> None:
        if not self.settings.has_place:
            return
        if self.busy:
            self._again = self._again or force
            return
        self.busy = True
        self.busy_changed.emit(True)
        w = Worker(self._work, self.settings.lat, self.settings.lon, force)
        w.signals.finished.connect(self._done)
        w.signals.failed.connect(self._failed)
        self._job = w
        start(w)

    def place_changed(self) -> None:
        self.sky = None
        self._again = True
        self.changed.emit()
        self.refresh()

    # -- background thread --------------------------------------------------
    def _work(self, lat: float, lon: float, force: bool):
        self.store.refresh(lat, lon, force)
        return self._assemble(lat, lon), (lat, lon)

    def _assemble(self, lat: float, lon: float) -> Sky:
        now, obs, st = time.time(), Observer(lat, lon), self.store

        def read(src, fn):
            data = st.get(src, lat, lon)
            if data is None:
                return None
            try:
                return fn(data)
            except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
                st.errors[src.key] = f"the answer wasn't in the expected format ({type(e).__name__})"
                return None

        orbits = {n: tle for n, s in sources.ORBITS.items() if (tle := read(s, parse_tle))}
        basis = (lat, lon, tuple(sorted(orbits.items())))
        if self._passes[0] != basis or now - self._passes[1] > 6 * 3600:
            found = [p for i in SATELLITES if i.norad in orbits for p in find_passes(i, orbits[i.norad], obs, now, 7)]
            self._passes = (basis, now, found)
        return build(self.settings, now,
                     clouds=read(sources.CLOUDS, weather.parse), kp=read(sources.KP, aurora.parse_kp),
                     ovation=read(sources.OVATION, lambda d: aurora.parse_ovation(d, lat, lon)),
                     launch_data=read(sources.LAUNCHES, lambda d: launches.parse(d, obs)), passes=self._passes[2])

    # -- back on the UI thread ----------------------------------------------
    def _done(self, result) -> None:
        sky, place = result
        self._finish_job()
        if place == (self.settings.lat, self.settings.lon):
            self.sky = sky
            if sky.clouds and sky.clouds.tz and sky.clouds.tz != self.settings.tz:
                self.settings.tz = sky.clouds.tz
                self.settings.save()
            self.changed.emit()
            self.check_alerts()
        if self._again:
            self._again = False
            self.refresh(force=True)

    def _failed(self, error) -> None:
        self._finish_job()
        (data_dir() / "error.log").write_text(getattr(error, "trace", str(error)), encoding="utf-8")
        self.changed.emit()

    def _finish_job(self) -> None:
        self.busy = False
        self.busy_changed.emit(False)

    def rebuild(self) -> None:
        """After a settings change that doesn't need new downloads."""
        self.refresh()

    def check_alerts(self) -> None:
        if not self.sky or not self.settings.has_place:
            return
        now = time.time()
        hour = place_time(now, self.settings.tz).hour if self.settings.tz else datetime.now().hour
        fresh: list[Alert] = due_alerts(self.sky, self.settings, now, self.sent, hour)
        for a in fresh:
            self.sent[a.key] = now
            self.alert.emit(a)
        if fresh:
            self.sent = {k: t for k, t in self.sent.items() if now - t < 5 * 86400}
            write_json(data_dir() / "sent.json", self.sent)
