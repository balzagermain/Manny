"""Client for Jev (TypeSafe) Choice decisions.

ADAPTER NOTE: the request/response shape lives in build_request() and
parse_response() only. Check them against TypeSafe's current API reference
before going live; nothing else in the bridge needs to change if the wire
format differs. parse_response() is deliberately tolerant of a few common
shapes and strict about one thing: the returned choice must be on the menu.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .config import Settings
from .http import BridgeError, request_json


@dataclass
class Decision:
    choice: str
    probabilities: dict[str, float]
    confidence: float
    decided_by: str  # "jev" | "policy" | "fallback"
    menu: list[str]
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def build_request(question: str, options: dict[str, str], state: dict) -> dict:
    return {
        "type": "choice",
        "question": question,
        "options": [{"id": k, "description": v} for k, v in options.items()],
        "state": state,
    }


def parse_response(data: Any, menu: list[str]) -> tuple[str, dict[str, float], float]:
    if not isinstance(data, dict):
        raise BridgeError("Jev returned an unexpected payload")
    body = data.get("decision") or data.get("result") or data

    choice = None
    for key in ("choice", "selected", "answer", "label", "option", "id"):
        v = body.get(key)
        if isinstance(v, dict):
            v = v.get("id") or v.get("label")
        if isinstance(v, str):
            choice = v
            break

    probs: dict[str, float] = {}
    raw = body.get("probabilities") or body.get("distribution") or {}
    if isinstance(raw, dict):
        probs = {str(k): float(v) for k, v in raw.items()}
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                k = item.get("id") or item.get("option") or item.get("label")
                v = item.get("probability", item.get("p"))
                if k is not None and v is not None:
                    probs[str(k)] = float(v)
    # Keep only what was on the menu.
    probs = {k: v for k, v in probs.items() if k in menu}

    if choice is None and probs:
        choice = max(probs, key=probs.get)
    if choice is None:
        raise BridgeError("Jev returned no choice")

    conf = body.get("confidence")
    confidence = float(conf) if conf is not None else float(probs.get(choice, 0.0))
    return choice, probs, confidence


class JevClient:
    def __init__(self, settings: Settings):
        self._url = settings.typesafe_url
        self._headers = {"Authorization": f"Bearer {settings.typesafe_api_key}"}
        self._timeout = settings.timeout_s

    def __repr__(self) -> str:
        return "JevClient(<redacted>)"

    def choose(self, question: str, options: dict[str, str], state: dict) -> Decision:
        menu = list(options)
        data = request_json(
            "POST",
            self._url,
            headers=self._headers,
            body=build_request(question, options, state),
            timeout=self._timeout,
        )
        choice, probs, confidence = parse_response(data, menu)
        if choice not in menu:
            raise BridgeError(f"Jev chose {choice!r}, which is not on the menu")
        return Decision(choice, probs, confidence, "jev", menu)
