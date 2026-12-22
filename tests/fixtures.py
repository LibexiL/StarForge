"""One made-up but realistic evening, shared by the tests and the screenshots: Dec 21 2026, 6:30 PM in New Jersey."""

from datetime import datetime, timezone

LAT, LON, TZ = 40.36, -74.59, "America/New_York"
NOW = datetime(2026, 12, 21, 23, 30, tzinfo=timezone.utc).timestamp()


def _sum(line: str) -> str:
    line = line.ljust(68)[:68]
    return line + str(sum(int(c) if c.isdigit() else c == "-" for c in line) % 10)


def tle(norad: int, incl: float, node: float, mm: float, ma: float = 310.0) -> str:
    return "\r\n".join([
        "NAME",
        _sum(f"1 {norad:05d}U 98067A   26355.50000000  .00016717  00000-0  30000-3 0  999"),
        _sum(f"2 {norad:05d} {incl:8.4f} {node:8.4f} 0003000  50.0000 {ma:8.4f} {mm:11.8f}00000")])


TLES = {25544: tle(25544, 51.64, 150.0, 15.498, 330), 48274: tle(48274, 41.47, 60.0, 15.60), 20580: tle(20580, 28.47, 10.0, 15.25)}


def clouds(cover=None) -> dict:
    start = NOW - 86400 - NOW % 3600
    cover = cover or (lambda h: 70 if h < 1.2 else 12 if h < 7 else 85)
    hours = [start + 3600 * i for i in range(9 * 24)]
    return {"timezone": TZ, "hourly": {"time": hours, "cloud_cover": [cover((t - NOW) / 3600) for t in hours]}}


def kp(level=lambda h: 2.33 if h < 20 else 6.0 if h < 34 else 3.0) -> list:
    start = NOW - 3 * 86400 - NOW % 10800
    return [{"time_tag": datetime.fromtimestamp(start + 10800 * i, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
             "kp": level((start + 10800 * i - NOW) / 3600), "observed": "observed" if i < 24 else "predicted", "noaa_scale": None}
            for i in range(48)]


def ovation(chance=9) -> dict:
    stamp = datetime.fromtimestamp(NOW + 1800, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"Observation Time": stamp, "Forecast Time": stamp, "Data Format": "[Longitude, Latitude, Aurora]",
            "coordinates": [[lo, la, chance if la >= 46 else 0] for lo in range(360) for la in range(-90, 91)]}


def launch(i=1, hours=3.0, status=1, lat="37.833", lon="-75.488", precision="Minute", name="Electron | Test Flight", place="Wallops Flight Facility, Virginia, USA", who="Rocket Lab") -> dict:
    return {"id": f"id-{i}", "name": name, "net": datetime.fromtimestamp(NOW + hours * 3600, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "net_precision": {"id": 1, "name": precision}, "status": {"id": status, "abbrev": {1: "Go", 2: "TBD", 3: "Success"}.get(status, "?")},
            "launch_service_provider": {"name": who}, "pad": {"name": "LC-2", "latitude": lat, "longitude": lon, "location": {"name": place}},
            "mission": {"type": "Technology"}}


def launches() -> dict:
    return {"results": [launch(), launch(2, 30, 1, "28.56", "-80.58", name="Falcon 9 | Starlink Group", place="Cape Canaveral SFS, FL, USA", who="SpaceX"),
                        launch(3, 200, 2, "40.96", "100.3", "Day", "Long March 2D | Payload", "Jiuquan Satellite Launch Center, China", "CASC"),
                        launch(4, -2, 3)]}
