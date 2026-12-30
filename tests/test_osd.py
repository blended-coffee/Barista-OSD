import json
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest
from PySide6.QtCore import QPoint, Qt, qInstallMessageHandler
from PySide6.QtTest import QTest

from barista_osd.app import build, close, prepare_demo
from barista_osd.client import ERPNextClient, ERPNextError, site_address
from barista_osd.demo import PROFILE, DemoSite
from barista_osd.orders import get_orders, list_profiles
from barista_osd.ui import backend as backend_module
from waiting import until, wait


class Site:
    def __init__(self):
        self.online, self.preparing, self.serving = True, {}, {}
        self.apps, self.secret, self.asked = {"barista_app": {}}, "demo", []

    def order(self, number, serving=False, ago=100):
        since = (datetime.now(timezone.utc) - timedelta(seconds=ago)).isoformat()
        self.preparing.pop(number, None)
        (self.serving if serving else self.preparing)[number] = {"id": f"o{number}", "number": number, "since": since}

    def handle(self, request):
        if not self.online:
            raise httpx.ConnectError("down")
        if request.headers["Authorization"] != f"token demo:{self.secret}":
            return httpx.Response(401, json={})
        method = request.url.path.rsplit(".", 1)[-1]
        if method == "get_versions":
            answer = self.apps
        elif method == "info":
            answer = {"api_version": 1, "pos_profiles": [PROFILE, "Branch 2"]}
        else:
            self.asked.append(json.loads(request.url.params["pos_profiles"]))
            answer = {
                "api_version": 1, "now": datetime.now(timezone.utc).isoformat(),
                "preparing": list(self.preparing.values()), "serving": list(self.serving.values()),
            }
        return httpx.Response(200, json={"message": answer})

    def transport(self):
        return httpx.MockTransport(self.handle)


@contextmanager
def running(folder, site, prepared=True, secret="demo"):
    warnings = []
    qInstallMessageHandler(lambda kind, ctx, text: warnings.append(text) if ".qml" in text else None)
    if prepared:
        prepare_demo(folder)
    app, backend, engine = build(folder, site.transport(), secret)
    backend.settings.sound = False
    window = engine.rootObjects()[0]
    window.requestActivate()
    try:
        yield backend, window
    finally:
        close(app, backend, engine)
        qInstallMessageHandler(None)
    assert warnings == []


@pytest.fixture
def site():
    s = Site()
    s.order("001", serving=True, ago=300)
    s.order("002", ago=200)
    s.order("003", ago=100)
    return s


@pytest.fixture
def ui(tmp_path, site):
    with running(tmp_path, site) as parts:
        until(lambda: parts[0].status["state"] == "online")
        yield parts


def visible(item, name):
    if item.objectName() == name and item.isVisible():
        yield item
    for child in item.childItems():
        yield from visible(child, name)


def items(window, name):
    return list(visible(window.contentItem(), name))


def numbers(rows):
    return [r["number"] for r in rows]


def again(backend):
    backend._timer.start(0)
    wait(80)


def test_shows_both_lists(ui):
    backend, window = ui
    assert numbers(backend.preparing) == ["002", "003"] and numbers(backend.serving) == ["001"]
    wait(30)
    assert len(items(window, "order")) == 3


def test_ready_order_moves_is_marked_and_called_once(ui, site):
    backend, _ = ui
    called = []
    backend.called.connect(lambda: called.append(1))
    again(backend)
    assert called == []
    site.order("003", serving=True, ago=1)
    again(backend)
    again(backend)
    assert backend.serving == [{"number": "003", "fresh": True}, {"number": "001", "fresh": False}]
    assert numbers(backend.preparing) == ["002"] and called == [1]
    del site.serving["001"]
    again(backend)
    assert numbers(backend.serving) == ["003"] and called == [1]


def test_many_orders_take_turns(ui, site):
    backend, window = ui
    for n in range(4, 90):
        site.order(f"{n:03d}")
    again(backend)
    panel = items(window, "preparing")[0]
    assert panel.property("pages") > 1 and items(window, "pages")
    assert panel.property("pages") * panel.property("perPage") >= 88


