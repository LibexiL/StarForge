import hashlib
import time
from datetime import datetime, timezone

import pytest

import fixtures as F
from starforge import aurora, launches, meteors, planner, satellites, updater, weather
from starforge.astro import Observer, moon_phase, night_for
from starforge.config import Settings


def ts(*a):
    return datetime(*a, tzinfo=timezone.utc).timestamp()


def settings(**kw):
    return Settings(place="Here", lat=F.LAT, lon=F.LON, tz=F.TZ, **kw)


def sky(s=None, now=F.NOW, clouds=None, kp=None, ovation=None, launch=None, orbits=F.TLES):
    s = s or settings()
    obs = Observer(s.lat, s.lon)
    return planner.build(s, now, clouds=weather.parse(clouds or F.clouds()), kp=aurora.parse_kp(kp or F.kp()),
                         ovation=aurora.parse_ovation(ovation or F.ovation(), s.lat, s.lon),
                         launch_data=launches.parse(launch or F.launches(), obs),
                         orbits={n: satellites.parse_tle(t) for n, t in orbits.items()})


def all_clear(_h):
    return 5


# -- astronomy ---------------------------------------------------------------
def test_known_sunset_and_full_moon():
    n = night_for(Observer(40.7, -74.0), ts(2026, 12, 21, 20))
    assert abs(n.sunset - ts(2026, 12, 21, 21, 32)) < 120
    assert abs(n.sunrise - ts(2026, 12, 22, 12, 17)) < 120
    assert abs(moon_phase(ts(2026, 12, 24, 1, 28))[0] - 180) < 1  # full moon of Dec 24 2026


def test_polar_places_do_not_crash():
    assert night_for(Observer(78, 15), ts(2026, 6, 21)) is None
    dark = night_for(Observer(78, 15), ts(2026, 12, 21))
    assert dark.sunset < ts(2026, 12, 21) < dark.sunrise and dark.dark_start <= dark.dark_end
    s = settings(alert_webcasts=True)
    s.lat, s.lon = 78.0, 15.0
    for now in (ts(2026, 6, 21), ts(2026, 12, 21)):
        k = planner.build(s, now)
        planner.due_alerts(k, s, now, {}, 12)
        planner.headline(k, s, str)


def test_shower_peaks():
    obs = Observer(40.7, -74)
    by = {m.shower.name: m for m in meteors.calendar(obs, ts(2026, 12, 22, 1))}
    assert abs(by["Quadrantids"].peak - ts(2027, 1, 4, 3)) < 6 * 3600
    assert abs(by["Perseids"].peak - ts(2027, 8, 13, 8)) < 12 * 3600
    assert abs(by["Geminids"].peak - ts(2027, 12, 14, 18)) < 12 * 3600
    south = {m.shower.name: m for m in meteors.calendar(Observer(-40, 175), ts(2026, 12, 22))}
    assert south["Ursids"].rate == 0 and south["Eta Aquariids"].rate > 15


# -- alerts -------------------------------------------------------------------
def first(k, kind):
    return next(e for e in k.events if e.kind == kind)


def test_pass_alert_only_when_clear():
    s = settings()
    k = sky(clouds=F.clouds(all_clear))
    e = first(k, "satellite")
    at = e.start - 9 * 60
    keys = [a.key for a in planner.due_alerts(k, s, at, {}, 20)]
    assert e.id in keys
    assert e.id not in [a.key for a in planner.due_alerts(k, s, at, {e.id: 1}, 20)]
    assert e.id not in [a.key for a in planner.due_alerts(k, s, e.start - 11 * 60, {}, 20)]
    cloudy = sky(clouds=F.clouds(lambda h: 90))
    assert not planner.due_alerts(cloudy, s, at, {}, 20)


def test_no_forecast_means_no_sky_alert():
    k = sky(clouds=F.clouds(all_clear))
    e = first(k, "satellite")
    k.clouds = None
    assert not planner.due_alerts(k, settings(), e.start - 60, {}, 20)


def test_aurora_alert_needs_dark_clear_and_strength():
    s = settings()
    storm = sky(clouds=F.clouds(all_clear), kp=F.kp(lambda h: 7.0))
    keys = lambda k, t: [a.key for a in planner.due_alerts(k, s, t, {}, 20) if a.kind == "aurora"]
    assert keys(storm, F.NOW)
    assert not keys(storm, storm.night.sunset - 600)                      # daylight
    assert not keys(sky(clouds=F.clouds(all_clear)), F.NOW)               # quiet field
    assert keys(sky(clouds=F.clouds(all_clear), ovation=F.ovation(55)), F.NOW)  # model says yes
    assert not keys(sky(clouds=F.clouds(lambda h: 80), kp=F.kp(lambda h: 7.0)), F.NOW)


