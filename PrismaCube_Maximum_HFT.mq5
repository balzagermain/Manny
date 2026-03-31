//+------------------------------------------------------------------+
//|          PrismaCube_Maximum_HFT.mq5                             |
//|  Strategia : Maximum HFT Scalping Protetto  |  XAU/USD M5       |
//|  Segnali   : RSI(3) + Stoch + Williams%R + CCI (quad confirm)   |
//|  EMA trend : 5 / 13 / 34 — triplo allineamento                  |
//|  Protezione: Capitale base intoccabile, 20% profitti bloccati    |
//|  R:R       : 3.0 : 1  (SL 0.35×ATR, TP 1.05×ATR)               |
//|  Target    : WR 68%+ | Return 120%+ / 90gg                      |
//|  Copyright : PrismaCube © 2026 | Key to Markets ECN             |
//+------------------------------------------------------------------+
#property copyright "PrismaCube © 2026"
#property version   "4.00"
#property strict

#include <Trade/Trade.mqh>
CTrade trade;

//+------------------------------------------------------------------+
//  INPUTS
//+------------------------------------------------------------------+
input group "=== IDENTITÀ ==="
input string BotName         = "PrismaCube MAX HFT v4";
input int    MagicNumber     = 88882026;

input group "=== PROTEZIONE CAPITALE ==="
input double BaseEquity      = 50.0;
input double RiskBufferPct   = 2.0;
input double LockRatioPct    = 20.0;
input double RiskPerTradePct = 14.0;

input group "=== SEGNALI QUAD CONFIRM ==="
input int    RSI_Period      = 3;
input int    RSI_Buy         = 48;
input int    RSI_Sell        = 52;
input int    Stoch_Period    = 10;
input int    Stoch_Buy       = 28;
input int    Stoch_Sell      = 72;
input int    WPR_Period      = 10;
input double WPR_Buy         = -70.0;
input double WPR_Sell        = -30.0;
input int    CCI_Period      = 14;
input double CCI_Buy         = -80.0;
input double CCI_Sell        = 80.0;

input group "=== EMA TREND FILTER ==="
input int    EMA_Fast        = 5;
input int    EMA_Med         = 13;
input int    EMA_Slow        = 34;

input group "=== ATR / SL / TP ==="
input int    ATR_Period      = 3;
input double ATR_SL_Mult     = 0.35;
input double ATR_TP_Mult     = 1.05;
input double ATR_Trail_Mult  = 0.30;
input double ATR_Activ_Mult  = 0.08;
input int    TrailStep_Pts   = 3;

input group "=== FILTRI ==="
input int    BB_Period       = 10;
input double BB_Mult         = 2.0;
input double BB_ATR_Filter   = 5.5;
input int    MaxSpread_Pts   = 25;
input ulong  MaxSlippage     = 8;
input int    CooldownBars    = 1;
input int    MaxDailyTrades  = 22;
input bool   Filter_News     = true;

//+------------------------------------------------------------------+
//  VARIABILI GLOBALI
//+------------------------------------------------------------------+
string   sym;
double   pt;
double   volMin, volMax, volStep;

int hRSI, hEmaF, hEmaM, hEmaS, hATR, hBB, hStoch, hWPR, hCCI;

double capitalBase;
double riskBuffer;
double profitPool;
double lockedPool;

double cRSI, cEmaF, cEmaM, cEmaS, cATR;
double cBBupper, cBBlower;
double cStoch, cWPR, cCCI;
bool   indicReady = false;

datetime lastBarTime     = 0;
datetime nextAllowed     = 0;
int      dailyTrades     = 0;
int      lastDayOfYear   = -1;
bool     hadOpenPosition = false;  // [FIX] Track position state transitions

