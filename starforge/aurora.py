"""Aurora: NOAA's Kp forecast and OVATION model, read for one place."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from .astro import cosd, distance_km, sind

POLE_LAT, POLE_LON = 80.8, -72.8  # north geomagnetic pole, 2025
VIEW_KM = 700  # aurora this far off still shows above the horizon


def utc(text: str) -> float:
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()


def magnetic_latitude(lat: float, lon: float) -> float:
    return math.degrees(math.asin(sind(lat) * sind(POLE_LAT) + cosd(lat) * cosd(POLE_LAT) * cosd(lon - POLE_LON)))


def kp_needed(lat: float, lon: float) -> float:
    """Rough Kp for aurora low on the horizon. Can be over 9, meaning practically never."""
    return max(0.0, (61.5 - abs(magnetic_latitude(lat, lon))) / 2.05)


def storm_scale(kp: float) -> str:
    level = int(kp + 0.34) - 4  # 4.67 counts as Kp 5, which is how NOAA rounds
    return f"G{min(5, level)}" if level >= 1 else ""


@dataclass(frozen=True)
class KpSlot:
    start: float  # each slot covers 3 hours
    kp: float
    kind: str     # observed, estimated or predicted


def parse_kp(data) -> list[KpSlot]:
    """Accepts rows as objects (current) or as arrays under a header row (older format)."""
    if data and isinstance(data[0], list):
        data = [dict(zip(data[0], row)) for row in data[1:]]
    out = [KpSlot(utc(r["time_tag"]), float(r["kp"]), r.get("observed") or "") for r in data if r.get("kp") is not None]
    if not out:
        raise ValueError("no Kp values in the answer")
    return sorted(out, key=lambda s: s.start)


def kp_at(slots: list[KpSlot], t: float) -> KpSlot | None:
    """The slot covering t. NOAA's file sometimes has a gap around now, so the last one from 6 hours back will do."""
    return next((s for s in reversed(slots) if s.start <= t < s.start + 21600), None)


@dataclass
class AuroraNow:
    valid: float
    overhead: int  # percent
    nearby: int    # best chance within sight


def nearby_cells(lat: float, lon: float) -> set[tuple[int, int]]:
    cells = set()
    for la in range(max(-90, math.floor(lat) - 8), min(90, math.ceil(lat) + 8) + 1):
        for lo in range(360):
            if distance_km(lat, lon, la, lo) <= VIEW_KM:
                cells.add((lo, la))
    return cells


def parse_ovation(data: dict, lat: float, lon: float) -> AuroraNow:
    near = nearby_cells(lat, lon)
    here = (round(lon % 360) % 360, round(lat))
    overhead = nearby = 0
    for lo, la, chance in data["coordinates"]:
        if (lo, la) in near:
            nearby = max(nearby, chance)
        if (lo, la) == here:
            overhead = chance
    return AuroraNow(utc(data["Forecast Time"]), int(overhead), int(nearby))
