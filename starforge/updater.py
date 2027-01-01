"""StarGazer updating itself from its GitHub releases.

It downloads the new installer, checks it against the SHA-256 GitHub publishes for it, and runs it
silently. The installer closes StarGazer, replaces the files and starts it again. The portable zip
can't be replaced that way, so there it only points at the download page.
"""

from __future__ import annotations

import fnmatch
import hashlib
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests
from packaging.version import InvalidVersion, Version

from . import APP_REPO, __version__
from .config import data_dir, read_json, write_json
from .system import is_frozen

LATEST = f"https://api.github.com/repos/{APP_REPO}/releases/latest"
PAGE = f"https://github.com/{APP_REPO}/releases/latest"
SETUP = ("StarForge-Setup-*.exe", "StarGazer-Setup-*.exe")   # the second is for when the repo takes the new name
DOWNLOADS = (f"https://github.com/{APP_REPO}/", "https://github.com/LibexiL/StarGazer/")
MAX_TRIES = 2  # automatic installs of one version before it waits for a click


class UpdateError(Exception):
    pass


@dataclass
class Update:
    version: str
    notes: str
    page: str
    url: str
    name: str
    size: int
    sha256: str


def is_newer(candidate: str, installed: str = __version__) -> bool:
    try:
        return Version(candidate.lstrip("vV")) > Version(installed)
    except InvalidVersion:
        return False


def read_release(r: dict) -> Update | None:
    """The update in a GitHub release, or None if it's not newer or has no installer yet."""
    tag = r.get("tag_name") or ""
    if r.get("draft") or r.get("prerelease") or not is_newer(tag):
        return None
    asset = next((a for a in r.get("assets", []) if any(fnmatch.fnmatch(a["name"], p) for p in SETUP)), None)
    if not asset or not asset["browser_download_url"].startswith(DOWNLOADS):
        return None
    digest = asset.get("digest") or ""
    return Update(tag.lstrip("vV"), r.get("body") or "", r.get("html_url") or PAGE, asset["browser_download_url"],
                  Path(asset["name"]).name, int(asset.get("size") or 0),
                  digest[7:].lower() if digest.startswith("sha256:") else "")


def check() -> Update | None:
    try:
        r = requests.get(LATEST, timeout=15, headers={"Accept": "application/vnd.github+json",
                                                      "User-Agent": f"StarForge/{__version__}"})
    except requests.RequestException as e:
        raise UpdateError("Couldn't reach GitHub. Check your connection.") from e
    if r.status_code == 404:
        return None  # nothing published yet
    if not r.ok:
        raise UpdateError(f"GitHub answered {r.status_code}. Try again later.")
    return read_release(r.json())


def can_install() -> bool:
    """True for copies put there by the installer."""
    return sys.platform == "win32" and is_frozen() and (Path(sys.executable).parent / "unins000.exe").exists()


def folder() -> Path:
    p = data_dir() / "update"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def download(u: Update, progress: Callable[[str, int, int], None] | None = None,
             cancelled: Callable[[], bool] | None = None) -> Path:
    if not u.sha256:
        raise UpdateError("GitHub has no checksum for this update, so StarGazer won't install it by itself.")
    dest = folder() / u.name
    if dest.exists() and _sha(dest) == u.sha256:
        return dest
    for old in folder().glob("*.exe*"):
        old.unlink(missing_ok=True)
    part, done = dest.with_name(dest.name + ".part"), 0
    try:
        with requests.get(u.url, stream=True, timeout=30, headers={"User-Agent": f"StarForge/{__version__}"}) as r:
            if not r.ok:
                raise UpdateError(f"The download failed (GitHub answered {r.status_code}).")
            with open(part, "wb") as f:
                for chunk in r.iter_content(256 * 1024):
                    if cancelled and cancelled():
                        raise UpdateError("Download cancelled.")
                    f.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress("Downloading", done, u.size)
        if _sha(part) != u.sha256:
            raise UpdateError("The download didn't match its checksum, so it wasn't installed.")
    except requests.RequestException as e:
        part.unlink(missing_ok=True)
        raise UpdateError("The download was interrupted.") from e
    except UpdateError:
        part.unlink(missing_ok=True)
        raise
    part.replace(dest)
    return dest


def tries(version: str) -> int:
    got = read_json(folder() / "tries.json", {})
    return int(got.get(version, 0)) if isinstance(got, dict) else 0


def installer_args(setup: Path, relaunch: str) -> list[str]:
    """relaunch: "window", "tray" or "no"."""
    return [str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/CLOSEAPPLICATIONS",
            "/FORCECLOSEAPPLICATIONS", f"/RELAUNCH={relaunch}", f"/LOG={folder() / 'install.log'}"]


def install(u: Update, setup: Path, relaunch: str) -> None:
    """Starts the installer. The caller must quit right after."""
    if _sha(setup) != u.sha256:
        raise UpdateError("The downloaded update changed on disk, so it wasn't installed.")
    write_json(folder() / "tries.json", {u.version: tries(u.version) + 1})
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(installer_args(setup, relaunch), creationflags=flags, close_fds=True)
