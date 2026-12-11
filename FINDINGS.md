# Findings

Each issue has its own commit and its own test file. The new tests failed before the fix and pass now.

## #101 – We are paying the rate provider far too much

**Root cause:** The cache used the text exactly as the user typed it as the key. So `USD/INR`, `usd/inr`
and `USD%2FINR` were saved as three different entries, and each one needed its own paid call.

**Fix:** In `cache.py`, the key now uses the existing `canonical()` function, which turns all three into
`USD/INR`. One entry, one call.

**Tests:** `test_issue_101_cache_key.py` checks that the three spellings make only one provider call, in any
order, and that different pairs are not mixed up.

**Side effects:** Old entries like `usd/inr` stay in the database but are never used. They can be deleted.

## #102 – The service crashes every morning after the nightly import

**Root cause:** The import saved the time as text with a timezone (`...+00:00`). The cache uses times without
a timezone. Python cannot subtract one from the other, so it crashed.

**Fix:** I added a small function, `parse_utc_naive()`, in `clock.py`. It converts the time to UTC and then
removes the timezone. The import uses it when saving. The cache uses it when reading, so old text
records also work.

**Tests:** `test_issue_102_import_timestamps.py` checks that an imported rate is read without a crash or a
provider call, that `+05:30` times are converted correctly, and that old text records still work.

**Side effects:**
- **Open question:** the snapshot time is midnight, but a rate is fresh for only 10 minutes. So a request
  at 6 AM still calls the provider. I did not change the 10-minute rule, because that is a business decision.
- If a record has an invalid time, the import now stops at that record.

## #103 – The "last 24 hours" chart is always missing the newest hours

**Root cause:** History rows were saved in India time, but the chart reads them as UTC. India is 5½ hours
ahead, so new points looked like they were in the future and the chart hid them.

**Fix:** In `cache.py`, history rows are now saved in UTC. The chart code was already correct.

**Tests:** `test_issue_103_history_utc.py` checks that a new rate shows on the chart right away, is saved in
UTC, and leaves the chart after 24 hours.

**Side effects:** Rows saved before the fix still have the wrong time. In a real database, I would:
1. Take a backup and pause new history writes.
2. Note the ids of all the old rows, then deploy the fix.
3. Subtract 5½ hours from only those rows, only once, and start writes again.
4. Check that the number of rows is the same and no row has a future time.

## #104 – After the cached rate expires, the first user still gets the old rate

**Root cause:** The code read the old rate, waited for the new one to be saved, but then returned the old
rate it had read earlier. Only the next user got the new rate.

**Fix:** In `cache.py`, the code now reads the database again after waiting. If the new rate is there, the
user gets it. If the provider is slow or down, the user still gets the old rate. The 2-second wait limit
is the same.

**Tests:** `test_issue_104_expired_refresh.py` checks a fast provider, a slow provider and a provider that is
down.

**Side effects:** If many users ask for the same expired rate at the same moment, each request still calls
the provider. I did not fix this here.

## #105 – A user's second alert was never saved

**Root cause:** The duplicate check only looked at the user. If the user already had any active alert, every
new alert was treated as a duplicate and not saved.

**Fix:** In `alerts.py`, the check now compares the user, pair, direction, threshold and active status. Only
an alert that matches on all of these is a duplicate.

**Tests:** `test_issue_105_distinct_alerts.py` checks that different alerts are saved, the same alert is saved
only once, and an alert can be created again after it has fired.

**Side effects:**
- Alerts lost before the fix were never saved, so users must create them again.
- If two identical requests arrive at exactly the same moment, both can still be saved.

## #106 – Users get the same alert notification again and again

**Root cause:** `check_alerts()` had `triggered=[]` as a default value. Python creates this list only once and
reuses it on every call. So old alerts stayed in the list and were sent again every time. A restart
cleared the list, which is why it looked fixed for a while.

**Fix:** In `alerts.py`:
- A new empty list is now created on every run.
- If one pair has no rate, that alert is skipped and checked again in the next run. Before, it stopped the
  whole run, so other users' alerts were not sent.

**Tests:** `test_issue_106_repeat_notifications.py` checks that each alert is sent only once, that alerts do not
leak into another database, and that one missing rate does not block other alerts.

**Side effects:**
- An alert is switched off before it is sent. If sending fails, that notification is lost. There is no retry.
- If two scheduler runs overlap, the same alert can still be sent twice.
