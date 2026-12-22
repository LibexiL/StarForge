import time

import fixtures as F
import pytest
from PySide6.QtWidgets import QApplication

from starforge import sources, updater
from starforge.config import Settings
from starforge.engine import Engine
from starforge.ui import theme
from starforge.ui.main_window import MainWindow
from starforge.ui.settings_dialog import SettingsDialog, parse_coords


@pytest.fixture
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyleSheet(theme.stylesheet())
    return a


def filled(monkeypatch):
    monkeypatch.setattr(time, "time", lambda: F.NOW)
    e = Engine(Settings(place="Princeton, New Jersey", lat=F.LAT, lon=F.LON, tz=F.TZ))
    for src, d in [(sources.CLOUDS, F.clouds()), (sources.KP, F.kp()), (sources.OVATION, F.ovation()), (sources.LAUNCHES, F.launches()),
                   *((x, F.TLES[n]) for n, x in sources.ORBITS.items())]:
        e.store.items[src.key] = {"at": F.NOW - 60, "url": e.store._url(src, F.LAT, F.LON), "data": d}
    e.sky = e._assemble(F.LAT, F.LON)
    return e


def test_every_page_draws(app, monkeypatch):
    e = filled(monkeypatch)
    w = MainWindow(e)
    w.show()
    assert not e.store.errors and w.hero.text() == "Clear 7:40 PM to 1:20 AM"
    for i in range(5):
        w.go(i)
        app.processEvents()
        assert not w.grab().isNull()
    seen = []
    e.alert.connect(seen.append)
    e.check_alerts()
    e.check_alerts()
    assert len({a.key for a in seen}) == len(seen)


def test_first_run_asks_for_a_place(app):
    w = MainWindow(Engine(Settings()))
    assert w.stack.currentWidget() is w.setup
    assert not w.tabs.button(1).isEnabled()


def test_changed_format_is_reported_not_fatal(app, monkeypatch):
    e = filled(monkeypatch)
    for key in ("clouds", "kp", "ovation", "launches"):
        e.store.items[key]["data"] = {"nope": []}
    e.sky = e._assemble(F.LAT, F.LON)
    assert set(e.store.errors) == {"clouds", "kp", "ovation", "launches"}
    MainWindow(e).show_all()


def test_settings_round_trip(app):
    s = Settings(place="X", lat=1.0, lon=2.0)
    d = SettingsDialog(s)
    d.cloud.setValue(50)
    d.upd.setCurrentIndex(1)
    assert d.apply() is False
    again = Settings.load()
    assert again.max_cloud == 50 and again.update_mode == "notify"
    assert parse_coords("40.71, -74.01") == (40.71, -74.01) and parse_coords("95 10") is None and parse_coords("Paris") is None


def test_portable_copy_only_points_to_the_page(app, monkeypatch):
    w = MainWindow(Engine(Settings(place="X", lat=1.0, lon=2.0)))
    w._manual = False
    w._checked(updater.Update("9.0.0", "", "https://github.com", "u", "n", 1, "s"))
    assert w.banner_go.text() == "Download" and not w.update_file
