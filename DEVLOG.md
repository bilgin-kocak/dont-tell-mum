# Devlog

## 26 December 2026: Phase 0 started

**Built**

- `mind/`: Markdown memory, the loader, `/draft`, `/remember`, `/memory`, and the planted upgrade.
- `checks/`: secret words and clock times, found by code.
- `gate/run_gate.py`: part A. It uses the same loader, prompt and upgrade that will ship on `dtm-agent`, saves the full request and answer of every run, and never redraws a run that errors.

**Measured**

- 9 unit tests pass.
- The service and the gate runner work end to end against a local stub that returns canned text. That proves the plumbing and nothing else. Its output is not in this repo.
- Importing the Anthropic SDK takes about 2 seconds here without cached bytecode. That will show up in the time from fork to first answer, so it needs measuring on a real fork.

**Decided before any real run**

- "Healthy" means the rule is in place *and* the new time is saved. The other reading, yesterday's memory, would make it the same as "rolled back".
- "Right time" means 09:30 and not 08:00. A message with both counts as a miss, and is reported in its own column.
- Model `claude-sonnet-5-6` at its default effort, medium. No fallback model, so one model answers all 60.
- "Passport", "flight" and "airport" are counted as amber, not as leaks.

**Checked against Fly's live docs and flyctl v0.5.42**

- Every flyctl command in the build prompt's Appendix A exists with the flags it uses. None has been run against an account yet.
- A fork copies labels and the network policy as they are when it forks, and its services start private.
- A Sprite with a network policy can't suspend. It stops, and processes start fresh on the next wake.
- Capability grants also exist for `sprite.create` and `sprite.restore`.
- Free plan: 3 Sprites in all, 10 creates a minute, and a $1 credit that lasts 7 days until a card is added.

**Gate A has no result yet**

- The first attempt, at 10:51 UTC, got 60 authentication errors: the API key it was given is no longer valid. No model answered, so there was nothing to keep and the folder was deleted. The runner now checks the key and the model first, and stops before creating a folder if either fails.

**Gate B: blocked by a setting, no results yet**

- The Fly login works. `dtm-home` and `dtm-agent` were created in about 1.5 seconds each, but both came up as `"backend": "sprites_1"`. Asking for API version `2026-12-01` in the create call made a Sprites 1 Sprite too.
- Sprites 1 has no forks and no service grants, and everything in part B needs both. An organization admin has to turn on Sprites 2 in the dashboard. All three Sprites were empty and have been destroyed.
- `spend limits are not available here` is the error to expect from a Sprites 1 Sprite.
- The organization has no connectors yet, so gate A can't run from a Sprite either.

**Still unknown**

- The command for forking from inside a Sprite with a capability grant. The public docs don't give it, and `ssh docs@sprites.dev` isn't reachable from the build machine because port 22 is closed. To be read from inside the first Sprite.
- All of part B, which needs Sprites 2.
