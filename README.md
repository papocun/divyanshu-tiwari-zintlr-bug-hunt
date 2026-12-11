# Bug Hunt: `rate_alerts`

## Background
`rate_alerts` is a small Python service that:
- caches currency exchange rates from an external provider (`cache.py`)
- preloads the cache every night from a snapshot file (`importer.py`)
- keeps a rate history for a "last 24 hours" chart (`history.py`)
- lets users set price alerts and notifies them (`alerts.py`)

The existing tests in `tests/test_existing_behaviour.py` all pass, but users have reported **6 issues**.
See [ISSUES.md](ISSUES.md).

You've just joined the team, and these tickets are assigned to you.

The project uses a tiny in-memory fake of MongoDB (`store.py`) and a fake rate provider
(`upstream.py`), so it runs with no setup. The bugs are **not** in `store.py`.

**Project convention:** every timestamp stored in the database is **UTC**.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q          # all existing tests pass
```

> **Important:** the existing tests only check what already works. They **do not** catch the reported
> issues, so "all passed" at the start is expected and does **not** mean anything is fixed.

Python 3.9+.

---

## What to do

For **each** issue:

1. **Reproduce it with a failing test first.** Add it in a **new file** under `tests/` (don't edit or delete
   `test_existing_behaviour.py`), and make sure it fails on the original code.
2. **Find the root cause.** Not just where it crashes, but *why* it happens.
3. **Fix it** with the smallest sensible change. Don't rewrite the project.
4. Make sure **all** tests pass (old + new).
5. **One commit per issue**, e.g. `fix(#103): store history timestamps in UTC`.

Then add a `FINDINGS.md` **at the root of your repo** with one short section per issue
(use the issue number in each heading):

```
## #10X – <title>
Root cause:   1–3 lines, in plain words
Fix:          what you changed and why this way
Side effects: anything else affected? existing bad data? other places with the same problem?
```

---

## Things we'll ask about in the follow-up call
- For #103: you fixed the code. What about the history rows **already** stored with the wrong time?
  How would you fix those, and how would you check you did it right?
- For #104: is your fix safe when the provider is **slow**? (The service must still answer quickly.)
- For #106: why does a restart "fix" it for a while?
- Did you find anything **else** that looks wrong, even if nobody reported it yet?

---

## How to submit

### 1. Follow the required interface exactly
Every submission is first checked **automatically**, then reviewed by a person.
Follow the **"Required interface"** section above exactly. If a file name, command, port or
output format is different, the automatic check fails even if your logic is correct.
Keep the project structure as it is: `rate_alerts/`, `tests/` and `FINDINGS.md` at the **root** of your repo.

Test your own work properly before submitting. Writing your own tests is part of the job.

### 2. Git and GitHub (mandatory)
- Create a **public** GitHub repo for this task, named **`<your-full-name>-zintlr-bug-hunt`**
  (lowercase, words joined with `-`), e.g. `riya-sharma-zintlr-bug-hunt`.
- Copy this folder into the repo and make the **original code your first commit**, so we can see exactly what you changed.
- Commit as you go. We **read your commit history**: small commits with clear messages are better than one big "final" commit.
- Do the work on a **feature branch** and open a **Pull Request** into `main` (e.g. branch `fix/reported-issues`). Write a proper PR description:
  which issues you fixed (link `FINDINGS.md`), how to run it and what you would improve with more time. **Do not merge it yourself.**
- **To submit:** email your recruiter the **link to your GitHub repo** and the **link to your Pull Request**.
  Don't send a zip; we'll review the code directly on GitHub.
- **Don't push anything after the deadline.** We review the last commit made before the deadline.

### 3. AI coding tools are allowed (and encouraged)
Use Claude, Cursor, Copilot, ChatGPT or anything else you like.
But **you must understand every line you submit.** In the follow-up call we'll ask you to explain and change your code live.

Add a short `AI_USAGE.md` to your repo:
- Which tools you used and for what
- One thing the AI got **wrong** or you had to correct, and how you noticed

### 4. README
Your repo needs a `README.md` with:
- How to install and run it (exact commands)
- How to run your tests
- Any assumptions or decisions you made, and why

### 5. Ask questions
If something is unclear, email your recruiter. Asking a good question is a plus, not a minus.
If you can't get an answer in time, **write down your assumption** in your README and move on.

### 6. Follow-up call (~20 min)
If shortlisted, you'll walk us through your solution, and we'll ask you to make a small change live.

## What we look for (in order)
1. **It works** and handles the bad cases, not just the happy path
2. **You understand it**: you can explain why, not just what
3. **Clean, readable code** with sensible structure and names
4. **Tests** for the important parts
5. **Clear communication**: README, PR description, commit messages

You do **not** need to finish everything to be shortlisted. A smaller, solid and well-explained
solution beats a big, half-working one. If you run out of time, list what's left in the PR description.


**Suggested time:** 0.5–1 day.
