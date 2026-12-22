"""Rocket launches from The Space Devs' Launch Library."""

from __future__ import annotations

from dataclasses import dataclass

from .astro import Observer, bearing, distance_km
from .aurora import utc


@dataclass
class Launch:
    id: str
    name: str
    net: float          # liftoff, "no earlier than"
    exact: bool         # the time is firm to the minute or so, not just a day or month
    status: str
    go: bool
    provider: str
    pad: str
    location: str
    lat: float | None
    lon: float | None
    mission: str
    distance: float | None = None
    bearing: float = 0.0
    in_sight: bool = False  # could be seen from here in a clear sky


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse(data: dict, obs: Observer) -> list[Launch]:
    out = []
    for r in data["results"]:
        if not r.get("net"):
            continue
        status, pad, mission = r.get("status") or {}, r.get("pad") or {}, r.get("mission") or {}
        if status.get("id") in (3, 4, 7):  # already flown
            continue
        lch = Launch(
            id=str(r["id"]), name=r.get("name") or "Launch", net=utc(r["net"]),
            exact=(r.get("net_precision") or {}).get("name") in ("Second", "Minute"),
            status=status.get("abbrev") or "", go=status.get("id") in (1, 6),
            provider=(r.get("launch_service_provider") or {}).get("name") or "",
            pad=pad.get("name") or "", location=(pad.get("location") or {}).get("name") or "",
            lat=_num(pad.get("latitude")), lon=_num(pad.get("longitude")),
            mission=mission.get("type") or "")
        if lch.lat is not None and lch.lon is not None:
            lch.distance = distance_km(obs.lat, obs.lon, lch.lat, lch.lon)
            lch.bearing = bearing(obs.lat, obs.lon, lch.lat, lch.lon)
            # The plume clears the horizon much farther away at night than in daylight.
            lch.in_sight = lch.distance < (1000 if obs.sun_alt(lch.net) < -4 else 150)
        out.append(lch)
    return sorted(out, key=lambda x: x.net)
