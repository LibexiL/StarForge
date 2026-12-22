"""Puts the data together: what's up tonight, and which alerts are due right now."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import aurora, launches, meteors, weather
from .astro import Night, Observer, compass, moon_name, moon_phase, night_for
from .config import Settings
from .satellites import SATELLITES, Pass, find_passes

CLEAR, PARTLY, CLOUDY, UNKNOWN = "clear", "partly", "cloudy", "unknown"


@dataclass
class Event:
    kind: str               # satellite, aurora, meteor, launch
    id: str
    title: str
    detail: str
    start: float
    end: float
    peak: float
    cloud: float | None = None
    sky: str = UNKNOWN
    watch: float = 0.0      # best moment of the longest clear part, for long events


@dataclass
class Sky:
    """Everything the screens show, worked out for one place at one time."""
    now: float
    obs: Observer
    night: Night | None
    clouds: weather.Clouds | None = None
    kp: list[aurora.KpSlot] = field(default_factory=list)
    kp_needed: float = 9.9
    aurora_now: aurora.AuroraNow | None = None
    passes: list[Pass] = field(default_factory=list)
    showers: list[meteors.ShowerNight] = field(default_factory=list)
    launches: list[launches.Launch] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    moon: tuple[float, float] = (0.0, 0.0)

    @property
    def moon_text(self) -> str:
        return f"{moon_name(self.moon[0])}, {self.moon[1] * 100:.0f}% lit"

    @property
    def tonight(self) -> list[Event]:
        if not self.night:
            return []
        return [e for e in self.events if e.end > self.now and e.start < self.night.sunrise + 1800]


def sky_state(cloud: float | None, limit: float) -> str:
    if cloud is None:
        return UNKNOWN
    return CLEAR if cloud <= limit else PARTLY if cloud <= min(100, limit + 30) else CLOUDY


def _rate(e: Event, clouds: weather.Clouds | None, limit: float) -> Event:
    if clouds is None:
        return e
    if e.kind in ("satellite", "launch"):
        e.cloud = clouds.at(e.peak)
    else:
        spells = clouds.clear_spells(e.start, e.end, limit)
        if spells:
            a, b = max(spells, key=lambda s: s[1] - s[0])
            e.watch = min(max(e.peak, a), b)
            e.cloud = clouds.average(a, b)
        else:
            e.cloud = clouds.average(e.start, e.end)
    e.sky = sky_state(e.cloud, limit)
    return e


def _satellite_event(p: Pass) -> Event:
    mins = max(1, round((p.end - p.start) / 60))
    detail = (f"Appears {compass(p.start_az)}, {p.max_alt:.0f}° high in the {compass(p.peak_az)}, "
              f"{'fades out' if p.fades else 'sets'} {compass(p.end_az)} · {mins} min")
    return Event("satellite", f"sat-{p.sat.norad}-{int(p.peak // 1200)}", f"{p.sat.name} pass", detail, p.start, p.end, p.peak)


def _aurora_events(sky: Sky) -> list[Event]:
    """One event per night where forecast Kp reaches what this place needs while it's dark."""
    out, seen = [], set()
    for day in range(4):
        night = night_for(sky.obs, sky.now + day * 86400)
        if not night or night.dark_start is None or int(night.middle) in seen:
            continue
        seen.add(int(night.middle))
        hits = [s for s in sky.kp if s.start < night.dark_end and s.start + 10800 > night.dark_start and s.kp >= sky.kp_needed]
        if not hits:
            continue
        start, end = max(hits[0].start, night.dark_start), min(hits[-1].start + 10800, night.dark_end)
        top = max(hits, key=lambda s: s.kp)
        scale = aurora.storm_scale(top.kp)
        out.append(Event("aurora", f"aurora-{int(night.middle // 86400)}", "Aurora possible",
                         f"Kp {top.kp:.1f}{f' ({scale} storm)' if scale else ''} forecast · you need about {sky.kp_needed:.0f}",
                         start, end, min(max(top.start + 5400, start), end)))
    return out


