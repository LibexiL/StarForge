"""Downloads the live data and keeps the last good copy of each on disk."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

import requests

from . import APP_REPO, __version__
from .config import cache_dir, read_json, write_json
from .satellites import SATELLITES, parse_tle

HEADERS = {"User-Agent": f"StarForge/{__version__} (github.com/{APP_REPO})"}


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    url: str
    every: int     # seconds between downloads
    stale: int     # older than this and it isn't trusted for alerts


CLOUDS = Source("clouds", "Cloud forecast (Open-Meteo)",
                "https://api.open-meteo.com/v1/forecast?latitude={lat:.3f}&longitude={lon:.3f}"
                "&hourly=cloud_cover&forecast_days=8&past_days=1&timeformat=unixtime&timezone=auto", 1800, 6 * 3600)
KP = Source("kp", "Kp forecast (NOAA SWPC)",
            "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json", 900, 12 * 3600)
OVATION = Source("ovation", "Aurora model (NOAA SWPC)",
                 "https://services.swpc.noaa.gov/json/ovation_aurora_latest.json", 600, 2 * 3600)
LAUNCHES = Source("launches", "Launches (The Space Devs)",
                  "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=25", 1800, 6 * 3600)
ORBITS = {s.norad: Source(f"tle-{s.norad}", f"{s.name} orbit (CelesTrak)",
                          f"https://celestrak.org/NORAD/elements/gp.php?CATNR={s.norad}&FORMAT=TLE", 12 * 3600, 10 * 86400)
          for s in SATELLITES}
ALL = [CLOUDS, KP, OVATION, LAUNCHES, *ORBITS.values()]


class Store:
    """The newest copy of each source, with when it was fetched."""

    def __init__(self):
        self.items: dict[str, dict] = {}
        self.errors: dict[str, str] = {}
        self._retry: dict[str, float] = {}
        for s in ALL:
            got = read_json(cache_dir() / f"{s.key}.json", None)
            if isinstance(got, dict) and "at" in got and "data" in got:
                self.items[s.key] = got

    def _url(self, s: Source, lat: float, lon: float) -> str:
        return s.url.format(lat=lat, lon=lon) if s is CLOUDS else s.url

    def get(self, s: Source, lat: float, lon: float):
        """Data for this place, or None if we have none or it's too old to trust."""
        it = self.items.get(s.key)
        if not it or it.get("url") != self._url(s, lat, lon) or time.time() - it["at"] > s.stale:
            return None
        return it["data"]

    def due(self, s: Source, lat: float, lon: float, now: float) -> bool:
        if now < self._retry.get(s.key, 0):
            return False
        it = self.items.get(s.key)
        return not it or it.get("url") != self._url(s, lat, lon) or not 0 <= now - it["at"] < s.every

    def fetch(self, s: Source, lat: float, lon: float) -> None:
        """Blocking. Never raises: problems are kept in `errors` and the old copy stays in use."""
        url = self._url(s, lat, lon)
        try:
            r = requests.get(url, headers=HEADERS, timeout=25)
            if r.status_code == 429:
                raise RuntimeError("the server asked us to slow down")
            if not r.ok:
                raise RuntimeError(f"the server answered {r.status_code}")
            data = "\n".join(parse_tle(r.text)) if s.key.startswith("tle-") else r.json()
        except (requests.RequestException, RuntimeError, ValueError, json.JSONDecodeError) as e:
            self.errors[s.key] = "couldn't connect" if isinstance(e, requests.ConnectionError) else str(e)
            self._retry[s.key] = time.time() + (1800 if "slow down" in str(e) else 300)
            return
        self.errors.pop(s.key, None)
        self._retry.pop(s.key, None)
        self.items[s.key] = {"at": time.time(), "url": url, "data": data}
        try:
            write_json(cache_dir() / f"{s.key}.json", self.items[s.key])
        except OSError:
            pass  # still usable from memory

    def refresh(self, lat: float, lon: float, force: bool = False) -> None:
        now = time.time()
        for s in ALL:
            it = self.items.get(s.key)
            recent = it and it.get("url") == self._url(s, lat, lon) and 0 <= now - it["at"] < 120
            if self.due(s, lat, lon, now) or (force and not recent and not s.key.startswith("tle-") and s is not LAUNCHES):
                self.fetch(s, lat, lon)


def search_places(text: str) -> list[dict]:
    r = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                     params={"name": text, "count": 8, "language": "en", "format": "json"}, headers=HEADERS, timeout=15)
    r.raise_for_status()
    out = []
    for p in r.json().get("results") or []:
        parts = [p["name"], p.get("admin1") or "", p.get("country_code") or ""]
        out.append({"name": ", ".join(x for x in dict.fromkeys(parts) if x), "lat": p["latitude"], "lon": p["longitude"],
                    "tz": p.get("timezone") or ""})
    return out
