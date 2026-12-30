"""Everything the QML screens can see or do."""

import sys
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QRunnable, QThreadPool, QTimer, QUrl, Signal, Slot

from ..client import ERPNextClient, ERPNextError, site_address
from ..config import Settings, get_secret, set_secret
from ..orders import get_orders, list_profiles

POLL_MS = 3_000
STALE_SECONDS = 60  # after this long without an answer, the numbers can't be trusted
FRESH_SECONDS = 20  # how long an order that just became ready stands out


class _Signals(QObject):
    done = Signal(object)


class _Job(QRunnable):
    """Runs work on another thread and reports (result, error text)."""

    def __init__(self, work):
        super().__init__()
        self.setAutoDelete(False)
        self.work, self.signals = work, _Signals()

    def run(self):
        try:
            outcome = self.work(), ""
        except ERPNextError as e:
            outcome = None, str(e)
        except Exception as e:  # shown rather than lost in a worker thread
            outcome = None, f"Unexpected problem: {type(e).__name__}: {e}"
        self.signals.done.emit(outcome)


class Backend(QObject):
    ordersChanged = Signal()
    statusChanged = Signal()
    settingsChanged = Signal()
    busyChanged = Signal()
    called = Signal()  # an order became ready
    message = Signal(str, str)  # kind (good, bad), text

    def __init__(self, folder: Path, transport=None, secret: str = ""):
        """transport and a fixed secret are for the demo and tests, which have no real site."""
        super().__init__()
        self.folder = folder
        self.settings = Settings.load(folder)
        self._transport, self._secret = transport, secret
        self._client: ERPNextClient | None = None
        self._round = 0  # raised when the site or profiles change, so late answers are ignored
        self._polling = self._busy = False
        self._poll_job = self._connect_job = None
        self._trying: tuple = ()
        self._preparing: list[dict] = []
        self._serving: list[dict] = []
        self._ready: set | None = None  # None until the first answer, which isn't news
        self._heard_at: float | None = None
        self._state, self._problem = "", ""
        self._sound = None
        self.called.connect(self._play)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(self._poll)
        self._open_client()

    # Orders

    @Property("QVariantList", notify=ordersChanged)
    def preparing(self):
        return self._preparing

    @Property("QVariantList", notify=ordersChanged)
    def serving(self):
        return self._serving

    def _show(self, preparing: list[dict], serving: list[dict]) -> None:
        preparing = [{"number": o["number"], "fresh": False} for o in preparing]
        serving = [{"number": o["number"], "fresh": o["age"] < FRESH_SECONDS} for o in serving]
        if (preparing, serving) != (self._preparing, self._serving):
            self._preparing, self._serving = preparing, serving
            self.ordersChanged.emit()

    @Slot()
    def _play(self) -> None:
        if not self.settings.sound:
            return
        if self._sound is None:
            from PySide6.QtMultimedia import QSoundEffect

            self._sound = QSoundEffect(self)
            self._sound.setSource(QUrl.fromLocalFile(str(Path(__file__).parent / "ready.wav")))
        self._sound.play()

    @Slot()
    def testSound(self) -> None:
        self._play()

    # Talking to the site

    def _open_client(self) -> None:
        s = self.settings
        self._round += 1
        self._client, self._problem = None, ""
        self._ready, self._heard_at = None, None
        self._opened_at = time.monotonic()
        self._show([], [])
        if s.site_url:
            try:
                secret = self._secret or get_secret(s.site_url, s.api_key)
                self._client = ERPNextClient(s.site_url, s.api_key, secret, self._transport)
            except ERPNextError as e:
                self._problem = str(e)
            except Exception as e:
                self._problem = f"Couldn't read this computer's password store: {e}"
        self._set_state()
        self._timer.start(0)

    def _set_state(self) -> None:
        silent = time.monotonic() - (self._heard_at or self._opened_at)
        if not self.settings.site_url:
            state = "setup"
        elif not self._client or silent > STALE_SECONDS:
            state = "stale"
        elif self._problem:
            state = "retrying"
        else:
            state = "online" if self._heard_at else "connecting"
        self._state = state
        self.statusChanged.emit()

    @Slot()
    def _poll(self) -> None:
        if self._polling or not self._client:
            return
        self._polling = True
        client, profiles, round_ = self._client, list(self.settings.pos_profiles), self._round

        def work():
            try:
                return round_, get_orders(client, profiles), ""
            except ERPNextError as e:
                return round_, None, str(e)

        self._poll_job = _Job(work)
        self._poll_job.signals.done.connect(self._polled)
        self.pool.start(self._poll_job)

    @Slot(object)
    def _polled(self, outcome) -> None:
        self._polling = False
        answer, error = outcome
        round_, orders, problem = answer or (self._round, None, error)
        if round_ == self._round:
            self._problem = problem
            if orders:
                self._heard_at = time.monotonic()
                self._show(**orders)
                ready = {(o["id"], o["since"]) for o in orders["serving"]}
                if self._ready is not None and ready - self._ready:
                    self.called.emit()
                self._ready = ready
            self._set_state()
        self._timer.start(POLL_MS if round_ == self._round else 0)

    @Property("QVariantMap", notify=statusChanged)
    def status(self):
        return {"state": self._state, "problem": self._problem}

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Slot(str, str, str)
    def connectSite(self, url: str, key: str, secret: str) -> None:
        """Try a site. The working setup is only replaced once the new one answers."""
        if self._busy:
            return
        url, key, secret = site_address(url), key.strip(), secret.strip()
        try:
            client = ERPNextClient(url, key, secret or self._secret or get_secret(url, key), self._transport)
        except ERPNextError as e:
            self.message.emit("bad", str(e))
            return
        except Exception as e:
            self.message.emit("bad", f"Couldn't use this computer's password store: {e}")
            return
        self._trying = url, key, secret

        def work():
            try:
                return list_profiles(client)
            finally:
                client.close()

        self._busy = True
        self.busyChanged.emit()
        self._connect_job = _Job(work)
        self._connect_job.signals.done.connect(self._connected)
        QThreadPool.globalInstance().start(self._connect_job)

    @Slot(object)
    def _connected(self, outcome) -> None:
        self._busy = False
        self.busyChanged.emit()
        profiles, error = outcome
        if error or not profiles:
            self.message.emit("bad", error or "Connected, but this user can't see any POS Profile.")
            return
        url, key, secret = self._trying
        if secret and not self._secret:
            try:
                set_secret(url, key, secret)
            except Exception as e:
                self.message.emit("bad", f"Couldn't save the secret in this computer's password store: {e}")
                return
        s = self.settings
        s.site_url, s.api_key, s.all_profiles = url, key, profiles
        s.pos_profiles = [p for p in s.pos_profiles if p in profiles] or list(profiles)
        self._save()
        self._open_client()
        self.message.emit("good", "Connected.")

    # Setup

    @Property("QVariantMap", notify=settingsChanged)
    def setup(self):
        s = self.settings
        return {
            "siteUrl": s.site_url, "apiKey": s.api_key, "shopName": s.shop_name, "sound": s.sound, "dark": s.dark,
            "profiles": [{"name": p, "on": p in s.pos_profiles} for p in s.all_profiles],
        }

    def _save(self) -> None:
        try:
            self.settings.save(self.folder)
        except OSError as e:
            self.message.emit("bad", f"The setup couldn't be saved: {e}")
        self.settingsChanged.emit()

    @Slot(str)
    def setShopName(self, name: str) -> None:
        self.settings.shop_name = name.strip()[:60]
        self._save()

    @Slot(bool)
    def setSound(self, on: bool) -> None:
        self.settings.sound = on
        self._save()

    @Slot(bool)
    def setDark(self, on: bool) -> None:
        self.settings.dark = on
        self._save()

    @Slot(str, bool)
    def showProfile(self, name: str, on: bool) -> None:
        s = self.settings
        chosen = [p for p in s.all_profiles if (on if p == name else p in s.pos_profiles)]
        if not chosen:
            self.message.emit("bad", "Keep at least one POS Profile.")
            return
        s.pos_profiles = chosen
        self._save()
        self._open_client()

    def stop(self) -> None:
        self._timer.stop()
        self._client = None
        self.pool.waitForDone()
        QThreadPool.globalInstance().waitForDone()


def keep_awake() -> None:
    """Stop Windows from turning off the screen while this runs. Elsewhere, set it in the system."""
    if sys.platform == "win32":
        import ctypes

        continuous, system, display = 0x80000000, 0x1, 0x2
        ctypes.windll.kernel32.SetThreadExecutionState(continuous | system | display)