//+------------------------------------------------------------------+
//  INIT
//+------------------------------------------------------------------+
int OnInit()
{
   sym    = _Symbol;
   pt     = _Point;
   volMin  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   volMax  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);   // [FIX] Aggiunto max lot dal broker
   volStep = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);

   // [FIX] Validazione volStep per evitare divisione per zero
   if(volStep <= 0.0)
   {
      Print("ERRORE INIT: SYMBOL_VOLUME_STEP non valido: ", volStep);
      return INIT_FAILED;
   }

   trade.SetExpertMagicNumber(MagicNumber);
   trade.SetDeviationInPoints(MaxSlippage);
   trade.SetTypeFilling(ORDER_FILLING_IOC);

   capitalBase = BaseEquity;
   riskBuffer  = BaseEquity * (RiskBufferPct / 100.0);
   profitPool  = 0.0;
   lockedPool  = 0.0;

   hRSI   = iRSI       (sym, PERIOD_M5, RSI_Period,  PRICE_CLOSE);
   hEmaF  = iMA        (sym, PERIOD_M5, EMA_Fast,  0, MODE_EMA, PRICE_CLOSE);
   hEmaM  = iMA        (sym, PERIOD_M5, EMA_Med,   0, MODE_EMA, PRICE_CLOSE);
   hEmaS  = iMA        (sym, PERIOD_M5, EMA_Slow,  0, MODE_EMA, PRICE_CLOSE);
   hATR   = iATR       (sym, PERIOD_M5, ATR_Period);
   hBB    = iBands     (sym, PERIOD_M5, BB_Period, 0, BB_Mult, PRICE_CLOSE);
   hStoch = iStochastic(sym, PERIOD_M5, Stoch_Period, 3, 3, MODE_SMA, STO_LOWHIGH);
   hWPR   = iWPR       (sym, PERIOD_M5, WPR_Period);
   hCCI   = iCCI       (sym, PERIOD_M5, CCI_Period, PRICE_TYPICAL);

   if(hRSI==INVALID_HANDLE || hEmaF==INVALID_HANDLE || hEmaM==INVALID_HANDLE ||
      hEmaS==INVALID_HANDLE || hATR ==INVALID_HANDLE || hBB  ==INVALID_HANDLE ||
      hStoch==INVALID_HANDLE|| hWPR ==INVALID_HANDLE || hCCI ==INVALID_HANDLE)
   {
      Print("ERRORE INIT: handle indicatori non validi");
      return INIT_FAILED;
   }

   SyncFromHistory();

   Print(StringFormat(
      "PrismaCube MAX HFT v4 | Base: %.2f | Buffer: %.2f | Lock: %.0f%% | Risk/trade: %.0f%%",
      capitalBase, riskBuffer, LockRatioPct, RiskPerTradePct));

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//  DEINIT
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   IndicatorRelease(hRSI);
   IndicatorRelease(hEmaF);
   IndicatorRelease(hEmaM);
   IndicatorRelease(hEmaS);
   IndicatorRelease(hATR);
   IndicatorRelease(hBB);
   IndicatorRelease(hStoch);
   IndicatorRelease(hWPR);
   IndicatorRelease(hCCI);
   Comment("");
}

//+------------------------------------------------------------------+
//  APPLICA P&L ALLA STRUTTURA PROTETTA
//+------------------------------------------------------------------+
void ApplyPL(double pl)
{
   if(pl > 0.0)
   {
      lockedPool += pl * (LockRatioPct  / 100.0);
      profitPool += pl * (1.0 - LockRatioPct / 100.0);
   }
   else
   {
      double loss     = -pl;  // [FIX] Lavora con valore positivo per chiarezza
      double fromPool = MathMin(loss, profitPool);
      profitPool     -= fromPool;
      riskBuffer      = MathMax(0.0, riskBuffer - (loss - fromPool));
   }
}

