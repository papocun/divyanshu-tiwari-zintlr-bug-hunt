"""Issue #103: a fetched rate must appear on the "last 24 hours" chart right away."""

from datetime import datetime, timezone

import pytest

from rate_alerts import clock, history
from rate_alerts.cache import RateCache
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream


@pytest.fixture
def set_time(monkeypatch):
    def _set(day, hour, minute):
        now = datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)
        monkeypatch.setattr(clock, "utc_now", lambda: now)

    return _set


@pytest.fixture
def db(set_time):
    """A database whose only history row comes from a real provider refresh at 10:00 UTC."""
    db = Database()
    set_time(8, 10, 0)
    RateCache(db, FakeUpstream({"USD/INR": 83.40})).get("USD/INR")
    return db


def test_fetched_rate_is_on_the_chart_immediately(db):
    assert [row["rate"] for row in history.recent(db, "USD/INR")] == [83.40]


def test_history_timestamp_is_stored_as_naive_utc(db):
    # an aware datetime never equals a naive one, so this also checks there is no tzinfo
    assert [row["recorded_at"] for row in db["rate_history"].find()] == [datetime(2026, 12, 8, 10, 0)]


def test_rate_leaves_the_chart_after_24_hours(db, set_time):
    set_time(9, 10, 1)
    assert history.recent(db, "USD/INR") == []
