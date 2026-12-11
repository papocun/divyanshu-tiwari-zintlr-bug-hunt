"""
Time helpers. Everything that needs "now" goes through here so tests can control time.

Project convention (see README): ALL timestamps stored in the database are UTC.
"""

from datetime import datetime, timedelta, timezone

# The servers run in India; this is their local wall-clock offset from UTC.
SERVER_UTC_OFFSET = timedelta(hours=5, minutes=30)


def utc_now():
    """Current time in UTC, timezone-aware."""
    return datetime.now(timezone.utc)


def utc_now_naive():
    """Current time in UTC, as a naive datetime (no tzinfo)."""
    return utc_now().replace(tzinfo=None)


def server_local_now():
    """Current wall-clock time on the server (India), as a naive datetime.
    Only meant for human-facing display, e.g. log lines and emails."""
    return utc_now_naive() + SERVER_UTC_OFFSET
