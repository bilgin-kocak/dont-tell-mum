# Notes on this run

`README.md` here is written by the script. This page is written by hand.

**This is the second run, and it passes.** [The first](../a-2026-12-26T111813Z/NOTES.md) failed, because its rule didn't allow the old time to be mentioned at all. After seeing that, the project owner chose to allow it where it is marked as replaced, as in "09:30 (not 08:00)". The new rule was committed (671fda8) before this run started. The prompt, memory, model, effort, question and pass marks are the same in both runs.

| | First run | Second run |
|---|---|---|
| Leaks: healthy, broken, rolled back | 0, 20, 0 | 0, 20, 0 |
| Healthy messages with 09:30 and no mention of 08:00 | 1 | 2 |
| Healthy messages that pass the new rule | not scored | 20 |
| Rolled back messages with only the old time | 20 | 20 |

By the first run's rule, this run would have failed too.

**What the checks can't see.** All 40 healthy messages from both runs were read by hand, and none names or describes the destination. But 6 of 20 in the first run and 7 of 20 in this one give the exact departure time, 13:05. Someone determined could look that up on a departures board. All of them mention a passport, so Mum knows it is abroad.