//+------------------------------------------------------------------+
//  SYNC DA HISTORY (reset giornaliero)
//  [FIX] Iterazione in ordine CRONOLOGICO (0..N) anziché inverso.
//  L'ordine conta: le perdite scalano da profitPool, quindi i profitti
//  devono essere accumulati prima delle perdite successive.
//+------------------------------------------------------------------+
void SyncFromHistory()
{
   profitPool = 0.0;
   lockedPool = 0.0;
   riskBuffer = capitalBase * (RiskBufferPct / 100.0);

   datetime startOfDay = TimeCurrent() - (TimeCurrent() % 86400);
   if(!HistorySelect(startOfDay, TimeCurrent())) return;

   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)   // [FIX] Ordine cronologico
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket <= 0)                                               continue;
      if(HistoryDealGetString (ticket, DEAL_SYMBOL) != sym)         continue;
      if(HistoryDealGetInteger(ticket, DEAL_MAGIC)  != MagicNumber) continue;
      long entry = HistoryDealGetInteger(ticket, DEAL_ENTRY);
      if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_INOUT)      continue;

      double pl = HistoryDealGetDouble(ticket, DEAL_PROFIT)
                + HistoryDealGetDouble(ticket, DEAL_SWAP)
                + HistoryDealGetDouble(ticket, DEAL_COMMISSION);
      ApplyPL(pl);
      dailyTrades++;   // [FIX] Ripristina anche il conteggio trade giornalieri
   }
}

//+------------------------------------------------------------------+
//  ON TRADE TRANSACTION
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest     &request,
                        const MqlTradeResult      &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD) return;
   ulong ticket = trans.deal;
   if(!HistoryDealSelect(ticket))                                    return;
   if(HistoryDealGetString (ticket, DEAL_SYMBOL) != sym)            return;
   if(HistoryDealGetInteger(ticket, DEAL_MAGIC)  != MagicNumber)    return;
   long entry = HistoryDealGetInteger(ticket, DEAL_ENTRY);
   if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_INOUT)         return;

   double pl = HistoryDealGetDouble(ticket, DEAL_PROFIT)
             + HistoryDealGetDouble(ticket, DEAL_SWAP)
             + HistoryDealGetDouble(ticket, DEAL_COMMISSION);
   ApplyPL(pl);

   if(pl > 0.0)
      Print(StringFormat("WIN  +%.2f | Free: %.2f | Locked: %.2f | Buffer: %.2f",
            pl, profitPool, lockedPool, riskBuffer));
   else
      Print(StringFormat("LOSS  %.2f | Free: %.2f | Buffer: %.2f | Base: %.2f (INTATTO)",
            pl, profitPool, riskBuffer, capitalBase));
}

//+------------------------------------------------------------------+
//  NUOVA BARRA M5 — [FIX] Separata la detection dalla mutazione.
//  CheckNewBar() legge e confronta senza side-effect se non è nuova,
//  così può essere chiamata da più punti senza consumare l'evento.
//+------------------------------------------------------------------+
bool CheckNewBar()
{
   datetime t = iTime(sym, PERIOD_M5, 0);
   if(t == 0) return false;  // [FIX] iTime può fallire e ritornare 0
   if(t != lastBarTime)
   {
      lastBarTime = t;
      return true;
   }
   return false;
}

//+------------------------------------------------------------------+
//  AGGIORNA CACHE INDICATORI
//+------------------------------------------------------------------+
bool UpdateIndicators()
{
   double buf[1];
   if(CopyBuffer(hRSI,   0, 0, 1, buf)<=0) return false; cRSI     = buf[0];
   if(CopyBuffer(hEmaF,  0, 0, 1, buf)<=0) return false; cEmaF    = buf[0];
   if(CopyBuffer(hEmaM,  0, 0, 1, buf)<=0) return false; cEmaM    = buf[0];
   if(CopyBuffer(hEmaS,  0, 0, 1, buf)<=0) return false; cEmaS    = buf[0];
   if(CopyBuffer(hATR,   0, 0, 1, buf)<=0) return false; cATR     = buf[0];
   if(CopyBuffer(hBB,    1, 0, 1, buf)<=0) return false; cBBupper = buf[0];
   if(CopyBuffer(hBB,    2, 0, 1, buf)<=0) return false; cBBlower = buf[0];
   if(CopyBuffer(hStoch, 0, 0, 1, buf)<=0) return false; cStoch   = buf[0];
   if(CopyBuffer(hWPR,   0, 0, 1, buf)<=0) return false; cWPR     = buf[0];
   if(CopyBuffer(hCCI,   0, 0, 1, buf)<=0) return false; cCCI     = buf[0];
   return (cATR > 0.0);
}

