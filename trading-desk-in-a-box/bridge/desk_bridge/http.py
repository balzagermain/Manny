"""Tiny stdlib HTTP helper. Errors never carry credentials or headers."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class BridgeError(RuntimeError):
    """A failure talking to the bot or to Jev. Message is safe to show."""


def request_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    body: Any = None,
    timeout: float,
) -> Any:
    data = None
    headers = dict(headers)
    headers.setdefault("Accept", "application/json")
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise BridgeError(f"{method} {_safe(url)} -> HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        raise BridgeError(f"{method} {_safe(url)} unreachable: {reason}") from None
    try:
        return json.loads(raw or b"null")
    except json.JSONDecodeError:
        raise BridgeError(f"{method} {_safe(url)} returned non-JSON") from None


def _safe(url: str) -> str:
    # Drop any userinfo and query string before a URL goes into a message.
    from urllib.parse import urlparse

    p = urlparse(url)
    host = p.hostname or ""
    if p.port:
        host = f"{host}:{p.port}"
    return f"{p.scheme}://{host}{p.path}"
