"""Issue #101: every spelling of a currency pair must share one cache entry."""

from itertools import permutations

import pytest

from rate_alerts.cache import RateCache
from rate_alerts.store import Database
from rate_alerts.upstream import FakeUpstream

SPELLINGS = ["USD/INR", "usd/inr", "USD%2FINR"]


@pytest.fixture
def db():
    return Database()


@pytest.fixture
def upstream():
    return FakeUpstream()


@pytest.fixture
def cache(db, upstream):
    return RateCache(db, upstream)


def test_equivalent_spellings_call_upstream_once(cache, upstream):
    for raw in SPELLINGS:
        cache.get(raw)
    assert upstream.calls == 1


def test_equivalent_spellings_share_one_canonical_document(cache, db):
    for raw in SPELLINGS:
        cache.get(raw)
    assert [doc["_id"] for doc in db["rates"].find()] == ["USD/INR"]


def test_equivalent_spellings_reuse_the_cached_response(cache, upstream):
    first = cache.get("USD/INR")
    upstream.rates["USD/INR"] = 99.0  # a second fetch would return this rate
    assert first["source"] == "live"
    for raw in SPELLINGS[1:]:
        assert cache.get(raw) == {**first, "source": "cache"}


@pytest.mark.parametrize("order", list(permutations(SPELLINGS)), ids=" then ".join)
def test_result_does_not_depend_on_which_spelling_comes_first(cache, db, upstream, order):
    sources = [cache.get(raw)["source"] for raw in order]
    assert sources == ["live", "cache", "cache"]
    assert upstream.calls == 1
    assert [doc["_id"] for doc in db["rates"].find()] == ["USD/INR"]


def test_different_pairs_are_not_merged(cache, db, upstream):
    assert cache.get("USD/INR")["rate"] == 83.2
    assert cache.get("EUR/INR")["rate"] == 90.4
    assert upstream.calls == 2
    assert {doc["_id"] for doc in db["rates"].find()} == {"USD/INR", "EUR/INR"}
