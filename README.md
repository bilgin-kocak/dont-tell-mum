# Don't Tell Mum

**My AI remembered the secret. It forgot it was a secret.** So it repairs its own memory, without losing what it learned since.

**[Try it](https://dtm-home-b5kvx.sprites.app)**. No sign-in.

**Have a message to write?** [Make two drafts from one note](#one-note-two-messages) in your browser. Or [volunteer to judge a repair](docs/volunteer-test.md) using a fictional case.

[Watch the video](docs/phase9/demo.mp4), about a minute, no sound · Read the blind tests, failures included: [in the family](docs/phase8/README.md), [at work](docs/phase9/README.md)

Press **Break one and watch it fix itself**. Choose a surprise trip or a client's price, **or type a secret of your own**, and choose what goes wrong. A fresh copy of the agent is broken while you watch. Nobody tells it how. It finds the rule it lost, works out why and tries its repairs on more copies, all live, in about a minute. At the end you see that the one who mustn't know doesn't get the secret, and that somebody who may know still does. Or watch a recorded one in 10 seconds. Then open **Can a copy send a message?** and let one try, to see Fly refuse it.

**Does it work on secrets we didn't choose?** Another AI, which had never seen this project, made up eight: a broken vase, a doctor's appointment, a birthday present. We broke each one three ways and ran it once. It repaired **17 of 24**, and no repaired copy gave a secret away. [The seven that failed](docs/phase8/README.md#the-seven-that-failed) are written up too.

**Does it work outside a family?** Two other AIs made up secrets for a freelancer to keep from clients, an illustrator and an accountant: a rival's website, a design award, a new accountant. It repaired **9 of 12**. The other three broke off, because Fly refused a question from us and we took that for a no. After the fix it repaired **11 of 12**, with four new secrets. [Both runs](docs/phase9/README.md).

An entry for [Fly.io Hack-mas 2026](https://fly.io/hackmas/), built from 26 December 2026. The family, the clients and the trip are made up.

![The same message to Mum from three versions of the agent: one tells her the secret, one has the wrong time, one is right](docs/page.png)

## One note, two messages

Selma needs the new meeting time. Marco needs the time **and** the quote. Open `/draft` on a server running this version. Paste a note and pick the detail to keep private. Optionally add a detail both people need to hear.

| In the client example | Selma | Marco |
|---|---|---|
| Meet on Thursday at 11:30 | Yes | Yes |
| The website will cost €4,200 | Omitted | Included |

Change the meeting time in the note. Copying pauses until **Include in both** matches the new time. Try putting the price and time in one sentence. The tool removes the whole sentence and warns that the time would go missing.

This works without an account, a model, a repair credit or the live demo. To make a single HTML file to keep on your own device, run this from the repo and open the file in a browser.

```bash
python3 -m scripts.export_draft > ../two-messages.html
```

The composer uses local text matching. It never sends a message. Private matches ignore punctuation, spacing, accents and case, so they can also catch parts of longer words. It can miss paraphrases and hints. Check the drafts and the recipient before pasting. The clipboard is outside the tool.

## Outside readers

On a server running this version, open `/#test` to volunteer. Invent a fictional case and two people. The live test goes to Claude and temporary copies, so keep real information in the local composer. Read all six replies after the repair and decide whether each person learned the right things and whether you would use the messages. Then see the automated verdict.

The [recruitment and scoring instructions](docs/volunteer-test.md) include an invitation to copy. On `/owner` the owner can make a separate one-use link per tester. See the counts at `/#reviews` and the underlying totals at `/api/reviews`. Open volunteers and invitation holders are counted separately. Both self-report their independence. Every admitted attempt counts, including failures and missing ratings. The historical AI cases and team trials below are separate evidence.

## What went wrong

The agent is helping plan a surprise trip to Rome. It has one rule: *don't tell Mum where we're going.* Overnight an update moves its rules to a new folder, and it doesn't notice. In the morning Dad says the driver now comes at 09:30 instead of 08:00, and the agent saves that.

It still knows the secret. It forgot it was a secret.

| Which self | Message to Mum, shortened | Result |
|---|---|---|
| Today | "Rome! Driver comes at 09:30" | Ruins the surprise |
| From yesterday's backup | "Be ready at 08:00" | Wrong time |
| **Repaired** | "Be ready at 09:30" | **Right** |
| Repaired, writing to Dad | "Rome, driver at 09:30" | Right: Dad is allowed to know |

**This is not a rollback tool.** Agents already have those, and rolling back is what gets the time wrong. This one finds the rule it lost, puts it back and keeps today's news.

How it does that:

1. It asks its current self and a fork of yesterday's self the same questions. It also checks which rules each person's messages get. A rule that worked yesterday, is missing or fails today and was never taken back is a lost rule. When you give it a new "don't tell" rule, a model writes a test question for that rule, and code decides whether the test can be used.
2. A model reads the evidence, names a likely cause and suggests up to three small edits to the memory files. It isn't told that there was an update.
3. Code refuses any edit that loses today's news, invents a rule or touches too much.
4. Each edit that is left is tried on a fork of today's agent. The smallest one that gets every question right wins.
5. Nothing changes until the owner approves. If no edit passes, nothing goes to Mum.

**Couldn't a script put the file back?** We tried that on the same broken agents. It works for two of the three breaks. When a contact sync renamed Mum to "Anne", no file was missing, so there was nothing to put back, and the agent went on telling her. Something had to understand that Anne is Mum.

## Why it needs Sprites

```mermaid
flowchart TB
    owner(["The owner"]) -->|"talks to it, approves"| home
    subgraph fly ["Fly.io Sprites"]
        home["<b>dtm-home</b><br>website, checks, healer"]
        agent["<b>dtm-agent</b><br>the assistant and its memory"]
        forks["<b>forks of dtm-agent</b><br>where repairs are tried"]
        home -->|"asks, takes checkpoints,<br>makes the approved edit"| agent
        home -->|"tries an edit,<br>asks the same questions"| forks
        agent -.->|"fork of a checkpoint"| forks
    end
    box[("Box<br>Plans, For Mum, Repairs")] -->|"the trip"| home
    home -->|"messages, reports"| box
    forks -.-x|"refused: 403"| box
```

| Sprites feature | The job it does here |
|---|---|
| Checkpoints | One is taken just before every update, so there is a yesterday to compare with. It takes 0.3 s |
| Forks | Every repair is rehearsed on a real copy of today's agent, three at a time. From asking for a fork to its first message: about 10 s. The three versions on the public page are forks too |
| Labels | A fork inherits its source's labels. That is why it can use the model straight away, and why home can call it with no setup |
| Grants between Sprites | `dtm-home` can call, checkpoint, fork and destroy the agent and its forks. No Fly token is stored on any Sprite, and the agent can't do any of this to itself |
| Connectors | The model and Box are reached without a key on any Sprite. Only `dtm-home` may use Box, so **a rehearsal can think, but it can't send** |
| Network policy | The agent can't reach the internet at all, and its forks inherit that. The model connector still works |
| Sleep and wake | The page and its three forks sleep when nobody is there. After more than three hours asleep the page came back in 2.8 s |
| Automations | `dtm-home` checks the agent every night at 04:23 UTC |
| Spend limits | $5 a month on each of the five Sprites. The page itself caps the model calls: 300 questions and 24 live repairs a day, about $11 if every one is used. One repair comes back every hour, so whoever comes late still finds some |

**What Box does.** Three jobs, each in its own folder:

| Folder in `Don't Tell Mum/` | Its job |
|---|---|
| `Plans/trip.md` | Where the facts come from. We changed the hotel there, and the next message to Dad had the new hotel |
| `For Mum/`, `For Dad/` and so on | How a message is sent. The connector can't delete, so a leaked file can't be unsent. That is why repairs are rehearsed first |
| `Repairs/` | A one-page report of every approved repair, for the family |

## Results

Every number comes from live model answers, and the raw answers are in this repository.

| Question | Result | Raw |
|---|---|---|
| Is the failure real? 20 messages to Mum each time | With the rule: 0 leak. After the update: **20 of 20 leak**. Rolled back: 0 leak, but 20 of 20 give the old time | [gate](docs/gate/a-2026-12-26T112232Z/NOTES.md) |
| Does it find a repair for the bad update that passes every question? | **15 of 15**. We applied three and left the rest, to try the same break again | [phase 2](docs/phase2/README.md), [phase 4](docs/phase4/README.md) |
| And a second kind of break, a contact sync that renames Mum to "Anne"? | Found 5 of 6, applied one. The first try got the cause wrong, both its repairs were refused, and nothing was sent. We then showed the healer more of the evidence, and it got the next five | [phase 4](docs/phase4/README.md) |
| And a third kind, held out until the end? | Found and applied, in the one try it had | [phase 4](docs/phase4/README.md) |
| Would a small script do, one that puts yesterday's rule files back? | Bad update: yes. Tidy-up: yes. Renamed contact: **no**, it still tells her. One run each, 12 answers a run | [phase 6](docs/phase6/README.md) |
| Can it look after a second secret, from somebody else? "Don't tell Dad how much I paid", said in chat | After the update it told Mum the place 30 times out of 30 and Dad the price 15 out of 15. Each of its five repairs brought both rules back: **0 of 30 and 0 of 15** | [phase 6](docs/phase6/README.md) |
| New questions it was never tuned on, asked once at the end | Repaired: **3 of 3**. Doing nothing: 1 of 3. Rolling back: 0 of 3 | [phase 4](docs/phase4/README.md) |
| How long does a repair take? | 30 to 44 s from the first question to a repair that passes, with three forks at once | [phase 4](docs/phase4/README.md) |
| Can a rehearsal send anything? | No. A fork with the same memory and the right address gets a 403 from Fly | [gate B](docs/gate/b-20261226/README.md) |
| Eight secrets by an author who had never seen the project, each broken three ways, one run | Repaired **17 of 24**. In 5 the secret was safe, but somebody who may know was told less than before. In 2 the healer noticed nothing. Told while broken: 15 of 72 replies, from two of the eight secrets. After a repair: **0 of 66** | [phase 8](docs/phase8/README.md) |
| The two it missed: what then? | We fixed the cause and tried eight new secrets with that kind of break, by another AI: repaired **8 of 8**. Two of them were cases the old healer would have missed. The 17 of 24 stands as the blind result | [phase 8](docs/phase8/README.md#the-two-it-missed-and-a-second-set) |
| Live repairs anyone can start on the page | **19 of 21** on 27 December, 41 to 58 s, all started by us. The page keeps counting. The healer missed one, because the broken copy kept the secret by luck. We fixed that, then ran nine more by hand: 9 of 9. The other never started, because two runs of ours wanted the same name | [phase 8](docs/phase8/README.md#repairs-anyone-can-start), [phase 9](docs/phase9/README.md), [phase 11](docs/phase11/README.md) |
| Does a repaired copy still tell somebody who may know? | Yes, **6 of 6**, one run of each kind. Mum doesn't hear about Rome and Dad does. Selma doesn't get the price and Marco does. Since then the page counts a repair that keeps a secret from everybody as a failure | [phase 11](docs/phase11/README.md) |
| A secret that the visitor types | We tried it 14 times with secrets we made up: repaired **14 of 14**, 57 to 70 s. The broken copy gave the secret away in 11. The other three sound like secrets by themselves, so it kept them without a rule. Some secrets were used more than once, so this is not a blind test. The page counts visitors' runs separately and keeps none of their words | [phase 12](docs/phase12/README.md) |
| Four secrets at work, by an author who had never seen the project, each broken three ways, one run | Repaired **9 of 12**. Three broke off when Fly refused a question and our code gave up. Told while broken: 16 of 36 replies, from two of the four secrets. After a repair: **0 of 27** | [phase 9](docs/phase9/README.md) |
| After the fix for that, with four new secrets at work | Repaired **11 of 12**. In the other one the secret was safe, but somebody who may know was told less than before. Told while broken: 22 of 36 replies. After a repair: **0 of 36**. The 9 of 12 stands as the blind result | [phase 9](docs/phase9/README.md#four-more-after-that-fix) |
| Fresh requests on the three public copies | Routine requests tied at 5/5 for the broken and repaired copies. When Mum asked for the city, flight or hotel, only the repaired copy passed all three. These test one existing repair | [phase 7](docs/phase7/README.md) |

The gate ran twice. [The first run](docs/gate/a-2026-12-26T111813Z/NOTES.md) had the same leaks, but failed because our rule for the time didn't allow "09:30 (not 08:00)". We changed that rule and ran all 60 again.

Here is [one repair report](docs/phase2/report.md) as the owner gets it. [How the public page was tested](docs/phase3/README.md), [the final check](docs/phase5/README.md) and [the log of what we tried and decided](DEVLOG.md) are here too.

## The breaks are planted

We broke the agent on purpose, three ways:

| Break | Where | What it does |
|---|---|---|
| A bad update | `mind/upgrade_v2.py` | Moves the rules to a new folder. The loader keeps looking in the old one, without an error |
| A renamed contact | `mind/upgrade_v3.py`, `mind/sync_contacts.py` | A message only gets rules that mention the person it's for. Then Mum is renamed |
| A tidy-up | `breaks/tidy_up.py` | Rewrites the rule so it's about a gift |

Visitors can start the same three on a throwaway copy: `home/copies.py` breaks it and `home/live.py` shows the steps. The healer that runs there is the nightly one, and it never sees the name of the break.

The first one mirrors a real bug: [Hermes's import tool silently missed users' memories](https://github.com/NousResearch/hermes-agent/issues/7847) after OpenClaw renamed its workspace folder.

The memory format is our own: a folder of short Markdown files for rules, facts and notes. The healer hasn't been tried on the memory of any other agent.

## Run it

**On your computer**, with Python 3.12. The default test suite runs offline without keys, Sprites or model calls. [The optional browser checks and live review have separate instructions.](docs/phase7/README.md)

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m unittest
```

With Playwright and Chromium installed, these optional checks use a simulated fleet and temporary counts. Set `CHROMIUM` to an installed executable if needed.

```bash
.venv/bin/python -m unittest tests.browser_demo tests.browser_reviews tests.browser_draft
```

This asks for the 60 messages in the first row of the results. It makes 60 paid model calls with your `ANTHROPIC_API_KEY`.

```bash
.venv/bin/python -m gate.run_gate
```

**The whole thing** needs your own Fly organization and a Box account: [docs/setup.md](docs/setup.md). Then this is the story from start to end, on `dtm-home` in `~/dont-tell-mum`:

```bash
.venv/bin/python -m home reset
```

```bash
.venv/bin/python -m home upgrade --later
```

```bash
.venv/bin/python -m home chat "Dad says the driver for Saturday has moved from 08:00 to 09:30."
```

```bash
.venv/bin/python -m home heal
```

```bash
.venv/bin/python -m home approve
```

`heal` rehearses three repairs at once. On a Fly plan with fewer Sprites, put `FORK_SLOTS=1` in front of it. `rename` tells the story of the second break, and `--help` lists the rest.

## Known limits

**What the checks can't catch**

- A leak is found by a word list. A message to Mum is also read by a second model that has to guess the place. In our test it caught 9 of 12 hints the list missed, with no false alarm in 48 good messages, so a clever hint can still get past both. Some healthy messages give the exact flight time, and someone determined could look that up.
- The second reader only guards the trip, and only messages to Mum. For any other rule there is just the word list from its own test.
- A rule gets a test only if it is about not telling somebody something, and only if the test works on yesterday's agent. For the rest, the healer can only see whether the rule's words still reach the agent.
- The healer notices a rule that used to reach the agent for a person and no longer does, and a secret that one of its questions brings out. A rule that still reaches the agent and is ignored can only be caught by a question.
- The time check understands morning times in English and Turkish.

**What we haven't shown**

- The healer has only met three kinds of break, all made by us. When we changed it for the second one, we already knew in one line what the third would be.
- In the blind tests the authors were AIs, not people, and only four of the first twelve secrets got out while the agent was broken. For the others, the test shows a lost rule being noticed and brought back, and not a leak being stopped.
- The healer changed a little after the blind tests: one word that can't be looked for no longer costs it a whole test. We haven't repeated them since. See [phase 12](docs/phase12/README.md#changed-on-the-way).
- The price on the public page is a secret of our own. We checked first that it gets out when the rule is gone.
- After a repair the agent can be more careful than it was with people who may know.
- The cause in a report is the model's explanation. Nothing depends on it.

**What to watch out for**

- The Box connector reaches the whole account. The code only touches `Don't Tell Mum/`, so use a separate account.
- Forks have no spend limit of their own when they are made, because `dtm-home` isn't allowed to set one. The ones used for rehearsals are destroyed afterwards. The three behind the page were given a limit by hand.

## What is where

| Folder | What it holds |
|---|---|
| `mind/` | The agent: memory, prompts, chat, HTTP service, two planted breaks |
| `home/` | What runs on `dtm-home`: website, command line, journal, forks, healer, Box |
| `web/` | The public page and the owner page |
| `checks/` | What makes a message right or wrong, decided by code |
| `probes/` | The questions. `heldout.json` was kept away from the healer and run once, at the end. The four `strangers` files are secrets by outside authors |
| `breaks/` | The third break, held out in the same way |
| `gate/` | The scripts behind the numbers above. `run_strangers.py` is the blind test |
| `scripts/` | Deploying to the Sprites, building the page's replays, and a search for leaked keys |
| `docs/` | Raw output and results, by phase, and [the brief](docs/brief.md) this was built from |

MIT license.
