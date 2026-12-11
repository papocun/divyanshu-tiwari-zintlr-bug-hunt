"""Issue #105: only an identical active alert is a duplicate; different alerts must all be saved."""

import pytest

from rate_alerts.alerts import check_alerts, create_alert
from rate_alerts.cache import RateCache
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream


@pytest.fixture
def db():
    return Database()


@pytest.fixture
def first_id(db):
    """user-1 already has one active alert: USD/INR above 84."""
    return create_alert(db, "user-1", "USD/INR", "above", 84)


@pytest.mark.parametrize(
    "pair, direction, threshold",
    [("EUR/INR", "above", 91), ("USD/INR", "below", 84), ("USD/INR", "above", 85)],
    ids=["different pair", "different direction", "different threshold"],
)
def test_different_alerts_are_both_saved(db, first_id, pair, direction, threshold):
    second_id = create_alert(db, "user-1", pair, direction, threshold)
    assert second_id != first_id
    saved = [(a["_id"], a["pair"], a["direction"], a["threshold"]) for a in db["alerts"].find({"active": True})]
    assert saved == [(first_id, "USD/INR", "above", 84), (second_id, pair, direction, threshold)]


@pytest.mark.parametrize(
    "pair, threshold",
    [("USD/INR", 84), ("usd/inr", 84), ("USD/INR", 84.0), ("USD/INR", "84")],
    ids=["exact repeat", "lowercase pair", "float threshold", "text threshold"],
)
def test_the_same_alert_is_saved_once(db, first_id, pair, threshold):
    assert create_alert(db, "user-1", pair, "above", threshold) == first_id
    assert db["alerts"].count() == 1


def test_an_alert_can_be_created_again_after_it_fired(db, first_id):
    fired = db["alerts"].find_one({"_id": first_id})
    db["alerts"].replace_one({"_id": first_id}, {**fired, "active": False})
    new_id = create_alert(db, "user-1", "USD/INR", "above", 84)
    assert new_id != first_id
    assert [a["_id"] for a in db["alerts"].find({"active": True})] == [new_id]


def test_both_of_a_users_alerts_can_fire(db, first_id, monkeypatch):
    # check_alerts() keeps fired alerts in its default list (#106); use a throwaway one here
    monkeypatch.setattr(check_alerts, "__defaults__", ([],))
    create_alert(db, "user-1", "EUR/INR", "above", 91)
    check_alerts(db, RateCache(db, FakeUpstream({"USD/INR": 85.0, "EUR/INR": 92.0})))
    # checks the saved state, not the returned list, which is the subject of #106
    assert [(a["pair"], a["active"]) for a in db["alerts"].find()] == [("USD/INR", False), ("EUR/INR", False)]
