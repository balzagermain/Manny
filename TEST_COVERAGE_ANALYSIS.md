# Test Coverage Analysis — PrismaCube Maximum HFT v4

## Current State

**Test coverage: 0%** — The codebase has no tests whatsoever. The entire trading logic runs untested in production on real capital.

The project is a single MQ5 file (`PrismaCube_Maximum_HFT.mq5`) — a MetaTrader 5 Expert Advisor for HFT scalping on XAU/USD M5. It contains ~550 lines of MQL5 code covering signal generation, risk management, capital protection, trailing stops, and order execution.

---

## Key Functions & Risk Assessment

| Function | Lines | Complexity | Financial Risk | Test Priority |
|---|---|---|---|---|
| `CalcLot()` | 286–306 | High | **Critical** — directly determines position size | **P0** |
| `ApplyPL()` | 167–181 | Medium | **Critical** — manages capital protection pools | **P0** |
| `ManageTrailing()` | 313–355 | High | **High** — modifies live stop-losses | **P0** |
| `OnTick()` (entry signals) | 486–501 | High | **High** — quad-confirmation buy/sell logic | **P1** |
| `SyncFromHistory()` | 189–214 | Medium | **High** — restores state after restart | **P1** |
| `IsNewsTime()` | 360–366 | Low | **Medium** — filters trades during news | **P2** |
| `CheckNewBar()` | 249–259 | Low | **Medium** — controls indicator refresh timing | **P2** |
| `DrawHUD()` | 371–397 | Low | Low — display only | **P3** |
| `OnInit()` | 96–145 | Medium | **Medium** — indicator handle validation | **P2** |

---

## Recommended Test Areas (by priority)

### P0 — Critical: Financial Correctness

#### 1. `CalcLot()` — Position Sizing

This function calculates lot size based on risk parameters, ATR, tick value, and tick size. A bug here directly causes over/under-sizing of trades.

**Test cases needed:**
- **Normal operation**: Given known ATR, tickVal, tickSize, riskBuffer, profitPool → verify correct lot
- **Zero/negative guards**: `cATR = 0`, `tickVal = 0`, `tickSize = 0`, `tradeable = 0` → must return 0
- **Volume step rounding**: Verify `MathFloor(lotRaw / volStep) * volStep` rounds down correctly (e.g., lotRaw=0.07, volStep=0.01 → 0.07; lotRaw=0.075, volStep=0.01 → 0.07)
- **Min/max clamping**: Result is clamped between `volMin` and `volMax`
- **Edge case — very small ATR**: Extremely low volatility should not produce excessively large lots
- **Edge case — riskBuffer depleted, profitPool > 0**: Only profitPool used for sizing
- **Edge case — both pools depleted**: Returns 0, preventing trading

#### 2. `ApplyPL()` — Capital Protection Logic

This is the core of the "base capital untouchable" guarantee. Profits are split into locked (20%) and free (80%) pools. Losses are absorbed first from the free pool, then from the risk buffer.

**Test cases needed:**
- **Profit distribution**: `pl = +100` → `lockedPool += 20`, `profitPool += 80`
- **Loss from profitPool only**: `profitPool = 50`, `pl = -30` → `profitPool = 20`, `riskBuffer` unchanged
- **Loss exceeding profitPool**: `profitPool = 20`, `riskBuffer = 10`, `pl = -25` → `profitPool = 0`, `riskBuffer = 5`
- **Loss exceeding both pools**: `profitPool = 5`, `riskBuffer = 3`, `pl = -20` → `profitPool = 0`, `riskBuffer = 0` (not negative)
- **Zero P&L**: `pl = 0` → no change to any pool
- **Negative edge — tiny float precision**: Test with values like `pl = -0.0000001`
- **Sequential trades**: Apply a sequence of wins and losses, verify final pool states match expected

#### 3. `ManageTrailing()` — Trailing Stop Management

Modifies live SL on open positions. Bugs here can widen stops (increasing risk) or trigger premature exits.

**Test cases needed:**
- **BUY activation threshold**: Trailing only activates when `(bid - openPrice) >= activDist`
- **BUY new SL calculation**: `newSL = bid - trailDist`, must be > current SL
- **BUY step filter**: `(newSL - sl) >= stepDist` — skip modification if movement is too small
- **BUY min distance**: `(bid - newSL) >= minDist` (broker STOPS_LEVEL)
- **SELL activation threshold**: `(openPrice - ask) >= activDist`
- **SELL new SL**: `newSL = ask + trailDist`, must be < current SL (or SL == 0)
- **SELL with SL == 0.0**: Special case — any valid newSL should be accepted
- **NormalizeDouble**: Verify SL prices are normalized to correct digits
- **No modification when conditions not met**: Verify `PositionModify` is NOT called

---

### P1 — High: Signal & State Integrity

#### 4. Entry Signal Logic (Quad Confirmation)

The buy/sell signals require all four oscillators + EMA trend + Bollinger width to align. This is the most complex conditional in the codebase.

