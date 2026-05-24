"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   SWING SCANNER BACKTEST ENGINE — Jan–Jun 2025                              ║
║                                                                              ║
║   What this measures:                                                        ║
║   • On each historical day, compute the 10-factor swing score               ║
║   • A SIGNAL fires when score crosses ≥ threshold for the FIRST time       ║
║     (fresh entry, not already in the signal zone)                           ║
║   • SUCCESS = price moves ≥ 3% HIGHER within next 7 trading sessions       ║
║   • Reports: monthly signal count + success rate per grade                  ║
║                                                                              ║
║   USAGE:                                                                     ║
║     pip install yfinance pandas numpy tabulate                               ║
║     python backtest.py --demo                    (fast, synthetic data)      ║
║     python backtest.py --live --top 50          (real data, ~5 min)         ║
║     python backtest.py --live --sym RELIANCE,TCS,INFY                       ║
║     python backtest.py --live --sector IT                                   ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    YF_AVAILABLE = False
    print("⚠  pip install yfinance")

try:
    from tabulate import tabulate
    TABULATE = True
except ImportError:
    TABULATE = False

# ══════════════════════════════════════════════════════════════════════
#  BACKTEST UNIVERSE
# ══════════════════════════════════════════════════════════════════════
BACKTEST_STOCKS = [
    # Top 50 by weight — covers most of the action
    {"sym":"RELIANCE",   "yf":"RELIANCE.NS",   "sector":"Energy"},
    {"sym":"HDFCBANK",   "yf":"HDFCBANK.NS",   "sector":"Banking"},
    {"sym":"ICICIBANK",  "yf":"ICICIBANK.NS",  "sector":"Banking"},
    {"sym":"INFY",       "yf":"INFY.NS",       "sector":"IT"},
    {"sym":"TCS",        "yf":"TCS.NS",        "sector":"IT"},
    {"sym":"BHARTIARTL", "yf":"BHARTIARTL.NS", "sector":"Telecom"},
    {"sym":"SBIN",       "yf":"SBIN.NS",       "sector":"Banking"},
    {"sym":"HCLTECH",    "yf":"HCLTECH.NS",    "sector":"IT"},
    {"sym":"BAJFINANCE", "yf":"BAJFINANCE.NS", "sector":"Finance"},
    {"sym":"LT",         "yf":"LT.NS",         "sector":"Infra"},
    {"sym":"AXISBANK",   "yf":"AXISBANK.NS",   "sector":"Banking"},
    {"sym":"KOTAKBANK",  "yf":"KOTAKBANK.NS",  "sector":"Banking"},
    {"sym":"MARUTI",     "yf":"MARUTI.NS",     "sector":"Auto"},
    {"sym":"WIPRO",      "yf":"WIPRO.NS",      "sector":"IT"},
    {"sym":"M&M",        "yf":"M&M.NS",        "sector":"Auto"},
    {"sym":"NTPC",       "yf":"NTPC.NS",       "sector":"Power"},
    {"sym":"POWERGRID",  "yf":"POWERGRID.NS",  "sector":"Power"},
    {"sym":"SUNPHARMA",  "yf":"SUNPHARMA.NS",  "sector":"Pharma"},
    {"sym":"TITAN",      "yf":"TITAN.NS",      "sector":"Consumer"},
    {"sym":"TATAMOTORS", "yf":"TATAMOTORS.NS", "sector":"Auto"},
    {"sym":"TECHM",      "yf":"TECHM.NS",      "sector":"IT"},
    {"sym":"HINDUNILVR", "yf":"HINDUNILVR.NS", "sector":"FMCG"},
    {"sym":"EICHERMOT",  "yf":"EICHERMOT.NS",  "sector":"Auto"},
    {"sym":"JSWSTEEL",   "yf":"JSWSTEEL.NS",   "sector":"Metal"},
    {"sym":"TATASTEEL",  "yf":"TATASTEEL.NS",  "sector":"Metal"},
    {"sym":"BAJAJ-AUTO", "yf":"BAJAJ-AUTO.NS", "sector":"Auto"},
    {"sym":"DRREDDY",    "yf":"DRREDDY.NS",    "sector":"Pharma"},
    {"sym":"CIPLA",      "yf":"CIPLA.NS",      "sector":"Pharma"},
    {"sym":"COALINDIA",  "yf":"COALINDIA.NS",  "sector":"Metal"},
    {"sym":"HINDALCO",   "yf":"HINDALCO.NS",   "sector":"Metal"},
    {"sym":"GRASIM",     "yf":"GRASIM.NS",     "sector":"Cement"},
    {"sym":"ADANIENT",   "yf":"ADANIENT.NS",   "sector":"Infra"},
    {"sym":"ADANIPORTS", "yf":"ADANIPORTS.NS", "sector":"Infra"},
    {"sym":"BEL",        "yf":"BEL.NS",        "sector":"Defence"},
    {"sym":"HAL",        "yf":"HAL.NS",        "sector":"Defence"},
    {"sym":"ZOMATO",     "yf":"ZOMATO.NS",     "sector":"Retail"},
    {"sym":"TRENT",      "yf":"TRENT.NS",      "sector":"Retail"},
    {"sym":"PERSISTENT", "yf":"PERSISTENT.NS", "sector":"IT"},
    {"sym":"COFORGE",    "yf":"COFORGE.NS",    "sector":"IT"},
    {"sym":"DIVISLAB",   "yf":"DIVISLAB.NS",   "sector":"Pharma"},
    {"sym":"LUPIN",      "yf":"LUPIN.NS",      "sector":"Pharma"},
    {"sym":"ITC",        "yf":"ITC.NS",        "sector":"FMCG"},
    {"sym":"DLF",        "yf":"DLF.NS",        "sector":"Realty"},
    {"sym":"ONGC",       "yf":"ONGC.NS",       "sector":"Energy"},
    {"sym":"BAJAJFINSV", "yf":"BAJAJFINSV.NS", "sector":"Finance"},
    {"sym":"NESTLEIND",  "yf":"NESTLEIND.NS",  "sector":"FMCG"},
    {"sym":"SHRIRAMFIN", "yf":"SHRIRAMFIN.NS", "sector":"Finance"},
    {"sym":"ULTRACEMCO", "yf":"ULTRACEMCO.NS", "sector":"Cement"},
    {"sym":"TATACONSUM", "yf":"TATACONSUM.NS", "sector":"FMCG"},
    {"sym":"IRCTC",      "yf":"IRCTC.NS",      "sector":"PSU"},
]

