# Risk Limits

**Hard limits don't live in a prompt.** Each limit below names where it is enforced. If the
answer would be "the prompt says so", it isn't a limit.

| Limit | Value (starting point) | Enforced by | Agent can change it? |
|---|---|---|---|
| Paper trading only | `dry_run: true` | Freqtrade config | No: config is not editable from the desk |
| Max concurrent positions | `max_open_trades: 3` | Freqtrade config | No |
| Size per trade | `stake_amount: 50` (quote currency) | Freqtrade config | No |
| Stop loss | `stoploss: -0.03` | Freqtrade config (and on-exchange stop if enabled) | No |
| No manual entries via API | `force_entry_enable: false` | Freqtrade config | No |
| Tradable pairs | whitelist in `pairlists` | Freqtrade config; bridge rejects others | No |
| Bot API reachable from the internet | never: `listen_ip_address: 127.0.0.1` | Freqtrade config; bridge refuses non-loopback URLs | No |
| Withdrawals | **disabled on the exchange API key** | Exchange key permissions | No: Level 4 isn't reachable from the desk |
| Desk can place/cancel orders | never | Desk Bridge has no such tool (tested) | No |
| Trades need human approval | `DESK_REQUIRE_TRADE_APPROVAL=1` | Desk Bridge guard | Only by you, in the bridge env |
| Minimum Jev confidence | `DESK_MIN_CONFIDENCE=0.6` | Desk Bridge | Only by you |

Starting values come from [bridge/freqtrade-config.example.json](bridge/freqtrade-config.example.json).
Size them to your own account; these are deliberately small.

## Before leaving dry_run

All of these, not some:

- [ ] 7-day test in [EVALUATION.md](EVALUATION.md) complete, with every metric written down
- [ ] Zero signal escapes and zero false closes in the last 7 days
- [ ] The desk stood down correctly at least once when the bot API was unreachable (test it: stop the API)
- [ ] Exchange key confirmed: trading on, **withdrawals off**, IP-restricted if your exchange supports it
- [ ] You changed `dry_run` yourself, by hand, in the config file. Nothing on the desk can.

## Things that are always Level 4 (human, always)

Raising stake or leverage, changing the stop loss, changing `max_open_trades`, editing the
whitelist or config, creating or rotating an API key, any transfer, any withdrawal.
