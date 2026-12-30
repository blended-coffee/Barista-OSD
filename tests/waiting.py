"""Waiting in tests. QTest.qWait keeps Python's lock, so the worker thread would never run."""

import time

from PySide6.QtCore import QCoreApplication


def wait(ms: int) -> None:
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        time.sleep(0.002)


def until(condition, ms: int = 4000) -> None:
    end = time.monotonic() + ms / 1000
    while not condition():
        assert time.monotonic() < end, "It didn't happen in time."
        wait(5)