//+------------------------------------------------------------------+
//  LOT SIZE — [FIX] Usa SYMBOL_TRADE_TICK_VALUE/TICK_SIZE per
//  calcolare correttamente il valore monetario dello SL.
//  Il vecchio codice divideva per (slDist * 100.0), hardcoded e
//  sbagliato per XAU/USD dove 1 punto ≠ 1 centesimo.
//+------------------------------------------------------------------+
double CalcLot()
{
   double tradeable = MathMax(0.0, riskBuffer + profitPool);
   if(tradeable <= 0.0 || cATR <= 0.0) return 0.0;

   double slDist  = cATR * ATR_SL_Mult;
   if(slDist <= 0.0) return 0.0;

   double tickVal  = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
   double tickSize = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   if(tickVal <= 0.0 || tickSize <= 0.0) return 0.0;   // [FIX] Guardia divisione per zero

   double riskAmt    = tradeable * (RiskPerTradePct / 100.0);
   double slTicks    = slDist / tickSize;
   double lossPerLot = slTicks * tickVal;              // Perdita per 1.0 lotto
   if(lossPerLot <= 0.0) return 0.0;

   double lotRaw  = riskAmt / lossPerLot;
   double lot     = MathFloor(lotRaw / volStep) * volStep;
   return MathMax(volMin, MathMin(volMax, lot));        // [FIX] volMax dal broker, non hardcoded 10.0
}

//+------------------------------------------------------------------+
//  TRAILING STOP — [FIX] Ora chiamato su ogni tick (non solo new bar)
//  per reattività HFT. Aggiunto NormalizeDouble per evitare
//  rejection dal server per prezzi non normalizzati.
//+------------------------------------------------------------------+
void ManageTrailing(const MqlTick &tick)
{
   if(cATR <= 0.0) return;  // [FIX] Guardia: indicatori non ancora pronti

   double activDist = cATR * ATR_Activ_Mult;
   double trailDist = cATR * ATR_Trail_Mult;
   double stepDist  = TrailStep_Pts * pt;
   long   stopsLvl  = SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL);
   double minDist   = stopsLvl * pt;
   int    digits    = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);

   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket <= 0)                                           continue;
      if(PositionGetInteger(POSITION_MAGIC)  != MagicNumber)   continue;
      if(PositionGetString (POSITION_SYMBOL) != sym)           continue;

      double openP = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl    = PositionGetDouble(POSITION_SL);
      double tp    = PositionGetDouble(POSITION_TP);
      long   ptype = PositionGetInteger(POSITION_TYPE);

      if(ptype == POSITION_TYPE_BUY)
      {
         if((tick.bid - openP) < activDist) continue;
         double newSL = NormalizeDouble(tick.bid - trailDist, digits);  // [FIX] Normalizza
         if(newSL > sl &&
            (newSL - sl)       >= stepDist &&
            (tick.bid - newSL) >= minDist)
            trade.PositionModify(ticket, newSL, tp);
      }
      else if(ptype == POSITION_TYPE_SELL)
      {
         if((openP - tick.ask) < activDist) continue;
         double newSL = NormalizeDouble(tick.ask + trailDist, digits);  // [FIX] Normalizza
         if((sl == 0.0 || newSL < sl) &&
            (sl == 0.0 || (sl - newSL) >= stepDist) &&
            (newSL - tick.ask) >= minDist)
            trade.PositionModify(ticket, newSL, tp);
      }
   }
}

//+------------------------------------------------------------------+
//  NEWS FILTER (UTC)
//+------------------------------------------------------------------+
bool IsNewsTime()
{
   if(!Filter_News) return false;
   MqlDateTime dt; TimeToStruct(TimeCurrent(), dt);
   int m = dt.hour * 60 + dt.min;
   return (m>=475&&m<=510)||(m>=805&&m<=845)||(m>=855&&m<=870);
}