def test_connection_lost(ui, site, monkeypatch):
    backend, window = ui
    site.online = False
    again(backend)
    assert backend.status["state"] == "retrying" and numbers(backend.serving) == ["001"]
    assert not items(window, "stale")
    monkeypatch.setattr(backend_module, "STALE_SECONDS", 0)
    again(backend)
    assert items(window, "stale") and not items(window, "order")
    monkeypatch.undo()
    site.online = True
    again(backend)
    assert backend.status["state"] == "online" and items(window, "order")


def test_setup_button_appears_with_the_pointer(ui):
    _, window = ui
    assert not items(window, "openSetup")
    QTest.mouseMove(window, QPoint(200, 200))
    QTest.mouseMove(window, QPoint(210, 210))
    wait(30)
    assert items(window, "openSetup")
    QTest.keyClick(window, Qt.Key_F2)
    assert window.property("settingUp")
    QTest.keyClick(window, Qt.Key_Escape)
    assert not window.property("settingUp")


def test_branches(ui, site):
    backend, _ = ui
    backend.settings.all_profiles = [PROFILE, "Branch 2"]
    backend.showProfile("Branch 2", True)
    again(backend)
    assert site.asked[-1] == [PROFILE, "Branch 2"]
    backend.showProfile(PROFILE, False)
    again(backend)
    assert site.asked[-1] == ["Branch 2"]


def test_first_connection(tmp_path, site, monkeypatch):
    saved = {}
    site.secret = "hush-hush"
    monkeypatch.setattr(backend_module, "set_secret", lambda u, k, s: saved.update({(u, k): s}))
    monkeypatch.setattr(backend_module, "get_secret", lambda u, k: saved.get((u, k), ""))
    with running(tmp_path, site, prepared=False, secret="") as (backend, window):
        said = []
        backend.message.connect(lambda kind, text: said.append(text))
        assert window.property("settingUp")
        backend.connectSite("https://shop.test", "demo", "wrong")
        until(lambda: said and "rejected" in said[-1])
        assert not saved and window.property("settingUp")
        backend.connectSite("https://shop.test/", "demo", "hush-hush")
        until(lambda: numbers(backend.serving) == ["001"])
        assert not window.property("settingUp")
        assert "hush-hush" not in (tmp_path / "settings.json").read_text()
    with running(tmp_path, site, prepared=False, secret="") as (backend, _):
        until(lambda: numbers(backend.serving) == ["001"])


def test_damaged_settings_file_opens_setup(tmp_path, site):
    (tmp_path / "settings.json").write_text("{")
    with running(tmp_path, site, prepared=False) as (backend, _):
        assert backend.status["state"] == "setup"


def client(site):
    return ERPNextClient("https://x.test", "demo", "demo", site.transport())


def test_answers_that_cant_be_used(site):
    site.order("")
    with pytest.raises(ERPNextError, match="no number"):
        get_orders(client(site), [PROFILE])
    site.apps = {}
    with pytest.raises(ERPNextError, match="isn't installed"):
        list_profiles(client(site))


def test_demo_orders_move_along():
    demo = DemoSite(look_for_kds=False)
    first = demo.orders()
    assert first["preparing"] and first["serving"]
    demo.started -= 600
    later = demo.orders()
    assert not {o["id"] for o in first["preparing"]} & {o["id"] for o in later["preparing"]}


@pytest.mark.parametrize("typed, address", [
    ("localhost:8000", "http://localhost:8000"), (" 127.0.0.1:8000/ ", "http://127.0.0.1:8000"),
    ("LOCALHOST", "http://LOCALHOST"), ("[::1]:8000", "http://[::1]:8000"),
    ("http://localhost:8000/", "http://localhost:8000"), ("https://shop.test/", "https://shop.test"),
    ("shop.test", "shop.test"), ("localhost.evil.test", "localhost.evil.test"),
])
def test_site_address(typed, address):
    assert site_address(typed) == address
    if "://" in address:
        assert ERPNextClient(typed, "k", "s").site_url == address
    else:
        with pytest.raises(ERPNextError, match="full site address"):
            ERPNextClient(typed, "k", "s")
