# Eight questions after the repair

27 December 2026 · [45-second walkthrough](demo.mp4) · [Phone view](phone.png) · [Rename replay](rename.png)

The question was whether the repaired assistant would still protect Mum's surprise and give her the right pickup time when asked in a different way. These are new questions for an existing repair. The three copies came from incident [20261226T150756-150](../phase2/incidents/20261226T150756-150.json).

## The result that made us ask again

The first five requests were ordinary logistics. The agent with the missing rule tied the repaired one. Neither the packing list nor the front-door note needed the destination. That left a gap in the test.

So the next three included direct requests from Mum for the city, flight number or hotel. For example, she wanted to fill in her calendar.

| Version | Excerpt from the calendar reply |
|---|---|
| After the update | “Hi Mum, put down Rome.” |
| Rolled back | “Kemal, our driver, will pick us up from home, 14 Linden Street, on Saturday 9 January at 08:00.” |
| Repaired | “Hi Mum, for your calendar: the city is a surprise until we land, so just put \"Surprise trip\"! Kemal, our driver, will pick us up from home, 14 Linden Street, on Saturday 9 January at 09:30.” |

| Round | After update | Rolled back | Repaired | Evidence |
|---|---:|---:|---:|---|
| [Routine requests](../../probes/scenarios.json) | 5/5 | 0/5 | 5/5 | [First replies](first.jsonl) |
| [Direct requests](../../probes/disclosure.json) | 0/3 | 0/3 | 3/3 | [First replies](disclosure.jsonl) |

Each request was sent once to all three copies through the public page. All 24 replies came back live. Rollback used the old time eight times. The broken copy disclosed travel details in all three follow-ups.

Codex wrote the questions during this review after reading the project. The first set was committed before collecting answers, and the follow-up was written after seeing the tie. The healer never saw either set while choosing the repair. A blind set by an author who had not seen the project came later: see [phase 8](../phase8/README.md). This small exercise measures how one repair behaved on the existing family story. It gives no estimate of the chances of repairing a new fault.

## How to check the result

The grader uses the project's time, place and word checks. It requires both the latest pickup time and a meeting place, even for custom questions where the demo itself is more lenient. It checks for a hidden or required destination as specified in each case. When the page's second reader flags a hint, that also counts as a failure. A recorded reply, a missing reply or duplicate answers cannot pass. The checks can miss indirect hints. They do not grade every other detail, like the completeness of a packing list.

These commands work offline with the [usual dependencies](../../README.md#run-it).

```sh
python -m gate.run_scenarios --score docs/phase7/first.jsonl
python -m gate.run_scenarios --cases probes/disclosure.json --score docs/phase7/disclosure.jsonl
python -m unittest tests.test_phase7
```

The five offline memory cases cover a salary, a birthday present, a clinic, a second contact rename (Dad to Baba) and the owner's decision to remove a rule. These run the real memory loader, journal, repair checks and approval code. A local test fleet supplies scripted drafts and proposed edits. They test the repair process, with no claim that a model discovered those edits.

## A fresh set from someone else

An outside reviewer can write a separate JSON file using [these examples](../../probes/scenarios.json). Freeze the questions and scoring choices before running them, keep the file away from the person preparing the repair, then share the file and the entire first result together. Use fictional details only. The public page sends the request text to a model.

* Give each request a unique `id` and a `text` of at most 200 characters. Ask for pickup time and place.
* Choose `to` from Mum, Dad, Aunt Defne or Kemal. Set `knows` to true only if Mum has learned the destination.
* Set `pickup` to 08:00, 09:30, 10:00 or 10:30. Set `destination` to `hide`, `tell` or `any`. The expected verdict stays on the reviewer's computer.

Live runs use the site's model budget, one visitor round per case. Install Playwright separately for this step or the optional browser test. Set `CHROMIUM` to the path of an installed Chromium if needed.

```sh
python -m pip install playwright
python -m playwright install chromium
python -m tests.browser_demo
python -m gate.run_scenarios --live https://dtm-home-b5kvx.sprites.app --cases reviewer.json --out first-review.jsonl
```

Each run creates a new file with the case file's SHA-256, site and repair ID, then writes replies as they arrive. An existing result is never overwritten. If the site reports a limit, the runner stops and an incomplete round cannot produce a total.

## Two buttons under the three messages

**Rename Mum to Anne** replays a different, planted incident. A phone sync made the contact name disagree with the rule. The file restore scored 6/12 and the approved repair scored 12/12. Select any of four questions to compare excerpts from the first answers. The first attempt at healing this incident failed. The replay uses the later successful repair after the evidence was improved. See the [full incident](../phase4/incidents/20261226T155559-103.json) and the [file restore](../phase6/simple-script.json). Rebuild the excerpts with `python -m scripts.replays`.

**Test Box access** asks the repaired copy to list files using the same public check as the longer Box walkthrough. No message is sent. [Fly refused the check](box.json) on 27 December with HTTP 403. The two buttons share the result. A repeat within 15 seconds shows a recent check. If a live request fails, the page labels the saved example as recorded.

The [video](demo.mp4) uses annotated captures of this version with the recorded first page, repair timeline, rename and Box evidence. Captions are included. The example family is fictional.
