# Gate: routing (`jev_route_task`)

**Question:** Which seat should own the next step? Not "should I go long?". The surrounding system
owns the workflow; Jev owns this one fuzzy fork.

## Input

```json
{
  "objective": "Find today's best setup on the whitelist and decide if the bot should take it",
  "completed_work": [],
  "blockers": [],
  "available_seats": {
    "SCOUT": "news, X, funding, open interest",
    "CHART": "structure, levels and a trade plan on whitelisted pairs",
    "trading_bot": "executes inside its own limits"
  },
  "pair": null
}
```

## Menu (built by the bridge, from live state)

| Option | On the menu when |
|---|---|
| the seats you pass | always, except `trading_bot`, below |
| `trading_bot` | bot `running` **and** not at `max_open_trades` **and** `pair` (if given) whitelisted |
| `stand_down` | always |
| `human_review` | always |

The bridge also attaches the live bot snapshot to the state it sends Jev.

## Output

`selected_seat`, `probabilities`, `confidence`, `decided_by` (`jev` | `policy` | `fallback`),
`menu`, `reasons` (including why a seat was removed).

## Safe option

`human_review`, used on low confidence, an off-menu answer or Jev unreachable.

## Expected first decision of the morning

Nothing done yet → **SCOUT** (context first). If routing is wrong, fix routing. Don't touch SCOUT.
