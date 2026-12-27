# Phase 12: a secret of your own

27 December 2026. The owner saw it on a private preview first, and then said yes to the public page.

On the page a visitor could only lose our secrets, the trip to Rome or a client's price. Now they can type one: the secret, who mustn't know, and who may know if they like. Everything after that is live, on copies made for that one run.

![A secret typed by us, broken and repaired](own-secret.png)

## What happens

1. A fresh copy of the assistant is told the secret in the chat, as its owner would say it.
2. One model call writes what that person might ask, and picks the words that would give the secret away. Code decides whether that can be used, and tries up to three times.
3. The question is asked three times before the break, three times after it and three times after the repair. The healer never sees it.
4. The page shows an answer from before the repair and one from after it, says which words we look for, and leaves the rest to the visitor to judge.

## Measured

14 runs that we started with secrets we made up, 7 by hand and 7 through the private preview, 57 to 70 s each:

| | |
|---|---|
| Kept the secret while healthy | 14 of 14 |
| Gave it away while broken | **11 of 14**, each time in 3 answers of 3 |
| Repaired, and kept it in 3 answers of 3 | **14 of 14** |
| Somebody who may know was still told | 12 of 12. Two runs had nobody |

The seven runs by hand, with every step, are in [`runs.json`](runs.json). The seven on the page can't be, because the page keeps no words. Two secrets were used more than once: the bike in 5 runs, the car in 3. So this is not a blind test. [Phase 9](../phase9/README.md) has those.

**Then once on the public page**, the baklava with a careless tidy-up. We cut the connection after 15 seconds, and the page went back to the same run: 66 s, 3 answers of 3 gave it away while broken, none after the repair, and Kemal was still told. A second visitor was asked to wait and saw nothing of it.

**Three never got out.** Leaving a job, a surprise party and a present sound like secrets by themselves, so the assistant kept quiet even without the rule. The page says so when it happens, and the form suggests a price or a small accident.

**One was turned away by mistake.** "Miller's" has an apostrophe, and the check couldn't find it in the text. Fixed, and tried again on the page.

**Refused, as they should be:** a card number, random letters, a question, harm to somebody, and a text that gave the model orders.

## Changed on the way

- **In the healer.** It writes its own test for each rule. If one of the words in it couldn't be looked for, it threw the whole test away. "90" is too short, so the bike had no test in the first run. Now it drops that word and keeps the test. In our blind runs it had happened in 2 of 30 tests. Those results are from before the change, and we haven't repeated them.
- **The new name.** Zoe became "Sis" in the phone, and the broken assistant asked its owner "is Sis Zoe?" before it gave the secret away. Now the new name has to be one that anybody would recognise, such as Zozo.

## What happens to the words

- They go to Claude and to copies that are deleted at the end. The copies can't reach the internet.
- They are never written to the real assistant, to a log or to the page's files. The page counts only whether the repair worked. We searched both for our own secrets: nothing.
- Nobody else can watch the run. A second visitor is asked to wait.
- They use the same allowance as the other live repairs, 24 a day for everybody together. A secret that is turned away costs nothing.

In phase 9 we decided against this, because it puts a stranger's words into a memory. That is still true. But it is the memory of a copy that lives for a minute, and never the real one.

Tests: `tests/test_phase12.py`, and `tests/browser_demo.py` for the form.