def test_launches():
    k = sky()
    near, far, vague = k.launches
    assert near.in_sight and not far.in_sight and not vague.exact and len(k.launches) == 3
    t = near.net - 14 * 60
    s = settings()
    assert [a.key for a in planner.due_alerts(k, s, t, {}, 20) if a.kind == "launch"] == ["launch-id-1"]
    s.alert_webcasts = True
    assert [a.key for a in planner.due_alerts(k, s, far.net - 600, {}, 20) if a.kind == "launch"] == ["webcast-id-2"]
    hold = sky(launch={"results": [F.launch(status=2)]})
    assert not [a for a in planner.due_alerts(hold, settings(), t, {}, 20) if a.kind == "launch"]


def test_quiet_hours():
    s = settings(quiet_enabled=True, quiet_from=23, quiet_to=7)
    assert planner.in_quiet_hours(s, 23) and planner.in_quiet_hours(s, 3)
    assert not planner.in_quiet_hours(s, 7) and not planner.in_quiet_hours(s, 12)


def test_older_kp_format():
    rows = [["time_tag", "kp", "observed", "noaa_scale"], ["2026-12-21 00:00:00", "4.67", "predicted", "G1"]]
    slot = aurora.parse_kp(rows)[0]
    assert slot.kp == 4.67 and slot.start == ts(2026, 12, 21) and aurora.storm_scale(slot.kp) == "G1"
    assert aurora.storm_scale(4.33) == ""


def test_a_gap_in_the_kp_forecast():
    slots = [s for s in aurora.parse_kp(F.kp()) if not F.NOW - 9000 < s.start < F.NOW + 30000]
    assert aurora.kp_at(slots, F.NOW) is not None
    assert aurora.kp_at(slots, F.NOW + 25000) is None


def test_bad_orbit_data_is_refused():
    with pytest.raises(ValueError):
        satellites.parse_tle("No GP data found")
    with pytest.raises(ValueError):
        satellites.parse_tle(F.TLES[25544].replace("51.6400", "51.7400"))


# -- updater ------------------------------------------------------------------
BLOB = b"pretend installer"


def release(tag="v99.0.0", digest=None, url=None, name="StarForge-Setup-v99.0.0.exe", **kw):
    return {"tag_name": tag, "assets": [{"name": name, "size": len(BLOB), "digest": digest or "sha256:" + hashlib.sha256(BLOB).hexdigest(),
            "browser_download_url": url or f"https://github.com/LibexiL/StarForge/releases/download/{tag}/{name}"}], **kw}


def test_reads_releases():
    assert updater.read_release(release()).version == "99.0.0"
    assert updater.read_release(release("v0.0.1")) is None
    assert updater.read_release(release("nonsense")) is None
    assert updater.read_release(release(prerelease=True)) is None
    assert updater.read_release(release(name="StarForge-99.apk")) is None
    assert updater.read_release(release(url="https://example.com/StarForge-Setup-v99.0.0.exe")) is None


class Reply:
    ok, status_code = True, 200
    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def iter_content(self, _n): yield self.body


def test_download_checks_the_file(monkeypatch):
    u = updater.read_release(release())
    monkeypatch.setattr(updater.requests, "get", lambda *a, **k: Reply(b"tampered"))
    with pytest.raises(updater.UpdateError):
        updater.download(u)
    assert not list(updater.folder().glob("*.exe*"))
    monkeypatch.setattr(updater.requests, "get", lambda *a, **k: Reply(BLOB))
    path = updater.download(u)
    assert path.read_bytes() == BLOB
    ran = []
    monkeypatch.setattr(updater.subprocess, "Popen", lambda args, **k: ran.append(args))
    updater.install(u, path, "tray")
    assert "/RELAUNCH=tray" in ran[0] and updater.tries("99.0.0") == 1
    path.write_bytes(b"swapped")
    with pytest.raises(updater.UpdateError):
        updater.install(u, path, "tray")


def test_no_checksum_no_install():
    with pytest.raises(updater.UpdateError):
        updater.download(updater.read_release(release(digest="none")))


def test_both_apps_share_a_version():
    from pathlib import Path
    from starforge import __version__
    manifest = (Path(__file__).resolve().parent.parent / "android/app/AndroidManifest.xml").read_text()
    assert f'android:versionName="{__version__}"' in manifest
