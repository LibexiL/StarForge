"""Hourly cloud cover from Open-Meteo."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass


@dataclass
class Clouds:
    times: list[float]
    cover: list[float]
    tz: str = ""

    def at(self, t: float) -> float | None:
        """Percent cloud at t, or None outside the forecast."""
        if len(self.times) < 2 or not self.times[0] <= t <= self.times[-1]:
            return None
        i = min(bisect_right(self.times, t) - 1, len(self.times) - 2)
        f = (t - self.times[i]) / (self.times[i + 1] - self.times[i])
        return self.cover[i] * (1 - f) + self.cover[i + 1] * f

    def average(self, start: float, end: float) -> float | None:
        n = max(1, int((end - start) / 1800))
        got = [self.at(start + (end - start) * i / n) for i in range(n + 1)]
        got = [g for g in got if g is not None]
        return sum(got) / len(got) if got else None

    def clear_spells(self, start: float, end: float, limit: float) -> list[tuple[float, float]]:
        spells, t, begun = [], start, None
        while t <= end:
            c = self.at(t)
            if c is not None and c <= limit:
                begun = t if begun is None else begun
            elif begun is not None:
                spells.append((begun, t))
                begun = None
            t += 600
        if begun is not None:
            spells.append((begun, end))
        return [s for s in spells if s[1] - s[0] >= 1800]


def parse(data: dict) -> Clouds:
    h = data["hourly"]
    pairs = [(float(t), float(c)) for t, c in zip(h["time"], h["cloud_cover"]) if c is not None]
    if len(pairs) < 2:
        raise ValueError("no cloud forecast in the answer")
    return Clouds([p[0] for p in pairs], [p[1] for p in pairs], data.get("timezone") or "")
