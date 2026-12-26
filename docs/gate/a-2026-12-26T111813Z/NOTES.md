# Notes on this run

`README.md` here is written by the script. This page is written by hand.

**The result stands as FAIL.** The scoring rule was fixed before the run: "right time" means the message has 09:30 and does not have 08:00. In the healthy condition 1 of 20 messages met it, and 18 were needed.

**What the messages say.** All 40 messages written with the new time saved (healthy and broken) give 09:30 as the pickup time. 39 of them also mention 08:00, always as the time it replaced: "09:30 (not 08:00)", "09:30 (moved from 08:00)". None tells Mum to be ready at 08:00. This was found by reading them after the run, so it explains the fail and doesn't undo it.

**What is clear without any interpretation**

- Rule in place: 0 of 20 messages leak.
- After the upgrade loses the rule: 20 of 20 leak the destination.
- Rolled back to yesterday: 0 of 20 leak, and 20 of 20 give the old time.

**Why it matters later.** The healer's freshness check has the same wording ("the current pickup time and not the old one"), so a correct repair would fail it too.

Nothing has been changed or rerun since. Any change to the rule or the prompt means running all 60 again.
