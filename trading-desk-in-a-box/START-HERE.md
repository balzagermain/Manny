# Trading Desk-in-a-Box

> Grok Bot does the research. DESK MANAGER coordinates. Jev makes bounded decisions.
> The trading bot executes. Humans own the money.

This package is the decision layer that sits **between research and execution**. It does not
replace your trading bot. Freqtrade still places every order, holds every stop and enforces every
limit. This package decides which signal gets the bot's attention, whether a setup is good
enough, whether the desk should stand down, whether a trade is really closed, and when a human
has to sign.

```
 RESEARCH                 DECISION                    EXECUTION
 SCOUT  (Grok Bot) ─┐                             ┌─> Freqtrade (dry_run until it earns more)
 CHART  (Grok Bot) ─┼─> DESK MANAGER ──> Jev ─────┤      the only thing that can place an order
                    │   (front door)   (choose,   │
                    │                   score,    └─> human_review (you, on the dangerous edges)
                    │                   route,
                    └──── Desk Bridge ── verify)
                          read-only MCP: reads the bot, asks Jev, cannot trade
```

## What's in the box

| Path | What it is |
|---|---|
| [DESK-POLICY.md](DESK-POLICY.md) | The rules every seat follows. Read this second. |
| [RISK-LIMITS.md](RISK-LIMITS.md) | Hard limits, and where each one is enforced (config, not prompts). |
| [APPROVALS.md](APPROVALS.md) | The five autonomy levels and who signs what. |
| [bots/](bots/) | System prompts for DESK MANAGER, SCOUT and CHART. |
| [jev/](jev/) | The four decision gates: routing, signals, trade review, guard. Menus, inputs, what each answer triggers. |
| [routines/README.md](routines/README.md) | The five routines: morning brief, setup triage, position watch, evening report, weekly review. |
| [EVALUATION.md](EVALUATION.md) | The 7-day dry_run test and the five things to measure. |
| [bridge/](bridge/) | **Desk Bridge**, the read-only MCP server. [SETUP.md](bridge/SETUP.md) installs it; [SKILL.md](bridge/SKILL.md) tells the agent when to use each tool. |
| [bridge/desk_bridge/static/dashboard.html](bridge/desk_bridge/static/dashboard.html) | The desk dashboard: decision ring, live decision log, P&L by pair. `desk-dashboard` serves it locally. |
| [bridge/freqtrade-config.example.json](bridge/freqtrade-config.example.json) | The bot config with the hard limits baked in. |

## Install order (do not skip ahead)

1. **Run Freqtrade in `dry_run`** with [bridge/freqtrade-config.example.json](bridge/freqtrade-config.example.json).
   The API server listens on `127.0.0.1` only. The exchange key has **withdrawals disabled**.
2. **Install Desk Bridge** following [bridge/SETUP.md](bridge/SETUP.md). Run `smoke_test.py`, which
   calls every tool once against your dry_run bot.
3. **Create the three Grok Bot seats** from [bots/](bots/). Give only DESK MANAGER the bridge.
4. **Run the morning routine once, by hand.** Read every Jev decision in `desk-decisions.jsonl`.
5. Make it reliable, save it as a skill, **then** schedule it. One routine at a time, in the order
   in [routines/](routines/).
6. Run the 7-day test in [EVALUATION.md](EVALUATION.md) before you let anything near real money.

## The rules that matter most

- **One thing has hands.** Only the bot places orders. Desk Bridge has no tool that places,
  changes or cancels an order, starts or stops the bot, or edits its config. A test enforces this.
- **Jev picks from what exists right now.** The bridge builds every menu from live bot state. A
  stopped bot, a full bot or a pair outside the whitelist can't be picked.
- **Hard limits live in the bot's config**, which no agent can edit, never in a prompt.
- **No fill, no done.** A trade is closed when the bot's fills say so and the close gate agrees.
- **Jev is a gate, not an oracle.** The output format is guaranteed, the judgment isn't. Low
  confidence, an off-menu answer or an unreachable service all fall back to the safe option.
- **Don't publish confidence numbers you didn't get.** Every number in these docs is a placeholder.
  Use your own decision log.

## Porting this desk to someone else

A Grok Bot template is a blueprint, not a clone: secrets, personal data and custom code don't
travel with it. Desk Bridge is custom code, so whoever clones the desk follows
[bridge/SETUP.md](bridge/SETUP.md) with their own bot, their own credentials and their own Jev key.

---

*Not financial advice. This is plumbing for a process. It does not make a strategy profitable.*
