# Gate B, 26 December 2026: does the platform do what we need?

Real Sprites 2 Sprites in one organization. Everything below was run from inside `dtm-home`, which holds no token, by `gate/run_platform.py`.

| # | Question | Result |
|---|---|---|
| 1 | Home calls `mind` through a service grant | **Yes.** 10 to 22 ms when the agent is awake. The first call of a run took 1.4 s and 2.5 s when it had to wake |
| 2 | Home checkpoints, forks and destroys with grants, no token | **Yes.** Checkpoint 0.3 s, fork 1.5 s, destroy 0.1 s (medians). A Sprite it has no grant for answers 403 |
| 3 | A new fork answers `/draft` with no setup | **Partly.** 18 of 18 forks replied, but with "no model connector is available", so no draft has been written yet. Fork request to that reply: 7.0 s with no network policy (5.9 to 8.6, 12 forks), 7.7 s with deny-all (7.1 to 8.2, 6 forks) |
| 4 | A fork calling Box is refused | **Not tested.** There is no Box connector yet |
| 5 | Model connector works with all outbound traffic denied | **Partly.** With deny-all, every outside address fails and `sprite.internal/v1/gateway/list` still answers 200, on the agent and on its forks. A model call is not tested yet |
| 6 | Box from home | **Not tested.** There is no Box connector yet |

Also seen: three forks at once work; every fork had the same memory files as the agent and knew its own name; forks inherit the deny-all policy; the agent can't change its own policy or destroy home (403 for each).

## Files

- `1-no-network-policy.json`: 6 forks.
- `2-no-policy-mislabelled.json`: 6 forks. Its `tag` says deny-all, but Fly had refused the policy change (`sprite_operation_in_progress`), so it ran with no policy. `outbound_from_agent` inside it shows that. Counted as "no network policy" above. The script now records the policy the agent really has.
- `3-deny-all-outbound.json`: 6 forks, policy confirmed on the agent and on each fork.
- `4-agent-cannot-change-itself.txt`: the agent trying to lift its own policy.
