"""
Existing tests: they check behaviour that ALREADY WORKS.

They all pass, but they do NOT catch the problems in ISSUES.md.
Passing these tests does NOT mean your work is done.

For each issue: add a NEW test (in a new file in this folder) that fails on the current code,
then fix the code so it passes. These existing tests must keep passing too.
"""

from datetime import timedelta

import pytest

from rate_alerts import alerts, clock, history
from rate_alerts.cache import RateCache, RateUnavailable
from rate_alerts.pairs import InvalidPair, canonical, parse_pair
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream


@pytest.fixture
def db():
    return Database()


@pytest.fixture
def upstream():
    return FakeUpstream()


@pytest.fixture
def cache(db, upstream):
    return RateCache(db, upstream)


# -- pairs ------------------------------------------------------------------

@pytest.mark.parametrize("raw", ["USD/INR", "usd/inr", " USD/INR ", "USD%2FINR", "usd-inr"])
def test_parse_pair_accepts_common_shapes(raw):
    assert parse_pair(raw) == ("USD", "INR")
    assert canonical(raw) == "USD/INR"


@pytest.mark.parametrize("raw", ["", "USDINR", "US/INR", "USD/IN1", None, "USD/INR/EUR"])
def test_parse_pair_rejects_garbage(raw):
    with pytest.raises(InvalidPair):
        parse_pair(raw)


# -- cache ------------------------------------------------------------------

def test_first_call_is_live_second_is_cached(cache, upstream):
    first = cache.get("USD/INR")
    second = cache.get("USD/INR")
    assert first["source"] == "live"
    assert second["source"] == "cache"
    assert second["rate"] == 83.2
    assert upstream.calls == 1


def test_invalid_pair_never_reaches_upstream(cache, upstream):
    with pytest.raises(InvalidPair):
        cache.get("not-a-pair")
    assert upstream.calls == 0


def test_unknown_pair_is_unavailable(cache):
    with pytest.raises(RateUnavailable):
        cache.get("USD/JPY")


# -- history ----------------------------------------------------------------

def test_history_is_newest_first(db):
    now = clock.utc_now_naive()
    for hours_ago, rate in [(3, 83.0), (1, 83.1), (2, 83.05)]:
        db["rate_history"].insert_one(
            {"pair": "USD/INR", "rate": rate, "recorded_at": now - timedelta(hours=hours_ago)}
        )
    rows = history.recent(db, "USD/INR", hours=24)
    assert [r["rate"] for r in rows] == [83.1, 83.05, 83.0]


# -- alerts -----------------------------------------------------------------

def test_same_alert_twice_is_not_duplicated(db):
    first = alerts.create_alert(db, "user-1", "USD/INR", "above", 84)
    second = alerts.create_alert(db, "user-1", "USD/INR", "above", 84)
    assert first == second
    assert db["alerts"].count() == 1


def test_alert_fires_and_is_sent(db, cache):
    alerts.create_alert(db, "user-1", "USD/INR", "above", 80)
    sent = []
    count = alerts.send_notifications(db, cache, lambda user, msg: sent.append((user, msg)))
    assert count == 1
    assert sent[0][0] == "user-1"
