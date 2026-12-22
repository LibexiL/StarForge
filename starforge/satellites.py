"""Finds passes you can actually see: up high, lit by the Sun, while it's dark on the ground."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from sgp4.api import Satrec

from .astro import EARTH_R, Observer, cosd, jd, sind, sun_equ

MIN_ALT = 10.0
SKY_DARK = -5.0  # Sun altitude below which bright satellites show


@dataclass(frozen=True)
class SatInfo:
    norad: int
    name: str
    magnitude: float  # at 1000 km, half lit; approximate


SATELLITES = [
    SatInfo(25544, "ISS", -1.8),
    SatInfo(48274, "Tiangong", 0.0),
    SatInfo(20580, "Hubble", 2.2),
]


@dataclass
class Pass:
    sat: SatInfo
    start: float
    end: float
    peak: float
    max_alt: float
    start_az: float
    peak_az: float
    end_az: float
    magnitude: float
    track: list[tuple[float, float, float]]  # time, altitude, azimuth
    fades: bool  # ends by entering the Earth's shadow, not by setting


def parse_tle(text: str) -> tuple[str, str]:
    lines = [ln.rstrip() for ln in text.splitlines()]
    one = next((ln for ln in lines if ln.startswith("1 ")), "")
    two = next((ln for ln in lines if ln.startswith("2 ")), "")
    if len(one) != 69 or len(two) != 69:
        raise ValueError("no orbit data in the answer")
    for ln in (one, two):
        total = sum(int(c) if c.isdigit() else c == "-" for c in ln[:68])
        if str(total % 10) != ln[68]:
            raise ValueError("orbit data failed its checksum")
    return one, two


def tle_epoch(line1: str) -> float:
    yy, day = int(line1[18:20]), float(line1[20:32])
    year = 2000 + yy if yy < 57 else 1900 + yy
    return datetime(year, 1, 1, tzinfo=timezone.utc).timestamp() + (day - 1) * 86400


def _sun_vec(t: float) -> tuple[float, float, float]:
    ra, dec = sun_equ(t)
    return cosd(dec) * cosd(ra), cosd(dec) * sind(ra), sind(dec)


def _sunlit(pos, sun) -> bool:
    along = sum(p * s for p, s in zip(pos, sun))
    if along >= 0:
        return True
    return math.sqrt(max(0, sum(p * p for p in pos) - along * along)) > EARTH_R


class _Tracker:
    def __init__(self, line1: str, line2: str, obs: Observer):
        self.sat, self.obs = Satrec.twoline2rv(line1, line2), obs

    def position(self, t: float):
        j = jd(t)
        whole = math.floor(j)
        err, pos, _ = self.sat.sgp4(whole, j - whole)
        return None if err else pos

    def visible(self, t: float) -> tuple[bool, float, float, float]:
        pos = self.position(t)
        if pos is None:
            return False, -90, 0, 0
        alt, az, rng = self.obs.look(pos, t)
        return alt >= MIN_ALT and _sunlit(pos, _sun_vec(t)) and self.obs.sun_alt(t) < SKY_DARK, alt, az, rng

    def magnitude(self, t: float, std: float) -> float:
        pos = self.position(t)
        o = self.obs.inertial(t)
        to_obs = [o[i] - pos[i] for i in range(3)]
        rng = math.sqrt(sum(x * x for x in to_obs))
        phase_cos = sum(a * b for a, b in zip(to_obs, _sun_vec(t))) / rng
        lit = max(0.02, (1 + phase_cos) / 2)
        return std - 15.75 + 2.5 * math.log10(rng * rng / lit)

    def edge(self, inside: float, outside: float) -> float:
        while abs(outside - inside) > 0.5:
            mid = (inside + outside) / 2
            if self.visible(mid)[0]:
                inside = mid
            else:
                outside = mid
        return inside


def find_passes(info: SatInfo, tle: tuple[str, str], obs: Observer, start: float, days: float = 7) -> list[Pass]:
    tr = _Tracker(tle[0], tle[1], obs)
    out: list[Pass] = []
    step, end = 20.0, start + days * 86400
    # Begin a little early so a pass already in progress keeps its real start time.
    t, run = start - 900, []
    while t < end:
        if not run and obs.sun_alt(t) >= SKY_DARK + 3:
            t += 600  # broad daylight: the Sun can't drop 3 degrees in 10 minutes
            continue
        ok = tr.visible(t)[0]
        if ok:
            run.append(t)
        elif run:
            p = _finish(tr, info, run, step)
            if p.end > start:
                out.append(p)
            run = []
        t += step
    return out


def _finish(tr: _Tracker, info: SatInfo, run: list[float], step: float) -> Pass:
    a, b = tr.edge(run[0], run[0] - step), tr.edge(run[-1], run[-1] + step)
    n = max(8, int((b - a) / 10))
    track = []
    for i in range(n + 1):
        t = a + (b - a) * i / n
        _, alt, az, _ = tr.visible(t)
        track.append((t, alt, az))
    peak = max(track, key=lambda x: x[1])
    return Pass(info, a, b, peak[0], peak[1], track[0][2], peak[2], track[-1][2],
                tr.magnitude(peak[0], info.magnitude), track, track[-1][1] > MIN_ALT + 1)