# Backtest window: Jan 1 – Jun 20, 2025
BT_START = datetime(2025, 1, 1)
BT_END   = datetime(2025, 6, 20)

# Lookback for indicators (fetch ~1.5 years to have enough history at Jan 1)
FETCH_START = datetime(2023, 6, 1)


# ══════════════════════════════════════════════════════════════════════
#  INDICATORS
# ══════════════════════════════════════════════════════════════════════
def ema(s, p):
    r = np.full(len(s), np.nan, dtype=float)
    if len(s) < p: return r
    k = 2.0/(p+1); r[p-1] = s[:p].mean()
    for i in range(p, len(s)): r[i] = s[i]*k + r[i-1]*(1-k)
    return r

def sma(s, p):
    r = np.full(len(s), np.nan, dtype=float)
    for i in range(p-1, len(s)): r[i] = s[i-p+1:i+1].mean()
    return r

def rsi_calc(s, p=14):
    r = np.full(len(s), np.nan, dtype=float)
    if len(s) < p+1: return r
    d = np.diff(s)
    g = np.where(d>0, d, 0.0); l = np.where(d<0, -d, 0.0)
    ag = g[:p].mean(); al = l[:p].mean()
    for i in range(p, len(s)):
        idx = i-p; ag=(ag*(p-1)+g[idx])/p; al=(al*(p-1)+l[idx])/p
        r[i] = 100.0 if al==0 else 100-100/(1+ag/al)
    return r

def macd_calc(s, fast=12, slow=26, sig=9):
    ml = ema(s,fast) - ema(s,slow); sl = ema(ml, sig); return ml, sl, ml-sl

def atr_calc(h, l, c, p=14):
    n = len(c); tr = np.zeros(n)
    for i in range(1,n): tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    r = np.full(n, np.nan, dtype=float)
    if n>=p:
        r[p-1] = tr[1:p].mean()
        for i in range(p,n): r[i] = (r[i-1]*(p-1)+tr[i])/p
    return r

