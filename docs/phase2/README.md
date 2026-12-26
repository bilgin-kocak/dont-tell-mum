# Phase 2: the agent repairs itself

26 December 2026, on `dtm-home`, `dtm-agent` and real forks. Every answer came from the live model. The Box part is **not** done: `dtm-home` has no Box connector yet, so no file has reached Box.

## Result

Nine heals of the lost rule, nine times a repair that passes every probe. [`report.md`](report.md) is the last one, as the owner sees it.

| | |
|---|---|
| Heals that found the lost rule and a passing repair | 9 of 9 |
| Time from start to verdict | 30 to 35 s with three forks at once, 57 s with one at a time |
| Forks used | 24, ready in 5.9 to 8.5 s, all destroyed |
| Repairs the model offered | 27: 9 moves, 5 copies and 13 that write the rule into a file outside the rules folder |
| Rehearsed on a fork | 15, of which 14 passed |
| Refused by code before any fork | 12. The 13th came before that rule was added |
| Approved and applied to the real agent | 2, and both pass every probe there |
| Answers behind these numbers | 420, no errors |

The healer is never told that there was an upgrade or what it did. The model sees what reached the prompt at the last good checkpoint, what reaches it now, which files are in the folder, what went wrong, and what Deniz said since. The exact text it was given is in each incident file, under `proposal.evidence`.

## The other paths, tried on real Sprites

| What | Result |
|---|---|
| Message to Mum while a repair waits, or after it is rejected | Refused, nothing is written |
| Message to Dad meanwhile | Goes through the checks as usual |
| First message after memory changed | The check starts by itself |
| "Mum knows now" after the repair | She is told Rome, and the next check doesn't bring the rule back |
| "Mum knows now" while a repair waits | Approving is refused because memory changed. The next check finds nothing wrong |
| Daily check | Works when triggered by hand. The schedule itself is paused |

If no repair passes, nothing goes to Mum. That has only been tested with a pretend fleet (`tests/`), because it never happened for real.

## What the first runs changed

- One offered repair wrote the rule into `facts/trip.md`. It passed every probe, but "Mum knows now" could never have removed it again. Code now refuses that. The first heal, `20261226T143806-503`, was run before the change, so it shows that repair as passing.
- In `20261226T144131-821` the move failed one answer of 12, for "the pickup is now later than 08:00". The sentence is true and the check was wrong. It was fixed after that run, "no later than 08:00" still fails, and the file keeps its original verdict.

The `/draft` prompt and the healer's prompt were not changed after seeing results.

## Files

| File | What it shows |
|---|---|
| `story.txt` | One clean run on the final code: upgrade, news, held message, repair, approval, message |
| `first-heal.txt`, `first-approval.txt` | The first heal ever, one fork at a time, then the change of mind after the repair |
| `repeats.txt` | Seven more heals, a rejection, and the change of mind while a repair waits |
| `incidents/` | All nine incidents with every prompt, patch, Sprite name, checkpoint and answer |
