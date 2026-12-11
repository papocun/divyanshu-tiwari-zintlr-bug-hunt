"""
Rate history: powers the "last 24 hours" chart in the app.
"""

from datetime import timedelta

from . import clock
from .pairs import canonical


def recent(db, raw_pair, hours=24):
    """All recorded rates for the pair in the last `hours` hours, newest first."""
    pair = canonical(raw_pair)
    end = clock.utc_now_naive()
    start = end - timedelta(hours=hours)
    return db["rate_history"].find(
        {"pair": pair, "recorded_at": {"$gte": start, "$lte": end}},
        sort=("recorded_at", -1),
    )
