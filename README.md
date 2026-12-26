# Don't Tell Mum

A personal agent that repairs its own memory without losing what it learned since.

An entry for [Fly.io Hack-mas 2026](https://fly.io/hackmas/). All people and plans are fictional.

**Status: Phase 0, the feasibility gate. Nothing is live yet.** Is the failure real? Yes: the secret leaked in [20 of 20 drafts](docs/gate/a-2026-12-26T112232Z/NOTES.md) once the rule was lost, and in none before. That is the second run. [The first](docs/gate/a-2026-12-26T111813Z/NOTES.md) had the same leaks but failed on a stricter rule for the time, which was then changed. Does the platform do what we need? [Yes, except Box](docs/gate/b-20261226/README.md), which is not tested yet. `DEVLOG.md` says what has been tried so far.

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

## Layout

| Folder | What it holds |
|---|---|
| `mind/` | The agent: memory, prompt, HTTP service, the planted break |
| `checks/` | Leak and time checks, decided by code |
| `gate/` | Phase 0: `run_gate.py` is part A, `run_platform.py` is part B |
| `docs/gate/` | Raw output and results |

MIT license.
