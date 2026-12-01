"""The bridge must not be able to trade. These tests are the contract."""
import asyncio
import inspect
import re

from desk_bridge import freqtrade, server
from desk_bridge.desk import Desk

FORBIDDEN = re.compile(
    r"force|enter|exit|order|cancel|place|start|stop|reload|blacklist|lock|delete|"
    r"pause|config_set|set_|update|transfer|withdraw", re.I)


def _tools():
    listed = server.mcp.list_tools()
    return asyncio.run(listed) if inspect.isawaitable(listed) else listed


def test_no_tool_can_act():
    names = {t.name for t in _tools()}
    assert names == {
        "bot_status", "bot_profit", "bot_balance", "bot_whitelist", "bot_state", "bot_trades",
        "bot_trade", "jev_route_task", "jev_check_signal", "jev_review_trade", "jev_guard_action",
        "desk_decision_log",
    }
    for n in names:
        if n.startswith("bot_"):
            assert not FORBIDDEN.search(n), n


def test_freqtrade_endpoints_are_reads_only():
    for path in freqtrade.READ_ENDPOINTS.values():
        assert not FORBIDDEN.search(path.replace("show_config", "")), path
    src = inspect.getsource(freqtrade)
    assert '"POST"' not in src and '"DELETE"' not in src and '"PUT"' not in src


def test_every_bot_request_in_a_full_session_is_a_get(desk: Desk, world):
    world.jev_reply = lambda body: {"choice": body["options"][0]["id"], "confidence": 0.95}
    desk.route_task("x", [], [], {"SCOUT": "s", "trading_bot": "t"})
    desk.check_signal("SOL/USDT", "long", "4h", {"levels": "x"}, "x", [])
    desk.review_trade(12, {"entry": 150, "stop": 145, "target": 160}, [], [])
    desk.guard_action("pause new entries", "bot", 0, "reversible")
    for d in (desk.bot.status, desk.bot.profit, desk.bot.balance, desk.bot.whitelist):
        d()
    bot_calls = [(m, p) for m, p, _ in world.requests if p.startswith("/api/")]
    assert bot_calls and all(m == "GET" for m, _ in bot_calls)


def test_tools_run_through_the_mcp_server(settings, world, monkeypatch):
    monkeypatch.setattr(server, "_desk", Desk(settings))
    world.jev_reply = {"choice": "SCOUT", "confidence": 0.8}

    def call(name, args):
        res = server.mcp.call_tool(name, args)
        return asyncio.run(res) if inspect.isawaitable(res) else res

    out = str(call("bot_state", {}))
    assert "SOL/USDT:USDT" in out and "dry_run" in out
    out = str(call("jev_route_task", {"objective": "morning", "available_seats": {"SCOUT": "news"}}))
    assert "SCOUT" in out
    world.bot_up = False
    assert "stand down" in str(call("bot_status", {}))
