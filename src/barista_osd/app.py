import argparse
import sys
from pathlib import Path

import shiboken6
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .config import Settings, data_dir
from .ui.backend import Backend, keep_awake

UI = Path(__file__).parent / "ui"


def build(folder: Path, transport=None, secret: str = ""):
    """Create the app, backend and loaded window."""
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    if QQuickStyle.name() != "Basic":  # it can only be set before the first window
        QQuickStyle.setStyle("Basic")
    app.setApplicationName("Barista OSD")
    for font in sorted((UI / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font))
    app.setFont(QFont("Inter"))
    backend = Backend(folder, transport, secret)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(str(UI / "qml" / "Main.qml"))
    if not engine.rootObjects():
        raise SystemExit("The window couldn't be loaded.")
    return app, backend, engine


def close(app, backend, engine) -> None:
    """Take the window down before the backend it is bound to."""
    backend.stop()
    app.processEvents()
    for window in engine.rootObjects():
        shiboken6.delete(window)
    shiboken6.delete(engine)


def prepare_demo(folder: Path) -> None:
    from .demo import PROFILE

    settings = Settings.load(folder)
    settings.site_url, settings.api_key = "https://demo.invalid", "demo"
    settings.pos_profiles = settings.all_profiles = [PROFILE]
    settings.shop_name = settings.shop_name or PROFILE
    settings.save(folder)


def main() -> int:
    parser = argparse.ArgumentParser(prog="barista-osd")
    parser.add_argument("--demo", action="store_true", help="show made-up orders, or those of the Barista KDS demo if it is open")
    parser.add_argument("--window", action="store_true", help="start in a window instead of full screen")
    args = parser.parse_args()
    folder = data_dir()
    if args.demo:
        from .demo import DemoSite

        folder = folder / "demo"
        folder.mkdir(exist_ok=True)
        prepare_demo(folder)
        app, backend, engine = build(folder, DemoSite().transport(), "demo")
    else:
        app, backend, engine = build(folder)
    keep_awake()
    if not (args.window or args.demo) and backend.settings.site_url:
        engine.rootObjects()[0].showFullScreen()
    code = app.exec()
    close(app, backend, engine)
    return code


if __name__ == "__main__":
    sys.exit(main())
