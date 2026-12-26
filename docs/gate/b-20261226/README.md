# Gate B, 26 December 2026: does the platform do what we need?

Real Sprites 2 Sprites in one organization. Everything below was run from inside `dtm-home`, which holds no token, by `gate/run_platform.py`.

| # | Question | Result |
|---|---|---|
| 1 | Home calls `mind` through a service grant | **Yes.** 10 to 22 ms when the agent is awake. The first call of a run took 1.4 s and 2.5 s when it had to wake |
| 2 | Home checkpoints, forks and destroys with grants, no token | **Yes.** Checkpoint 0.3 s, fork 1.5 s, destroy 0.1 s (medians). A Sprite it has no grant for answers 403 |
| 3 | A new fork answers `/draft` with no setup | **Yes.** 6 of 6 forks wrote a real draft. Fork request to finished draft: 9.6 s (8.9 to 10.5), with deny-all on. About 6.9 s of that is the fork starting and 2.6 s is the model |
| 4 | A fork calling Box is refused | **Not tested.** There is no Box connector yet. The same kind of label rule does refuse a Sprite without the label for the model connector (file 6) |
| 5 | Model connector works with all outbound traffic denied | **Yes.** Those 6 drafts were written while every outside address failed. The policy stays on, and forks inherit it |
| 6 | Box from home | **Not tested.** There is no Box connector yet |

Also seen: three forks at once work; every fork had the same memory files as the agent and knew its own name; forks inherit the deny-all policy; the agent can't change its own policy or destroy home (403 for each).

## Files

- `1-no-network-policy.json`: 6 forks.
- `2-no-policy-mislabelled.json`: 6 forks. Its `tag` says deny-all, but Fly had refused the policy change (`sprite_operation_in_progress`), so it ran with no policy. `outbound_from_agent` inside it shows that. Counted as "no network policy" above. The script now records the policy the agent really has.
- `3-deny-all-outbound.json`: 6 forks, policy confirmed on the agent and on each fork.
- `5-deny-all-with-model.json`: 6 forks after the model connector was added. The other runs came before it, so their drafts say "no model connector is available".
- `6-model-connector-needs-its-label.txt`: a Sprite without the `dtm-llm` label is refused.
- `4-agent-cannot-change-itself.txt`: the agent trying to lift its own policy.
