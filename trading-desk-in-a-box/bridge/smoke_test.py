"""Run every Desk Bridge tool once against YOUR bot, in dry_run, before packaging.

    export FREQTRADE_API_URL=http://127.0.0.1:8080 FREQTRADE_USERNAME=... FREQTRADE_PASSWORD=...
    export TYPESAFE_API_URL=... TYPESAFE_API_KEY=...
    python smoke_test.py

Refuses to run unless the bot reports dry_run=true. Sends nothing but GETs
to the bot. Each Jev gate is called with one safe example; the decisions are
written to the decision log like any other.
"""
import json
import sys

from desk_bridge.config import Settings
from desk_bridge.desk import Desk
from desk_bridge.http import BridgeError


def show(name, value):
    print(f"\n== {name}\n" + json.dumps(value, indent=2, default=str)[:1500])


def main() -> int:
    desk = Desk(Settings.from_env())
    try:
        snap = desk.bot.snapshot()
    except BridgeError as e:
        print(f"bot unreachable: {e}")
        return 1
    show("bot_state", snap)
    if snap.get("dry_run") is not True:
        print("\nREFUSING: the bot is not in dry_run. Smoke-test against a dry_run bot only.")
        return 2

    show("bot_status", desk.bot.status())
    show("bot_profit", desk.bot.profit())
    show("bot_balance", desk.bot.balance())
    show("bot_whitelist", desk.bot.whitelist())
    trades = desk.bot.trades(limit=5).get("trades", [])
    show("bot_trades (last 5)", trades)

    pair = (snap["whitelist"] or ["BTC/USDT"])[0].split(":")[0]
    show("jev_route_task", desk.route_task(
        "Smoke test: find today's best setup or a clear 'nothing today'", [], [],
        {"SCOUT": "news, X, funding, open interest",
         "CHART": "structure, levels and a trade plan on whitelisted pairs",
         "trading_bot": "executes inside its own limits"}))
    show("jev_check_signal", desk.check_signal(
        pair, "long", "4h", {"levels": "smoke test, no real evidence"}, "none (smoke test)",
        ["this is a smoke test"]))
    closed = [t for t in trades if not t.get("is_open")]
    if closed:
        t = closed[-1]
        rate = float(t.get("open_rate") or 1)
        show("jev_review_trade", desk.review_trade(
            t["trade_id"], {"entry": rate, "stop": rate * 0.97, "target": rate * 1.06},
            ["smoke test"], ["plan is synthetic"]))
    else:
        show("jev_review_trade", desk.review_trade(-1, {"entry": 1, "stop": 0.97, "target": 1.06}, [], []))
    show("jev_guard_action", desk.guard_action("pause new entries on the bot", "bot", 0, "reversible"))
    print(f"\nDecisions logged to {desk.settings.decision_log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
