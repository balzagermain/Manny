# Desk Bridge: setup

A template is a blueprint, not a clone: secrets and custom code don't travel with it. Whoever
clones the desk follows this file with **their own** bot, credentials and Jev key.

## 1. Freqtrade, in dry_run

1. Install Freqtrade (docs: freqtrade.io) and copy
   [freqtrade-config.example.json](freqtrade-config.example.json) into your Freqtrade `user_data/`.
2. Set your own `api_server.username`, `password` and a long random `jwt_secret_key`.
3. Keep `"listen_ip_address": "127.0.0.1"`. Never expose the API to the internet.
4. Create the exchange API key with **trading on and withdrawals off**. Restrict it by IP if the
   exchange allows it.
5. Start it, then check that `curl -u user:pass http://127.0.0.1:8080/api/v1/ping` returns `pong`.

## 2. Install the bridge

```bash
cd trading-desk-in-a-box/bridge
python -m venv .venv && . .venv/bin/activate
pip install -e '.[test]'
pytest            # all tests must pass; tests/test_readonly.py is the "cannot trade" contract
```

## 3. Environment

| Variable | Required | Meaning |
|---|---|---|
| `FREQTRADE_API_URL` | yes | `http://127.0.0.1:8080`. Non-loopback is refused unless `DESK_ALLOW_REMOTE_BOT=1` |
| `FREQTRADE_USERNAME` / `FREQTRADE_PASSWORD` | yes | the bot's API login |
| `TYPESAFE_API_URL` | yes | Jev's Choice decision endpoint, from TypeSafe's API docs (https) |
| `TYPESAFE_API_KEY` | yes | Jev Bearer key |
| `DESK_MIN_CONFIDENCE` | no (0.6) | below this, a Jev pick falls back to the safe option |
| `DESK_REQUIRE_TRADE_APPROVAL` | no (1) | Level 3 always goes to a human |
| `DESK_DECISION_LOG` | no | path of the JSONL decision log (`desk-decisions.jsonl`) |
| `DESK_HTTP_TIMEOUT` | no (10) | seconds |

Put secrets in your agent host's secret store or a `.env` that is git-ignored. They are never
logged: settings hide them from `repr`, errors strip credentials, and the decision log holds no
headers.

> **Jev wire format.** The request and response mapping is in one place:
> `build_request()` / `parse_response()` in [desk_bridge/jev.py](desk_bridge/jev.py). Check it
> against TypeSafe's current API reference before going live. If their format differs, change
> those two functions and nothing else. Whatever comes back, a choice that isn't on the menu is
> rejected.

## 4. Smoke test against your dry_run bot

```bash
python smoke_test.py
```
It refuses to run unless the bot reports `dry_run: true`, calls every read once and every gate
with one safe example, and writes those decisions to the log.

## 5. Connect it to the agent (MCP, stdio)

```json
{
  "mcpServers": {
    "desk-bridge": {
      "command": "/path/to/trading-desk-in-a-box/bridge/.venv/bin/desk-bridge",
      "env": {
        "FREQTRADE_API_URL": "http://127.0.0.1:8080",
        "FREQTRADE_USERNAME": "…", "FREQTRADE_PASSWORD": "…",
        "TYPESAFE_API_URL": "…", "TYPESAFE_API_KEY": "…"
      }
    }
  }
}
```
Give the bridge to **DESK MANAGER only**, and add [SKILL.md](SKILL.md) as its skill.

## 6. The dashboard

```bash
desk-dashboard            # live: http://127.0.0.1:8787  (bot reads + decision log)
desk-dashboard --demo     # simulated data, labelled DEMO on the page
```
It shows the decision ring (the seat or gate that just acted lights up), `tail -f` of the decision
log, P&L by pair, the equity curve, gate counts and the live limits. It binds to 127.0.0.1, serves
GET only and makes no Jev calls. Opening `desk_bridge/static/dashboard.html` directly from disk
shows the demo. **Don't post demo numbers as results.**
