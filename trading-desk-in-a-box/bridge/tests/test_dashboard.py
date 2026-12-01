import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from desk_bridge.dashboard import build_state, make_handler
from desk_bridge.freqtrade import FreqtradeReader


@pytest.fixture
def dash(settings):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings, FreqtradeReader(settings)))
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_live_state_reads_bot_and_log(desk, settings, world):
    desk.guard_action("read balances", "bot", 0, "reversible")
    st = build_state(settings, desk.bot)
    assert st["mode"] == "live" and not st["errors"]
    assert st["snapshot"]["dry_run"] is True and len(st["trades"]) == 2
    assert st["decisions"][-1]["tool"] == "jev_guard_action"
    assert "s3cret" not in json.dumps(st)


def test_bot_down_is_reported_not_raised(settings, world):
    world.bot_up = False
    st = build_state(settings, FreqtradeReader(settings))
    assert st["errors"] and st["snapshot"]["state"] == "unreachable"


def test_demo_when_unconfigured():
    assert build_state(None, None) == {"mode": "demo"}


def test_dashboard_serves_page_and_refuses_writes(dash, world):
    page = urllib.request.urlopen(dash + "/").read().decode()
    assert "Claude <em>Trading Desk</em>" in page
    st = json.loads(urllib.request.urlopen(dash + "/api/state").read())
    assert st["mode"] == "live"
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(urllib.request.Request(dash + "/api/state", data=b"{}", method="POST"))
    assert e.value.code == 405
    assert all(m == "GET" for m, p, _ in world.requests if p.startswith("/api/"))
