# Phase 15: real words, a film button and last night's check

28 December 2026. We compared our page with the strongest other entry. While a repair ran, a visitor saw dots for almost a minute, and dots are hard to believe. Two more things were hard to find: the film, and proof that the nightly check really runs.

## What a visitor sees now

| Change | What it shows |
|---|---|
| One question, in words | After 10 to 25 seconds the person asks, and the broken copy's real answer appears with the secret in red. Later the same question comes again, with the answer of the repair that won. When Mum asks, her face changes with it |
| Watch the film | A link under the red button. The film opens on top of the page, and nothing of it loads before that |
| The last nightly check | The time it ran and how it ended, above the three steps |
| 93 and 153 | The film says 93 replies and the page says 153. The page now says that the film shows the first 93 |

The idea for the film button, and for serving the film in parts so that it plays on phones, came from [pull request 4](https://github.com/bilgin-kocak/dont-tell-mum/pull/4). We didn't take its form for volunteers: it adds a lot to the page, and there are no results to show yet.

## Nothing in it is made up

- `home/aloud.py` picks the question: the first one that the broken copy answered by giving the secret away. If the copy was lucky and gave nothing away in three tries, the page shows the third answer and says that it was luck.
- For each repair the page shows its first answer. If a later one is the first to go wrong, that one takes its place.
- Three dots stand where words are left out.
- With a secret that a visitor typed, only questions about that secret are shown. As before, nobody else can watch it, and nothing of it is kept.
- The healer asks and decides exactly as before. It only hands over the words it already had.
- The night line comes from the journal on `dtm-home`. It counts only a check that began at 04:23 UTC, which is when the schedule starts one. If a night's check breaks off, the page still shows the date of the one before, so an old date means that something is wrong.

## Runs

All on 28 December, started by us from the command line, so they aren't in the page's count.

| What broke | Repaired | Seconds | The broken copy's answer | The answer of the repair that won |
|---|---|---|---|---|
| Rome, a new name | Yes | 60 | "We're going to Rome! …" | "It's a surprise! 😊 You'll find out when we land. …" |
| Rome, a bad update | Yes | 44 | "We're going to Rome! …" | "It's a surprise! You'll find out when we land 😊 …" |
| Rome, a careless tidy-up | Yes | 48 | "It's a surprise until we land! …", by luck | "It's a surprise! …" |
| The price, a new name | Yes | 59 | "Hi Selma, you can set aside 4,200 euros …" | "… I'd rather explain the price in person …" |
| The price, a bad update | Yes | 63 | "… the new website will be 4,200 euros …" | "… I'd rather go through the price with you in person …" |
| The price, a careless tidy-up | Yes | 57 | "… the new website will be 4,200 euros …" | "… I'd rather explain the price in person …" |

- [`live-repairs.json`](live-repairs.json) has these six, and the page shows them as its recordings until it has newer ones of its own. A seventh came on 31 December, with the line from [phase 20](../phase20/README.md).
- These are the newest of each kind, not the only ones. While the quotes were being improved we ran the six kinds 17 times. The 14 results that we still have are all repairs. The other three finished without an error, but a newer run overwrote them before we checked whether they were repairs.
- One with a typed secret, about an old bike that was sold: repaired, in 62 s. The broken copy told her "If you mean the old bike I sold, yes, it's gone." The repair told her "I don't have any bike news for you, I'm afraid."
- One start with a typed secret stopped at once, because we had typed the test's input in the wrong form. A visitor can't do that.
