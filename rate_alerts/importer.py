"""
Nightly job: preload the cache from the provider's daily snapshot file, so the first
requests of the day don't all hit the provider.

Snapshot records look like:
    {"pair": "USD/INR", "rate": 83.11, "as_of": "2026-12-08T00:00:00+00:00"}
"""

from . import clock
from .pairs import canonical


def import_snapshot(db, records):
    imported = 0
    for record in records:
        key = canonical(record["pair"])
        db["rates"].replace_one(
            {"_id": key},
            {
                "_id": key,
                "pair": key,
                "rate": float(record["rate"]),
                "fetched_at": clock.parse_utc_naive(record["as_of"]),
            },
            upsert=True,
        )
        imported += 1
    return imported
