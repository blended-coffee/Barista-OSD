"""Render the display to PNG files: python tests/screenshots.py OUTPUT_FOLDER"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from test_osd import Site  # noqa: E402
from waiting import wait  # noqa: E402

from barista_osd.app import build, close, prepare_demo  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    site = Site()
    for n in range(38, 47):
        site.order(f"{n:03d}", serving=n < 42, ago=5 if n == 40 else 400 - n)
    prepare_demo(Path(tmp))
    app, backend, engine = build(Path(tmp), site.transport(), "demo")
    window = engine.rootObjects()[0]

    def shot(name, *size):
        window.resize(*size)
        wait(200)
        window.grabWindow().save(str(out / f"{name}.png"))

    shot("dark", 1920, 1080)
    backend.setDark(False)
    shot("light", 1920, 1080)
    shot("tall", 1080, 1920)
    for n in range(50, 90):
        site.order(f"{n:03d}", serving=n > 74)
    backend._timer.start(0)
    shot("busy", 1280, 720)
    window.setProperty("settingUp", True)
    shot("setup", 1280, 720)
    close(app, backend, engine)