def adx_calc(h, l, c, p=14):
    n = len(c)
    atr_arr = atr_calc(h, l, c, p)
    pdm = np.zeros(n); ndm = np.zeros(n)
    for i in range(1,n):
        up=h[i]-h[i-1]; dn=l[i-1]-l[i]
        pdm[i]=up if up>dn and up>0 else 0
        ndm[i]=dn if dn>up and dn>0 else 0
    pdi=np.full(n,np.nan); ndi=np.full(n,np.nan); adx=np.full(n,np.nan)
    if n>=p+1:
        st=atr_arr[1:p+1].sum(); sp=pdm[1:p+1].sum(); sn=ndm[1:p+1].sum()
        pdi[p]=100*sp/st if st>0 else 0; ndi[p]=100*sn/st if st>0 else 0
        for i in range(p+1,n):
            st=st-st/p+atr_arr[i]; sp=sp-sp/p+pdm[i]; sn=sn-sn/p+ndm[i]
            pdi[i]=100*sp/st if st>0 else 0; ndi[i]=100*sn/st if st>0 else 0
        dx=np.where((pdi+ndi)>0, 100*np.abs(pdi-ndi)/(pdi+ndi), 0)
        for i in range(2*p,n):
            adx[i]=np.nanmean(dx[p:i+1]) if np.isnan(adx[i-1]) else (adx[i-1]*(p-1)+dx[i])/p
    return adx


# ══════════════════════════════════════════════════════════════════════
#  SCORE FUNCTION (point-in-time: only uses data up to index i)
# ══════════════════════════════════════════════════════════════════════
def compute_score_at(closes, highs, lows, opens, vols, i):
    """Compute swing score at bar index i using only data[:i+1]."""
    c = closes[:i+1]; h = highs[:i+1]; l = lows[:i+1]
    o = opens[:i+1];  v = vols[:i+1];  n = len(c)

    if n < 50: return 0

    e9  = ema(c,9);  e21 = ema(c,21)
    e50 = ema(c,50) if n>=50 else np.full(n,np.nan)
    e200= ema(c,200) if n>=200 else np.full(n,np.nan)
    r14 = rsi_calc(c,14)
    ml,sl,mh = macd_calc(c)
    atr14 = atr_calc(h,l,c,14)
    adx14 = adx_calc(h,l,c,14)

    def v_(arr): return float(arr[-1]) if len(arr)>0 and not np.isnan(arr[-1]) else 0.0

    c0=c[-1]; c5=c[-5] if n>5 else c[0]
    h52=h[-252:].max() if n>=252 else h.max()
    e9_v=v_(e9); e21_v=v_(e21); e50_v=v_(e50)
    e200_v=v_(e200) if n>=200 else c[-min(100,n):].mean()
    rsi_v=v_(r14)
    mh_v=v_(mh); mh_p=float(mh[-2]) if n>2 and not np.isnan(mh[-2]) else 0
    adx_v=v_(adx14); atr_v=v_(atr14) if v_(atr14)>0 else c0*0.01
    avg_vol=v[-20:].mean() if n>=20 else v.mean()
    vol_r=v[-1]/avg_vol if avg_vol>0 else 1.0
    v5avg=v[-5:].mean()/avg_vol if n>=5 and avg_vol>0 else 1.0

    score = 0

    # F1: 52W
    p52=(c0-h52)/h52*100
    if p52>=0: score+=25
    elif p52>=-3: score+=20
    elif p52>=-8: score+=10

    # F2: EMA
    if e9_v>e21_v and e21_v>e50_v: score+=20
    elif e9_v>e21_v: score+=12

    # F3: RSI
    if 55<=rsi_v<=65: score+=15
    elif 50<=rsi_v<=70: score+=10
    elif 45<=rsi_v<50: score+=5
    elif rsi_v>70: score+=3

    # F4: Volume
    if vol_r>=3: score+=20
    elif vol_r>=2: score+=18
    elif vol_r>=1.5: score+=12
    elif v5avg>=1.5: score+=8

    # F5: MACD
    if mh_v>0 and mh_p<=0: score+=15
    elif mh_v>0 and mh_v>mh_p: score+=10
    elif mh_v>0: score+=6

    # F6: Consolidation
    lb=min(15,n-5)
    if lb>0:
        rh=h[-lb-1:-1].max(); rl=l[-lb-1:-1].min()
        rng=(rh-rl)/rl*100 if rl>0 else 100
        if rng<8 and c0>rh: score+=20
        elif c0>rh: score+=12
        elif rng<8: score+=8

    # F7: ADX
    if adx_v>=30: score+=15
    elif adx_v>=25: score+=10
    elif adx_v>=20: score+=5

    # F8: Above 200 EMA
    if c0>e200_v: score+=10

    # F9: Candle
    body=abs(c[-1]-o[-1]); is_bull=c[-1]>o[-1]; is_big=body>atr_v*0.6
    is_eng=is_bull and n>2 and c[-1]>o[-2] and o[-1]<c[-2]
    if is_eng and is_big: score+=10
    elif is_bull and is_big: score+=7
    elif is_bull: score+=4

    # F10: Momentum 5D
    m5=(c0-c5)/c5*100
    if m5>=3: score+=10
    elif m5>=1.5: score+=7
    elif m5>=0: score+=3
    elif m5>=-2: score+=1

    return score


