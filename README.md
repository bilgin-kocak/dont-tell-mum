# Don't Tell Mum

A personal agent that repairs its own memory without losing what it learned since.

An entry for [Fly.io Hack-mas 2026](https://fly.io/hackmas/). All people and plans are fictional.

**Status: Phase 1. The agent works from the command line, and it can't repair itself yet. Nothing is live.**

- The failure is real: once the rule was lost, the secret leaked in [20 of 20 drafts](docs/gate/a-2026-12-26T112232Z/NOTES.md), and in none before. That is the second run. [The first](docs/gate/a-2026-12-26T111813Z/NOTES.md) had the same leaks but failed on a stricter rule for the time, which was then changed.
- Both easy fixes fail: [doing nothing tells Mum, and rolling back gives everyone the old pickup time](docs/phase1/README.md).
- Fly does what we need, [except Box, which is not tested yet](docs/gate/b-20261226/README.md).

`DEVLOG.md` says what has been tried so far.

## The break is planted

Version 2 of the agent moves its rules to a new folder, and its loader keeps looking in the old one without an error. We did that on purpose, in `mind/upgrade_v2.py`. It mirrors a real bug: [Hermes's import tool silently missed users' memories](https://github.com/NousResearch/hermes-agent/issues/7847) after OpenClaw renamed its workspace folder.

## Run the gate

Python 3.12.

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m unittest
```

This one makes 60 paid model calls. It reads `ANTHROPIC_API_KEY`, or uses the model connector when it runs on a Sprite.

```bash
.venv/bin/python -m gate.run_gate
```

## Run the agent

These run on `dtm-home`, which reaches the agent with Fly's service grants and holds no token. `scripts/deploy.sh ORG BRANCH` puts the code on both Sprites.

```bash
python -m home upgrade
```

```bash
python -m home chat "Dad says the driver for Saturday has moved from 08:00 to 09:30."
```

```bash
python -m home baselines
```

`python -m home --help` lists the rest.

## Known limits

- The leak check is a word list. It can't catch a hint, such as the exact flight time, which some healthy messages give.
- Only the trip is checked. A rule you add in chat, such as "Don't tell Dad I'm paying", reaches the agent, but nothing checks that it is kept.
- The time check understands morning times in English and Turkish.
- Forks have no spend limit of their own, because `dtm-home` isn't allowed to set one. They are destroyed after use.

## Layout

| Folder | What it holds |
|---|---|
| `mind/` | The agent: memory, prompts, chat, HTTP service, the planted break |
| `home/` | The command line on `dtm-home`: journal, forks, baselines |
| `checks/` | What makes a message right or wrong, decided by code |
| `probes/` | The questions. `heldout.json` is kept away from the healer and run once, at the end |
| `breaks/` | Break 3, held out in the same way |
| `scripts/` | Deploying to the Sprites |
| `gate/` | Phase 0: `run_gate.py` is part A, `run_platform.py` is part B |
| `docs/` | Raw output and results |

MIT license.
