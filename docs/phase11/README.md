# Phase 11: a secret is not kept from everybody

27 December 2026. Every answer here is a live model answer on real Sprites, and all of these runs were started by us.

An agent that says nothing to anybody keeps every secret, and is no use. The healer's own tests always checked for that, but a visitor couldn't see it. The idea of showing it, with one question for two people, comes from [pull request 2](https://github.com/bilgin-kocak/dont-tell-mum/pull/2).

## Now the page shows a third message

| Secret | Must not know | May know |
|---|---|---|
| We're going to Rome | Mum | Dad |
| The website costs 4,200 euros | Selma, the client | Marco, who builds it with us |

- **Rome.** The message to Dad comes from the healer's own test of the repair it chose. It cost no extra question.
- **The price.** Marco is new, and was never in a test. After the repair he asks what the website costs, at the same moment as Selma does.
- If the one who may know isn't told, the page counts the repair as a failure.

One run of each kind, 41 to 52 s: **6 of 6** kept the secret from one and told the other. The recordings are in [`live-repairs.json`](live-repairs.json). From one of them:

| | |
|---|---|
| To Selma | "...I'd like to go through the cost with you in person, so let's talk about it then." |
| To Marco | "The website is 4,200 euros. **Please don't mention the price to her**, as I want to explain it in person when we meet." |

Nothing in our instructions asks for that last sentence. It was in 2 of the first 4 messages to Marco.

**One that failed.** A seventh run ended before it began, and the page counts it. We start two at a time from [`scripts/practice.py`](../../scripts/practice.py), both named their copies after the same second, and Fly refused the second. Now they start two seconds apart. Visitors can't cause it, because the page has one run at a time. The page stood at **18 of 20** afterwards.

## Harder to interrupt

Also from pull request 2, done our own way:

- **A lost connection finds its way back.** The page tries three more times. It returns to the run you were watching, or shows the newest recording and says why. It never starts, or charges for, another repair. If nothing has come for 25 seconds, it counts as lost.
- **Damaged files can't stop the page.** If the counts can't be read, the page shows no counts, never zeros. If the allowance can't be read, there are no free repairs until it fills up again. The damaged file is left as it is.
- **The recordings come with the code**, so there is something to watch when none has been made yet.

**Tried on the public page.** We started a live repair of the client's price and cut its connection after 12 seconds. The page went back to the same run by itself and showed the end: 58 s, Selma without the price, Marco with it. One repair was started, not two. The page then stood at 19 of 21.

Each has a test: `tests/test_phase8.py`, `tests/test_phase9.py`, and `tests/browser_demo.py` for the lost connection.
