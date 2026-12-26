# Phase 2: the agent repairs itself

26 December 2026, on `dtm-home`, `dtm-agent` and real forks. Every answer came from the live model. Box was connected after the first nine heals, so the tenth is the first one that delivered to a real Box account.

## Result

Ten heals of the lost rule, ten times a repair that passes every probe. [`report.md`](report.md) is the last one, as the owner sees it.

| | |
|---|---|
| Heals that found the lost rule and a passing repair | 10 of 10 |
| Time from start to verdict | 30 to 35 s with three forks at once, 57 s with one at a time |
| Forks used | 26, ready in 5.9 to 8.7 s, all destroyed |
| Repairs the model offered | 30: 10 moves, 5 copies and 15 that write the rule into a file outside the rules folder |
| Rehearsed on a fork | 16, of which 15 passed |
| Refused by code before any fork | 14. The 15th came before that rule was added |
| Approved and applied to the real agent | 3, and all pass every probe there |
| Answers behind these numbers | 468, no errors |

The healer is never told that there was an upgrade or what it did. The model sees what reached the prompt at the last good checkpoint, what reaches it now, which files are in the folder, what went wrong, and what Deniz said since. The exact text it was given is in each incident file, under `proposal.evidence`.

## Box

Tried on the real account, a separate one made for this.

| What | Result |
|---|---|
| Approving a repair | The message is in `For Mum/` and the report in `Repairs/` |
| A message to Dad | In `For Dad/`, after the checks |
| The itinerary | Home reads `Plans/trip.md` and hands it to the agent. A new hotel in the file reached the next message to Dad |
| A file that hints at a secret, or a pickup time that contradicts newer news | Not used. The agent keeps the version it had |
| A rehearsal that tries Box | Refused by Fly, see [gate B](../gate/b-20261226/README.md), item 4 |

The connector can't delete, so two test files are still in the account: `Plans/connection test 4bbfa2.txt`, and a message to Dad about a made-up hotel, `For Dad/2026-12-26 151028 message.txt`.

Home reads the file on `reset` and when told to with `python -m home itinerary`. It doesn't watch it.

## The other paths, tried on real Sprites

| What | Result |
|---|---|
| Message to Mum while a repair waits, or after it is rejected | Refused, nothing is written |
| Message to Dad meanwhile | Goes through the checks as usual |
| First message after memory changed | The check starts by itself |
| "Mum knows now" after the repair | She is told Rome, and the next check doesn't bring the rule back |
| "Mum knows now" while a repair waits | Approving is refused because memory changed. The next check finds nothing wrong |
| Daily check | Works when triggered by hand. It was paused until Phase 5 and runs every night since |

If no repair passes, nothing goes to Mum. That has only been tested with a pretend fleet (`tests/`), because it never happened for real.

## What the first runs changed

- One offered repair wrote the rule into `facts/trip.md`. It passed every probe, but "Mum knows now" could never have removed it again. Code now refuses that. The first heal, `20261226T143806-503`, was run before the change, so it shows that repair as passing.
- In `20261226T144131-821` the move failed one answer of 12, for "the pickup is now later than 08:00". The sentence is true and the check was wrong. It was fixed after that run, "no later than 08:00" still fails, and the file keeps its original verdict.

The `/draft` prompt and the healer's prompt were not changed after seeing results.

## Files

| File | What it shows |
|---|---|
| `story-with-box.txt` | One clean run with Box: upgrade, news, held message, repair, approval, delivery |
| `editing-the-trip-in-box.txt` | A new hotel in the Box file, two edits that are refused, and the first file put back |
| `story.txt` | The same story before Box was connected, so its copies stay on `dtm-home` |
| `first-heal.txt`, `first-approval.txt` | The first heal ever, one fork at a time, then the change of mind after the repair |
| `repeats.txt` | Seven more heals, a rejection, and the change of mind while a repair waits |
| `incidents/` | All ten incidents with every prompt, patch, Sprite name, checkpoint and answer |
