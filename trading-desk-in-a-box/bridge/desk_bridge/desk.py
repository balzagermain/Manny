"""The four decision gates.

Each gate follows the same shape:

  1. Pull the live facts from the bot itself (never trust the caller's copy).
  2. Apply hard rules that need no model (policy). These can end the call.
  3. Build a menu of only the options that exist right now.
  4. Ask Jev to pick from that menu.
  5. Apply post-checks: low confidence, or a pick the facts contradict,
     falls back to the safe option.
  6. Log the decision for the weekly review.

If the bot or Jev cannot be reached, the gate returns its safe option with
decided_by="fallback". The desk stands down instead of getting stuck.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
from typing import Any, Callable

from .config import Settings
from .freqtrade import FreqtradeReader, pair_in_whitelist
from .http import BridgeError
from .jev import Decision, JevClient
from .policy import LEVEL_NAMES, classify

SAFE = {
    "route": "human_review",
    "signal": "verify_more",
    "review": "verify_more",
    "guard": "human_review",
}

SIGNAL_OPTIONS = {
    "accept": "Evidence is sufficient and consistent; the setup may go to the bot (subject to approval).",
    "verify_more": "Promising but a named gap must be closed by CHART or SCOUT first.",
    "reject": "Evidence is weak, stale or contradicted; drop the setup.",
}
REVIEW_OPTIONS = {
    "closed_as_planned": "Fills confirm the trade is closed and the exit matches the plan (stop or target) within normal slippage.",
    "verify_more": "Something needed to call this closed is missing or unverified.",
    "mismatch": "Fills contradict the plan: wrong side, wrong size, exit far from stop/target, or unexplained exit reason.",
}
GUARD_OPTIONS = {
    "allow": "Proceed and log it.",
    "confirm": "Proceed only after the desk manager restates the action and confirms it.",
    "human_review": "A human must approve before anything happens.",
    "deny": "Do not do this.",
}
ALWAYS_SEATS = {
    "stand_down": "Nothing worth doing right now; stop the workflow and report why.",
    "human_review": "A human must decide; anything that moves money or changes a limit.",
}


class Desk:
    def __init__(
        self,
        settings: Settings,
        bot: FreqtradeReader | None = None,
        jev: JevClient | None = None,
        clock: Callable[[], _dt.datetime] | None = None,
    ):
        self.settings = settings
        self.bot = bot or FreqtradeReader(settings)
        self.jev = jev or JevClient(settings)
        self._clock = clock or (lambda: _dt.datetime.now(_dt.timezone.utc))

    # ------------------------------------------------------------ helpers
    def _snapshot(self) -> tuple[dict | None, str | None]:
        try:
            return self.bot.snapshot(), None
        except BridgeError as e:
            return None, str(e)

    def _ask(self, kind: str, question: str, options: dict[str, str], state: dict, safe: str | None = None) -> Decision:
        menu = list(options)
        safe = safe or SAFE[kind]
        assert safe in menu, "the safe option must be on the menu"
        try:
            d = self.jev.choose(question, options, state)
        except BridgeError as e:
            return Decision(safe, {}, 0.0, "fallback", menu, [f"Jev unavailable, safe default used: {e}"])
        if d.confidence < self.settings.min_confidence and d.choice != safe:
            d.reasons.append(
                f"Jev picked {d.choice!r} at confidence {d.confidence:.2f} < "
                f"{self.settings.min_confidence:.2f}; escalated to {safe!r}"
            )
            d.choice = safe
            d.decided_by = "policy"
        return d

    def _log(self, tool: str, inputs: dict, d: Decision, extra: dict | None = None) -> dict:
        out = d.to_dict()
        if extra:
            out.update(extra)
        record = {"ts": self._clock().isoformat(), "tool": tool, "inputs": inputs, "result": out}
        path = self.settings.decision_log
        if path:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                with open(path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, default=str) + "\n")
            except OSError as e:
                out.setdefault("reasons", []).append(f"decision log not written: {e.strerror}")
        return out

    # ------------------------------------------------------------ gates
    def route_task(
        self,
        objective: str,
        completed_work: list[str],
        blockers: list[str],
        available_seats: dict[str, str],
        pair: str | None = None,
    ) -> dict:
        inputs = {"objective": objective, "completed_work": completed_work, "blockers": blockers,
                  "available_seats": available_seats, "pair": pair}
        snap, err = self._snapshot()
        seats = {k: v for k, v in available_seats.items() if k not in ALWAYS_SEATS}
        removed: list[str] = []

        if "trading_bot" in seats:
            why = None
            if snap is None:
                why = f"bot unreachable ({err})"
            elif snap["state"] != "running":
                why = f"bot state is {snap['state']!r}"
            elif snap["max_open_trades"] not in (None, -1) and snap["open_trades"] >= snap["max_open_trades"]:
                why = f"bot is full ({snap['open_trades']}/{snap['max_open_trades']} open trades)"
            elif pair and not pair_in_whitelist(pair, snap["whitelist"]):
                why = f"{pair} is not on the whitelist"
            if why:
                seats.pop("trading_bot")
                removed.append(f"trading_bot removed: {why}")
            elif snap.get("dry_run"):
                seats["trading_bot"] += " (dry_run: paper trades only)"

        options = {**seats, **ALWAYS_SEATS}
        state = {**inputs, "available_seats": options, "bot": snap}
        d = self._ask("route", "Which seat should own the next step?", options, state)
        d.reasons = removed + d.reasons
        return self._log("jev_route_task", inputs, d, {"selected_seat": d.choice})

    def check_signal(
        self,
        pair: str,
        direction: str,
        timeframe: str,
        evidence: dict[str, Any],
        source_quality: str,
        known_conflicts: list[str],
    ) -> dict:
        inputs = {"pair": pair, "direction": direction, "timeframe": timeframe, "evidence": evidence,
                  "source_quality": source_quality, "known_conflicts": known_conflicts}
        menu = list(SIGNAL_OPTIONS)
        snap, err = self._snapshot()
        if snap is None:
            d = Decision("verify_more", {}, 1.0, "policy", menu,
                         [f"cannot confirm {pair} is tradable: bot unreachable ({err})"])
            return self._log("jev_check_signal", inputs, d)
        if not pair_in_whitelist(pair, snap["whitelist"]):
            d = Decision("reject", {}, 1.0, "policy", menu, [f"{pair} is not on the bot's whitelist"])
            return self._log("jev_check_signal", inputs, d)
        if direction.lower() == "short" and snap.get("trading_mode") in (None, "spot"):
            d = Decision("reject", {}, 1.0, "policy", menu, ["bot trades spot; it cannot short"])
            return self._log("jev_check_signal", inputs, d)
        if not evidence:
            d = Decision("verify_more", {}, 1.0, "policy", menu, ["no evidence supplied"])
            return self._log("jev_check_signal", inputs, d)

        d = self._ask("signal", "Is this setup good enough for the bot to take?", SIGNAL_OPTIONS,
                      {**inputs, "bot": {k: snap[k] for k in ("state", "dry_run", "open_trades", "max_open_trades")}})
        return self._log("jev_check_signal", inputs, d)

    def review_trade(
        self,
        trade_id: int,
        original_plan: dict[str, float],
        what_was_verified: list[str],
        known_gaps: list[str],
    ) -> dict:
        inputs = {"trade_id": trade_id, "original_plan": original_plan,
                  "what_was_verified": what_was_verified, "known_gaps": known_gaps}
        menu = list(REVIEW_OPTIONS)
        try:
            trade = self.bot.trade(trade_id)
        except BridgeError as e:
            d = Decision("verify_more", {}, 1.0, "policy", menu, [f"no fills: {e}. No fill, no done."])
            return self._log("jev_review_trade", inputs, d, {"fills": None})

        fills = summarize_fills(trade)
        if not trade or fills["trade_id"] is None:
            d = Decision("verify_more", {}, 1.0, "policy", menu, ["bot has no such trade. No fill, no done."])
            return self._log("jev_review_trade", inputs, d, {"fills": fills})
        if fills["is_open"]:
            d = Decision("verify_more", {}, 1.0, "policy", menu, ["bot still reports the trade open"])
            return self._log("jev_review_trade", inputs, d, {"fills": fills})

        comparison = compare_to_plan(original_plan, fills)
        d = self._ask("review", "Is this trade really closed as planned?", REVIEW_OPTIONS,
                      {**inputs, "fills": fills, "plan_vs_fills": comparison})
        if d.choice == "closed_as_planned" and fills["close_rate"] is None:
            d.choice, d.decided_by = "verify_more", "policy"
            d.reasons.append("no close rate in the fills; cannot be closed_as_planned")
        return self._log("jev_review_trade", inputs, d, {"fills": fills, "plan_vs_fills": comparison})

    def guard_action(
        self,
        proposed_action: str,
        target: str,
        money_at_risk: float,
        reversibility: str,
        existing_approval_policy: str = "",
    ) -> dict:
        inputs = {"proposed_action": proposed_action, "target": target, "money_at_risk": money_at_risk,
                  "reversibility": reversibility, "existing_approval_policy": existing_approval_policy}
        level, reasons = classify(proposed_action, target, money_at_risk, reversibility)
        extra = {"level": level, "level_name": LEVEL_NAMES[level]}
        menu_all = list(GUARD_OPTIONS)

        if level in (0, 1):
            d = Decision("allow", {}, 1.0, "policy", menu_all, reasons + ["READ/PREPARE runs automatically"])
            return self._log("jev_guard_action", inputs, d, extra)
        if level == 4:
            d = Decision("human_review", {}, 1.0, "policy", menu_all,
                         reasons + ["MONEY/IRREVERSIBLE: human, always"])
            return self._log("jev_guard_action", inputs, d, extra)
        if level == 3 and self.settings.require_trade_approval:
            d = Decision("human_review", {}, 1.0, "policy", menu_all,
                         reasons + ["TRADE needs human approval until the desk has proven itself in dry_run"])
            return self._log("jev_guard_action", inputs, d, extra)

        if level == 2:
            keys = ["allow", "confirm"]
        else:  # TRADE with approval relaxed, or UNKNOWN: never auto-allow
            keys = ["confirm", "human_review", "deny"]
        options = {k: GUARD_OPTIONS[k] for k in keys}
        safe = "confirm" if level == 2 else "human_review"
        d = self._ask("guard", "How should the desk treat this action?", options, {**inputs, **extra}, safe)
        d.reasons = reasons + d.reasons
        return self._log("jev_guard_action", inputs, d, extra)


def _f(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def summarize_fills(trade: dict) -> dict:
    orders = trade.get("orders") or []
    return {
        "trade_id": trade.get("trade_id"),
        "pair": trade.get("pair"),
        "is_open": bool(trade.get("is_open")),
        "is_short": bool(trade.get("is_short")),
        "open_rate": _f(trade.get("open_rate")),
        "close_rate": _f(trade.get("close_rate")),
        "amount": _f(trade.get("amount")),
        "stake_amount": _f(trade.get("stake_amount")),
        "profit_ratio": _f(trade.get("profit_ratio") or trade.get("close_profit")),
        "profit_abs": _f(trade.get("profit_abs") or trade.get("close_profit_abs")),
        "exit_reason": trade.get("exit_reason") or trade.get("sell_reason"),
        "open_date": trade.get("open_date"),
        "close_date": trade.get("close_date"),
        "filled_orders": sum(1 for o in orders if (o.get("status") or "").lower() in {"closed", "filled"}),
        "orders": len(orders),
    }


def compare_to_plan(plan: dict[str, Any], fills: dict) -> dict:
    entry, stop, target = _f(plan.get("entry")), _f(plan.get("stop")), _f(plan.get("target"))
    out: dict[str, Any] = {"plan": {"entry": entry, "stop": stop, "target": target}}
    if entry and fills["open_rate"]:
        out["entry_slippage_pct"] = round((fills["open_rate"] - entry) / entry * 100, 3)
    cr = fills["close_rate"]
    if cr and stop and target:
        d_stop, d_target = abs(cr - stop), abs(cr - target)
        out["exit_nearest"] = "stop" if d_stop < d_target else "target"
        ref = stop if d_stop < d_target else target
        out["exit_vs_nearest_pct"] = round((cr - ref) / ref * 100, 3)
    if entry and stop and target:
        planned_long = target > entry
        out["side_matches_plan"] = planned_long != fills["is_short"]
    return out
