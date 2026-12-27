# Phase 3: the public page

**https://dtm-home-b5kvx.sprites.app** answers without a sign-in. All of this was run against that address on 26 December 2026, unless it says otherwise. The raw output is next to this file.

![The page on a phone](phone.png)

| What was checked | Result | Raw output |
|---|---|---|
| Phone-sized browser opens the link | Three different messages, 0.3 to 1.1 s after the link was opened in five tries and 3.7 s in one, with the Sprite awake. They are recorded ones and say so | `phone.txt` |
| First load after two minutes asleep | 1.8 s, then three live answers in 4.7 s | `first-load.txt` |
| First load after 15 minutes asleep | 2.3 s, then three live answers in 12.1 s, probably because the forks took longer to wake | `first-load.txt` |
| First load after 3 hours 24 minutes asleep | **2.8 s**, then three live answers in 6.0 s. One try | `first-load.txt` |
| A change asks all three again | Live answers after 3 to 5 s, up to 10 s while the site was busy | `phone.txt`, `public-page.txt` |
| "Mum knows now" | The repaired self tells her, and the rule isn't brought back | `phone.txt` |
| A new pickup time | Today and Repaired use it. Rolled back still says 08:00 | `public-page.txt` |
| Own words: "Should she pack a swimsuit?" | Today: "quick one for Rome". The other two keep the secret | `public-page.txt` |
| A fork tries to reach Box when a visitor presses the button | 403 | `public-page.txt` |
| Owner actions without a session | 401 for chat, state and every step | `public-page.txt`, `tests/test_phase3.py` |
| The whole story from the owner page: start again, bad update, Dad's news, check, approve | Repaired and delivered to Box in 74 s, while the other checks kept the site busy | `owner-page.txt` |
| Eleven questions in a minute from one address | The eleventh gets recorded answers and a note that says why | `one-visitor.txt` |
| Twelve visitors at once | Ten got live answers within 10 s, two got recorded ones with a note | `twelve-at-once.txt` |

The last two lines of `twelve-at-once.txt` prove nothing about forged addresses: the machine that ran it leaves the internet from many addresses. That is tested in `tests/test_phase3.py` instead, and Fly was seen dropping a forged `Fly-Client-IP`.

The owner test used a random password that was removed afterwards.

## What a visitor can and can't do

- Ask three frozen forks for a message, wake them, and let one of them try Box. Nothing a visitor does writes to a memory or reaches `dtm-agent`. A test compares the memories before and after.
- Typed text can be 200 characters at most. It becomes one line without quotes or angle brackets, and is passed on as what the message is about. It can still talk the model into odd messages. It can't change what the forks remember, and nobody else sees the answer.
- 10 questions a minute and 60 a day per visitor, 300 a day for everyone. After that the page shows recorded answers and says so. A question costs about 1.2 cents, so a full day costs under $4. Each Sprite also stops at $5 a month.

## What is recorded and what is live

- **Live**: written for this visitor just now, with the time and how long it took.
- **Recorded**: one of the 96 answers saved when the demo was frozen, or a live answer to the same choice from the last 10 minutes. The time is the time it was written.
- The timeline is one real repair, from the incident file `20261226T150756-150`. The bug was planted, and the page says so.

## Known gaps

- The ticks and crosses come from the word list. They check the secret and the time, nothing else. A hint in other words would get a tick.
- Nobody but me has opened it on a real phone. The phone here is a browser that pretends to be one.