**Test cases needed:**
- **All conditions met (BUY)**: RSI <= 48, Stoch <= 28, WPR <= -70, CCI <= -80, EMA5 > EMA13 > EMA34, bbWidth < ATR×5.5 → buy signal = true
- **All conditions met (SELL)**: RSI >= 52, Stoch >= 72, WPR >= -30, CCI >= 80, EMA5 < EMA13 < EMA34, lowVol → sell signal = true
- **One indicator fails**: For each of the 6 conditions, verify that flipping just that one condition to false kills the signal
- **Boundary values**: Test at exact threshold values (RSI = 48, Stoch = 28, etc.)
- **Both signals simultaneously**: Verify this is impossible given the parameter ranges (RSI can't be both <= 48 and >= 52)

#### 5. `SyncFromHistory()` — State Recovery

Rebuilds capital pools from trade history after restart. The chronological ordering fix is critical.

**Test cases needed:**
- **Empty history**: No deals → pools at initial values
- **Single winning deal**: Verify profit distribution matches `ApplyPL()`
- **Single losing deal**: Verify loss absorption
- **Sequence of mixed deals**: Win, win, loss, win → verify final state is order-dependent and correct
- **Filter by symbol and magic number**: Deals from other EAs or symbols are ignored
- **Only OUT/INOUT entries counted**: DEAL_ENTRY_IN deals are skipped
- **Daily trade counter**: Verify `dailyTrades` is correctly restored

---

### P2 — Medium: Filters & Guards

#### 6. `IsNewsTime()`

**Test cases needed:**
- **Inside each news window**: 475–510 min, 805–845 min, 855–870 min → returns true
- **Outside all windows**: e.g., 300 min, 600 min, 900 min → returns false
- **Boundaries**: 474 min → false, 475 min → true, 510 min → true, 511 min → false
- **Filter disabled**: `Filter_News = false` → always returns false

#### 7. `OnTick()` Filters

**Test cases needed:**
- **Spread filter**: Spread > MaxSpread_Pts → no trade
- **Cooldown filter**: `tick.time < nextAllowed` → no trade
- **Daily limit**: `dailyTrades >= MaxDailyTrades` → no trade
- **Tradeable == 0**: Both pools depleted → protection mode, no trade
- **Daily reset**: Day-of-year change triggers `SyncFromHistory()` and counter reset

#### 8. `OnInit()` Validation

**Test cases needed:**
- **volStep == 0**: Should return `INIT_FAILED`
- **Invalid indicator handle**: Any handle == `INVALID_HANDLE` → `INIT_FAILED`
- **Normal initialization**: All handles valid, volStep > 0 → `INIT_SUCCEEDED`

---

### P3 — Low Priority

#### 9. `DrawHUD()` — Display

- Verify return percentage calculation: `(totalEq - capitalBase) / capitalBase * 100`
- Verify it doesn't crash when `capitalBase = 0` (division by zero guarded)

---

## Testing Strategy for MQL5

MQL5 code runs inside MetaTrader and cannot be tested with standard unit testing frameworks directly. Here are the recommended approaches:

### Option A: Extract Logic into Testable Functions (Recommended)

1. **Refactor pure logic** (`ApplyPL`, `CalcLot` math, `IsNewsTime`, signal conditions) into standalone functions that don't depend on MT5 API calls
2. **Create a test script** (`Script_TestPrismaCube.mq5`) that runs these functions with known inputs and asserts expected outputs using `Print()` + return code checks
3. Run the test script in MetaTrader's Strategy Tester or as a standalone script

### Option B: Strategy Tester Validation

1. Run backtests on historical data with known market conditions
2. Verify trade count, win rate, max drawdown, and capital protection invariants
3. Create a validation script that checks post-backtest:
   - Base capital was never touched
   - Locked pool only increases
   - No lot size exceeds `volMax`
   - SL/TP distances respect ATR multipliers

### Option C: Port Logic to C++ / Python for Unit Testing

1. Port pure math functions (`ApplyPL`, `CalcLot`, signal logic) to C++ or Python
2. Write standard unit tests (Google Test / pytest)
3. Maintain parity between ported code and MQ5 source

### Recommended Approach

**Use Option A as the primary strategy** — it stays within the MQL5 ecosystem and tests the actual production code. Supplement with **Option B** for integration-level validation on historical data.

---

## Summary of Gaps

| Area | Risk if Untested | Effort to Test |
|---|---|---|
| Lot sizing (`CalcLot`) | Account blow-up from oversizing | Low |
| Capital protection (`ApplyPL`) | Base capital erosion | Low |
| Trailing stop logic | Uncontrolled losses | Medium |
| Entry signals (quad confirm) | False signals, missed entries | Medium |
| History sync | Wrong state after restart | Medium |
| News/spread/cooldown filters | Trading during unsafe conditions | Low |
| Initialization guards | Crash on invalid broker data | Low |

**Bottom line**: The three highest-impact, lowest-effort improvements are testing `CalcLot()`, `ApplyPL()`, and `IsNewsTime()`. These are pure functions (or near-pure) that can be tested with a simple MQ5 script in under an hour, and they guard against the most financially dangerous bugs.
