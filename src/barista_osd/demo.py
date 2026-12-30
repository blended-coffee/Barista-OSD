"""Made-up orders. If the Barista KDS demo is open on this computer, its orders are shown instead."""

import json
import time
from datetime import datetime, timedelta, timezone

import httpx

PROFILE = "Demo Shop"
KDS_DEMO = "http://127.0.0.1:8765"
EVERY, PREPARE, SERVE = 9, 60, 45  # seconds


class DemoSite:
    def __init__(self, look_for_kds: bool = True):
        self.started = time.time() - 100  # as if it had been open a while
        # Not through any proxy: it is on this computer.
        self.kds = httpx.Client(timeout=1, trust_env=False) if look_for_kds else None

    def orders(self) -> dict:
        now = time.time()
        preparing, serving = [], []
        for n in range(int((now - self.started) // EVERY) + 1):
            sent = self.started + n * EVERY
            ready = sent + PREPARE + (n * 37 % 30)  # not all take as long
            if now < ready + SERVE:
                since = datetime.fromtimestamp(sent if now < ready else ready, timezone.utc)
                order = {"id": str(n), "number": f"{n % 999 + 1:03d}", "since": since.isoformat()}
                (preparing if now < ready else serving).append(order)
        return {"api_version": 1, "now": datetime.now(timezone.utc).isoformat(), "preparing": preparing, "serving": serving}

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.kds:
            try:
                reply = self.kds.get(
                    KDS_DEMO + request.url.raw_path.decode(), headers={"Authorization": request.headers["Authorization"]}
                )
                if reply.is_success:
                    return httpx.Response(200, json=reply.json())
            except (httpx.HTTPError, ValueError):
                pass
        method = request.url.path.rsplit(".", 1)[-1]
        answers = {
            "get_versions": lambda: {"barista_app": {}},
            "info": lambda: {"api_version": 1, "pos_profiles": [PROFILE]},
            "get_orders": self.orders,
        }
        return httpx.Response(200, json={"message": answers[method]()})

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)