def build(s: Settings, now: float, *, clouds=None, kp=None, ovation=None, launch_data=None, orbits=None,
          passes: list[Pass] | None = None) -> Sky:
    """Pass `passes` to reuse ones already worked out; otherwise they come from `orbits` (norad -> tle)."""
    obs = Observer(s.lat, s.lon)
    sky = Sky(now, obs, night_for(obs, now), clouds=clouds, kp=kp or [], kp_needed=aurora.kp_needed(s.lat, s.lon),
              aurora_now=ovation, moon=moon_phase(now))
    if passes is None:
        passes = [p for info in SATELLITES if orbits and info.norad in orbits
                  for p in find_passes(info, orbits[info.norad], obs, now, 7)]
    sky.passes = sorted((p for p in passes if p.end > now and p.max_alt >= s.min_pass_alt), key=lambda p: p.start)
    sky.showers = meteors.calendar(obs, now)
    sky.launches = [x for x in (launch_data or []) if x.net > now - 3600]

    ev = [_satellite_event(p) for p in sky.passes]
    ev += _aurora_events(sky)
    for m in sky.showers:
        if m.night and m.rate >= 1:
            moon = "Moon down" if not m.moon_up else f"{m.moon_lit * 100:.0f}% Moon up"
            ev.append(Event("meteor", f"meteor-{m.shower.name}-{int(m.night.middle // 86400)}", f"{m.shower.name} peak",
                            f"Up to {m.rate:.0f} an hour from a dark spot · {moon}", m.start, m.end, m.best))
    for x in sky.launches:
        if x.in_sight and x.exact:
            ev.append(Event("launch", f"launch-{x.id}", x.name,
                            f"{x.location} · look {compass(x.bearing)}, {x.distance:.0f} km away", x.net, x.net + 600, x.net + 60))
    sky.events = sorted((_rate(e, clouds, s.max_cloud) for e in ev), key=lambda e: e.start)
    return sky


@dataclass
class Alert:
    key: str
    title: str
    body: str
    kind: str


def in_quiet_hours(s: Settings, hour: int) -> bool:
    if not s.quiet_enabled or s.quiet_from == s.quiet_to:
        return False
    if s.quiet_from < s.quiet_to:
        return s.quiet_from <= hour < s.quiet_to
    return hour >= s.quiet_from or hour < s.quiet_to


