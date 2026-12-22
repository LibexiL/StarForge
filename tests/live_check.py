"""Downloads every real source once and reads it with the app's own code. Not part of pytest, since servers have bad days."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from starforge import aurora, launches, sources, weather  # noqa: E402
from starforge.astro import Observer  # noqa: E402

LAT, LON = 40.36, -74.59
store, bad = sources.Store(), 0
readers = {"clouds": weather.parse, "kp": aurora.parse_kp, "ovation": lambda d: aurora.parse_ovation(d, LAT, LON),
           "launches": lambda d: launches.parse(d, Observer(LAT, LON))}
for s in sources.ALL:
    store.fetch(s, LAT, LON)
    data = store.get(s, LAT, LON)
    try:
        if data is None:
            raise RuntimeError(store.errors.get(s.key, "no data"))
        got = readers.get(s.key, lambda d: d.splitlines()[0])(data)
        print("ok  ", s.key, "-", f"{len(got)} items" if isinstance(got, list) else str(got)[:110])
    except Exception as e:
        bad += 1
        print("FAIL", s.key, "-", type(e).__name__, e)
try:
    print("ok   search -", sources.search_places("Princeton")[0])
except Exception as e:
    bad += 1
    print("FAIL search -", e)
sys.exit(bool(bad))
