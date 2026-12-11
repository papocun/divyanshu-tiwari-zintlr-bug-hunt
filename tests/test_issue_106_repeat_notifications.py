"""Issue #106: an alert is sent once, in the run where it fires, and never again."""

from datetime import datetime, timezone

import pytest

from rate_alerts import alerts, clock
from rate_alerts.cache import RateCache
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream


@pytest.fixture
def run(monkeypatch):
    """Runs the scheduler job once and returns (users whose alerts were triggered, users notified)."""
    check_alerts = alerts.check_alerts

    def _run(db, cache):
        triggered, notified = [], []

        def recording_check_alerts(*args):
            result = check_alerts(*args)
            triggered.extend(alert["user_id"] for alert in result)
            return result

        monkeypatch.setattr(alerts, "check_alerts", recording_check_alerts)
        alerts.send_notifications(db, cache, lambda user_id, message: notified.append(user_id))
        return triggered, notified

    return _run


def test_each_alert_is_sent_only_in_the_run_where_it_fires(run, monkeypatch):
    def set_time(minute):
        now = datetime(2026, 12, 8, 10, minute, tzinfo=timezone.utc)
        monkeypatch.setattr(clock, "utc_now", lambda: now)

    db = Database()
    upstream = FakeUpstream({"USD/INR": 83.2, "EUR/INR": 89.0})
    cache = RateCache(db, upstream, ttl_minutes=1)  # short, so every run sees the current rate
    alerts.create_alert(db, "user-1", "USD/INR", "above", 80)
    alerts.create_alert(db, "user-2", "EUR/INR", "above", 90)

    results = []
    for minute, eur_rate in [(0, 89.0), (5, 89.0), (10, 92.0), (15, 92.0)]:
        set_time(minute)
        upstream.rates["EUR/INR"] = eur_rate
        results.append(run(db, cache))

    assert results == [
        (["user-1"], ["user-1"]),
        ([], []),
        (["user-2"], ["user-2"]),
        ([], []),
    ]


def test_fired_alerts_do_not_leak_into_another_database(run):
    first = Database()
    alerts.create_alert(first, "user-1", "USD/INR", "above", 80)
    assert run(first, RateCache(first, FakeUpstream())) == (["user-1"], ["user-1"])

    empty = Database()
    assert run(empty, RateCache(empty, FakeUpstream())) == ([], [])


def test_an_unavailable_pair_does_not_block_other_alerts(run):
    db = Database()
    alerts.create_alert(db, "user-1", "EUR/INR", "above", 90)
    alerts.create_alert(db, "user-2", "USD/INR", "above", 80)
    cache = RateCache(db, FakeUpstream({"USD/INR": 83.2}))  # no EUR/INR, so get() raises RateUnavailable

    assert run(db, cache) == (["user-2"], ["user-2"])
    assert [a["user_id"] for a in db["alerts"].find({"active": True})] == ["user-1"]
