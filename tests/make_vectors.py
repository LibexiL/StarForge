"""Writes android/tests/vectors.json: inputs plus this app's answers, which the Android tests must match."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import fixtures as F  # noqa: E402
from starforge import aurora, launches, planner, satellites, weather  # noqa: E402
from starforge.astro import Observer, moon_phase, night_for  # noqa: E402
from starforge.config import Settings  # noqa: E402
from starforge.places import clock  # noqa: E402


def case(name, lat, lon, now, cover=None, kp=None, chance=9, gap=False, **kw):
    s = Settings(place=name, lat=lat, lon=lon, tz=F.TZ, **kw)
    obs = Observer(lat, lon)
    c, k, o, la = F.clouds(cover), F.kp(kp) if kp else F.kp(), F.ovation(chance), F.launches()
    if gap:  # NOAA sometimes leaves out the hours around now
        k = [r for r in k if not now - 9000 < aurora.utc(r["time_tag"]) < now + 30000]
    sky = planner.build(s, now, clouds=weather.parse(c), kp=aurora.parse_kp(k), ovation=aurora.parse_ovation(o, lat, lon),
                        launch_data=launches.parse(la, obs), orbits={n: satellites.parse_tle(t) for n, t in F.TLES.items()})
    alerts = []
    for i in range(0, 86400, 420):
        for a in planner.due_alerts(sky, s, now + i, {x["key"] for x in alerts}, 12):
            alerts.append({"t": now + i, "key": a.key, "title": a.title, "body": a.body})
    n = sky.night
    return {"name": name, "settings": vars(s), "now": now, "clouds": c, "kp": k, "chance": chance, "launches": la,
            "tles": {str(a): b for a, b in F.TLES.items()},
            "night": n and [n.sunset, n.sunrise, n.dark_start, n.dark_end], "moon": moon_phase(now), "kp_needed": sky.kp_needed,
            "kp_now": getattr(aurora.kp_at(sky.kp, now), "kp", None), "nearby": sky.aurora_now.nearby, "overhead": sky.aurora_now.overhead,
            "headline": planner.headline(sky, s, lambda t: clock(t, s.tz)),
            "passes": [[p.sat.norad, p.start, p.end, p.max_alt, p.peak_az, p.magnitude] for p in sky.passes],
            "events": [[e.id, e.title, e.detail, e.start, e.end, e.sky] for e in sky.events], "alerts": alerts}


CASES = [case("New Jersey", F.LAT, F.LON, F.NOW), case("Fairbanks", 64.84, -147.72, F.NOW, lambda h: 10, chance=60),
         case("Storm", 47.6, -122.3, F.NOW, lambda h: 20, lambda h: 7.33, alert_webcasts=True),
         case("Dunedin", -45.87, 170.5, F.NOW + 9 * 3600, lambda h: 5 if h % 7 < 4 else 60), case("Svalbard night", 78.2, 15.6, F.NOW, lambda h: 0),
         case("Svalbard summer", 78.2, 15.6, F.NOW + 182 * 86400), case("Gap", F.LAT, F.LON, F.NOW, gap=True), case("Quito", -0.18, -78.47, F.NOW + 13 * 86400)]

if __name__ == "__main__":
    out = ROOT / "android" / "tests" / "vectors.json"
    out.write_text(json.dumps(CASES), encoding="utf-8")
    print(f"{out.relative_to(ROOT)}: {len(CASES)} cases, {sum(len(c['events']) for c in CASES)} events, "
          f"{sum(len(c['passes']) for c in CASES)} passes, {sum(len(c['alerts']) for c in CASES)} alerts")
