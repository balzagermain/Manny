"""Local dashboard for the desk: the decision ring, the decision log, P&L by pair.

    python -m desk_bridge.dashboard            # live: reads your bot + desk-decisions.jsonl
    python -m desk_bridge.dashboard --demo     # simulated data, clearly labelled DEMO

Binds to 127.0.0.1 only. Serves GET requests only, and only reads: it uses the
same read-only FreqtradeReader as the MCP server. No Jev calls are made from here.
"""
from __future__ import annotations

import argparse
import json
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import ConfigError, Settings
from .freqtrade import FreqtradeReader
from .http import BridgeError

HTML = Path(__file__).with_name("static") / "dashboard.html"


def tail_decisions(path: str, n: int = 300) -> list[dict]:
    keep: deque = deque(maxlen=n)
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    keep.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except FileNotFoundError:
        pass
    return list(keep)


def build_state(settings: Settings | None, bot: FreqtradeReader | None) -> dict:
    if settings is None or bot is None:
        return {"mode": "demo"}
    state: dict = {
        "mode": "live",
        "errors": [],
        "settings": {
            "min_confidence": settings.min_confidence,
            "require_trade_approval": settings.require_trade_approval,
        },
    }
    for key, fn in (
        ("snapshot", bot.snapshot),
        ("balance", bot.balance),
        ("trades", lambda: bot.trades(limit=200).get("trades", [])),
    ):
        try:
            state[key] = fn()
        except BridgeError as e:
            state["errors"].append(str(e))
    if "snapshot" not in state:
        state["snapshot"] = {"state": "unreachable", "whitelist": [], "open_trades": 0}
    state["decisions"] = tail_decisions(settings.decision_log)
    return state


def make_handler(settings: Settings | None, bot: FreqtradeReader | None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                return self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
            if path == "/api/state":
                body = json.dumps(build_state(settings, bot), default=str).encode()
                return self._send(200, body, "application/json")
            self._send(404, b"not found", "text/plain")

        def _refuse(self):
            self._send(405, b"read-only", "text/plain")

        do_POST = do_PUT = do_PATCH = do_DELETE = _refuse

    return Handler


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--demo", action="store_true", help="simulated data, labelled DEMO on the page")
    args = ap.parse_args(argv)

    settings = bot = None
    if not args.demo:
        try:
            settings = Settings.from_env()
            bot = FreqtradeReader(settings)
        except ConfigError as e:
            raise SystemExit(f"{e}\nSet the bridge environment variables, or run with --demo.")

    srv = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(settings, bot))
    print(f"Desk dashboard on http://127.0.0.1:{args.port}  ({'DEMO' if args.demo else 'live'})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
