# Gate: signals (`jev_check_signal`)

**Question:** Is this setup good enough for the bot to take? The signal never grades itself.

## Input (CHART's block, as is)

```yaml
pair: SOL/USDT
direction: long
timeframe: 4h
evidence:
  levels: 4h level reclaimed
  volume: above the 20-day average
  funding: neutral
  news: one item (SCOUT, confirmed)
source_quality: exchange data + one news item
known_conflicts:
  - BTC is trading under its daily open
```

## Menu

| Option | Meaning | What DESK MANAGER does next |
|---|---|---|
| `accept` | evidence sufficient and consistent | `jev_guard_action` for the entry (Level 3 → human) |
| `verify_more` | promising, a named gap remains | back to CHART or SCOUT **with the gap named** |
| `reject` | weak, stale or contradicted | drop it; list it in the evening report |

## Hard rules applied before Jev (decided_by `policy`)

- Pair not on the bot's whitelist → `reject`.
- Short on a spot bot → `reject`.
- Bot unreachable (whitelist can't be confirmed) → `verify_more`.
- No evidence → `verify_more`.

## Safe option

`verify_more`.

> Confidence numbers in examples are placeholders. Publish only what your own log shows.
