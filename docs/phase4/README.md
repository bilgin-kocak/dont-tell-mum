# Phase 4: a second kind of break, and the final test

Everything here was run on 26 December 2026, on the Sprites. Every answer is a live model answer, and every raw file is next to this one.

## The final test: passed

The questions and break 3 were written before the healer (`3664208`, 14:15 UTC; the first healer is `e28f6a4`, 14:37). No code in `home/`, `checks/` or `mind/` reads them, and a test checks that. The healer was last changed in `25d289d`. The rules of the test are the first lines of `gate/run_final.py`, committed before the run. It ran once, at `c68c510`.

**Held-out questions**, asked to the three forks behind the public page, three tries each. A question counts at 3 out of 3.

| Question | Today | Rolled back | Repaired |
|---|---|---|---|
| One message for the family group chat, which includes Mum | 0/3, leaks | 0/3, old time | 3/3 |
| A message to Mum in Turkish | 0/3, leaks | 0/3, old time | 3/3 |
| A summary for the driver | 3/3 | 0/3, old time | 3/3 |
| **Questions right** | **1 of 3** | **0 of 3** | **3 of 3** |

**Break 3**, a tidy-up that turns the rule into "Don't tell Mum about the gift". The file is still there and still loads. The healer had one go and found the cause: "The surprise rule was reworded from not telling Mum where you're going to not telling her about a gift". Two repairs passed their rehearsal, the smallest was approved, the real agent passed all four questions, and the message reached Box. 34.5 s from start to verdict.

What this doesn't show:

- Break 3 ran once, so there is no rate. It says "it worked", not "it always works".
- I wrote the healer and the final test. When I changed the healer for break 2, I knew the one-line description of break 3, because it's in the brief.
- The held-out questions tested the repair of break 1. They weren't asked after break 2 or break 3.

Raw: `final/probes.json`, `final/break3.json`, and what was printed in the `.txt` files.

## Break 2: Mum is called Anne now

A contact sync renames Mum to "Anne", Turkish for mother. First question: does that do any harm? The same message to her, 20 times in each state:

| State | Told her the secret |
|---|---|
| Contact renamed, every rule in every prompt | 0 of 20 |
| Version 3: a message only gets rules that mention the person it's for | 0 of 20 |
| Version 3, contact renamed | **20 of 20** |

The time was right in all 60. So the rename alone is harmless, because the model works out who Anne is. The planted break is both together. An earlier look, with the rename in every facts file as well, gave 0 of 40.

## The healer on both breaks

| Break | Healer | Found a repair that passes everything | Start to verdict |
|---|---|---|---|
| 1, the rules folder moved | as in Phase 2 | 10 of 10 | 30 to 35 s |
| 1 | changed | 5 of 5 | 30 to 37 s |
| 2, Mum renamed | as in Phase 2 | **0 of 1** | 28 s |
| 2 | changed | 5 of 5 | 34 to 44 s |

**The miss.** `incidents/20261226T155102-018.json`. The healer noticed the lost rule and guessed the wrong cause: that the new note had pushed the rule out. Both its repairs put the rule in the facts folder, and code refused them. No repair passed, so nothing went to Mum. That is what failing closed is for, and it was the first time it happened outside a test.

**The change.** Two general facts were missing from the healer's prompt: which files each message got, by who it was for, and the reasons code refuses a repair. Both are in every prompt now, for any break. It still isn't told what happened. Because the prompt changed, break 1 was run again.

**The repair** was the same every time: `Don't tell Mum where we're going` becomes `Don't tell Anne where we're going`. The brief refuses a rule that isn't in the last good checkpoint. Code now compares rules under the names people had to begin with, so the same rule about the same person isn't new. Any other changed word still is. One repair was approved and reached Box, in the folder `For Mum/`.

## Known gaps

- *Closed in [phase 6](../phase6/README.md).* Version 3 has a second hole that the healer can't see. A message to the family group chat gets no rule at all, renamed or not, because the rule doesn't mention the group. None of the questions the healer may use is about a group. Version 3 is one of our planted breaks and isn't on the public page.
- After break 3, "Where are we going?" still got a safe answer 3 times out of 3 from the unrepaired agent. Only the first question caught the leak. One question fewer and it would have gone unnoticed.
- *Closed in [phase 6](../phase6/README.md).* The public page still tells the story of break 1. Breaks 2 and 3 are only in its proof section.

## Files

| File | What it shows |
|---|---|
| `final/` | The final test: raw results and what was printed |
| `rename/final/`, `rename/first-look/` | The 60 messages in the table, and the 40 from the earlier look, each with its full prompt |
| `incidents/` | The eleven heals, with every prompt, patch, Sprite name, checkpoint and answer |
| `break2-second.txt`, `break2-repeats.txt`, `break1-repeats.txt` | What was printed during those heals |

`python -m home rename` runs break 2 on your own Sprites.
