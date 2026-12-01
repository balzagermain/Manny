import json

import pytest

from desk_bridge.config import ConfigError, Settings
from desk_bridge.freqtrade import pair_in_whitelist
from desk_bridge.jev import parse_response
from desk_bridge.policy import classify

SEATS = {
    "SCOUT": "news, X, funding, open interest",
    "CHART": "structure, levels and a trade plan on whitelisted pairs",
    "trading_bot": "executes inside its own limits",
}


# ------------------------------------------------------------------ routing
def test_morning_routes_to_scout(desk, world):
    r = desk.route_task("One checked setup or a clear nothing today", [], [], SEATS)
    assert r["selected_seat"] == "SCOUT"
    assert r["decided_by"] == "jev"
    assert set(r["menu"]) == {"SCOUT", "CHART", "trading_bot", "stand_down", "human_review"}
    sent = world.jev_bodies[-1]
    assert sent["type"] == "choice"
    assert "dry_run" in [o for o in sent["options"] if o["id"] == "trading_bot"][0]["description"]


def test_stopped_bot_is_not_on_the_menu(desk, world):
    world.config["state"] = "stopped"
    world.jev_reply = {"choice": "CHART", "confidence": 0.9}
    r = desk.route_task("x", [], [], SEATS)
    assert "trading_bot" not in r["menu"]
    assert any("stopped" in why for why in r["reasons"])


def test_full_bot_and_unlisted_pair_remove_trading_bot(desk, world):
    world.config["max_open_trades"] = 1
    world.jev_reply = {"choice": "stand_down", "confidence": 0.9}
    assert "trading_bot" not in desk.route_task("x", [], [], SEATS)["menu"]
    world.config["max_open_trades"] = 3
    assert "trading_bot" not in desk.route_task("x", [], [], SEATS, pair="DOGE/USDT")["menu"]
    assert "trading_bot" in desk.route_task("x", [], [], SEATS, pair="SOL/USDT")["menu"]


def test_jev_off_menu_answer_falls_back(desk, world):
    world.jev_reply = {"choice": "trading_bot", "confidence": 0.99}
    world.config["state"] = "stopped"
    r = desk.route_task("x", [], [], SEATS)
    assert r["selected_seat"] == "human_review"
    assert r["decided_by"] == "fallback"


def test_low_confidence_escalates(desk, world):
    world.jev_reply = {"choice": "CHART", "probabilities": {"CHART": 0.4, "SCOUT": 0.35}}
    r = desk.route_task("x", [], [], SEATS)
    assert r["selected_seat"] == "human_review"
    assert r["decided_by"] == "policy"
    assert r["confidence"] == pytest.approx(0.4)


def test_jev_down_stands_down_instead_of_hanging(desk, world):
    world.jev_up = False
    r = desk.route_task("x", [], [], SEATS)
    assert r["selected_seat"] == "human_review" and r["decided_by"] == "fallback"


# ------------------------------------------------------------------ signals
EVIDENCE = {"levels": "4h level reclaimed", "volume": "above 20d avg", "funding": "neutral"}


def test_signal_gate_accept(desk, world):
    world.jev_reply = {"choice": "accept", "probabilities": {"accept": 0.7, "verify_more": 0.25, "reject": 0.05}}
    r = desk.check_signal("SOL/USDT", "long", "4h", EVIDENCE, "exchange data + one news item",
                          ["BTC under daily open"])
    assert r["choice"] == "accept" and r["confidence"] == pytest.approx(0.7)


def test_signal_not_whitelisted_is_rejected_without_jev(desk, world):
    r = desk.check_signal("PEPE/USDT", "long", "4h", EVIDENCE, "x", [])
    assert r["choice"] == "reject" and r["decided_by"] == "policy"
    assert world.jev_bodies == []


def test_signal_short_on_spot_rejected(desk, world):
    world.config["trading_mode"] = "spot"
    r = desk.check_signal("SOL/USDT", "short", "4h", EVIDENCE, "x", [])
    assert r["choice"] == "reject"


def test_signal_bot_down_verify_more(desk, world):
    world.bot_up = False
    r = desk.check_signal("SOL/USDT", "long", "4h", EVIDENCE, "x", [])
    assert r["choice"] == "verify_more" and "unreachable" in r["reasons"][0]


# ------------------------------------------------------------------ close gate
PLAN = {"entry": 150.0, "stop": 145.5, "target": 160.0}


def test_review_closed_trade(desk, world):
    world.jev_reply = {"choice": "closed_as_planned", "confidence": 0.88}
    r = desk.review_trade(12, PLAN, ["fills pulled from bot"], [])
    assert r["choice"] == "closed_as_planned"
    assert r["plan_vs_fills"]["exit_nearest"] == "target"
    assert r["plan_vs_fills"]["side_matches_plan"] is True
    sent = world.jev_bodies[-1]["state"]
    assert sent["fills"]["close_rate"] == 159.9  # fills came from the bot, not the caller


