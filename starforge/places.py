"""Times shown in the chosen place's time zone, so a cabin two zones away still reads right."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo


def place_time(t: float, tz: str) -> datetime:
    try:
        return datetime.fromtimestamp(t, ZoneInfo(tz)) if tz else datetime.fromtimestamp(t)
    except (KeyError, ValueError, OSError):
        return datetime.fromtimestamp(t)


def clock(t: float, tz: str, h24: bool = False) -> str:
    d = place_time(t, tz)
    return d.strftime("%H:%M") if h24 else d.strftime("%I:%M %p").lstrip("0")


def day(t: float, tz: str, now: float) -> str:
    d, n = place_time(t, tz).date(), place_time(now, tz).date()
    gap = (d - n).days
    if gap in (0, 1):
        return ("Today", "Tomorrow")[gap]
    return d.strftime("%A") if 1 < gap < 7 else f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if d.year != n.year else "")


def countdown(seconds: float) -> str:
    s = int(max(0, seconds))
    if s >= 2 * 86400:
        return f"{round(s / 86400)} days"
    if s >= 3600:
        return f"{s // 3600}h {s % 3600 // 60:02d}m"
    return f"{s // 60}m" if s >= 60 else "under a minute"
