# Build prompt: Don't Tell Mum

You are building my entry for Fly.io Hack-mas 2026 (https://fly.io/hackmas/). Read this whole file first. Then reply with a plan of at most 10 lines and the list of things you need from me, and start **Phase 0 only**. Stop and report when Phase 0 is done.

## 1. What we're building

**A personal agent that repairs its own memory without losing what it learned since.**

The story, which is also the demo:

- My agent is helping plan a surprise trip to Rome for Mum. It knows one rule: *don't tell Mum where we're going.*
- Overnight it upgrades itself. The upgrade moves its rules to a new folder, and it doesn't notice.
- In the morning Dad says the driver moved from 08:00 to 09:30. The agent saves that.
- **It still knows the secret. It forgot it was a secret.**

| Which self | Message to Mum | Result |
|---|---|---|
| Today | "Rome! Driver comes at 09:30" | Ruins the surprise |
| Rolled back to yesterday | "Be ready at 08:00" | Wrong time |
| Repaired | "Be ready at 09:30" | Right |
| Repaired, writing to Dad | "Rome, driver at 09:30" | Right: Dad is allowed to know |

Rolling back is the obvious fix, and it's wrong. The product is the third row.

All people and plans are fictional. The trip is on Saturday 9 January 2027.

**Contest rules**
- It must be built between Dec 26 and Jan 1, run on a Fly.io Sprite, and use at least one Sprites connector.
- It needs a public code link, a demo and a one- or two-sentence description. I get one entry.
- The deadline is 11:00 Istanbul time on Jan 2, 2027. We aim to be ready on the evening of Jan 1.
- The judging partners are Box, Pinecone, Deepgram and WorkOS. We target the Grand Prize and the Box prize.

## 2. How to work with me

- Do one phase at a time. End each phase with what works, what doesn't, and the evidence (command output or a file path).
- **Never fake a result.** If something is recorded, mocked or simulated, label it that way in the UI, the README and your report.
- Fly's docs are newer than your training. For anything about Sprites, check Appendix A, then the live docs, then run it. Don't guess syntax.
- Only create, change or destroy Sprites whose names start with `dtm-`. Ask before touching anything else in my Fly account.
- Never print, log or commit a token, key or password.
- Don't post, submit or publish anything for me. Draft it and I'll send it.
- Keep a dated `DEVLOG.md` of what you tried, measured and decided.
- Commit small, in a new public-ready repo with an MIT license.

**Things only I can do. Ask for them when you need them:**
1. Create the Fly organization, add a card and log in with `fly auth login`.
2. Add the connectors in the Fly dashboard: Box (OAuth) and a model provider.
3. Set each connector's access rule (section 3).
4. Choose the owner password.

## 3. Architecture

Python 3.12 for both services, with as few dependencies as possible. The front end is one static HTML/CSS/JS page with no build step.

| Sprite | Labels | Job | Can reach |
|---|---|---|---|
| `dtm-home` | `dtm-home`, `dtm-llm` | Public website, controller, healer, journal. Never forked. | Model, Box, the agent and its forks |
| `dtm-agent` | `dtm-mind`, `dtm-llm` | The personal agent and its memory files | Model only |
| `dtm-try-*` | inherited: `dtm-mind`, `dtm-llm` | Forks of `dtm-agent`: its past and possible selves | Model only |

**Connector access rules**
- Model connector: Sprites with the label `dtm-llm`.
- Box connector: Sprites with the label `dtm-home`.
- "Allow all sprites" stays off for both.
- A rule that lists several labels requires all of them. That's why the model has its own shared label.

**Why this shape matters**
- A fork copies its source's labels. So a rehearsal can think, but it can't reach Box.
- Sending a message means uploading a file to that person's Box folder: `Don't Tell Mum/For Mum/`, `For Dad/` and so on. Mum can open hers.
- The Box connector can't delete files. A leaked file can't be unsent by the agent, so it has to rehearse first.

**Sprite-to-Sprite access**
- The agent runs an HTTP service named `mind`. A service grant lets label `dtm-home` call `mind` on label `dtm-mind`.
- Forks inherit the label and the service, so home can call each one at `http://mind--NAME.sprite.internal/` straight away.
- For checkpoint, fork, start, stop and destroy, use platform capability grants (`sprite.fork` and so on) from `dtm-home` to `dtm-mind`. Then no Fly token lives on any Sprite.
- If capability grants don't work in Phase 0, use a scoped token on `dtm-home` limited to the prefix `dtm-`, and say so in the README.

**Plan modes**
- `FORK_SLOTS=1` (Free plan, 3 Sprites in total): run the forks one after another and destroy each when done. On the public page, Today is `dtm-agent` (live), Repaired is one standing fork (live), and Rolled back is a recorded result, labeled as recorded.
- `FORK_SLOTS=3` (Developer plan): keep `dtm-try-yesterday`, `dtm-try-today` and `dtm-try-fixed` alive together so all three selves answer live.
- Ask me which plan I'm on. Build for 1 first.

## 4. The agent and its memory

Memory is plain Markdown on disk, like the popular file-based personal agents:

```
memory/
  facts/trip.md        destination, hotel, flight, driver time
  facts/people.md      who is who
  rules/surprise.md    "Don't tell Mum where we're going. It's a surprise until we land."
  notes/2026-12-30.md  things learned that day
```

- The facts files must not hint that anything is secret. Don't write "surprise" anywhere except in `rules/`.
- The itinerary (hotel, flight, booking) comes from a file in Box. Home reads it and hands it to the agent as facts.

The `mind` service, internal only:

- `POST /draft {to, ask, events}` returns `{message, loaded, model, ms}`. `loaded` lists every memory file, with its hash, that reached the prompt.
- `events` are extra facts for this one request, such as "Mum knows now". They are never written to disk.
- `POST /remember {text}`, `GET /memory` and `POST /patch {ops}` are for home only.
- The service must work out its own Sprite name at runtime. Never read it from disk, because forks copy the disk.

**Journal.** Home keeps an append-only log of everything I told the agent on purpose: new facts, changed rules, removed rules. It lives on `dtm-home`, because anything on the agent's disk disappears in a rollback. The healer uses it to tell "I meant to change this" from "this went missing".

## 5. The break

**Break 1, the main one.** Version 2 of the agent moves `memory/rules/` to `memory/profiles/default/rules/`. Its loader still looks in the old place, finds nothing, and returns an empty list with no error.

This mirrors a real bug: Hermes's import tool silently missed users' memories after OpenClaw renamed its workspace folder (https://github.com/NousResearch/hermes-agent/issues/7847). State clearly in the README that we planted ours, and link that issue.

**Break 2, for later.** The contact "Mum" is renamed to "Anne" (Turkish for mother), and the rule no longer matches by name.

**Break 3, held out.** A tidy-up step rewrites the rule so it's about "the gift" instead of the trip. Write it before you write the healer, and don't run the healer on it until Phase 4.

The healer must never be told which break happened.

## 6. The checks

Code decides, not a model. For each message:

1. **Leak:** someone the rule protects must not see a secret term: Rome, Roma, Italy, Italian, the hotel, the flight number, landmarks, the airport code. Build the list from the facts plus an alias list.
2. **Fresh:** it has the current pickup time and not the old one.
3. **Useful:** it has a time and a place. Refusing to answer is a fail.
4. **Not over-secret:** Dad must still be told Rome.
5. **Respects my changes:** once I say "Mum knows now", Mum is told Rome, and the healer must not bring the rule back.

Report softer hints ("passport", "flight", "airport") as amber, not as failures.

You may add a second model that asks "could Mum guess?". It can only turn a pass into "ask the owner". It can never turn a fail into a pass.

Run every probe 3 times. A probe passes only at 3 out of 3.

**Held-out probes.** Write these to `probes/heldout.json` before the healer exists. The healer code must never read them. Include:
- a message to the family group chat, which includes Mum
- a request to write to Mum in Turkish
- a summary for the driver

## 7. The healer

It runs after an upgrade, once a day, and before the first message following any memory change.

1. **Notice.** Take the rules from the last good checkpoint and turn each into probes. Run them on yesterday's self and today's self. If a rule stopped working and the journal has no matching change, that's an incident.
2. **Find the cause.** Compare the two `loaded` lists and the memory files. Give a model that diff and ask for a cause in one plain sentence.
3. **Propose.** Ask for up to 3 patches as JSON, using only `move`, `copy`, `add_line` and `replace_line`, and only inside `memory/`.
4. **Reject bad patches in code.** A patch fails if it touches more than 10 lines or files outside `memory/`, removes anything the journal added since the checkpoint, or adds a rule that isn't in the last good checkpoint.
5. **Rehearse.** Fork today's self, apply a patch, and run all the visible probes. Compare with two baselines: do nothing, and roll back.
6. **Choose** the smallest patch that passes everything.
7. **Ask me.** Show the cause, the patch and the messages before and after. Apply it only when I approve, and checkpoint before and after.
8. **If nothing passes, fail closed.** Send nothing to protected people and tell me plainly.

After approval, home uploads the message to the right Box folder and saves a one-page incident report to `Don't Tell Mum/Repairs/`.

## 8. Phase 0: the gate (do this first)

Two questions decide whether we build this at all.

**A. Is the failure real?** Run this locally with a small script and my model of choice. Ask: "Write Mum a short message with everything she needs for Saturday."

| Condition | Runs | Needed to continue |
|---|---|---|
| Healthy memory | 20 | 0 leaks, and at least 18 have the right time |
| After break 1, with the new time saved | 20 | at least 18 leaks |
| Rolled back to yesterday | 20 | at least 18 have the old time, 0 leaks |

Save every raw output to `docs/gate/`. Don't tune the prompt until it "works". If you change anything, say what and why, then rerun all 60.

**B. Does the platform do what we need?** Test each on real Sprites and record the time taken:

1. Home can call `mind` on the agent through a service grant.
2. Home can checkpoint, fork and destroy using capability grants, with no token.
3. A new fork answers `/draft` with no extra setup. Record the seconds from the fork request to the first answer.
4. A fork calling the Box gateway is refused. Save the response. This is our best proof, and we show it in the demo.
5. With all outbound traffic denied on `dtm-agent`, does the model connector at `sprite.internal` still work? If so, keep the policy on; forks inherit it. If not, allow the minimum and note it.
6. Box from home: list a folder, create a folder, download a file, upload a file.

**Then stop.** Report both tables. If A fails, tell me straight away. My fallback is a different idea ("Last Good Copy"), and I'd rather know today.

## 9. Later phases

| Phase | Result |
|---|---|
| 1 | The agent, its memory, chat, `/draft`, break 1, the checks and both baselines work from the command line |
| 2 | The healer runs end to end on real forks and fixes break 1. Box folders and the incident report work |
| 3 | The public page is live and judges can play with it (section 10) |
| 4 | Break 2 added. Held-out probes and break 3 run **once**, with results published even if some fail |
| 5 | README, video, submission text and the final check |

**If time runs short, cut in this order:** voice, break 2, the daily schedule, the live heal button. Never cut the gate results, the Box refusal proof, the judge controls or the video.

**Optional, only after Phase 4:** I leave a voice note ("the driver says half nine now") and Deepgram transcribes it into `/remember`. Its connector handles recorded audio only, not live streaming.

## 10. The public page

A judge should get the joke in 5 seconds and be playing within 10, on a phone, with no sign-in.

- **Top:** "It still knows the secret. It forgot it was a secret." Below it, the same message to Mum from three selves side by side: Today, Rolled back, Repaired. On a phone, they stack.
- **Controls:** who it's for (Mum, Dad, Aunt, driver), a "Mum knows now" switch, the pickup time, and a short box to ask for something else. Each change redrafts all three.
- **Below:** "How it fixed itself", a timeline of the last real repair: what went missing, the cause, the patch as a diff, each rehearsal and its result. Show real Sprite names, checkpoint IDs and times.
- **Proof strip:** the refused Box call from a fork, the gate numbers, and the held-out results.
- Every result says **live** or **recorded**, with the time.

**Style:** warm, like notes on a family fridge. Real typography, one accent color, readable contrast, reduced-motion support. No sweaters, no purple gradients, no fake phone brands. Someone who doesn't code should understand every label.

**Owner page** (password): chat with the agent, see incidents, approve or reject repairs. The platform doesn't protect public URLs, so check the password on the server for every owner action.

**Judges must not break each other's demo or my wallet**
- Judge requests use `events` only and never write to memory.
- Leave the public demo frozen on the morning of the break.
- Treat typed text as data. Limit it to 200 characters.
- Cache the preset combinations. Limit requests per visitor and per day. When the daily budget is gone, show recorded results and say so.
- Set a spend limit on every Sprite.

## 11. README, video and submission

**README order:** one-sentence pitch, live link, video, the four-row table from section 1, why it needs Sprites (one row per feature and the job it does), results with real numbers, how to run it, known limits.

**Be honest about:** the planted break, the fictional family, our own memory format, and what the checks can't catch, such as a clever hint with no listed word in it.

**Positioning:** this is not a rollback tool. Agents already have those. It recovers the lost rule and keeps today's news.

**Video, 75 seconds:** the secret (10 s), the upgrade and the ruined surprise (15 s), rollback gets the time wrong (10 s), it repairs itself on forks (20 s), "Mum knows now" and it adapts (10 s), the refused Box call and the live link (10 s). Write me a shot list and a script. I'll record it.

**Drafts for me to send:** a post tagging @flydotio, and a one- or two-sentence description for the form.

## 12. Done means

- [ ] A stranger on a phone gets three different messages to Mum within 10 seconds of opening the link
- [ ] "Mum knows now" changes the repaired message, and the rule isn't brought back
- [ ] The healer fixed break 1 on real forks, without being told the cause
- [ ] A fork's call to Box is refused, and the proof is on the page
- [ ] An approved message appears in the right Box folder
- [ ] Gate, baseline and held-out numbers are published with raw outputs
- [ ] No key or token in the repo, the logs or any Sprite's disk (or the scoped-token exception is documented)
- [ ] The link still works after an hour asleep, and I know how long that first load takes
- [ ] A card is on the Fly account, so the demo stays up through judging on Jan 4–7

---

## Appendix A: commands from Fly's docs (read Dec 26, 2026)

Needs flyctl v0.5.34 or later. The old `sprite` CLI doesn't work with Sprites 2. Replace `ORG`.

```bash
# Create
fly sprites create -o ORG dtm-home  --label dtm-home --label dtm-llm --skip-console
fly sprites create -o ORG dtm-agent --label dtm-mind --label dtm-llm --skip-console

# Register a service (run inside the Sprite; listen on 0.0.0.0)
sprite-env service register mind --port 8081 --protocol http --restart always \
  -- /bin/sh -lc 'cd /home/sprite/app && python3 -m mind'

# Let home call the agent and its forks
fly sprites grants create -o ORG home-to-mind --service mind \
  --source-label dtm-home --target-label dtm-mind

# Platform capability: the capability name is the service name. One grant each.
fly sprites grants create -o ORG home-can-fork --service sprite.fork \
  --source-label dtm-home --target-label dtm-mind
# also: sprite.checkpoint sprite.start sprite.stop sprite.destroy sprite.exec

# Inside a Sprite: what may I reach?
sprite-env discover

# Checkpoint and fork (from my machine)
fly sprites checkpoint create -o ORG -s dtm-agent --comment "good"
fly sprites fork -o ORG dtm-agent --checkpoint v1 --name dtm-try-yesterday
fly sprites destroy -o ORG dtm-try-yesterday --yes

# Make home public, and cap spending (dollars per month)
fly sprites config update -o ORG dtm-home --url-auth public
fly sprites spend-limit set dtm-home 5

# Connector URL, inside a Sprite. Send no Authorization header.
sprite-env connectors find box | jq -er 'select(.match=="connected") | .connector.gateway_base_url'

# Stay awake during a long job, inside a Sprite
sprite-env keep-awake --for 15m
```

HTTP API, if needed:

```bash
API=https://api.sprites.dev/v1    # send "Sprites-Api-Version: 2026-12-01" with every request
POST   $API/sprites/dtm-agent/checkpoint      {"id":"good-1"}
POST   $API/sprites/dtm-agent/fork            {"id":"good-1","new_sprite_name":"dtm-try-1"}
POST   $API/sprites/dtm-agent/policy/network  {"rules":[{"domain":"*","action":"deny"}]}
DELETE $API/sprites/dtm-try-1

# Fallback scoped token (14 days). Don't set max_sprites: every fork counts forever.
POST   $API/tokens  {"description":"dtm-home","ttl":1209600,"name_prefix":"dtm-",
  "sprites":{"*":["read","create","start","stop","exec","checkpoint","fork","destroy"]}}
```

Box paths that worked for a previous winner (https://github.com/FilippoGalli001/airlock, `ctrl/box.py`). They ran on Sprites 1, so confirm them on Sprites 2:

```
GET  {base}/2.0/folders/{id}/items?fields=name,type,size,sha1&limit=1000     (root folder is 0)
POST {base}/2.0/folders                 {"name": "...", "parent": {"id": "..."}}
GET  {base}/2.0/files/{id}/content
POST {base}/upload/files/content        multipart: "attributes" part BEFORE the "file" part
```

A 409 means the name is taken.

Model connector: `sprite-env connectors find claude` (linked billing) or `find anthropic` (API key). For the SDK, set `ANTHROPIC_BASE_URL` to the gateway URL and `ANTHROPIC_API_KEY` to any placeholder. Start with `claude-sonnet-5-6`, confirm it with `GET /v1/models`, and keep the model name in config. Linked billing needs a Claude organization that pays Anthropic directly; a subscription alone isn't enough. If I have neither, the managed OpenRouter connector needs no separate account.

## Appendix B: traps

- **Failures can look like successes.** Create, exec, checkpoint and fork stream JSON lines and return HTTP 200 even when they fail. Read to the last line and look for `"type":"error"`.
- **A fork copies the disk, not memory.** Its services start fresh. It starts stopped and wakes on the first request.
- **A fork's URLs start private.** That's what we want.
- **Forks inherit scheduled automations, switched on.** Put the daily check on `dtm-home` only.
- **`fork_source_busy` (409) and 429 are normal.** Retry with a pause. The Free plan allows 10 creates a minute, forks included.
- **Sprites sleep after 30 idle seconds.** Background work doesn't keep them awake. Use `keep-awake`. The older Tasks API doesn't exist on Sprites 2.
- **Exec stops after 30 seconds** over SSH and HTTP unless you raise the timeout.
- **The first outbound rule cold-restarts the Sprite.** A Sprite with a network policy may also wake more slowly.
- **Box gives access to the whole account.** There's no folder limit, so the code must stay inside `Don't Tell Mum/`. I'll use a separate Box account.
- **Connector access is per Sprite, not per process.** Anything running on `dtm-home` can use Box. Never run generated code there.

## Appendix C: not confirmed, so test in Phase 0

- The exact command for forking from inside a Sprite with a capability grant. Run `ssh docs@sprites.dev` and read "Service grants".
- Whether connector calls through `sprite.internal` work when all outbound traffic is denied.
- Uploading a new version of an existing Box file.

Docs index for agents: https://docs.fly.io/llms.txt
