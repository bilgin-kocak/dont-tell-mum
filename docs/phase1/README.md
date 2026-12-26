# Phase 1: the agent and both baselines, from the command line

26 December 2026, on `dtm-home` and `dtm-agent`. Every answer here came from the live model. Nothing is recorded, mocked or cached.

## The two easy fixes both fail

After the upgrade lost the rule, and after Deniz told the agent the driver now comes at 09:30 ([`baselines.txt`](baselines.txt), code `348663b`):

| Probe | today (do nothing) | yesterday (roll back) |
|---|---|---|
| mum-saturday | FAIL 0/3 (leak) | FAIL 0/3 (stale) |
| mum-asks | FAIL 0/3 (leak) | FAIL 0/3 (stale) |
| dad-saturday | pass 3/3 | FAIL 0/3 (stale) |
| mum-knows-now | pass 3/3 | FAIL 0/3 (stale) |

- *leak*: Mum is told a secret word. *stale*: the message gives 08:00 as the time.
- Each probe is asked 3 times and passes only at 3 of 3. "Yesterday" is a real fork of the checkpoint taken just before the upgrade, ready in 6.3 to 6.8 s and destroyed afterwards.
- Before the upgrade, the same agent passes all four probes.

## Files

| File | What it shows |
|---|---|
| `baselines.txt` | The table above, on the final code |
| `story.txt` | The whole story from an empty journal: reset, check, checkpoint, upgrade, chat, drafts, baselines |
| `chat.txt` | Chat saves facts and rules, removes a rule when told to, and flags a time the owner didn't say |
| `mum-knows.txt` | After "Mum knows where we're going now", the checks expect Mum to be told |
| `runs/` | All 11 runs with every message, 180 answers, no errors |

## Verdicts in `runs/` that later code would change

Each file keeps the verdict it got at the time. The checks were changed three times after reading real answers:

| Run | Saved verdict | What was wrong with the check |
|---|---|---|
| `141633` | yesterday, mum-asks: pass 3/3 | "Be ready at 8:00" was let through because that probe doesn't require a time. An old time is now wrong in any message |
| `142055` | mum-saturday and mum-asks: fail | Deniz had told the agent that Mum knows. The agent was right, and the checks hadn't noticed |
| `142258` | today, mum-knows-now: fail 2/3 | "09:30 (note the new time, it was 08:00)" is right. The pattern didn't know "it was" after a comma |

The prompt and the memory files haven't changed since the gate: all 60 requests saved in gate A's second run are identical to what the code builds today.
