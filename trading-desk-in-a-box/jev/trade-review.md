# Gate: trade review (`jev_review_trade`)

**Question:** Is this trade really closed, or does it just look closed?

## The checklist DESK MANAGER fills first

```
IS IT CLOSED?
plan:        entry / stop / target
fills:       open_rate / close_rate / amount / exit_reason   (from bot_trade, not memory)
verified:    what was checked
known_gaps:  what wasn't
```

## Input

```json
{ "trade_id": 12,
  "original_plan": { "entry": 150.0, "stop": 145.5, "target": 160.0 },
  "what_was_verified": ["fills pulled from bot", "exit_reason roi"],
  "known_gaps": [] }
```

The bridge fetches the trade **itself** by `trade_id` and computes `plan_vs_fills`: entry
slippage %, whether the exit was nearer the stop or the target, how far from it, and whether the
side matches the plan.

## Menu

| Option | Meaning |
|---|---|
| `closed_as_planned` | bot shows it closed; exit matches stop or target within normal slippage |
| `verify_more` | something needed is missing |
| `mismatch` | fills contradict the plan: wrong side, size, or an exit far from both levels |

## Hard rules (decided_by `policy`)

- Trade not found, or bot unreachable → `verify_more`. **No fill, no done.**
- Bot reports the trade open → `verify_more`. Jev isn't asked.
- Jev says `closed_as_planned` but there's no close rate → downgraded to `verify_more`.

Typed output guarantees the format, not the judgment. This is a gate, not an oracle.
