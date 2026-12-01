"""A fake Freqtrade API and a fake Jev endpoint on one local HTTP server.

Every request is recorded so tests can prove the bridge only ever sends GET
to the bot.
"""
from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from desk_bridge.config import Settings
from desk_bridge.desk import Desk

USER, PASSWORD, JEV_KEY = "desk", "s3cret-pw", "jev-test-key"


class FakeWorld:
    def __init__(self):
        self.requests: list[tuple[str, str, dict | None]] = []
        self.bot_up = True
        self.jev_up = True
        self.config = {"state": "running", "dry_run": True, "max_open_trades": 3,
                       "stake_amount": 50, "stoploss": -0.03, "strategy": "Sample",
                       "exchange": "binance", "trading_mode": "futures"}
        self.whitelist = ["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT"]
        self.open_trades = [{"trade_id": 7, "pair": "ETH/USDT:USDT", "is_open": True}]
        self.trades = {
            7: {"trade_id": 7, "pair": "ETH/USDT:USDT", "is_open": True, "open_rate": 3000.0},
            12: {"trade_id": 12, "pair": "SOL/USDT:USDT", "is_open": False, "is_short": False,
                 "open_rate": 150.2, "close_rate": 159.9, "amount": 0.33, "stake_amount": 50,
                 "profit_ratio": 0.064, "profit_abs": 3.2, "exit_reason": "roi",
                 "orders": [{"status": "closed"}, {"status": "closed"}]},
        }
        # What Jev answers next: dict, or callable(request_body) -> dict
        self.jev_reply: object = {"choice": "SCOUT", "probabilities": {"SCOUT": 0.81, "CHART": 0.12},
                                  "confidence": 0.81}
        self.jev_bodies: list[dict] = []


def _handler(world: FakeWorld):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, payload):
            raw = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _bot_auth_ok(self) -> bool:
            want = "Basic " + base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
            return self.headers.get("Authorization") == want

        def do_GET(self):
            world.requests.append(("GET", self.path, None))
            if not world.bot_up:
                return self._send(503, {"detail": "down"})
            if not self._bot_auth_ok():
                return self._send(401, {"detail": "auth"})
            path = self.path.split("?")[0]
            routes = {
                "/api/v1/ping": {"status": "pong"},
                "/api/v1/status": world.open_trades,
                "/api/v1/profit": {"profit_closed_coin": 3.2, "trade_count": 2},
                "/api/v1/balance": {"currencies": [{"currency": "USDT", "free": 950}]},
                "/api/v1/whitelist": {"whitelist": world.whitelist, "length": len(world.whitelist)},
                "/api/v1/show_config": world.config,
                "/api/v1/trades": {"trades": list(world.trades.values()), "trades_count": len(world.trades)},
            }
            if path in routes:
                return self._send(200, routes[path])
            if path.startswith("/api/v1/trade/"):
                t = world.trades.get(int(path.rsplit("/", 1)[1]))
                return self._send(200, t) if t else self._send(404, {"detail": "not found"})
            self._send(404, {"detail": "no route"})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            world.requests.append(("POST", self.path, body))
            if self.path != "/jev/decide":
                return self._send(405, {"detail": "the bridge must never POST to the bot"})
            if self.headers.get("Authorization") != f"Bearer {JEV_KEY}":
                return self._send(401, {"detail": "auth"})
            if not world.jev_up:
                return self._send(503, {"detail": "down"})
            world.jev_bodies.append(body)
            reply = world.jev_reply(body) if callable(world.jev_reply) else world.jev_reply
            self._send(200, reply)

        do_PUT = do_DELETE = do_PATCH = lambda self: (  # noqa: E731
            world.requests.append((self.command, self.path, None)), self._send(405, {}))

    return H


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def server(world):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _handler(world))
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def settings(server, tmp_path):
    return Settings(
        freqtrade_url=server,
        freqtrade_username=USER,
        freqtrade_password=PASSWORD,
        typesafe_url=server + "/jev/decide",
        typesafe_api_key=JEV_KEY,
        decision_log=str(tmp_path / "decisions.jsonl"),
        timeout_s=3,
    )


@pytest.fixture
def desk(settings):
    return Desk(settings)
