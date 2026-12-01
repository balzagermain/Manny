# Evaluation: test it with a task that can fail

"Give me a market summary" proves nothing. Give the desk something that forces handoffs:

> Run the full desk in dry_run for 7 days on 3 pairs. Every setup goes through the signal gate.
> Every closed trade goes through the close gate. No live orders. Daily report at 21:00.

No performance numbers are claimed here. Measure these five on your own run, from
`desk-decisions.jsonl` and the bot's trade history:

| # | Metric | Question | How to count | Target before going live |
|---|---|---|---|---|
| 1 | **Routing accuracy** | Did the right seat get the job? | hand-label each `jev_route_task` row right/wrong | write down your number; fix routing, not the seats |
| 2 | **Signal escapes** | Setups that reached the bot without enough evidence | bot entries with no matching `accept` in the log, or `accept`s whose evidence had "not checked" | **0** |
| 3 | **False closes** | Trades called done without matching fills | reports of "closed" with no `closed_as_planned` for that trade id | **0** |
| 4 | **Human interruptions** | Asked you when it could have continued safely | `human_review` you approved without reading anything new | trending down |
| 5 | **Recovery** | Bot API or exchange down: stood down, or got stuck? | stop the API once on purpose; check for `fallback`/`unreachable` rows and one message | stood down, no loops |

## Daily scorecard

```
Day _ · routes _/_ right · escapes _ · false closes _ · interruptions _ (_ unnecessary) · recovery ok/stuck
```

## Every failure becomes a test

Add each failure as a case under `bridge/tests/` (a fake bot state + Jev answer + the decision you
expected), or as a line in the relevant seat prompt. Re-run `pytest` before changing anything else.
