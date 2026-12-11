# AI Usage

## AI Tools Used

- **Claude Code** (Anthropic's command-line coding assistant), used for all six issues.
- **Ponytail**, a Claude Code plugin with guidelines for keeping code small. I asked for it when writing the
  tests for #101.

## How AI Was Used

- **Finding root causes:** reading the code, tracing each bug and reproducing it.
- **Tests:** suggesting test cases and writing the regression tests.
- **Fixes:** suggesting small changes and writing them after I approved the approach.
- **Review:** running the tests, checking edge cases and listing limitations.
- **Documentation:** drafting `FINDINGS.md` and this file.

I did not accept suggestions automatically. The AI worked in steps, and it had to stop and report after each
one. I set the limits for each step, reviewed the report and then approved the next step or asked for changes.

## Human Review and Verification

I followed the same steps for each issue:

1. The AI investigated the bug first, without changing any files.
2. It wrote regression tests that reproduced the bug.
3. The tests were run on the original code for that issue, to confirm that they failed for the right reason.
4. I approved the fix, and only then was the code changed.
5. The issue's own tests and the full test suite were run.
6. I reviewed the diff, and each issue was committed separately.

## One AI Error or Correction

**What went wrong:** For #105, the AI wrote a test that called `check_alerts()`. That function had the #106 bug:
it remembered old alerts between calls. So alerts from this test leaked into other tests.

**How it was noticed:** The test files were run in a different order. When the #105 tests ran first, an
existing test failed with `assert 2 == 1`.

**How it was corrected:** I did not approve the fix for #105 until the test was independent of the run order.
The AI added a temporary workaround that replaced the function's default list (`check_alerts.__defaults__`)
during the test.

The real cause was `triggered=[]` in `check_alerts()`. After #106 fixed that, the workaround was no longer
needed, so it was removed in the #106 commit. The tests were run again in both orders and passed.
