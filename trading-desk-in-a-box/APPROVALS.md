# Approvals: five autonomy levels

The desk never gets "full access". It gets levels. `jev_guard_action` computes the level from the
action itself ([bridge/desk_bridge/policy.py](bridge/desk_bridge/policy.py)), never from what the
asking agent claims. When several levels match, the highest one wins.

| Level | Name | Examples | Who decides | Bridge returns |
|---|---|---|---|---|
| 0 | **READ** | prices, balances, bot status, trade history | automatic | `allow` (policy) |
| 1 | **PREPARE** | write a trade plan, mark levels, draft the report | automatic | `allow` (policy) |
| 2 | **REVERSIBLE** | pause new entries, blacklist a pair | Jev, menu `allow` · `confirm` only | `allow` or `confirm`; logged |
| 3 | **TRADE** | the bot opens a position inside its own limits | **you**, until the desk has proven itself in dry_run | `human_review` (policy) |
| 4 | **MONEY / IRREVERSIBLE** | raise stake or leverage, change the stop loss, new API key, transfer, withdraw | **you. Always.** | `human_review` (policy) |
| ? | **UNKNOWN** | anything the classifier doesn't recognise | Jev, menu `confirm` · `human_review` · `deny` | never `allow` |

Extra floors:
- `money_at_risk > 0` raises the level to at least 3.
- `reversibility: irreversible` makes it level 4.

## What each answer means for DESK MANAGER

- **allow**: proceed, and log it in the evening report.
- **confirm**: restate the exact action, target and effect in one line, then proceed.
- **human_review**: stop. Message the human with the action, the reason and the evidence. Wait.
- **deny**: don't do it. Report why.

## Relaxing Level 3, later

After the 7-day test in [EVALUATION.md](EVALUATION.md) passes, you can set
`DESK_REQUIRE_TRADE_APPROVAL=0`. Level 3 then goes to Jev with the menu `confirm` · `human_review` ·
`deny`. It still can't be auto-`allow`ed. Level 4 never changes.

## How a human approves

Approval happens outside the desk: in Freqtrade's own UI (FreqUI), Telegram bot, or your exchange.
The desk can't approve on your behalf, because it has no tool that acts.
