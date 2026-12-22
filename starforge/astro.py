"""Sun, Moon and coordinate math. Times are unix seconds, angles are degrees.

Formulas follow Meeus, "Astronomical Algorithms", shortened to what's useful
here: the Sun is good to about 0.01 degrees and the Moon to about 0.2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

EARTH_R = 6378.137
_F = 1 / 298.257223563
_E2 = _F * (2 - _F)
COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def sind(x): return math.sin(math.radians(x))
def cosd(x): return math.cos(math.radians(x))


def jd(t: float) -> float:
    return t / 86400 + 2440587.5


def days2000(t: float) -> float:
    return jd(t) - 2451545.0


def gmst(t: float) -> float:
    d = days2000(t)
    return (280.46061837 + 360.98564736629 * d) % 360


def compass(az: float) -> str:
    return COMPASS[int((az % 360) / 22.5 + 0.5) % 16]


def obliquity(t: float) -> float:
    return 23.4393 - 3.563e-7 * days2000(t)


def ecl_to_equ(lon: float, lat: float, t: float) -> tuple[float, float]:
    e = obliquity(t)
    ra = math.degrees(math.atan2(sind(lon) * cosd(e) - math.tan(math.radians(lat)) * sind(e), cosd(lon))) % 360
    dec = math.degrees(math.asin(sind(lat) * cosd(e) + cosd(lat) * sind(e) * sind(lon)))
    return ra, dec


def sun_longitude(t: float) -> float:
    """Apparent ecliptic longitude, equinox of date."""
    T = (days2000(t) + 69 / 86400) / 36525
    L = 280.46646 + 36000.76983 * T
    M = 357.52911 + 35999.05029 * T
    C = (1.914602 - 0.004817 * T) * sind(M) + 0.019993 * sind(2 * M) + 0.000289 * sind(3 * M)
    return (L + C - 0.00569 - 0.00478 * sind(125.04 - 1934.136 * T)) % 360


def solar_longitude_j2000(t: float) -> float:
    """What meteor shower tables use."""
    return (sun_longitude(t) - 0.0139697 * days2000(t) / 365.25) % 360


def sun_equ(t: float) -> tuple[float, float]:
    return ecl_to_equ(sun_longitude(t), 0.0, t)


def moon_ecl(t: float) -> tuple[float, float]:
    d = days2000(t) + 69 / 86400
    L = 218.3164477 + 13.17639648 * d
    D = 297.8501921 + 12.19074912 * d
    M = 357.5291092 + 0.98560028 * d
    Mp = 134.9633964 + 13.06499295 * d
    F = 93.2720950 + 13.22935024 * d
    lon = (L + 6.2888 * sind(Mp) + 1.2740 * sind(2 * D - Mp) + 0.6583 * sind(2 * D) + 0.2136 * sind(2 * Mp)
           - 0.1851 * sind(M) - 0.1143 * sind(2 * F) + 0.0588 * sind(2 * D - 2 * Mp)
           + 0.0571 * sind(2 * D - M - Mp) + 0.0533 * sind(2 * D + Mp) + 0.0458 * sind(2 * D - M)
           - 0.0409 * sind(M - Mp) - 0.0347 * sind(D) - 0.0304 * sind(M + Mp))
    lat = (5.1281 * sind(F) + 0.2806 * sind(Mp + F) + 0.2777 * sind(Mp - F) + 0.1732 * sind(2 * D - F)
           + 0.0554 * sind(2 * D - Mp + F) + 0.0463 * sind(2 * D - Mp - F) + 0.0326 * sind(2 * D + F))
    return lon % 360, lat


def moon_equ(t: float) -> tuple[float, float]:
    return ecl_to_equ(*moon_ecl(t), t)


def moon_phase(t: float) -> tuple[float, float]:
    """(phase angle 0-360 with 0 = new and 180 = full, illuminated fraction 0-1)."""
    lon, lat = moon_ecl(t)
    diff = (lon - sun_longitude(t)) % 360
    return diff, (1 - cosd(lat) * cosd(diff)) / 2


def moon_name(phase: float) -> str:
    names = ["New moon", "Waxing crescent", "First quarter", "Waxing gibbous",
             "Full moon", "Waning gibbous", "Last quarter", "Waning crescent"]
    for i, center in enumerate((0, 90, 180, 270)):
        if abs((phase - center + 180) % 360 - 180) < 7:
            return names[i * 2]
    return names[int(phase // 90) * 2 + 1]


@dataclass(frozen=True)
class Observer:
    lat: float
    lon: float

    def altaz(self, ra: float, dec: float, t: float) -> tuple[float, float]:
        h = gmst(t) + self.lon - ra
        alt = math.degrees(math.asin(max(-1, min(1, sind(self.lat) * sind(dec) + cosd(self.lat) * cosd(dec) * cosd(h)))))
        az = math.degrees(math.atan2(-cosd(dec) * sind(h), sind(dec) * cosd(self.lat) - cosd(dec) * cosd(h) * sind(self.lat)))
        return alt, az % 360

    def sun_alt(self, t: float) -> float:
        return self.altaz(*sun_equ(t), t)[0]

    def moon_alt(self, t: float) -> float:
        alt = self.altaz(*moon_equ(t), t)[0]
        return alt - 0.95 * cosd(alt)  # parallax: we're not at the Earth's center

    def inertial(self, t: float) -> tuple[float, float, float]:
        """Position in km in the same frame sgp4 uses."""
        n = EARTH_R / math.sqrt(1 - _E2 * sind(self.lat) ** 2)
        th = gmst(t) + self.lon
        return n * cosd(self.lat) * cosd(th), n * cosd(self.lat) * sind(th), n * (1 - _E2) * sind(self.lat)

    def look(self, pos: tuple[float, float, float], t: float) -> tuple[float, float, float]:
        """(altitude, azimuth, range km) of an inertial position."""
        o = self.inertial(t)
        dx, dy, dz = (pos[i] - o[i] for i in range(3))
        th, la = gmst(t) + self.lon, self.lat
        east = -sind(th) * dx + cosd(th) * dy
        north = -sind(la) * cosd(th) * dx - sind(la) * sind(th) * dy + cosd(la) * dz
        up = cosd(la) * cosd(th) * dx + cosd(la) * sind(th) * dy + sind(la) * dz
        rng = math.sqrt(dx * dx + dy * dy + dz * dz)
        return math.degrees(math.asin(up / rng)), math.degrees(math.atan2(east, north)) % 360, rng


def distance_km(lat1, lon1, lat2, lon2) -> float:
    a = sind((lat2 - lat1) / 2) ** 2 + cosd(lat1) * cosd(lat2) * sind((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(min(1, math.sqrt(a)))


def bearing(lat1, lon1, lat2, lon2) -> float:
    d = lon2 - lon1
    return math.degrees(math.atan2(sind(d) * cosd(lat2), cosd(lat1) * sind(lat2) - sind(lat1) * cosd(lat2) * cosd(d))) % 360


@dataclass(frozen=True)
class Night:
    """Sunset to sunrise. dark_start/dark_end bound the time the Sun is 12 degrees down, if it gets there."""
    sunset: float
    sunrise: float
    dark_start: float | None
    dark_end: float | None

    @property
    def middle(self) -> float:
        return (self.sunset + self.sunrise) / 2


def _crossings(obs: Observer, start: float, end: float, limit: float, step: float = 600):
    """Times the Sun crosses `limit`, as (time, going_down)."""
    out = []
    prev_t, prev = start, obs.sun_alt(start) - limit
    t = start + step
    while t <= end:
        cur = obs.sun_alt(t) - limit
        if (prev > 0) != (cur > 0):
            lo, hi = prev_t, t
            while hi - lo > 1:
                mid = (lo + hi) / 2
                if (obs.sun_alt(mid) - limit > 0) == (prev > 0):
                    lo = mid
                else:
                    hi = mid
            out.append((hi, prev > 0))
        prev_t, prev = t, cur
        t += step
    return out


def night_for(obs: Observer, t: float) -> Night | None:
    """The night in progress at t, or the next one. None when the Sun won't set within a day (polar summer).

    In polar winter, when the Sun never rises, a full 24 hours around t is used.
    """
    marks = _crossings(obs, t - 86400, t + 2 * 86400, -0.833)
    sunset = sunrise = None
    for when, down in marks:
        if down:
            sunset = when
        elif sunset is not None and when > t:
            sunrise = when
            break
    if sunset is None or sunrise is None or sunset > t + 86400:
        if obs.sun_alt(t) < -0.833:
            sunset = sunset if sunset is not None and sunset <= t else t - 43200
            sunrise = sunset + 86400 if sunset > t - 43200 else t + 43200
        else:
            return None
    dark = [x for x in _crossings(obs, sunset, sunrise, -12.0)]
    ds = next((x for x, down in dark if down), None)
    de = next((x for x, down in reversed(dark) if not down), None)
    # Polar night: it's already dark at the edges, whatever the Sun does around noon.
    if obs.sun_alt(sunset) < -12:
        ds = sunset
    if obs.sun_alt(sunrise) < -12:
        de = sunrise
    if ds is None or de is None:
        ds = de = None
    return Night(sunset, sunrise, ds, de)
