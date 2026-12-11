"""Issue #102: rates loaded by the nightly import must be readable from the cache.

UNRESOLVED BUSINESS QUESTION: the ticket expects a morning request to get the imported
rate with no provider call, but a rate is only fresh for 10 minutes after its `as_of`.
These tests keep the existing 10-minute rule and do not settle that question.
"""

from datetime import datetime, timezone

import pytest

from rate_alerts import clock
from rate_alerts.cache import RateCache
from rate_alerts.importer import import_snapshot
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream

SNAPSHOT = {"pair": "USD/INR", "rate": 83.11, "as_of": "2026-12-08T00:00:00+00:00"}
MIDNIGHT_UTC = datetime(2026, 12, 8)


@pytest.fixture
def db():
    return Database()


@pytest.fixture
def upstream():
    return FakeUpstream()


@pytest.fixture
def cache(db, upstream):
    return RateCache(db, upstream)


@pytest.fixture
def set_time(monkeypatch):
    def _set(hour, minute):
        now = datetime(2026, 12, 8, hour, minute, tzinfo=timezone.utc)
        monkeypatch.setattr(clock, "utc_now", lambda: now)

    return _set


def test_fresh_imported_rate_is_served_without_calling_the_provider(db, cache, upstream, set_time):
    set_time(0, 5)
    import_snapshot(db, [SNAPSHOT])
    result = cache.get("USD/INR")
    assert (result["rate"], result["source"]) == (83.11, "cache")
    assert upstream.calls == 0


@pytest.mark.parametrize("as_of", ["2026-12-08T00:00:00+00:00", "2026-12-08T05:30:00+05:30"])
def test_import_stores_fetched_at_as_naive_utc(db, as_of):
    import_snapshot(db, [{**SNAPSHOT, "as_of": as_of}])
    # an aware datetime never equals a naive one, so this checks the type and the conversion
    assert db["rates"].find_one({"_id": "USD/INR"})["fetched_at"] == MIDNIGHT_UTC


@pytest.mark.parametrize(
    "stored",
    ["2026-12-08T00:00:00+00:00", "2026-12-08T05:30:00+05:30", "2026-12-08T00:00:00"],
)
def test_existing_string_timestamps_are_still_readable(db, cache, upstream, set_time, stored):
    set_time(0, 5)
    db["rates"].insert_one({"_id": "USD/INR", "pair": "USD/INR", "rate": 83.11, "fetched_at": stored})
    result = cache.get("USD/INR")
    assert (result["rate"], result["source"]) == (83.11, "cache")
    assert upstream.calls == 0


def test_importing_an_old_snapshot_does_not_make_it_fresh(db, cache, upstream, set_time):
    set_time(6, 0)
    import_snapshot(db, [SNAPSHOT])
    cache.get("USD/INR")
    assert upstream.calls == 1
