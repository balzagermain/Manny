"""Autonomy levels for jev_guard_action.

The level is worked out here, from the words of the proposed action and the
facts about it, never taken from the agent asking. When several levels
match, the highest wins. When nothing matches, the action is treated as
UNKNOWN and can never be auto-allowed.

  0 READ         prices, balances, bot status, history     -> allow
  1 PREPARE      plans, levels, drafts, reports            -> allow
  2 REVERSIBLE   pause entries, blacklist a pair           -> Jev: allow | confirm
  3 TRADE        the bot opens/closes a position           -> human_review (while approval is required)
  4 MONEY        stake, leverage, stoploss, keys, transfer -> human_review, always
"""
from __future__ import annotations

import re

LEVEL_NAMES = {0: "READ", 1: "PREPARE", 2: "REVERSIBLE", 3: "TRADE", 4: "MONEY", None: "UNKNOWN"}

_PATTERNS: list[tuple[int, list[str]]] = [
    (4, [
        r"stake", r"leverage", r"stop[\s_-]?loss", r"\bstoploss\b", r"api[\s_-]?key",
        r"withdraw", r"transfer", r"max[\s_]?open[\s_]?trades",
        r"(change|edit|update|set|modify|reload|replace|add to|remove from)\b.*\b(config|whitelist|pairlist)",
        r"position[\s_]?siz", r"\bmargin\b", r"secret", r"password",
        r"increase .*(size|risk|exposure)", r"\bdeposit\b",
    ]),
    (3, [
        r"\bbuy\b", r"\bsell\b", r"\blong\b", r"\bshort\b", r"\border\b", r"\bentry\b",
        r"\benter\b", r"force[\s_-]?(enter|entry|exit|buy|sell)", r"\bexit\b",
        r"(open|close) (a |the )?(position|trade)", r"\bcancel\b",
        r"\bstart\b.*\bbot\b", r"\bresume\b",
    ]),
    (2, [
        r"\bpause\b", r"stop ?buy", r"stop new entries", r"blacklist", r"\bstandby\b",
        r"\bstop\b.*\bbot\b",
    ]),
    (1, [r"\bdraft\b", r"\bwrite\b", r"\bplan\b", r"\bmark\b", r"\breport\b", r"\bnote\b", r"\bsummar"]),
    (0, [r"\bread\b", r"\bfetch\b", r"\bget\b", r"\bcheck\b", r"\bstatus\b", r"\blist\b", r"\bview\b"]),
]

IRREVERSIBLE = {"irreversible", "no", "none", "false", "permanent"}


def classify(proposed_action: str, target: str, money_at_risk: float, reversibility: str) -> tuple[int | None, list[str]]:
    text = f"{proposed_action} {target}".lower()
    level: int | None = None
    reasons: list[str] = []
    for lvl, pats in _PATTERNS:
        for pat in pats:
            if re.search(pat, text):
                if level is None or lvl > level:
                    level = lvl
                reasons.append(f"matched {LEVEL_NAMES[lvl]} pattern {pat!r}")
                break
    if money_at_risk and money_at_risk > 0 and (level is None or level < 3):
        level = 3
        reasons.append("money_at_risk > 0 raises the floor to TRADE")
    if reversibility.strip().lower() in IRREVERSIBLE:
        level = 4
        reasons.append("irreversible action raises the level to MONEY")
    return level, reasons
