"""Paths and user settings."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from . import APP_NAME


def data_dir() -> Path:
    """%LOCALAPPDATA%\\StarForge on Windows. STARFORGE_HOME overrides it (used by tests)."""
    override = os.environ.get("STARFORGE_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / APP_NAME
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def cache_dir() -> Path:
    p = data_dir() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path: Path, data) -> None:
    """Write atomically so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


@dataclass
class Settings:
    # Place. lat/lon stay None until the user picks one.
    place: str = ""
    lat: float | None = None
    lon: float | None = None
    tz: str = ""
    # What counts as clear, in percent cloud cover
    max_cloud: int = 35
    # Alerts
    alert_satellites: bool = True
    alert_aurora: bool = True
    alert_meteors: bool = True
    alert_launches: bool = True
    alert_webcasts: bool = False
    satellite_lead_min: int = 10
    launch_lead_min: int = 15
    min_pass_alt: int = 25
    min_meteor_rate: int = 10
    min_aurora_chance: int = 30
    quiet_enabled: bool = False
    quiet_from: int = 0   # hour
    quiet_to: int = 7
    # App
    start_with_windows: bool = True
    close_to_tray: bool = True
    clock_24h: bool = False
    scene: str = "match"   # "match" follows the category, or a name from ui/scenes.py
    motion: bool = True
    # Updates: "auto" installs by itself, "notify" asks first, "off" never checks
    update_mode: str = "auto"

    @property
    def has_place(self) -> bool:
        return self.lat is not None and self.lon is not None

    @classmethod
    def load(cls) -> "Settings":
        raw = read_json(data_dir() / "settings.json", {})
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known}) if isinstance(raw, dict) else cls()

    def save(self) -> None:
        write_json(data_dir() / "settings.json", asdict(self))