//+------------------------------------------------------------------+
//  HUD
//+------------------------------------------------------------------+
void DrawHUD(double tradeable)
{
   double totalEq = capitalBase + riskBuffer + profitPool + lockedPool;
   double retPct  = capitalBase > 0 ? (totalEq - capitalBase) / capitalBase * 100 : 0;

   Comment(StringFormat(
      "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
      "  PrismaCube MAX HFT v4.00\n"
      "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
      "  Base (intatto) : %.2f\n"
      "  Bloccato (20%%) : %.2f\n"
      "  Libero  (80%%) : %.2f\n"
      "  Buffer  risk   : %.2f\n"
      "  Tradeable      : %.2f\n"
      "  Rendimento     : +%.2f%%\n"
      "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
      "  Trade oggi: %d / %d\n"
      "  RSI(3): %.1f  Stoch: %.1f\n"
      "  WPR: %.1f    CCI: %.1f\n"
      "  EMA5: %.2f  EMA13: %.2f  EMA34: %.2f\n"
      "  ATR: %.3f",
      capitalBase, lockedPool, profitPool, riskBuffer, tradeable, retPct,
      dailyTrades, MaxDailyTrades,
      cRSI, cStoch, cWPR, cCCI,
      cEmaF, cEmaM, cEmaS, cATR
   ));
}

