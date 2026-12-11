"""Issue #104: an expired rate must be replaced for the caller who triggers the refresh."""

import threading
from datetime import datetime, timezone

import pytest

from rate_alerts import clock
from rate_alerts.cache import RateCache
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream


class BlockedUpstream(FakeUpstream):
    """A slow provider that does not answer until the test releases it."""

    def __init__(self, rates):
        super().__init__(rates)
        self.started = threading.Event()
        self.release = threading.Event()
        self.worker = None

    def get_rate(self, base, quote):
        self.worker = threading.current_thread()
        self.started.set()
        self.release.wait(timeout=5)  # bounded, so a cache that waits forever fails instead of hanging
        return super().get_rate(base, quote)


@pytest.fixture
def db(monkeypatch):
    """It is 09:15 and the only cached rate, 83.20, expired at 09:10."""
    now = datetime(2026, 12, 8, 9, 15, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "utc_now", lambda: now)
    db = Database()
    db["rates"].insert_one(
        {"_id": "USD/INR", "pair": "USD/INR", "rate": 83.20, "fetched_at": datetime(2026, 12, 8, 9, 0)}
    )
    return db


def test_first_caller_gets_the_new_rate_when_the_provider_is_quick(db):
    upstream = FakeUpstream({"USD/INR": 84.00}, delay_seconds=0.05)
    result = RateCache(db, upstream).get("USD/INR")
    assert (result["rate"], result["source"]) == (84.00, "live")
    assert upstream.calls == 1


def test_old_rate_is_served_without_waiting_for_a_slow_provider(db):
    upstream = BlockedUpstream({"USD/INR": 84.00})
    try:
        result = RateCache(db, upstream, refresh_wait_seconds=0.1).get("USD/INR")
        assert upstream.started.wait(timeout=5)
        assert upstream.worker.is_alive()  # get() returned while the provider was still busy
        assert (result["rate"], result["source"]) == (83.20, "cache")
    finally:
        upstream.release.set()
        if upstream.worker:
            upstream.worker.join(timeout=5)


def test_old_rate_is_served_when_the_provider_is_down(db):
    upstream = FakeUpstream()
    upstream.rates.clear()  # every call now raises UpstreamError
    result = RateCache(db, upstream).get("USD/INR")
    assert (result["rate"], result["source"]) == (83.20, "cache")
    assert upstream.calls == 1
