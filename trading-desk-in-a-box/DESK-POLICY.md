# Desk Policy

Every seat follows these rules. Where a rule can be enforced in code or config, it is, and the
enforcement point is named.

## 1. Who does what

| Seat | Owns | Never does | Tools |
|---|---|---|---|
| **DESK MANAGER** (Grok Bot) | The workflow: objective, delegation, tracking, morning status, evening report | Research, charting, trading, touching bot settings | Desk Bridge (all tools) |
| **SCOUT** (Grok Bot) | News, X, funding, open interest on whitelisted pairs; the morning brief | Trade plans, decisions about the bot | Web/X/market data |
| **CHART** (Grok Bot) | Structure, levels and the trade plan (entry, stop, target) on whitelisted pairs | Grading its own signal, placing orders | Market data, charts |
| **Jev** (TypeSafe) | One fuzzy decision at a time, picked from a fixed menu, with probabilities | Writing, researching, executing | Called only through Desk Bridge |
| **Freqtrade** | Orders, stops, position sizing, exchange connection, retries | Thinking | Its own config |
| **You** | Money, limits, keys, anything irreversible | — | — |

If a trading bot already does a job, no model does it.

## 2. One front door

You talk to DESK MANAGER. It turns the request into one objective, asks `jev_route_task` who owns
the next step, delegates, tracks evidence and comes back only when the objective is complete, an
approval is needed or the desk is genuinely blocked.

## 3. Decisions go through gates, not essays

| Fork in the workflow | Gate | Menu |
|---|---|---|
| Who acts next? | `jev_route_task` | the available seats + `stand_down` + `human_review` |
| Is this setup good enough? | `jev_check_signal` | `accept` · `verify_more` · `reject` |
| Is this trade really closed? | `jev_review_trade` | `closed_as_planned` · `verify_more` · `mismatch` |
| May the desk do this? | `jev_guard_action` | `allow` · `confirm` · `human_review` · `deny` |

Details per gate: [jev/](jev/).

## 4. Only offer what exists right now

The bridge builds menus from live bot state, not from what the agent says:

- Bot not `running`, unreachable, or at `max_open_trades` → `trading_bot` is not on the routing menu.
- Pair not on the bot's whitelist → the signal gate rejects it without asking Jev.
- Spot bot and a short setup → rejected.
- Next step moves money → `human_review` is always on the menu.

## 5. Signals never grade themselves

CHART writes the plan. `jev_check_signal` grades it. `verify_more` goes back to CHART or SCOUT
**with the gap named** ("funding not checked", "news item is a single unconfirmed source").

## 6. No fill, no done

Before DESK MANAGER reports any trade as closed it must:

1. Restate the original plan: entry, stop, target.
2. Pull the fills from the bot (`bot_trade`).
3. Put the real numbers next to the plan.
4. List what wasn't verified.
5. Run `jev_review_trade`.

The bridge pulls fills itself by `trade_id`. A trade the bot still reports open can never be
`closed_as_planned`.

## 7. Safe defaults

| Situation | What the bridge returns |
|---|---|
| Jev unreachable or errors | the gate's safe option, `decided_by: "fallback"` |
| Jev answers off the menu | safe option, `decided_by: "fallback"` |
| Jev confidence < `DESK_MIN_CONFIDENCE` (default 0.6) | safe option, `decided_by: "policy"` |
| Bot unreachable | `trading_bot` dropped; signals → `verify_more`; reviews → `verify_more` |

Safe options: routing → `human_review`, signal → `verify_more`, review → `verify_more`,
guard → `human_review` (or `confirm` at level 2).

When the bot API or the exchange is down, the desk **stands down and reports it**. It does not
retry in a loop.

## 8. Logging

Every gate decision is appended to `desk-decisions.jsonl` (inputs, menu, choice, probabilities,
confidence, `decided_by`, reasons). No secrets are logged. The evening report and the weekly
review read from this file through `desk_decision_log`.

## 9. Adding tools

Wallet trackers, liquidation maps, a second exchange and sentiment feeds are useful later. Add one
only when a routine has a job it can't do without it, and route it through the same gates.
