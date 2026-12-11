"""
Client for the external exchange-rate provider.

In this exercise it's a fake: it returns made-up rates and counts how often it was called.
Every call costs us money, so we want as few calls as possible.
"""

import threading
import time

from . import clock


class UpstreamError(Exception):
    pass


class FakeUpstream:
    def __init__(self, rates=None, delay_seconds=0.0):
        # rates: {"USD/INR": 83.2, ...}
        self.rates = dict(rates or {"USD/INR": 83.2, "EUR/INR": 90.4, "GBP/INR": 105.3})
        self.delay_seconds = delay_seconds
        self.calls = 0
        self._lock = threading.Lock()

    def get_rate(self, base, quote):
        """Expects UPPERCASE 3-letter codes. Returns {"rate": float, "as_of": "<ISO-8601 UTC>"}."""
        with self._lock:
            self.calls += 1
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        key = "%s/%s" % (base, quote)
        if key not in self.rates:
            raise UpstreamError("no rate for %s" % key)
        return {"rate": self.rates[key], "as_of": clock.utc_now().isoformat()}