def due_alerts(sky: Sky, s: Settings, now: float, sent, hour: int) -> list[Alert]:
    """Alerts to show now. Nothing sky-related goes out unless the forecast says it's clear."""
    if in_quiet_hours(s, hour):
        return []
    out: list[Alert] = []

    def cloud_now(t: float) -> float | None:
        return sky.clouds.at(t) if sky.clouds else None

    def add(key: str, title: str, body: str, kind: str):
        if key not in sent:
            out.append(Alert(key, title, body, kind))

    for e in sky.events:
        if e.kind == "satellite" and s.alert_satellites:
            if e.start - s.satellite_lead_min * 60 <= now < e.end - 30:
                c = cloud_now(e.peak)
                if c is not None and c <= s.max_cloud:
                    left = round((e.start - now) / 60)
                    add(e.id, f"{e.title} {'now' if left <= 0 else f'in {left} min'}", f"{e.detail}. {c:.0f}% cloud.", e.kind)
        elif e.kind == "launch" and s.alert_launches:
            if e.start - s.launch_lead_min * 60 <= now < e.start + 120 and _is_go(sky, e.id):
                c = cloud_now(e.peak)
                if c is not None and c <= s.max_cloud:
                    left = round((e.start - now) / 60)
                    add(e.id, f"Launch {'now' if left <= 0 else f'in {left} min'}: {e.title}", f"{e.detail}. {c:.0f}% cloud.", e.kind)
        elif e.kind == "meteor" and s.alert_meteors:
            if e.start <= now < e.end - 1800 and _shower_rate(sky, e.id) >= s.min_meteor_rate:
                c = cloud_now(now)
                if c is not None and c <= s.max_cloud:
                    add(e.id, f"{e.title} and it's clear", f"{e.detail}. {c:.0f}% cloud right now.", e.kind)

    if s.alert_aurora and sky.night and sky.night.dark_start is not None and sky.night.dark_start <= now < sky.night.dark_end:
        slot = aurora.kp_at(sky.kp, now)
        chance = sky.aurora_now.nearby if sky.aurora_now and abs(sky.aurora_now.valid - now) < 5400 else 0
        strong = slot is not None and slot.kp >= max(sky.kp_needed, 3)
        c = cloud_now(now)
        if (chance >= s.min_aurora_chance or strong) and c is not None and c <= s.max_cloud:
            bits = ([f"{chance}% chance within sight"] if chance else []) + ([f"Kp {slot.kp:.1f}"] if slot else [])
            way = "north" if sky.obs.lat >= 0 else "south"
            add(f"aurora-now-{int(sky.night.middle // 86400)}", "Aurora may be visible now",
                f"{', '.join(bits)}, {c:.0f}% cloud. Look {way} from somewhere dark.", "aurora")

    if s.alert_webcasts:
        for x in sky.launches:
            if x.go and x.exact and x.net - s.launch_lead_min * 60 <= now < x.net:
                if s.alert_launches and x.in_sight and any(a.key == f"launch-{x.id}" for a in out):
                    continue
                add(f"webcast-{x.id}", f"Launch in {max(1, round((x.net - now) / 60))} min: {x.name}",
                    f"{x.provider}, from {x.location}. Too far to see from here." if not x.in_sight else f"{x.provider}, from {x.location}.",
                    "launch")
    return out


def _is_go(sky: Sky, event_id: str) -> bool:
    return any(x.go for x in sky.launches if f"launch-{x.id}" == event_id)


def _shower_rate(sky: Sky, event_id: str) -> float:
    return next((m.rate for m in sky.showers
                 if m.night and f"meteor-{m.shower.name}-{int(m.night.middle // 86400)}" == event_id), 0)


def headline(sky: Sky, s: Settings, clock) -> tuple[str, str]:
    """(verdict, one supporting line) for the top of the Tonight page. `clock` formats a time."""
    n = sky.night
    if n is None:
        return "No night right now", "The Sun doesn't set here at this time of year."
    begin, end = max(n.sunset, sky.now), n.sunrise
    if sky.clouds is None or sky.clouds.average(begin, end) is None:
        verdict = "Waiting for the cloud forecast"
    else:
        spells = sky.clouds.clear_spells(begin, end, s.max_cloud)
        total = sum(b - a for a, b in spells)
        if not spells:
            verdict = "Clouded out tonight"
        elif total >= 0.85 * (end - begin):
            verdict = "Clear all night"
        else:
            a, b = max(spells, key=lambda x: x[1] - x[0])
            verdict = (f"Clear until {clock(b)}" if a <= begin + 600 else
                       f"Clear from {clock(a)}" if b >= end - 600 else f"Clear {clock(a)} to {clock(b)}")
    good = [e for e in sky.tonight if e.sky == CLEAR]
    if good:
        e = good[0]
        line = f"Next up: {e.title} at {clock(max(e.start, sky.now))}" + (f", and {len(good) - 1} more" if len(good) > 1 else "")
    elif sky.tonight:
        line = f"{len(sky.tonight)} event{'s' if len(sky.tonight) != 1 else ''} tonight, but clouds may be in the way"
        if sky.clouds is None:
            line = f"{len(sky.tonight)} event{'s' if len(sky.tonight) != 1 else ''} tonight"
    else:
        line = "Nothing special overhead tonight"
    return verdict, line
