"""Meteor showers: when they peak, and how many you might see from here."""

from __future__ import annotations

from dataclasses import dataclass

from .astro import Night, Observer, moon_phase, night_for, sind, solar_longitude_j2000


@dataclass(frozen=True)
class Shower:
    name: str
    peak_lon: float   # solar longitude (J2000) at the peak
    zhr: int          # meteors an hour in a perfect sky with the radiant overhead
    ra: float
    dec: float
    speed: int        # km/s
    falloff: float    # how fast the rate drops away from the peak, per degree of solar longitude
    parent: str


# From the International Meteor Organization's working list; typical years, not outbursts.
SHOWERS = [
    Shower("Quadrantids", 283.15, 80, 230, 49, 41, 1.8, "asteroid 2003 EH1"),
    Shower("Lyrids", 32.32, 18, 271, 34, 49, 0.22, "comet Thatcher"),
    Shower("Eta Aquariids", 45.5, 50, 338, -1, 66, 0.08, "comet Halley"),
    Shower("Southern Delta Aquariids", 127.6, 25, 340, -16, 41, 0.09, "comet 96P/Machholz"),
    Shower("Perseids", 140.0, 100, 48, 58, 59, 0.20, "comet Swift-Tuttle"),
    Shower("Orionids", 208.0, 20, 95, 16, 66, 0.12, "comet Halley"),
    Shower("Leonids", 235.27, 10, 152, 22, 71, 0.39, "comet Tempel-Tuttle"),
    Shower("Geminids", 262.2, 150, 112, 33, 35, 0.39, "asteroid Phaethon"),
    Shower("Ursids", 270.7, 10, 217, 76, 33, 0.61, "comet Tuttle"),
]


@dataclass
class ShowerNight:
    shower: Shower
    peak: float          # when the shower itself peaks
    night: Night | None  # the best night here
    start: float         # best watching window
    end: float
    best: float
    rate: float          # an hour, dark site, clear sky, at `best`
    moon_lit: float      # 0-1
    moon_up: bool        # at `best`


def peak_time(shower: Shower, after: float) -> float:
    """First time after `after` that the Sun reaches the shower's peak longitude."""
    t = after + ((shower.peak_lon - solar_longitude_j2000(after)) % 360) / 360 * 365.2564 * 86400
    for _ in range(6):
        diff = (shower.peak_lon - solar_longitude_j2000(t) + 180) % 360 - 180
        t += diff / 0.98565 * 86400
    return t


def rate_at(shower: Shower, obs: Observer, t: float, peak: float) -> float:
    alt = obs.altaz(shower.ra, shower.dec, t)[0]
    if alt <= 0 or obs.sun_alt(t) > -12:
        return 0.0
    activity = 10 ** (-shower.falloff * abs(t - peak) / 86400 * 0.98565)
    # Moonlight hides the faint ones. Limiting magnitude 6.5 with no Moon, about 4.5 under a high full Moon.
    malt = obs.moon_alt(t)
    lost = 2.0 * moon_phase(t)[1] ** 1.5 * min(1, max(0, sind(malt)) * 1.6) if malt > 0 else 0
    return shower.zhr * activity * sind(alt) * 2.3 ** -lost


def plan(shower: Shower, obs: Observer, after: float) -> ShowerNight:
    """The best night for the shower's next peak. Looks back two days so a peak just past still counts tonight."""
    peak = peak_time(shower, after - 2 * 86400)
    best = None
    for offset in (-1, 0, 1):
        night = night_for(obs, peak + offset * 86400)
        if night is None or night.sunrise < after:
            continue
        samples = []
        t = night.sunset
        while t < night.sunrise:
            samples.append((rate_at(shower, obs, t, peak), t))
            t += 900
        top, when = max(samples)
        if best is None or top > best[0]:
            best = (top, when, night, samples)
    if best is None:
        if peak < after:  # this year's is over; plan the next one
            return plan(shower, obs, after + 30 * 86400)
        return ShowerNight(shower, peak, None, peak, peak, peak, 0.0, moon_phase(peak)[1], False)
    top, when, night, samples = best
    good = [t for r, t in samples if r >= max(0.5, top * 0.5)] or [when]
    return ShowerNight(shower, peak, night, good[0], good[-1] + 900, when, top, moon_phase(when)[1], obs.moon_alt(when) > 0)


def calendar(obs: Observer, after: float) -> list[ShowerNight]:
    return sorted((plan(s, obs, after) for s in SHOWERS), key=lambda n: n.start)
