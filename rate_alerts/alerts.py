"""
Price alerts: "tell me when USD/INR goes above 84".

* create_alert() is called by the API when a user saves an alert. The app sometimes sends the
  same request twice (double-clicks, retries), so creating the *same* alert twice must not
  create a duplicate.
* send_notifications() runs every 5 minutes from a scheduler (same long-running process).
  Each alert fires at most once and is then deactivated.
"""

from . import clock
from .cache import RateUnavailable
from .pairs import canonical

VALID_DIRECTIONS = ("above", "below")


def create_alert(db, user_id, raw_pair, direction, threshold):
    if direction not in VALID_DIRECTIONS:
        raise ValueError("direction must be one of %s" % (VALID_DIRECTIONS,))
    pair = canonical(raw_pair)
    threshold = float(threshold)

    existing = db["alerts"].find_one({
        "user_id": user_id,
        "pair": pair,
        "direction": direction,
        "threshold": threshold,
        "active": True,
    })
    if existing:
        return existing["_id"]

    return db["alerts"].insert_one({
        "user_id": user_id,
        "pair": pair,
        "direction": direction,
        "threshold": threshold,
        "active": True,
        "created_at": clock.utc_now_naive(),
    })


def check_alerts(db, cache):
    """Returns the alerts that fired in this run and deactivates them."""
    triggered = []
    for alert in db["alerts"].find({"active": True}):
        try:
            rate = cache.get(alert["pair"])["rate"]
        except RateUnavailable:
            continue  # stays active, so the next run checks it again
        if alert["direction"] == "above":
            fired = rate > alert["threshold"]
        else:
            fired = rate < alert["threshold"]
        if fired:
            triggered.append(alert)
            alert.update({"active": False, "triggered_at": clock.utc_now_naive()})
            db["alerts"].replace_one({"_id": alert["_id"]}, alert)
    return triggered


def send_notifications(db, cache, sender):
    """sender(user_id, message) delivers one notification."""
    fired = check_alerts(db, cache)
    for alert in fired:
        sender(alert["user_id"], "%s is %s %s" % (alert["pair"], alert["direction"], alert["threshold"]))
    return len(fired)