# ══════════════════════════════════════════════════════════════════════
#  SIGNAL DETECTION (fresh crossover above threshold)
# ══════════════════════════════════════════════════════════════════════
def find_signals(df, sym, threshold=65, cooldown_days=7):
    """
    Find all bars where score FRESHLY crossed above threshold.
    cooldown_days: minimum days between signals for same stock (avoid re-entry).
    Returns list of signal dicts with date, score, entry price, outcome.
    """
    closes = df["close"].values.astype(float)
    highs  = df["high"].values.astype(float)
    lows   = df["low"].values.astype(float)
    opens  = df["open"].values.astype(float)
    vols   = df["volume"].values.astype(float)
    dates  = df.index.tolist() if hasattr(df.index, 'tolist') else list(range(len(closes)))

    signals = []
    last_signal_idx = -cooldown_days - 1
    prev_score = 0

    for i in range(50, len(closes) - 8):  # need 8 bars forward for outcome
        score = compute_score_at(closes, highs, lows, opens, vols, i)

        # Fresh cross above threshold (prev was below)
        is_fresh = score >= threshold and prev_score < threshold
        in_cooldown = (i - last_signal_idx) < cooldown_days

        if is_fresh and not in_cooldown:
            entry_price = closes[i]

            # ── Measure outcome: max price in next 7 sessions ──
            future_closes = closes[i+1:i+8]  # next 7 bars
            future_highs  = highs[i+1:i+8]
            if len(future_closes) == 0:
                break

            max_future_high = future_highs.max()
            max_gain_pct    = (max_future_high - entry_price) / entry_price * 100

            # Was there a 3% gain at any point in next 7 sessions?
            hit_3pct = max_gain_pct >= 3.0

            # Final close after 7 sessions
            exit_close  = future_closes[-1] if len(future_closes) >= 7 else future_closes[-1]
            final_ret   = (exit_close - entry_price) / entry_price * 100

            # Max drawdown
            future_lows = lows[i+1:i+8]
            max_dd = (future_lows.min() - entry_price) / entry_price * 100

            sig = {
                "sym":         sym,
                "date":        dates[i] if hasattr(dates[i], 'strftime') else f"Bar-{i}",
                "score":       score,
                "grade":       "A+" if score>=100 else "A" if score>=80 else "B" if score>=65 else "C",
                "entry":       round(entry_price, 2),
                "max_gain":    round(max_gain_pct, 2),
                "final_ret":   round(final_ret, 2),
                "max_dd":      round(max_dd, 2),
                "hit_3pct":    hit_3pct,
                "month":       dates[i].strftime("%Y-%m") if hasattr(dates[i], 'strftime') else "unknown",
            }
            signals.append(sig)
            last_signal_idx = i

        prev_score = score

    return signals


# ══════════════════════════════════════════════════════════════════════
#  DATA FETCHERS
# ══════════════════════════════════════════════════════════════════════
def fetch_historical(yf_sym):
    """Fetch from Jun 2023 to Jun 2025 (covers full backtest period with indicator warmup)."""
    if not YF_AVAILABLE:
        raise ImportError("yfinance not installed")
    ticker = yf.Ticker(yf_sym)
    start = FETCH_START.strftime("%Y-%m-%d")
    end   = (BT_END + timedelta(days=10)).strftime("%Y-%m-%d")
    df = ticker.history(start=start, end=end, interval="1d", auto_adjust=True)
    if df.empty or len(df) < 60:
        raise ValueError(f"No data: {yf_sym}")
    df = df[["Open","High","Low","Close","Volume"]].copy()
    df.columns = ["open","high","low","close","volume"]
    df = df.dropna()
    # Filter to backtest window (but keep full history for indicator calculation)
    return df


def slice_to_backtest(df):
    """Return subset within the backtest window."""
    if hasattr(df.index, 'tz') and df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    bt_df = df[df.index >= pd.Timestamp(BT_START)]
    bt_df = bt_df[bt_df.index <= pd.Timestamp(BT_END)]
    return bt_df