def test_review_open_trade_is_never_closed(desk, world):
    r = desk.review_trade(7, PLAN, [], [])
    assert r["choice"] == "verify_more" and world.jev_bodies == []


def test_review_unknown_trade_no_fill_no_done(desk, world):
    r = desk.review_trade(999, PLAN, [], [])
    assert r["choice"] == "verify_more" and "No fill, no done" in r["reasons"][0]


# ------------------------------------------------------------------ guard
@pytest.mark.parametrize("action,target,risk,rev,expected", [
    ("read balances", "bot", 0, "reversible", "allow"),
    ("draft the evening report", "desk", 0, "reversible", "allow"),
    ("raise stake_amount to 100", "bot config", 0, "reversible", "human_review"),
    ("change the stop loss to -5%", "SOL/USDT", 0, "reversible", "human_review"),
    ("withdraw 500 USDT", "exchange", 500, "irreversible", "human_review"),
    ("open a long position", "SOL/USDT", 50, "reversible", "human_review"),
])
def test_guard_policy_levels(desk, world, action, target, risk, rev, expected):
    r = desk.guard_action(action, target, risk, rev)
    assert r["choice"] == expected and r["decided_by"] == "policy"
    assert world.jev_bodies == []


def test_guard_reversible_asks_jev_with_narrow_menu(desk, world):
    world.jev_reply = {"choice": "allow", "confidence": 0.9}
    r = desk.guard_action("pause new entries on the bot", "bot", 0, "reversible")
    assert r["level"] == 2 and r["choice"] == "allow" and r["decided_by"] == "jev"
    assert [o["id"] for o in world.jev_bodies[-1]["options"]] == ["allow", "confirm"]


def test_guard_reversible_cannot_get_deny_or_low_conf_allow(desk, world):
    world.jev_reply = {"choice": "allow", "confidence": 0.3}
    assert desk.guard_action("blacklist DOGE/USDT", "bot", 0, "reversible")["choice"] == "confirm"


def test_guard_unknown_action_never_auto_allowed(desk, world):
    world.jev_reply = {"choice": "allow", "confidence": 0.99}
    r = desk.guard_action("rotate the frobnicator", "?", 0, "reversible")
    assert r["level"] is None and r["choice"] == "human_review" and r["decided_by"] == "fallback"


def test_trade_approval_can_be_relaxed_but_not_to_allow(settings, world):
    from dataclasses import replace
    from desk_bridge.desk import Desk
    d = Desk(replace(settings, require_trade_approval=False))
    world.jev_reply = {"choice": "confirm", "confidence": 0.9}
    r = d.guard_action("open a long position", "SOL/USDT", 50, "reversible")
    assert r["choice"] == "confirm"
    assert "allow" not in [o["id"] for o in world.jev_bodies[-1]["options"]]


# ------------------------------------------------------------------ plumbing
def test_decisions_are_logged_without_secrets(desk, settings, world):
    desk.route_task("x", [], [], SEATS)
    desk.guard_action("read balances", "bot", 0, "reversible")
    lines = open(settings.decision_log).read().splitlines()
    assert [json.loads(line)["tool"] for line in lines] == ["jev_route_task", "jev_guard_action"]
    blob = "\n".join(lines)
    assert "s3cret-pw" not in blob and "jev-test-key" not in blob


def test_settings_repr_hides_secrets(settings):
    assert "s3cret" not in repr(settings) and "jev-test-key" not in repr(settings)


def test_config_refuses_exposed_bot():
    env = {"FREQTRADE_API_URL": "http://203.0.113.5:8080", "FREQTRADE_USERNAME": "u",
           "FREQTRADE_PASSWORD": "p", "TYPESAFE_API_URL": "https://jev.example/decide",
           "TYPESAFE_API_KEY": "k"}
    with pytest.raises(ConfigError, match="127.0.0.1"):
        Settings.from_env(env)
    with pytest.raises(ConfigError, match="missing"):
        Settings.from_env({})


def test_pair_matching():
    wl = ["SOL/USDT:USDT", "BTC/USDT"]
    assert pair_in_whitelist("sol/usdt", wl) and pair_in_whitelist("BTC/USDT", wl)
    assert not pair_in_whitelist("ETH/USDT", wl)


def test_parse_response_shapes():
    menu = ["a", "b"]
    assert parse_response({"choice": "a", "confidence": 0.7}, menu) == ("a", {}, 0.7)
    c, p, conf = parse_response({"probabilities": [{"id": "a", "p": 0.2}, {"id": "b", "p": 0.8}]}, menu)
    assert (c, conf) == ("b", 0.8)
    c, p, _ = parse_response({"decision": {"selected": {"id": "a"}, "probabilities": {"a": 0.9, "zzz": 0.1}}}, menu)
    assert c == "a" and p == {"a": 0.9}


def test_classify_irreversible_is_money():
    level, _ = classify("pause entries", "bot", 0, "irreversible")
    assert level == 4
