"""Settings for Desk Bridge, read from the environment.

Secrets are held in fields with repr=False so they never show up in logs,
tracebacks or tool output.
"""
from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass, field
from typing import Mapping
from urllib.parse import urlparse


class ConfigError(RuntimeError):
    pass


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _is_loopback(host: str) -> bool:
    if host in {"localhost"}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class Settings:
    freqtrade_url: str
    freqtrade_username: str = field(repr=False)
    freqtrade_password: str = field(repr=False)
    typesafe_url: str
    typesafe_api_key: str = field(repr=False)
    # Below this confidence a Jev answer is escalated to the safe option.
    min_confidence: float = 0.6
    # Level 3 (the bot opens a position) always goes to a human while True.
    require_trade_approval: bool = True
    decision_log: str = "desk-decisions.jsonl"
    timeout_s: float = 10.0
    allow_remote_bot: bool = False

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env
        missing = [
            k
            for k in (
                "FREQTRADE_API_URL",
                "FREQTRADE_USERNAME",
                "FREQTRADE_PASSWORD",
                "TYPESAFE_API_URL",
                "TYPESAFE_API_KEY",
            )
            if not env.get(k)
        ]
        if missing:
            raise ConfigError("missing environment variables: " + ", ".join(missing))

        settings = cls(
            freqtrade_url=env["FREQTRADE_API_URL"].rstrip("/"),
            freqtrade_username=env["FREQTRADE_USERNAME"],
            freqtrade_password=env["FREQTRADE_PASSWORD"],
            typesafe_url=env["TYPESAFE_API_URL"],
            typesafe_api_key=env["TYPESAFE_API_KEY"],
            min_confidence=float(env.get("DESK_MIN_CONFIDENCE", "0.6")),
            require_trade_approval=_bool(env.get("DESK_REQUIRE_TRADE_APPROVAL"), True),
            decision_log=env.get("DESK_DECISION_LOG", "desk-decisions.jsonl"),
            timeout_s=float(env.get("DESK_HTTP_TIMEOUT", "10")),
            allow_remote_bot=_bool(env.get("DESK_ALLOW_REMOTE_BOT"), False),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if not 0.0 <= self.min_confidence <= 1.0:
            raise ConfigError("DESK_MIN_CONFIDENCE must be between 0 and 1")
        bot = urlparse(self.freqtrade_url)
        if bot.scheme not in {"http", "https"} or not bot.hostname:
            raise ConfigError("FREQTRADE_API_URL must be an http(s) URL")
        if not self.allow_remote_bot and not _is_loopback(bot.hostname):
            raise ConfigError(
                "FREQTRADE_API_URL must point at 127.0.0.1/localhost. The bot API "
                "should never be exposed. Set DESK_ALLOW_REMOTE_BOT=1 only for a "
                "private network you control (e.g. a docker bridge)."
            )
        jev = urlparse(self.typesafe_url)
        if jev.scheme != "https" and not _is_loopback(jev.hostname or ""):
            raise ConfigError("TYPESAFE_API_URL must use https")