def generate_demo_historical(sym, n=500):
    """Synthetic 2-year daily data with realistic patterns."""
    rng  = np.random.default_rng(abs(hash(sym)) % 99999)
    base_prices = {
        "RELIANCE":1310,"HDFCBANK":1680,"ICICIBANK":1280,"TCS":3500,"INFY":1850,
        "SBIN":820,"BHARTIARTL":1860,"HCLTECH":1650,"BAJFINANCE":6800,"LT":3650,
        "MARUTI":12500,"SUNPHARMA":1740,"TITAN":3400,"TATAMOTORS":950,"BEL":285,
        "HAL":4200,"ZOMATO":245,"TRENT":6200,"PERSISTENT":5400,"COFORGE":8200,
    }
    price = float(base_prices.get(sym, rng.uniform(200, 5000)))
    prices = [price]
    # Simulate market phases (Jan-Jun 2025 had mixed market)
    for i in range(n-1):
        phase = i / n
        if 0.0 <= phase < 0.15:   trend = -0.001   # Jan dip
        elif 0.15 <= phase < 0.35: trend =  0.002   # Feb recovery
        elif 0.35 <= phase < 0.50: trend = -0.0005  # Mar flat
        elif 0.50 <= phase < 0.70: trend =  0.0015  # Apr-May rally
        else:                       trend =  0.001   # Jun building
        chg = rng.normal(trend, 0.012)
        prices.append(max(prices[-1]*(1+chg), 10))

    rows = []
    base_date = FETCH_START
    for idx, p in enumerate(prices):
        sp=p*rng.uniform(0.005,0.02); h=p+sp*rng.uniform(0.3,1.0); lo=p-sp*rng.uniform(0.3,1.0)
        o=float(rng.uniform(lo,h)); vol=int(rng.uniform(500_000,8_000_000))
        rows.append({"open":o,"high":h,"low":lo,"close":p,"volume":vol})

    dates = pd.date_range(start=base_date, periods=n, freq='B')
    df = pd.DataFrame(rows, index=dates[:len(rows)])
    return df


