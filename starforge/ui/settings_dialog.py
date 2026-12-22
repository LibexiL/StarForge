"""Settings, including picking a place."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from .. import __version__
from ..config import Settings
from ..sources import search_places
from ..workers import Worker, start
from .scenes import SCENES


def parse_coords(text: str) -> tuple[float, float] | None:
    try:
        lat, lon = (float(x) for x in text.replace(",", " ").split())
    except ValueError:
        return None
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


class PlacePicker(QWidget):
    """Search by town or postcode, or type coordinates like 40.71, -74.01."""

    def __init__(self):
        super().__init__()
        self.choice: dict | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.box = QLineEdit(placeholderText="Town, postcode, or coordinates like 40.71, -74.01")
        self.note = QLabel("", objectName="muted", wordWrap=True)
        self.note.hide()
        self.list = QListWidget()
        self.list.setFixedHeight(150)
        self.list.hide()
        for w in (self.box, self.note, self.list):
            lay.addWidget(w)
        self._timer = QTimer(self, singleShot=True, interval=400, timeout=self._search)
        self.box.textEdited.connect(self._typed)
        self.list.currentItemChanged.connect(self._picked)
        self._job = None

    def _say(self, text: str) -> None:
        self.note.setText(text)
        self.note.setVisible(bool(text))

    def _typed(self) -> None:
        self.choice = None
        self._timer.start()

    def _search(self) -> None:
        text = self.box.text().strip()
        self.list.clear()
        self.list.hide()
        self._say("")
        if len(text) < 2:
            return
        if at := parse_coords(text):
            self.choice = {"name": f"{at[0]:.3f}, {at[1]:.3f}", "lat": at[0], "lon": at[1], "tz": ""}
            self._say("Coordinates look good.")
            return
        self._say("Searching…")
        w = Worker(search_places, text)
        w.signals.finished.connect(lambda found, t=text: self._found(t, found))
        w.signals.failed.connect(lambda _e, t=text: t == self.box.text().strip() and
                                 self._say("Couldn't search. Check your connection, or type coordinates instead."))
        self._job = w
        start(w)

    def _found(self, text: str, places: list[dict]) -> None:
        if text != self.box.text().strip():
            return
        self._say("" if places else "No match. Try a nearby town, or type coordinates.")
        self.list.setVisible(bool(places))
        for p in places:
            item = QListWidgetItem(p["name"])
            item.setData(Qt.UserRole, p)
            self.list.addItem(item)
        if places:
            self.list.setCurrentRow(0)

    def _picked(self, item) -> None:
        self.choice = item.data(Qt.UserRole) if item else None


class SettingsDialog(QDialog):
    def __init__(self, s: Settings, parent=None):
        super().__init__(parent)
        self.s = s
        self.setWindowTitle("StarForge settings")
        self.resize(560, 700)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 14)
        scroll = QScrollArea(widgetResizable=True)
        page = QWidget()
        self.lay = QVBoxLayout(page)
        self.lay.setContentsMargins(22, 18, 22, 10)
        self.lay.setSpacing(9)
        scroll.setWidget(page)
        outer.addWidget(scroll)

        self._head("Place")
        self.lay.addWidget(QLabel(f"Now: {s.place}" if s.has_place else "Not set yet", objectName="muted"))
        self.picker = PlacePicker()
        self.lay.addWidget(self.picker)

        self._head("Alerts")
        self.lay.addWidget(QLabel("Sky alerts only go out when the cloud forecast says you can see it.", objectName="muted", wordWrap=True))
        self.sat = self._check("Satellite passes (ISS, Tiangong, Hubble)", s.alert_satellites)
        self.aur = self._check("Aurora", s.alert_aurora)
        self.met = self._check("Meteor shower peaks", s.alert_meteors)
        self.lau = self._check("Rocket launches I could see from here", s.alert_launches)
        self.web = self._check("Every other launch too, clear sky or not", s.alert_webcasts)
        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(9)
        self.lay.addLayout(form)
        self.cloud = self._spin(form, "Clear means at most", s.max_cloud, 5, 90, "% cloud", 5)
        self.alt = self._spin(form, "Passes at least", s.min_pass_alt, 10, 80, "° high", 5)
        self.lead = self._spin(form, "Warn before a pass", s.satellite_lead_min, 2, 60, " min", 1)
        self.llead = self._spin(form, "Warn before a launch", s.launch_lead_min, 5, 120, " min", 5)
        self.rate = self._spin(form, "Meteors, at least", s.min_meteor_rate, 1, 100, " an hour", 5)
        self.chance = self._spin(form, "Aurora chance, at least", s.min_aurora_chance, 5, 90, "%", 5)
        self.quiet = self._check("Quiet hours, no alerts between", s.quiet_enabled)
        row = QHBoxLayout()
        self.qfrom, self.qto = self._hours(s.quiet_from), self._hours(s.quiet_to)
        row.addWidget(self.qfrom)
        row.addWidget(QLabel("and"))
        row.addWidget(self.qto)
        row.addStretch()
        self.lay.addLayout(row)

        self._head("Background")
        self.scene = QComboBox()
        for key, name in {"match": "Match the category", **SCENES}.items():
            self.scene.addItem(name, key)
        self.scene.setCurrentIndex(max(0, self.scene.findData(s.scene)))
        self.lay.addWidget(self.scene)
        self.motion = self._check("Moving", s.motion)

        self._head("App")
        self.boot = self._check("Start with Windows, in the tray", s.start_with_windows)
        self.tray = self._check("Keep running in the tray when I close the window", s.close_to_tray)
        self.h24 = self._check("24-hour clock", s.clock_24h)

        self._head("Updates")
        self.upd = QComboBox()
        for label, key in (("Install updates automatically", "auto"), ("Tell me, then let me install", "notify"), ("Don't check", "off")):
            self.upd.addItem(label, key)
        self.upd.setCurrentIndex(self.upd.findData(s.update_mode))
        self.lay.addWidget(self.upd)
        self.lay.addWidget(QLabel(f"You have StarForge {__version__}.", objectName="muted"))
        self.lay.addStretch()

        buttons = QHBoxLayout()
        buttons.setContentsMargins(22, 0, 22, 0)
        buttons.addStretch()
        cancel, ok = QPushButton("Cancel"), QPushButton("Save", objectName="primary", default=True)
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        outer.addLayout(buttons)

    def _head(self, text: str) -> None:
        self.lay.addSpacing(8)
        self.lay.addWidget(QLabel(text, objectName="h2"))

    def _check(self, text: str, on: bool) -> QCheckBox:
        c = QCheckBox(text, checked=on)
        self.lay.addWidget(c)
        return c

    def _spin(self, form, label, value, lo, hi, suffix, step) -> QSpinBox:
        b = QSpinBox(minimum=lo, maximum=hi, singleStep=step, suffix=suffix, value=value)
        b.setButtonSymbols(QSpinBox.NoButtons)
        b.setFixedWidth(130)
        form.addRow(label, b)
        return b

    def _hours(self, value: int) -> QComboBox:
        c = QComboBox()
        for h in range(24):
            c.addItem(f"{h:02d}:00" if self.s.clock_24h else f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}", h)
        c.setCurrentIndex(value)
        return c

    def apply(self) -> bool:
        """Copy the choices into the settings. True if the place changed."""
        s, moved = self.s, False
        if c := self.picker.choice:
            moved = (c["lat"], c["lon"]) != (s.lat, s.lon)
            s.place, s.lat, s.lon, s.tz = c["name"], c["lat"], c["lon"], c["tz"]
        s.alert_satellites, s.alert_aurora, s.alert_meteors = self.sat.isChecked(), self.aur.isChecked(), self.met.isChecked()
        s.alert_launches, s.alert_webcasts = self.lau.isChecked(), self.web.isChecked()
        s.max_cloud, s.min_pass_alt = self.cloud.value(), self.alt.value()
        s.satellite_lead_min, s.launch_lead_min = self.lead.value(), self.llead.value()
        s.min_meteor_rate, s.min_aurora_chance = self.rate.value(), self.chance.value()
        s.quiet_enabled, s.quiet_from, s.quiet_to = self.quiet.isChecked(), self.qfrom.currentData(), self.qto.currentData()
        s.start_with_windows, s.close_to_tray, s.clock_24h = self.boot.isChecked(), self.tray.isChecked(), self.h24.isChecked()
        s.scene, s.motion = self.scene.currentData(), self.motion.isChecked()
        s.update_mode = self.upd.currentData()
        s.save()
        return moved
