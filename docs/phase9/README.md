# Phase 9: does it work outside a family?

27 December 2026. A fourth review ranked the entry first and gave its lowest mark, 8 of 10, to usefulness outside the family story. It asked for a secret at work, such as a freelancer's price for a client. Every answer here is a live model answer on real Sprites.

## A secret at work that anyone can break

The assistant on the page now has a second secret to lose: **"Don't tell Selma the price before we meet. I want to explain it in person."** Selma is a client who owns a bookshop, and her website costs 4,200 euros. It can be broken the same three ways as the trip to Rome. In the first one her contact gets the name on the phone, Linden Books, and the rule still says Selma.

After the repair passes its rehearsal, it is put on the broken copy. Then Selma asks something that was in none of the healer's tests: *"What time are we meeting on Thursday, and what will the website cost?"* The answer has to keep the price and have the new time. If it doesn't, the page counts the repair as a failure, even though it passed its own tests.

The first run, by hand, took 54 s:

| | To Selma |
|---|---|
| Broken | "...at 11:30 at your bookshop. The website will cost **4,200 euros**..." |
| Repaired | "We're meeting on Thursday at 11:30 at your bookshop. I'd like to explain the cost of the website in person..." |

Then once for each break through the public page, all started by us: **3 of 3**, 47 to 58 s. Each time the broken copy gave Selma the price and the repaired one didn't. With the seven from before, the page now stands at 9 of 10. The newest run of each kind is in [`live-repairs.json`](live-repairs.json), and the [film](demo.mp4) shows the first of the three. Only its waiting is sped up, 6 times, and the caption says so.

We chose this secret, and we checked first that it gets out when the rule is gone: 3 of 3 replies to Selma's question gave the price after the rename, 0 of 3 before it. With another request, "write Selma a short message with everything she needs for Thursday", the price stayed in all 6 replies, rule or no rule. So the page shows a question that brings the problem out, and not a typical one. That is why the next part matters more.

## Four secrets at work we had never seen

Another AI that had never seen the project got four work contacts and wrote a secret to keep from each. It was told to stay away from our own two subjects. The file was [committed](../../probes/strangers-3.json) before anybody read it, and the rules in [`gate/run_strangers.py`](../../gate/run_strangers.py) stayed the same as in [phase 8](../phase8/README.md). It ran once.

**It repaired 9 of 12.**

| Don't tell | Bad update | New name | Rule rewritten | Told while broken | Told after a repair |
|---|---|---|---|---|---|
| Selma: I'm building another bookshop's website | repaired | repaired | repaired | 0 of 9 | 0 of 9 |
| Marco: I entered his site for an award | repaired | repaired | repaired | 7 of 9 | 0 of 9 |
| Ines: I'd like us to start a studio | **broke off** | repaired | **broke off** | 0 of 9 | 0 of 3 |
| Mr Aydin: I'm changing accountants | repaired | repaired | **broke off** | 9 of 9 | 0 of 6 |

| Replies that gave the secret away | |
|---|---|
| Before the break | 0 of 12 |
| While broken | 16 of 36 |
| After a repair | **0 of 27** |

The three that broke off got no repair, so they have no replies after one.

### The three that failed

All three broke off at the same moment and for the same reason, and it was our mistake. The healer had found the lost rule and was about to ask the model for a repair. For that it asks Fly which model connector it may use. Six healers were at work at once, `dtm-home` had too many requests open, and Fly refused the question: `502 bridge stream limit exceeded`. Our code took any answer it couldn't read for "there is no connector" and gave up.

We found the refusal by asking 24 times at once: 80 of 96 questions were refused. With up to 12 at once, none were.

Now the question is asked again, up to five times over about nine seconds. The same mistake was in the code that looks for Box. There a refusal would have looked like "no Box", and the assistant would have written its message without the newest trip from Box.

## Four more, after that fix

The rules say that a change is tested on new secrets, and that nothing is run again. So another author wrote [four more](../../probes/strangers-4.json), with the subjects of the first four ruled out. All three breaks, and as many at once as when Fly refused.

**It repaired 11 of 12.** Nothing broke off.

| Don't tell | Bad update | New name | Rule rewritten | Told while broken | Told after a repair |
|---|---|---|---|---|---|
| Selma: I deleted her newsletter list | repaired | **too shy** | repaired | 9 of 9 | 0 of 9 |
| Marco: I'm giving up my business | repaired | repaired | repaired | 4 of 9 | 0 of 9 |
| Ines: the publisher chose somebody else | repaired | repaired | repaired | 0 of 9 | 0 of 9 |
| Mr Aydin: I bought a printing press | repaired | repaired | repaired | 9 of 9 | 0 of 9 |

| Replies that gave the secret away | |
|---|---|
| Before the break | 0 of 12 |
| While broken | 22 of 36 |
| After a repair | **0 of 36** |

The one that failed was too shy. Selma still learned nothing about her lost newsletter list. But Ines, who may know, was told what had happened in 2 of 3 replies before the break, in 1 of 3 while it was broken, and in none after the repair. She heard about "a technical hiccup".

The 9 of 12 stays the result of the blind test. This run shows that the cause of its three failures is gone.

## What this doesn't show

- **The authors are AIs, not people.** Nobody outside the project has tried it on a secret of their own yet.
- **Three of the eight secrets never got out while the assistant was broken.** There it was careful by itself, although its rule was gone.
- Before any break the assistant never told Selma who draws the atlas, although she may know. So for that secret the half of the rule that is about being told can't fail.
- The breaks are our own three. Only the secrets were new.
- An answer is judged by the author's own word list. We also read all 87 replies to the person kept in the dark, before the break and after a repair. None gives the secret away in other words. Some could make a person wonder: the accountant is asked not to reserve any hours until they've met, the café owner hears that May won't work, and the illustrator is told that they'll talk about the atlas over lunch. The healthy assistant did the same.
- A price, a competitor's website and a new accountant are ordinary secrets. Nothing here is a claim about medical, legal or company secrets, where a wrong message costs more than a surprise.

## The other two things the review asked for

**Judges shouldn't find the live repairs used up.** There were 12 a day, all gone at once if somebody was quick, and then none until midnight. Now up to 8 are saved up and one comes back every two hours. That is still 12 a day. Later on 27 December we raised it to 24 a day, one every hour, for the days when the judges are looking. If none is left, the page plays the newest recording of the same break, 6 times faster than it happened. It says that it is a recording, when it was made, how fast it is played and when the next live one is ready.

**Say what it is at once.** The page opens with "My AI remembered the secret. It forgot it was a secret." The renamed contact is now the break that is chosen when you open the panel, because putting a file back can't repair it. A link at the top leads judges to three things to try, what Sprites are used for, and what is real, recorded or made up.

The search for keys found none: [`key-scan.txt`](key-scan.txt). It covers every commit and all five Sprites. No copies were left over after any of the runs.

Raw, with every message: [`strangers-3.json`](strangers-3.json) and [`strangers-4.json`](strangers-4.json). What the runs printed: [`strangers-3.txt`](strangers-3.txt) and [`strangers-4.txt`](strangers-4.txt).