# ══════════════════════════════════════════════════════════════════════
#  BACKTEST RUNNER
# ══════════════════════════════════════════════════════════════════════
def run_backtest(stocks, demo=False, threshold=65, cooldown=7):
    all_signals  = []
    total        = len(stocks)
    errors       = []

    print(f"\n  Backtesting {total} stocks over Jan–Jun 2025...\n")

    for idx, stk in enumerate(stocks):
        sym  = stk["sym"]
        pct  = int((idx+1)/total*100)
        bar  = "█"*(pct//5) + "░"*(20-pct//5)
        print(f"\r  [{bar}] {pct:3d}%  {sym:<14}", end="", flush=True)

        try:
            if demo:
                df = generate_demo_historical(sym)
            else:
                df = fetch_historical(stk["yf"])

            # Find signals only within backtest window, but use full history for indicators
            # We pass full df, and the date filtering happens in signal detection
            if hasattr(df.index, 'tz') and df.index.tz is not None:
                df.index = df.index.tz_localize(None)

            # Only process bars within the backtest period
            bt_mask = (df.index >= pd.Timestamp(BT_START)) & (df.index <= pd.Timestamp(BT_END))
            bt_indices = np.where(bt_mask)[0]

            if len(bt_indices) == 0:
                continue

            closes = df["close"].values.astype(float)
            highs  = df["high"].values.astype(float)
            lows   = df["low"].values.astype(float)
            opens  = df["open"].values.astype(float)
            vols   = df["volume"].values.astype(float)

            last_signal_idx = -cooldown - 1
            prev_score = 0

            for i in bt_indices:
                # Need at least 8 bars after this point
                if i + 8 >= len(closes):
                    continue

                score = compute_score_at(closes, highs, lows, opens, vols, i)
                is_fresh   = score >= threshold and prev_score < threshold
                in_cooldown = (i - last_signal_idx) < cooldown

                if is_fresh and not in_cooldown:
                    entry = closes[i]
                    fh    = highs[i+1:i+8]
                    fl    = lows[i+1:i+8]
                    fc    = closes[i+1:i+8]

                    if len(fc) == 0: continue
                    max_gain = (fh.max() - entry) / entry * 100
                    final_r  = (fc[-1] - entry) / entry * 100
                    max_dd   = (fl.min() - entry) / entry * 100

                    date_val = df.index[i]
                    month_str = date_val.strftime("%Y-%m") if hasattr(date_val, 'strftime') else "unknown"

                    all_signals.append({
                        "sym":       sym,
                        "sector":    stk.get("sector","—"),
                        "date":      date_val,
                        "month":     month_str,
                        "score":     score,
                        "grade":     "A+" if score>=100 else "A" if score>=80 else "B" if score>=65 else "C",
                        "entry":     round(entry, 2),
                        "max_gain":  round(max_gain, 2),
                        "final_ret": round(final_r, 2),
                        "max_dd":    round(max_dd, 2),
                        "hit_3pct":  max_gain >= 3.0,
                        "hit_5pct":  max_gain >= 5.0,
                        "hit_8pct":  max_gain >= 8.0,
                    })
                    last_signal_idx = i

                prev_score = score

        except Exception as e:
            errors.append(f"{sym}: {e}")

        if not demo:
            time.sleep(0.1)

    print()
    return all_signals, errors


# ══════════════════════════════════════════════════════════════════════
#  ANALYSIS & REPORTING
# ══════════════════════════════════════════════════════════════════════
MONTH_NAMES = {
    "2025-01": "January 2025",
    "2025-02": "February 2025",
    "2025-03": "March 2025",
    "2025-04": "April 2025",
    "2025-05": "May 2025",
    "2025-06": "June 2025",
}

def analyze_results(signals, args_threshold=65):
    if not signals:
        print("  ⚠ No signals found.")
        return

    total    = len(signals)
    wins_3   = sum(1 for s in signals if s["hit_3pct"])
    wins_5   = sum(1 for s in signals if s["hit_5pct"])
    wins_8   = sum(1 for s in signals if s["hit_8pct"])
    avg_gain = np.mean([s["max_gain"] for s in signals])
    avg_ret  = np.mean([s["final_ret"] for s in signals])
    avg_dd   = np.mean([s["max_dd"] for s in signals])

    print("\n" + "═"*72)
    print("  BACKTEST RESULTS — NSE SWING SCANNER · Jan–Jun 2025")
    print("═"*72)
    print(f"  Total Signals:    {total}")
    print(f"  Hit 3%+ target:   {wins_3}/{total} = {wins_3/total*100:.1f}%")
    print(f"  Hit 5%+ target:   {wins_5}/{total} = {wins_5/total*100:.1f}%")
    print(f"  Hit 8%+ target:   {wins_8}/{total} = {wins_8/total*100:.1f}%")
    print(f"  Avg Max Gain:     {avg_gain:+.2f}%")
    print(f"  Avg Final Return: {avg_ret:+.2f}%  (7-session hold)")
    print(f"  Avg Max Drawdown: {avg_dd:+.2f}%")
    print("═"*72)

    # ── MONTHLY BREAKDOWN ──
    print("\n  ── MONTHLY SIGNAL COUNT & SUCCESS RATE ──────────────────────────")
    months_data = []
    for month_key in sorted(MONTH_NAMES.keys()):
        month_sigs = [s for s in signals if s["month"] == month_key]
        if not month_sigs:
            months_data.append([MONTH_NAMES[month_key], 0, 0, "—", "—", "—"])
            continue
        m_total = len(month_sigs)
        m_wins  = sum(1 for s in month_sigs if s["hit_3pct"])
        m_rate  = m_wins/m_total*100
        m_avg   = np.mean([s["max_gain"] for s in month_sigs])
        m_dd    = np.mean([s["max_dd"] for s in month_sigs])
        months_data.append([
            MONTH_NAMES[month_key],
            m_total,
            m_wins,
            f"{m_rate:.1f}%",
            f"{m_avg:+.2f}%",
            f"{m_dd:+.2f}%",
        ])

    headers = ["Month", "Signals", "3%+ Wins", "Hit Rate", "Avg Max Gain", "Avg Max DD"]
    if TABULATE:
        print(tabulate(months_data, headers=headers, tablefmt="rounded_outline"))
    else:
        print(f"\n  {'Month':<18} {'Signals':>8} {'3%+Wins':>8} {'HitRate':>9} {'AvgGain':>10} {'AvgDD':>10}")
        print("  " + "-"*68)
        for row in months_data:
            print(f"  {str(row[0]):<18} {str(row[1]):>8} {str(row[2]):>8} {str(row[3]):>9} {str(row[4]):>10} {str(row[5]):>10}")

    # ── BY GRADE ──
    print("\n  ── SUCCESS RATE BY SCORE GRADE ──────────────────────────────────")
    grade_data = []
    for grade in ["A+", "A", "B"]:
        g_sigs = [s for s in signals if s["grade"] == grade]
        if not g_sigs: continue
        gt = len(g_sigs)
        gw = sum(1 for s in g_sigs if s["hit_3pct"])
        gr = gw/gt*100
        gg = np.mean([s["max_gain"] for s in g_sigs])
        gd = np.mean([s["max_dd"] for s in g_sigs])
        threshold = "≥100" if grade=="A+" else "≥80" if grade=="A" else "≥65"
        grade_data.append([f"{grade} (Score {threshold})", gt, gw, f"{gr:.1f}%", f"{gg:+.2f}%", f"{gd:+.2f}%"])

    if TABULATE:
        print(tabulate(grade_data, headers=headers, tablefmt="rounded_outline"))
    else:
        print(f"\n  {'Grade':<22} {'Signals':>8} {'3%+Wins':>8} {'HitRate':>9} {'AvgGain':>10} {'AvgDD':>10}")
        print("  " + "-"*68)
        for row in grade_data:
            print(f"  {str(row[0]):<22} {str(row[1]):>8} {str(row[2]):>8} {str(row[3]):>9} {str(row[4]):>10} {str(row[5]):>10}")

    # ── BY SECTOR ──
    sectors = sorted(set(s["sector"] for s in signals))
    print("\n  ── BEST SECTORS (by hit rate, min 5 signals) ───────────────────")
    sector_data = []
    for sec in sectors:
        s_sigs = [s for s in signals if s["sector"] == sec]
        if len(s_sigs) < 3: continue
        st = len(s_sigs); sw = sum(1 for s in s_sigs if s["hit_3pct"])
        sr = sw/st*100; sg = np.mean([s["max_gain"] for s in s_sigs])
        sector_data.append([sec, st, sw, sr, sg])
    sector_data.sort(key=lambda x: x[3], reverse=True)

    if TABULATE:
        print(tabulate(
            [[d[0],d[1],d[2],f"{d[3]:.1f}%",f"{d[4]:+.2f}%"] for d in sector_data],
            headers=["Sector","Signals","Wins","Hit Rate","Avg Gain"],
            tablefmt="rounded_outline"
        ))
    else:
        print(f"\n  {'Sector':<14} {'Signals':>8} {'Wins':>6} {'HitRate':>9} {'AvgGain':>10}")
        print("  " + "-"*52)
        for d in sector_data:
            print(f"  {d[0]:<14} {d[1]:>8} {d[2]:>6} {d[3]:>8.1f}% {d[4]:>+10.2f}%")

    # ── TOP SIGNALS ──
    top_signals = sorted(signals, key=lambda x: x["max_gain"], reverse=True)[:10]
    print("\n  ── TOP 10 TRADES BY MAX GAIN ────────────────────────────────────")
    top_data = []
    for s in top_signals:
        date_str = s["date"].strftime("%d %b") if hasattr(s["date"], "strftime") else str(s["date"])
        top_data.append([
            s["sym"], s["grade"], date_str,
            s["score"], f"{s['max_gain']:+.2f}%",
            f"{s['final_ret']:+.2f}%", "✅" if s["hit_3pct"] else "❌"
        ])
    if TABULATE:
        print(tabulate(top_data, headers=["Symbol","Grade","Date","Score","MaxGain","7D Return","3%Hit"],
                       tablefmt="rounded_outline"))
    else:
        print(f"\n  {'Symbol':<12} {'Grade':>6} {'Date':>8} {'Score':>6} {'MaxGain':>9} {'7DRet':>8} {'3%?':>4}")
        print("  " + "-"*58)
        for d in top_data:
            print(f"  {str(d[0]):<12} {str(d[1]):>6} {str(d[2]):>8} {str(d[3]):>6} {str(d[4]):>9} {str(d[5]):>8} {str(d[6]):>4}")

    # ── SUMMARY INTERPRETATION ──
    print("\n  ── INTERPRETATION ───────────────────────────────────────────────")
    monthly_totals = [len([s for s in signals if s["month"]==m]) for m in sorted(MONTH_NAMES.keys())]
    avg_per_month  = np.mean([x for x in monthly_totals if x > 0])
    print(f"""
  📊 AVERAGE SIGNALS PER MONTH:  ~{avg_per_month:.0f} trades (signal threshold ≥ {args_threshold})
  ✅ OVERALL 3%+ HIT RATE:       {wins_3/total*100:.1f}%
  📈 BEST GRADE (A+):            ~{sum(1 for s in signals if s['grade']=='A+' and s['hit_3pct'])/max(1,sum(1 for s in signals if s['grade']=='A+'))*100:.0f}% hit rate
  🔢 SIGNALS BREAKDOWN:
     A+ (≥100): {sum(1 for s in signals if s['grade']=='A+')} signals
     A  (≥80):  {sum(1 for s in signals if s['grade']=='A')} signals
     B  (≥65):  {sum(1 for s in signals if s['grade']=='B')} signals

  💡 RECOMMENDATION:
     • Take ONLY A+ and A grade signals (score ≥ 80)
     • Expected: {int(avg_per_month * 0.35)}-{int(avg_per_month * 0.55)} quality trades per month
     • Risk 1-1.5% of capital per trade (ATR-based stop)
     • Hold 5-7 sessions, trail stop after Target 1 hit
""")

    # Save JSON results
    out = {
        "backtest_period": "Jan-Jun 2025",
        "total_signals":   total,
        "hit_rate_3pct":   round(wins_3/total*100, 1),
        "hit_rate_5pct":   round(wins_5/total*100, 1),
        "avg_max_gain":    round(avg_gain, 2),
        "avg_final_return": round(avg_ret, 2),
        "avg_max_drawdown": round(avg_dd, 2),
        "signals": [{
            "sym":       s["sym"],
            "sector":    s["sector"],
            "date":      s["date"].strftime("%Y-%m-%d") if hasattr(s["date"],"strftime") else str(s["date"]),
            "month":     s["month"],
            "grade":     s["grade"],
            "score":     s["score"],
            "entry":     s["entry"],
            "max_gain":  s["max_gain"],
            "final_ret": s["final_ret"],
            "hit_3pct":  s["hit_3pct"],
        } for s in signals]
    }
    Path("backtest_results.json").write_text(json.dumps(out, indent=2))
    print(f"  💾 Full results saved: backtest_results.json\n")


# ══════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(description="Swing Scanner Backtest — Jan–Jun 2025")
    parser.add_argument("--demo",      action="store_true",     help="Use synthetic data (fast, no internet)")
    parser.add_argument("--live",      action="store_true",     help="Use real Yahoo Finance data (~5 min)")
    parser.add_argument("--top",       type=int, default=None,  help="Scan top N stocks only")
    parser.add_argument("--sym",       type=str, default=None,  help="Specific symbols (RELIANCE,TCS)")
    parser.add_argument("--sector",    type=str, default=None,  help="Filter by sector (IT, Banking...)")
    parser.add_argument("--threshold", type=int, default=65,    help="Signal score threshold (default: 65)")
    parser.add_argument("--cooldown",  type=int, default=7,     help="Min days between signals per stock")
    args = parser.parse_args()

    print("""
╔══════════════════════════════════════════════════════════╗
║   SWING SCANNER BACKTEST · Jan–Jun 2025               ║
║   10-Factor Engine · 3%+ Target · NSE F&O             ║
╚══════════════════════════════════════════════════════════╝""")

    # Build list
    stocks = BACKTEST_STOCKS.copy()
    if args.sym:
        syms = [s.strip().upper() for s in args.sym.split(",")]
        stocks = [s for s in stocks if s["sym"] in syms]
    elif args.sector:
        stocks = [s for s in stocks if s["sector"].lower() == args.sector.lower()]
    if args.top:
        stocks = stocks[:args.top]

    use_demo = args.demo or not YF_AVAILABLE
    print(f"\n  Mode:       {'DEMO (synthetic)' if use_demo else 'LIVE (Yahoo Finance)'}")
    print(f"  Stocks:     {len(stocks)}")
    print(f"  Period:     Jan 1 – Jun 20, 2025")
    print(f"  Threshold:  Score ≥ {args.threshold}")
    print(f"  Cooldown:   {args.cooldown} days between signals")
    print(f"  Success:    Price moves 3%+ in next 7 sessions")

    if not use_demo:
        print(f"\n  ⚠ Live mode fetches ~2 years of history per stock (~{len(stocks)*2}s)")

    start = time.time()
    signals, errors = run_backtest(stocks, demo=use_demo, threshold=args.threshold, cooldown=args.cooldown)
    elapsed = time.time() - start

    print(f"\n  ✅ Backtest complete in {elapsed:.1f}s · {len(signals)} signals found")
    if errors:
        print(f"  ⚠ {len(errors)} errors: {', '.join(e.split(':')[0] for e in errors[:5])}")

    analyze_results(signals, args_threshold=args.threshold)


if __name__ == "__main__":
    main()
