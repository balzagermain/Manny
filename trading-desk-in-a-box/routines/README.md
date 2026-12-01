# Routines

**Run it once by hand → make it reliable → save the method as a skill → only then automate it.**

Five routines, automated in this order. Don't schedule the next one until the previous one has run
cleanly by hand at least three times.

| # | Routine | Seat | When | Ends with |
|---|---|---|---|---|
| 1 | Morning brief | SCOUT | daily, before your session | brief + "worth the desk's attention" (max 3) |
| 2 | Setup triage | CHART + Jev | when the brief is ready | one plan through `jev_check_signal`, **stopped before any order** |
| 3 | Position watch | DESK MANAGER | every 30 min | silence, unless something changed |
| 4 | Evening report | DESK MANAGER | 21:00 | signals, trades with fills, one keep, one change |
| 5 | Weekly review | DESK MANAGER + Jev | Sunday | where the gates were too loose or too strict |

---

## 1. Morning brief (SCOUT)

```
Objective: one checked setup the bot is allowed to take today, or a clear "nothing today".
Completed: nothing.   Available: SCOUT, CHART, trading_bot (dry_run).
Constraints: fresh data only · no pairs outside the whitelist · no order without approval.
```
1. DESK MANAGER: `bot_state` → whitelist, bot state, open trades.
2. `jev_route_task`. Expected: **SCOUT**.
3. SCOUT: news, funding and OI on the whitelist; CONFIRMED vs NOISE.
4. Claims that matter → handed to CHART, not straight to the bot.

## 2. Setup triage (CHART + Jev)

1. `jev_route_task` with the brief done. Expected: **CHART**.
2. CHART writes the plan block ([../bots/chart.md](../bots/chart.md)).
3. `jev_check_signal`. `verify_more` → back with the gap named (max 2 loops, then `stand_down`).
4. `accept` → `jev_guard_action("open a long position", pair, stake, "reversible")` → Level 3 →
   **human_review**. Stop. Send the plan to the human.

## 3. Position watch (DESK MANAGER)

Every 30 minutes: `bot_status`, compare each open trade with its plan. Speak only if a trade
opened, closed, or is within 0.5% of its stop. On close → the close gate
([../jev/trade-review.md](../jev/trade-review.md)). Bot unreachable twice in a row → one message,
then silence until it's back.

## 4. Evening report (DESK MANAGER, 21:00)

From `desk_decision_log` and `bot_profit`:
```
Signals: found N · accepted N · verify_more N · rejected N
Trades: opened N · closed N (each with plan vs fills and the close-gate result)
Human approvals asked: N
Fallbacks / policy overrides: N (why)
One thing that worked. One thing to change tomorrow.
```

## 5. Weekly review (DESK MANAGER + Jev, Sunday)

Every Jev decision from the log next to what the market did afterwards. For each gate: where it
was **too loose** (accepted a setup that failed for a reason the evidence showed) and where it was
**too strict** (rejected a setup that worked for the reasons given). Every failure becomes a test
case in [../EVALUATION.md](../EVALUATION.md).
