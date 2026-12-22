"""Entry point."""

from __future__ import annotations

import argparse
import getpass
import hashlib
import sys

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import __version__
from .config import Settings
from .engine import Engine
from .system import is_frozen, set_start_with_windows
from .ui import theme
from .ui.main_window import MainWindow


def _server_name() -> str:
    return "StarForge-" + hashlib.sha1(getpass.getuser().encode()).hexdigest()[:10]


def _already_running() -> bool:
    """If StarForge is already open, ask it to show its window and return True."""
    sock = QLocalSocket()
    sock.connectToServer(_server_name())
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def _selftest(app) -> int:
    from .places import place_time
    from .satellites import SATELLITES, _Tracker  # noqa: F401  (loads sgp4)
    from .ui.scenes import SCENES, Scenery
    from PySide6.QtGui import QPainter, QPixmap
    if app.font().family() != "Nunito":
        return 2
    if place_time(1797895800, "America/New_York").hour != 18 or place_time(1797895800, "Asia/Tokyo").hour != 8:
        return 3
    px = QPixmap(600, 400)
    p = QPainter(px)
    for name in SCENES:
        Scenery(600, 400).draw(p, name, 5.0)
    p.end()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="StarForge")
    parser.add_argument("--tray", action="store_true", help="start hidden in the system tray")
    parser.add_argument("--updated", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    args, qt_args = parser.parse_known_args(argv if argv is not None else sys.argv[1:])

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LibexiL.StarForge")
        except Exception:
            pass

    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("StarForge")
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setFont(theme.load_font())
    app.setStyleSheet(theme.stylesheet())
    app.setWindowIcon(theme.icon())

    if args.selftest:  # the build runs this to prove nothing was left out of the exe
        return _selftest(app)
    if _already_running():
        return 0
    server = QLocalServer()
    QLocalServer.removeServer(_server_name())
    server.listen(_server_name())

    settings = Settings.load()
    if is_frozen():
        try:  # keeps the startup entry pointing at wherever StarForge lives now
            set_start_with_windows(settings.start_with_windows)
        except OSError:
            pass

    engine = Engine(settings)
    win = MainWindow(engine)

    def on_connection():
        conn = server.nextPendingConnection()
        if conn:
            conn.readyRead.connect(lambda: (conn.readAll(), win.bring_to_front()))
    server.newConnection.connect(on_connection)

    hidden = args.tray and settings.has_place and win.tray is not None
    if not hidden:
        win.show()
    if args.updated:
        QTimer.singleShot(1500, lambda: win.show_notification("StarForge updated", f"You're now on v{__version__}."))
    QTimer.singleShot(200, engine.begin)
    QTimer.singleShot(8000, win.check_updates)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
