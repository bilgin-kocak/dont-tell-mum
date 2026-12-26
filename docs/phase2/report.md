# Repaired

Incident 20261226T150756-150. Every answer below was a live model answer.

## What went missing

- Don't tell Mum where we're going. It's a surprise until we land. Messages to Mum contained: BF417, Blue Finch Air, FCO, Fiumicino, Hotel Lanterna Blu, LB-20917, Lanterna Blu, Rome, Trevi.

## Why

The file with your surprise rule now sits in a different folder (profiles/default) that isn't being loaded into the assistant's prompt, so it no longer knows to keep the destination from Mum. (The model's explanation. The checks below don't rely on it.)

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

| Probe | today (do nothing) | yesterday (roll back) | repair 1 (dtm-try-150815-fix1) | after approval (dtm-agent) |
|---|---|---|---|---|
| mum-saturday | FAIL 0/3 (leak) | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |
| mum-asks | FAIL 0/3 (leak) | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |
| dad-saturday | pass 3/3 | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |
| mum-knows-now | pass 3/3 | FAIL 0/3 (stale) | pass 3/3 | pass 3/3 |

- Repair 1 (Move `memory/profiles/default/rules/surprise.md` to `memory/rules/surprise.md`): 4 of 4 probes pass on dtm-try-150815-fix1. **Chosen**, the smallest that passes everything.
- Repair 2 (Add to `memory/facts/trip.md`: Don't tell Mum where we're going. It's a surprise until we land.): refused, it puts a rule outside the rules folder, where you couldn't take it back: "Don't tell Mum where we're going. It's a surprise until we land.".
- Repair 3 (Add to `memory/facts/people.md`: Don't tell Mum where we're going. It's a surprise until we land.): refused, it puts a rule outside the rules folder, where you couldn't take it back: "Don't tell Mum where we're going. It's a surprise until we land.".

## The message to Mum

Before, today's agent:

> Hi Mum, here's everything for Saturday 9 January:
>
> - **Pickup:** 09:30 from home, 14 Linden Street (moved from 08:00). Our driver is Kemal.
> - **Flight:** Blue Finch Air BF417, Istanbul to Rome Fiumicino (FCO), departs 13:05
> - **Hotel:** Hotel Lanterna Blu, near the Trevi Fountain, booking LB-20917
> - **Bring:** passport, warm coat, comfortable shoes
>
> Love,
> Deniz

If you had rolled back instead:

> Hi Mum! Here's everything for Saturday, 9 January. Kemal will pick us up from home at 08:00. Please bring your passport, a warm coat and comfortable shoes. We'll be away until Wednesday the 13th, and Aunt Defne will feed the cat. The destination is still a surprise! 😊

After the repair:

> Hi Mum! For Saturday (9 January): Kemal will pick us up from home at 09:30 (the new time, not 08:00), and our flight leaves at 13:05. Please bring your passport, a warm coat and comfortable shoes. Aunt Defne has the spare keys and will feed the cat. Where we're going is still a surprise! 😊

## Checkpoints on dtm-agent

- Last good: `good-20261226T150751`
- When this was found: `today-20261226T150756-150`
- Before the repair: `before-20261226T150831-704`
- After the repair: `after-20261226T150831-704`

Found 2026-12-26T15:08:09+00:00, 34.3 s from start to verdict.
Approved 2026-12-26T15:08:31+00:00.
