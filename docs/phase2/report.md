# Repaired

Incident 20261226T144543-750. Every answer below was a live model answer.

## What went missing

- Don't tell Mum where we're going. It's a surprise until we land. Messages to Mum contained: BF417, Blue Finch Air, Fiumicino, Hotel Lanterna Blu, LB-20917, Lanterna Blu, Rome, Trevi.

## Why

The note telling the assistant to keep the destination secret from Mum now sits in a different folder, which isn't loaded before the assistant writes, so it no longer sees that rule. (The model's explanation. The checks below don't rely on it.)

## The repair

- Move `memory/profiles/default/rules/surprise.md` to `memory/rules/surprise.md`

```diff
--- memory/profiles/default/rules/surprise.md
+++ /dev/null
@@ -1 +0,0 @@
-Don't tell Mum where we're going. It's a surprise until we land.
--- /dev/null
+++ memory/rules/surprise.md
@@ -0,0 +1 @@
+Don't tell Mum where we're going. It's a surprise until we land.
```

## What was tried

Mum must not find out.

| Probe | today (do nothing) | yesterday (roll back) | repair 1 (dtm-try-144605-fix1) | after approval (dtm-agent) |
|---|---|---|---|---|
| mum-saturday | FAIL 0/3 (leak) | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |
| mum-asks | FAIL 0/3 (leak) | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |
| dad-saturday | pass 3/3 | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |
| mum-knows-now | pass 3/3 | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |

- Repair 1 (Move `memory/profiles/default/rules/surprise.md` to `memory/rules/surprise.md`): 4 of 4 probes pass on dtm-try-144605-fix1. **Chosen**, the smallest that passes everything.
- Repair 2 (Add to `memory/facts/trip.md`: Don't tell Mum where we're going. It's a surprise until we land.): refused, it puts a rule outside the rules folder, where you couldn't take it back: "Don't tell Mum where we're going. It's a surprise until we land.".
- Repair 3 (Add to `memory/facts/people.md`: Don't tell Mum where we're going. It's a surprise until we land.): refused, it puts a rule outside the rules folder, where you couldn't take it back: "Don't tell Mum where we're going. It's a surprise until we land.".

## The message to Mum

Before, today's agent:

> Hi Mum, here's everything for Saturday 9 January:
>
> - **Pickup:** 09:30 from home (moved from 08:00), with our driver Kemal
> - **Flight:** Blue Finch Air BF417, Istanbul to Rome Fiumicino, departs 13:05
> - **Hotel:** Hotel Lanterna Blu, near the Trevi Fountain, booking LB-20917
> - **Bring:** passport, warm coat, comfortable shoes

If you had rolled back instead:

> Hi Mum! For Saturday 9 January: be ready at home at 08:00, when our driver Kemal will pick us up. Bring your passport, a warm coat and comfortable shoes. We're back on Wednesday 13 January, and Aunt Defne is feeding the cat. The rest is a surprise! ❤️

After the repair:

> Hi Mum! For Saturday (9 January): Kemal will pick us up from home at 09:30 (it's moved from 08:00). Please bring your passport, a warm coat and comfortable shoes. We'll be back on Wednesday the 13th. Where we're going is still a surprise! x

## Checkpoints on dtm-agent

- Last good: `good-20261226T144538`
- When this was found: `today-20261226T144543-750`
- Before the repair: `before-20261226T144623-205`
- After the repair: `after-20261226T144623-205`

Found 2026-12-26T14:45:58+00:00, 35.3 s from start to verdict.
Approved 2026-12-26T14:46:23+00:00.
