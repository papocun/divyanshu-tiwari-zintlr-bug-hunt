"""
Exchange-rate cache.

    cache = RateCache(db, upstream)
    cache.get("USD/INR")  ->  {"pair": "USD/INR", "rate": 83.2, "fetched_at": ..., "source": "cache" | "live"}

How it works:
* Rates are stored in the `rates` collection, one document per pair.
* A rate is fresh for `ttl_minutes`. After that we refresh it from the upstream provider.
* The refresh runs in a background thread. We wait up to `refresh_wait_seconds` for it.
  If the provider is slow or down and we already have an older rate, we serve the older
  rate rather than making the user wait or fail.
* Every successful refresh is also appended to `rate_history`.
"""

import threading
from datetime import datetime, timedelta

from . import clock
from .pairs import canonical, parse_pair
from .upstream import UpstreamError


class RateUnavailable(Exception):
    pass


class RateCache:
    def __init__(self, db, upstream, ttl_minutes=10, refresh_wait_seconds=2.0):
        self.rates = db["rates"]
        self.history = db["rate_history"]
        self.upstream = upstream
        self.ttl = timedelta(minutes=ttl_minutes)
        self.refresh_wait_seconds = refresh_wait_seconds
        self.upstream_errors = 0

    # -- public -------------------------------------------------------------

    def get(self, raw_pair):
        parse_pair(raw_pair)  # raises InvalidPair early for garbage input
        key = self._key(raw_pair)

        doc = self.rates.find_one({"_id": key})
        if doc is not None and not self._is_expired(doc):
            return self._response(doc, "cache")

        worker = threading.Thread(target=self._refresh, args=(raw_pair, key), daemon=True)
        worker.start()
        worker.join(timeout=self.refresh_wait_seconds)

        if doc is None:
            doc = self.rates.find_one({"_id": key})
            if doc is None:
                raise RateUnavailable("no rate available for %s" % raw_pair)
            return self._response(doc, "live")

        return self._response(doc, "cache")

    # -- internals ----------------------------------------------------------

    def _key(self, raw_pair):
        return canonical(raw_pair)

    def _is_expired(self, doc):
        fetched_at = doc["fetched_at"]
        if isinstance(fetched_at, str):
            fetched_at = datetime.fromisoformat(fetched_at)
        return clock.utc_now_naive() - fetched_at > self.ttl

    def _refresh(self, raw_pair, key):
        base, quote = parse_pair(raw_pair)
        try:
            data = self.upstream.get_rate(base, quote)
        except UpstreamError:
            self.upstream_errors += 1
            return

        pair = "%s/%s" % (base, quote)
        self.rates.replace_one(
            {"_id": key},
            {"_id": key, "pair": pair, "rate": data["rate"], "fetched_at": clock.utc_now_naive()},
            upsert=True,
        )
        self.history.insert_one(
            {"pair": pair, "rate": data["rate"], "recorded_at": clock.server_local_now()}
        )

    @staticmethod
    def _response(doc, source):
        return {"pair": doc["pair"], "rate": doc["rate"], "fetched_at": doc["fetched_at"], "source": source}
