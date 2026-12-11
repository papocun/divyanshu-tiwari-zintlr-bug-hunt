# Reported issues

These 6 issues came from users, the finance team, QA and the on-call engineer.

They describe **what goes wrong** (the symptom), not **why** it happens. Finding the "why" is your job.
Some issues may share a cause, and one issue may need more than one fix.

Each issue has:
- **What's happening**: the problem in plain words
- **Example**: a real step-by-step case with numbers
- **Expected vs Actual**: what should happen and what happens instead

---

## #101 – We are paying the rate provider far too much

**Reported by:** Finance team

**What's happening**
Every time our service asks the external rate provider for a rate, we pay for that call.
That's why we have a cache: if we already have a fresh rate, we should use it and **not** call the provider again.

The November bill was **3–4 times higher** than planned, and our traffic did not go up.
So we seem to be calling the provider much more often than we should.

**Example**
Within one minute, three different apps ask for the same currency pair, each written slightly differently:

| Time | App | Asks for |
|---|---|---|
| 10:00:05 | Website | `USD/INR` |
| 10:00:20 | Mobile app | `usd/inr` |
| 10:00:40 | Finance CSV upload | `USD%2FINR` (this is `USD/INR` with the `/` URL-encoded) |

All three mean the same thing: US Dollar → Indian Rupee.

**Expected vs Actual**
- **Expected:** the provider is called **once** (at 10:00:05). The other two requests are served from the cache.
- **Actual:** the provider is called **three times**.

**Extra info from on-call**
Looking at the database, the `rates` collection has separate documents with ids `USD/INR`, `usd/inr`
and `USD%2FINR`. Not sure if that's related.

---

## #102 – The service crashes every morning after the nightly import

**Reported by:** On-call engineer

**What's happening**
Every night, a job (`importer.py`) loads the provider's daily snapshot file into our cache, so the
first requests of the day don't all have to call the provider.

Since we turned this job on, the **first request** for many currency pairs each morning **crashes**.
Pairs that were **not** in the snapshot file work fine.

**Example**
1. At night, the import loads this record:
   ```json
   {"pair": "USD/INR", "rate": 83.11, "as_of": "2026-12-08T00:00:00+00:00"}
   ```
2. In the morning, a user asks for `USD/INR`.
3. The request fails with this error:
   ```
   TypeError: can't subtract offset-naive and offset-aware datetimes
   ```
4. A user asks for `GBP/INR`, which was **not** in the snapshot. That one works normally.

**Expected vs Actual**
- **Expected:** the user gets the imported rate **83.11** straight from the cache, with no provider call.
- **Actual:** the request crashes with the error above.

---

## #103 – The "last 24 hours" chart is always missing the newest hours

**Reported by:** Product team

**What's happening**
The app shows a chart of how a rate moved during the **last 24 hours** (powered by `history.py`).
Every rate we fetch from the provider is saved into the history.

The chart never shows the **most recent 5–6 hours**. Older points look fine.
It feels like the chart is always running about half a working day behind.

**Example**
(All times below are UTC.)

1. At **10:00**, the service fetches a new USD/INR rate: **83.40**.
2. At **10:05**, a user opens the "last 24 hours" chart for USD/INR.
3. The **83.40** point is **not** on the chart.
4. That point only starts showing up on the chart at around **15:30**, about 5½ hours later.

**Expected vs Actual**
- **Expected:** a rate fetched at 10:00 appears on the chart right away, at 10:00.
- **Actual:** it is missing for about 5½ hours and then suddenly appears.

**Note:** the project rule is that **every timestamp stored in the database must be in UTC**.

---

## #104 – After the cached rate expires, the first user still gets the old rate

**Reported by:** QA team

**What's happening**
A cached rate is fresh for **10 minutes**. After that it is "expired", and the next request should
fetch a new rate from the provider.

If the provider is **slow** or **down**, we're allowed to give the user the old rate so they don't
have to wait. But QA found that the user gets the old rate **even when the provider answers quickly**.

**Example**
1. At **09:00**, USD/INR is fetched and cached: **83.20**.
2. At **09:15** (cache has expired), the provider's rate is now **84.00**, and it answers in about **0.3 seconds**.
3. User A asks for USD/INR at 09:15. They get **83.20** (the old rate), and the request takes about 0.5 seconds longer than usual.
4. User B asks for USD/INR one second later. They get **84.00** (the new rate).

So the new rate *was* fetched in time for User A, yet User A was still given the old one.

**Expected vs Actual**
- **Expected:** User A gets **84.00**, since the provider answered quickly.
- **Actual:** User A gets **83.20**, and only the *next* user sees 84.00.

**Important:** when the provider really **is** slow, the service must **still answer quickly** with the
old rate. Don't make users wait for a slow provider.

---

## #105 – A user's second alert was never saved

**Reported by:** Customer support

**What's happening**
Users can create price alerts, for example "tell me when USD/INR goes **above 84**".

Sometimes the app sends the same "create alert" request twice by mistake (double-click, network retry).
To handle this, the code checks for duplicates, so the **same** alert isn't saved twice.
That part works. But now users are losing alerts that are **not** duplicates.

**Example**
A user (`user-1`) creates two alerts:

| Step | Alert | App says |
|---|---|---|
| 1 | USD/INR **above 84** | "Alert saved" |
| 2 | EUR/INR **above 91** | "Alert saved" |

Later, EUR/INR goes up to 92. The user gets **no** notification.
When support checks the database, **only the USD/INR alert exists**.

**Expected vs Actual**
- **Expected:** two alerts are saved, and both can fire. (Creating *exactly the same* alert twice should still save it only once.)
- **Actual:** only the first alert is saved. The second one is silently dropped, even though the app said "saved".

---

## #106 – Users get the same alert notification again and again

**Reported by:** Customer support

**What's happening**
Every **5 minutes**, a scheduler runs `send_notifications()`. It checks all active alerts and notifies
users whose alert condition is met. An alert should fire **only once** and then be switched off.

Users are getting notifications for alerts that already fired, over and over.
- It gets **worse the longer the server has been running**.
- After the server is **restarted**, it's fine for a while, then it starts again.

**Example**
(The server was started at 09:55. Each row is one run of the scheduler.)

| Time | What happened | Who got notified |
|---|---|---|
| 10:00 | user-1's alert "USD/INR above 80" fires | user-1 ✅ (correct) |
| 10:05 | nothing new fired | user-1 ❌ (again) |
| 10:10 | user-2's alert "EUR/INR above 90" fires | user-1 ❌, user-2 ✅ |
| 10:15 | nothing new fired | user-1 ❌, user-2 ❌ |
| … | … | the list keeps growing |
| 14:00 | server restarted | nobody (back to normal) |

**Expected vs Actual**
- **Expected:** each user is notified **once**, when their alert fires. Runs where nothing new fires send **nothing**.
- **Actual:** everyone whose alert fired since the last restart is notified again on **every** run.
