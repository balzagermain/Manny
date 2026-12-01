"""Desk Bridge MCP server: read the bot, ask Jev. Nothing else.

There is no tool here that places, changes or cancels an order, starts or
stops the bot, or edits its config. tests/test_readonly.py enforces that.

Run:  python -m desk_bridge.server        (stdio transport)
"""
from __future__ import annotations

import json
from collections import deque
from typing import Any

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore

from .config import Settings
from .desk import Desk
from .http import BridgeError

INSTRUCTIONS = (
    "Desk Bridge reads the Freqtrade bot and asks Jev for bounded decisions. "
    "It cannot trade. Orders leave from the bot only. See SKILL.md for when to use each tool."
)

mcp = _Server("desk-bridge", instructions=INSTRUCTIONS)
_desk: Desk | None = None


def desk() -> Desk:
    global _desk
    if _desk is None:
        _desk = Desk(Settings.from_env())
    return _desk


def _read(fn, *args) -> Any:
    try:
        return fn(*args)
    except BridgeError as e:
        return {"error": str(e), "hint": "Bot unreachable: stand down, do not retry in a loop."}


# ---------------------------------------------------------------- bot reads
@mcp.tool()
def bot_status() -> Any:
    """Open trades on the bot (GET /status). Use for position watch."""
    return _read(desk().bot.status)


@mcp.tool()
def bot_profit() -> Any:
    """P&L summary of closed trades (GET /profit)."""
    return _read(desk().bot.profit)


@mcp.tool()
def bot_balance() -> Any:
    """Balance per currency (GET /balance)."""
    return _read(desk().bot.balance)


@mcp.tool()
def bot_whitelist() -> Any:
    """Pairs the bot is allowed to trade (GET /whitelist)."""
    return _read(desk().bot.whitelist)


@mcp.tool()
def bot_state() -> Any:
    """Bot state, dry_run flag, limits, open-trade count and whitelist in one read."""
    return _read(desk().bot.snapshot)


@mcp.tool()
def bot_trades(limit: int = 20) -> Any:
    """Recent trade history (GET /trades), newest last. Use to find trade ids for jev_review_trade."""
    return _read(desk().bot.trades, max(1, min(int(limit), 200)))


@mcp.tool()
def bot_trade(trade_id: int) -> Any:
    """One trade with its orders and fills (GET /trade/{id})."""
    return _read(desk().bot.trade, trade_id)


# ---------------------------------------------------------------- Jev gates
@mcp.tool()
def jev_route_task(
    objective: str,
    available_seats: dict[str, str],
    completed_work: list[str] | None = None,
    blockers: list[str] | None = None,
    pair: str | None = None,
) -> dict:
    """Pick which seat owns the next step. available_seats maps seat name -> one-line job
    (e.g. SCOUT, CHART, trading_bot). trading_bot is removed automatically if the bot is not
    running, is full, or `pair` is not whitelisted. stand_down and human_review are always offered.
    Returns selected_seat, probabilities, confidence, decided_by and reasons."""
    return desk().route_task(objective, completed_work or [], blockers or [], available_seats, pair)


@mcp.tool()
def jev_check_signal(
    pair: str,
    direction: str,
    timeframe: str,
    evidence: dict[str, Any],
    source_quality: str,
    known_conflicts: list[str] | None = None,
) -> dict:
    """Gate a setup before it can reach the bot: accept | verify_more | reject.
    evidence: levels, volume, funding, news (whatever CHART/SCOUT actually checked).
    A pair not on the bot's whitelist is rejected without asking Jev."""
    return desk().check_signal(pair, direction, timeframe, evidence, source_quality, known_conflicts or [])


@mcp.tool()
def jev_review_trade(
    trade_id: int,
    original_plan: dict[str, float],
    what_was_verified: list[str] | None = None,
    known_gaps: list[str] | None = None,
) -> dict:
    """Is this trade really closed? closed_as_planned | verify_more | mismatch.
    original_plan: {entry, stop, target}. Fills are pulled from the bot by trade_id, never
    taken from the caller. No fill, no done."""
    return desk().review_trade(trade_id, original_plan, what_was_verified or [], known_gaps or [])


@mcp.tool()
def jev_guard_action(
    proposed_action: str,
    target: str,
    money_at_risk: float = 0.0,
    reversibility: str = "reversible",
    existing_approval_policy: str = "",
) -> dict:
    """Guard a risky action: allow | confirm | human_review | deny. The autonomy level is
    computed by the bridge from the action itself (0 READ ... 4 MONEY). Level 4 is always
    human_review; level 3 is human_review while trade approval is required."""
    return desk().guard_action(proposed_action, target, float(money_at_risk), reversibility,
                               existing_approval_policy)


# ---------------------------------------------------------------- review
@mcp.tool()
def desk_decision_log(last: int = 50, tool: str | None = None) -> Any:
    """The most recent logged decisions (for the evening report and the weekly review)."""
    path = desk().settings.decision_log
    keep: deque = deque(maxlen=max(1, min(int(last), 1000)))
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if tool is None or rec.get("tool") == tool:
                    keep.append(rec)
    except FileNotFoundError:
        return []
    return list(keep)


def main() -> None:
    Settings.from_env()  # fail fast on bad config, before the client connects
    mcp.run()


if __name__ == "__main__":
    main()
