"""Read-only client for the Freqtrade REST API.

There is deliberately no generic request method here: the client can only
issue GET requests to the endpoints listed in READ_ENDPOINTS. Anything that
places, changes or cancels an order (forceenter, forceexit, start, stop,
reload_config, delete trade, ...) simply does not exist in this module.
"""
from __future__ import annotations

import base64
from typing import Any
from urllib.parse import urlencode

from .config import Settings
from .http import request_json

READ_ENDPOINTS: dict[str, str] = {
    "ping": "/api/v1/ping",
    "status": "/api/v1/status",  # open trades
    "profit": "/api/v1/profit",  # P&L summary of closed trades
    "balance": "/api/v1/balance",
    "whitelist": "/api/v1/whitelist",
    "show_config": "/api/v1/show_config",  # state, dry_run, limits
    "trades": "/api/v1/trades",  # trade history (paged)
    "trade": "/api/v1/trade/{trade_id}",  # one trade with its orders
}


class FreqtradeReader:
    def __init__(self, settings: Settings):
        self._base = settings.freqtrade_url
        token = base64.b64encode(
            f"{settings.freqtrade_username}:{settings.freqtrade_password}".encode()
        ).decode()
        self._headers = {"Authorization": f"Basic {token}"}
        self._timeout = settings.timeout_s

    def __repr__(self) -> str:  # never print the auth header
        return f"FreqtradeReader({self._base!r})"

    def _get(self, name: str, params: dict[str, Any] | None = None, **path: Any) -> Any:
        if name not in READ_ENDPOINTS:
            raise ValueError(f"not a read endpoint: {name}")
        url = self._base + READ_ENDPOINTS[name].format(**path)
        if params:
            url += "?" + urlencode(params)
        return request_json("GET", url, headers=self._headers, timeout=self._timeout)

    def ping(self) -> Any:
        return self._get("ping")

    def status(self) -> list[dict]:
        return self._get("status") or []

    def profit(self) -> dict:
        return self._get("profit") or {}

    def balance(self) -> dict:
        return self._get("balance") or {}

    def whitelist(self) -> list[str]:
        data = self._get("whitelist") or {}
        return list(data.get("whitelist", [])) if isinstance(data, dict) else list(data)

    def show_config(self) -> dict:
        return self._get("show_config") or {}

    def trades(self, limit: int = 50, offset: int = 0) -> dict:
        return self._get("trades", {"limit": int(limit), "offset": int(offset)}) or {}

    def trade(self, trade_id: int) -> dict:
        return self._get("trade", trade_id=int(trade_id)) or {}

    def snapshot(self) -> dict:
        """The live facts the decision layer builds its menus from."""
        cfg = self.show_config()
        open_trades = self.status()
        return {
            "state": cfg.get("state", "unknown"),
            "dry_run": cfg.get("dry_run"),
            "max_open_trades": cfg.get("max_open_trades"),
            "stake_amount": cfg.get("stake_amount"),
            "stoploss": cfg.get("stoploss"),
            "strategy": cfg.get("strategy"),
            "exchange": cfg.get("exchange"),
            "trading_mode": cfg.get("trading_mode"),
            "open_trades": len(open_trades),
            "whitelist": self.whitelist(),
        }


def pair_in_whitelist(pair: str, whitelist: list[str]) -> bool:
    """SOL/USDT matches SOL/USDT and the futures form SOL/USDT:USDT."""
    p = pair.strip().upper()
    for w in whitelist:
        w = w.upper()
        if p == w or p == w.split(":", 1)[0]:
            return True
    return False
