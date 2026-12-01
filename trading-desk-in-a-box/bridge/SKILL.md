---
name: desk-bridge
description: Read the Freqtrade bot and ask Jev for bounded decisions (route, signal, close, guard). Use for every trading-desk fork. It cannot trade.
---

# Desk Bridge: when to use each tool

Desk Bridge **reads** the bot and **asks** Jev. It has no tool that places, changes or cancels an
order, starts or stops the bot, or edits its config. Orders leave from the bot only.

## Reads (Level 0, use freely)

| Tool | Use it when |
|---|---|
| `bot_state` | start of every workflow: state, dry_run, limits, open count, whitelist |
| `bot_status` | position watch: open trades |
| `bot_trades` | finding the trade id of something that just closed |
| `bot_trade` | pulling the fills for one trade before the close gate |
| `bot_profit` / `bot_balance` | evening report |
| `bot_whitelist` | giving SCOUT and CHART their scope |
| `desk_decision_log` | evening report and weekly review |

## Gates (one fork each)

| Tool | Ask it | Menu |
|---|---|---|
| `jev_route_task` | who acts next | your seats + `stand_down` + `human_review` |
| `jev_check_signal` | is CHART's setup good enough | `accept` · `verify_more` · `reject` |
| `jev_review_trade` | is this trade really closed | `closed_as_planned` · `verify_more` · `mismatch` |
| `jev_guard_action` | may the desk do this | `allow` · `confirm` · `human_review` · `deny` |

## Reading a gate's answer

- `decided_by: "jev"`: Jev picked it. Quote `confidence` only from here.
- `decided_by: "policy"`: a hard rule decided, or Jev's confidence was too low. `reasons` says which.
- `decided_by: "fallback"`: Jev was unreachable or answered off the menu; this is the safe option.
- Always pass `reasons` on to the human when the answer is `human_review`, `reject` or `mismatch`.

## Never

- Never retry a gate to get a different answer.
- Never quote a probability that didn't come back from a tool.
- If a read returns `error`, stand down and say so. Don't loop.