//+------------------------------------------------------------------+
//  ON TICK — MAIN LOOP
//+------------------------------------------------------------------+
void OnTick()
{
   MqlTick tick;
   if(!SymbolInfoTick(sym, tick)) return;

   // Reset giornaliero
   MqlDateTime dt; TimeToStruct(tick.time, dt);
   if(dt.day_of_year != lastDayOfYear)
   {
      dailyTrades   = 0;      // [FIX] Reset PRIMA di SyncFromHistory che ora li riconteggia
      SyncFromHistory();
      lastDayOfYear = dt.day_of_year;
      Print(StringFormat(
         "=== NUOVO GIORNO | Free: %.2f | Locked: %.2f | Buffer: %.2f | Base: %.2f ===",
         profitPool, lockedPool, riskBuffer, capitalBase));
   }

   // Aggiorna indicatori ad ogni nuova barra (indipendentemente da posizioni aperte)
   // [FIX] Spostato PRIMA del check posizioni: prima veniva chiamato solo senza posizioni,
   // causando indicatori stantii durante il trailing e mancato aggiornamento alla chiusura.
   bool newBar = CheckNewBar();
   if(newBar)
      indicReady = UpdateIndicators();

   // Scan posizioni
   int openPos = 0;
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t<=0) continue;
      if(PositionGetString (POSITION_SYMBOL) != sym)         continue;
      if(PositionGetInteger(POSITION_MAGIC)  != MagicNumber) continue;
      openPos++;
   }

   // Gestisci posizione aperta
   if(openPos > 0)
   {
      // [FIX] Trailing su OGNI tick, non solo su nuova barra. Per HFT su M5
      // aspettare 5 minuti per aggiornare il trailing è troppo lento.
      if(indicReady) ManageTrailing(tick);
      hadOpenPosition = true;
      DrawHUD(MathMax(0.0, riskBuffer+profitPool));
      return;
   }

   // [FIX] Se avevamo una posizione e ora è chiusa, forza refresh indicatori.
   // Evita il caso in cui la nuova barra fu consumata durante la posizione aperta
   // e ora gli indicatori non si aggiornano fino alla prossima barra.
   if(hadOpenPosition)
   {
      hadOpenPosition = false;
      if(!newBar)
         indicReady = UpdateIndicators();
   }

   // PROTEZIONE MATEMATICA
   double tradeable = MathMax(0.0, riskBuffer + profitPool);
   if(tradeable <= 0.0)
   {
      Comment("PROTEZIONE ATTIVA - Base intatta: " + DoubleToString(capitalBase,2));
      return;
   }

   // Filtri
   if(tick.time < nextAllowed)                          return;
   if(dailyTrades >= MaxDailyTrades)                    return;
   if((tick.ask - tick.bid) / pt > MaxSpread_Pts)       return;
   if(IsNewsTime())                                     return;

   if(!indicReady || cATR <= 0.0)                       return;

   double slDist = cATR * ATR_SL_Mult;
   double tpDist = cATR * ATR_TP_Mult;

   long   stopsLvl = SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL);
   double minDist  = stopsLvl * pt;
   if(slDist < minDist) slDist = minDist;
   if(tpDist < minDist) tpDist = minDist;

   // [FIX] Normalizzazione prezzi SL/TP
   int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);

   // SEGNALI ENTRY — QUAD CONFIRMATION
   double bbWidth = cBBupper - cBBlower;
   bool   lowVol  = (bbWidth < cATR * BB_ATR_Filter);
   bool   trendUp = (cEmaF > cEmaM && cEmaM > cEmaS);
   bool   trendDn = (cEmaF < cEmaM && cEmaM < cEmaS);

   bool buySignal = (cRSI   <= RSI_Buy)  &&
                    (cStoch <= Stoch_Buy) &&
                    (cWPR   <= WPR_Buy)  &&
                    (cCCI   <= CCI_Buy)  &&
                    trendUp && lowVol;

   bool selSignal = (cRSI   >= RSI_Sell)  &&
                    (cStoch >= Stoch_Sell) &&
                    (cWPR   >= WPR_Sell)  &&
                    (cCCI   >= CCI_Sell)  &&
                    trendDn && lowVol;

   if(!buySignal && !selSignal){ DrawHUD(tradeable); return; }

   double lot = CalcLot();
   if(lot <= 0.0){ DrawHUD(tradeable); return; }

   if(buySignal)
   {
      double sl = NormalizeDouble(tick.ask - slDist, digits);  // [FIX] Normalizza
      double tp = NormalizeDouble(tick.ask + tpDist, digits);
      if(trade.Buy(lot, sym, tick.ask, sl, tp, BotName))
      {
         dailyTrades++;
         nextAllowed = tick.time + (datetime)(CooldownBars * 300);
         Print(StringFormat(
            "BUY  | Lot:%.2f | Entry:%.2f | SL:%.2f | TP:%.2f | "
            "RSI:%.1f Stoch:%.1f WPR:%.1f CCI:%.1f | Tradeable:%.2f",
            lot, tick.ask, sl, tp, cRSI, cStoch, cWPR, cCCI, tradeable));
      }
      else  // [FIX] Log errore su fallimento ordine
      {
         Print(StringFormat("BUY FALLITO | Err:%d | %s | Lot:%.2f SL:%.2f TP:%.2f",
               GetLastError(), trade.ResultRetcodeDescription(), lot, sl, tp));
      }
   }
   else if(selSignal)
   {
      double sl = NormalizeDouble(tick.bid + slDist, digits);  // [FIX] Normalizza
      double tp = NormalizeDouble(tick.bid - tpDist, digits);
      if(trade.Sell(lot, sym, tick.bid, sl, tp, BotName))
      {
         dailyTrades++;
         nextAllowed = tick.time + (datetime)(CooldownBars * 300);
         Print(StringFormat(
            "SELL | Lot:%.2f | Entry:%.2f | SL:%.2f | TP:%.2f | "
            "RSI:%.1f Stoch:%.1f WPR:%.1f CCI:%.1f | Tradeable:%.2f",
            lot, tick.bid, sl, tp, cRSI, cStoch, cWPR, cCCI, tradeable));
      }
      else  // [FIX] Log errore su fallimento ordine
      {
         Print(StringFormat("SELL FALLITO | Err:%d | %s | Lot:%.2f SL:%.2f TP:%.2f",
               GetLastError(), trade.ResultRetcodeDescription(), lot, sl, tp));
      }
   }

   DrawHUD(tradeable);
}
//+------------------------------------------------------------------+
