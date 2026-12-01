# Gate: guard (`jev_guard_action`)

**Question:** May the desk do this, and how?

## Input

```json
{ "proposed_action": "pause new entries on the bot",
  "target": "bot",
  "money_at_risk": 0,
  "reversibility": "reversible",
  "existing_approval_policy": "APPROVALS.md v1" }
```

## How the answer is reached

1. The bridge classifies the action into a level (see [../APPROVALS.md](../APPROVALS.md)).
2. Levels 0–1 → `allow`, 3 (while approval is required) and 4 → `human_review`, without asking Jev.
3. Level 2 → Jev picks from `allow` · `confirm` (safe: `confirm`).
4. Unknown → Jev picks from `confirm` · `human_review` · `deny` (safe: `human_review`).

The result includes `level` and `level_name`, so the evening report can show what was asked and
at which level.

## Why the menu shrinks

Jev only chooses from things that exist right now. A Level 2 action has no `deny` because pausing
entries is always safe to undo. An unknown action has no `allow` because nobody has decided it is
safe yet.
