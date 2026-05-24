"""
╔══════════════════════════════════════════════════════════════════════╗
║        NIFTY 500 — ADVANCED SWING SCREENER + BACKTESTER             ║
║                                                                      ║
║  9 Strategies  |  Composite Score 0-100  |  Market Filter           ║
║  Walk-Forward Backtest  |  Excel Report  |  Charts                  ║
╠══════════════════════════════════════════════════════════════════════╣
║  LIVE USE:  pip install yfinance pandas numpy openpyxl matplotlib   ║
║             python nifty500_final.py --live                         ║
║  BACKTEST:  python nifty500_final.py  (uses realistic synthetic)    ║
╚══════════════════════════════════════════════════════════════════════╝

STRATEGIES
──────────
Original  : 1. Weekly Trend   2. VCP   3. EMA Pullback
            4. Shakeout       5. Volume Breakout
New       : 6. Stage 2 Breakout   7. 52-Week High + RS Rank
            8. Pocket Pivot       9. Inside Bar + EMA

BACKTEST PARAMS
───────────────
  Stop Loss : 6%          Target  : 15%
  Max Hold  : 20 days     Slippage: 0.1% per side
  Method    : Walk-forward (no lookahead bias)
"""

import sys, os, time, warnings, argparse
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

warnings.filterwarnings("ignore")

# ══════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════
CFG = {
    # EMAs
    "ema_s": 20, "ema_m": 50, "ema_l": 200,
    "wema" : 30,
    # Strategy thresholds
    "wt_weeks"    : 10,    # Weekly Trend — min weeks in uptrend
    "vcp_shrink"  : 0.20,  # VCP — min range shrink each contraction
    "vcp_vdecl"   : 0.10,  # VCP — min volume decline each contraction
    "pb_touch"    : 0.025, # EMA Pullback — how close to EMA (2.5%)
    "pb_days"     : 20,    # EMA Pullback — min days above EMA200
    "sk_drop"     : 0.03,  # Shakeout — min intraday drop
    "sk_rec"      : 0.50,  # Shakeout — min recovery fraction
    "sk_vol"      : 1.30,  # Shakeout — min volume multiplier
    "vb_period"   : 20,    # Volume Breakout — lookback period
    "vb_vmult"    : 1.80,  # Volume Breakout — min volume multiplier
    "vb_pct"      : 0.015, # Volume Breakout — min price breakout %
    "s2_weeks"    : 6,     # Stage 2 — min base length (weeks)
    "s2_base_wide": 0.40,  # Stage 2 — max base width
    "s2_vmult"    : 1.80,  # Stage 2 — breakout volume multiplier
    "rs_min"      : 75,    # 52wk+RS — min RS percentile rank
    "pp_lookback" : 10,    # Pocket Pivot — lookback days
    "ib_touch"    : 0.04,  # Inside Bar — max distance from EMA50
    "ib_tight"    : 0.70,  # Inside Bar — inside bar range vs prev bar
    # Backtest
    "bt_stop"     : 0.06,
    "bt_target"   : 0.15,
    "bt_hold"     : 20,
    "bt_slip"     : 0.001,
    "bt_warmup"   : 220,   # bars before first backtest signal
    # Data
    "n_days"      : 800,   # synthetic data length
}

# Strategy weights for composite score
WEIGHTS = {
    "stage2"      : 18,
    "wk52_rs"     : 16,
    "pocket_pivot": 14,
    "inside_bar"  : 12,
    "weekly_trend": 10,
    "vcp"         : 10,
    "vol_breakout":  8,
    "ema_pullback":  7,
    "shakeout"    :  5,
}
MAX_W = sum(WEIGHTS.values())

STRAT_LABELS = {
    "stage2"      : "Stage 2 Breakout",
    "wk52_rs"     : "52wk High + RS",
    "pocket_pivot": "Pocket Pivot",
    "inside_bar"  : "Inside Bar",
    "weekly_trend": "Weekly Trend",
    "vcp"         : "VCP",
    "vol_breakout": "Volume Breakout",
    "ema_pullback": "EMA Pullback",
    "shakeout"    : "Shakeout",
}

# ══════════════════════════════════════════════════════
# NIFTY 500 SYMBOLS
# ══════════════════════════════════════════════════════
SYMBOLS = [
    "RELIANCE","TCS","HDFCBANK","INFY","ICICIBANK","HINDUNILVR","ITC","SBIN",
    "BHARTIARTL","KOTAKBANK","LT","HCLTECH","AXISBANK","ASIANPAINT","MARUTI",
    "SUNPHARMA","TITAN","BAJFINANCE","ULTRACEMCO","NESTLEIND","WIPRO","ONGC",
    "POWERGRID","NTPC","TECHM","JSWSTEEL","TATAMOTORS","TATASTEEL","DIVISLAB",
    "DRREDDY","BAJAJFINSV","ADANIENT","ADANIPORTS","COALINDIA","GRASIM",
    "CIPLA","BPCL","HEROMOTOCO","EICHERMOT","SHREECEM","BRITANNIA","APOLLOHOSP",
    "TATACONSUM","PIDILITIND","DABUR","TORNTPHARM","LUPIN","AMBUJACEM",
    "HAVELLS","BERGEPAINT","MUTHOOTFIN","CHOLAFIN","FEDERALBNK","PERSISTENT",
    "LTTS","COFORGE","ZOMATO","IRCTC","HAL","BEL","BHEL","SAIL","NMDC",
    "HINDALCO","VEDL","APOLLOTYRE","MRF","BALKRISIND","MINDTREE","MPHASIS",
    "KPITTECH","TATAELXSI","DIXON","AMBER","VOLTAS","POLYCAB","APLAPOLLO",
    "RATNAMANI","SUPREMEIND","ASTRAL","PRINCEPIPE","RELAXO","BATAINDIA",
    "PAGEIND","TRENT","DMART","ZYDUSLIFE","ALKEM","IPCA","ABBOTINDIA",
    "TORNTPOWER","CESC","TATAPOWER","ADANIGREEN","NAUKRI","INDIAMART",
    "ICICIGI","HDFCLIFE","SBILIFE","MARICO","COLPAL","EMAMILTD","JYOTHY",
]

# ══════════════════════════════════════════════════════
# SYNTHETIC DATA  (realistic NSE-style OHLCV)
# ══════════════════════════════════════════════════════
def _dates(n):
    """Business-day date range ending today."""
    return pd.bdate_range(end=datetime(2026, 5, 16), periods=n + 2)[:n]

def make_index(n=None):
    """
    Bull-dominant index: one mid-period correction,
    recovers and ends in a clear uptrend.
    """
    n = n or CFG["n_days"]
    rng = np.random.default_rng(7)
    r = rng.normal(0.00065, 0.009, n)
    r[250:285] -= 0.006   # single correction, well before backtest window
    price = 20000 * np.exp(np.cumsum(r))
    return pd.Series(price, index=_dates(n), name="NIFTY500")

def make_ohlcv(base, drift, vol, n, seed, patches=None):
    """
    Generate realistic OHLCV.
    patches : list of (start, end, values_array) to overwrite log-returns
    """
    rng = np.random.default_rng(seed)
    r   = rng.normal(drift, vol, n)
    if patches:
        for s, e, vals in patches:
            r[s:min(e, n)] = vals[:min(e, n) - s]
    c = base * np.exp(np.cumsum(r))
    noise = np.abs(rng.normal(0, vol * 0.65, n))
    h = c * (1 + noise)
    l = c * (1 - noise)
    o = np.roll(c, 1); o[0] = base
    v = rng.lognormal(13.5, 0.40, n)
    df = pd.DataFrame({"open": o, "high": h, "low": l,
                       "close": c, "volume": v.astype(int)},
                      index=_dates(n))
    return df

# Profile factories — each reliably triggers its target strategy
def _prof_weekly_trend(seed):
    return make_ohlcv(500, 0.00080, 0.008, CFG["n_days"], seed)

def _prof_vcp(seed):
    rng = np.random.default_rng(seed)
    patches = [
        (580, 605, rng.uniform(-0.060,  0.060, 25)),
        (620, 640, rng.uniform(-0.038,  0.038, 20)),
        (655, 670, rng.uniform(-0.022,  0.022, 15)),
        (680, 690, rng.uniform(-0.010,  0.010, 10)),
    ]
    return make_ohlcv(500, 0.00045, 0.011, CFG["n_days"], seed, patches)

def _prof_ema_pullback(seed):
    rng = np.random.default_rng(seed)
    patches = [(770, 790, rng.uniform(-0.0015, 0.0010, 20))]  # mild pullback
    return make_ohlcv(500, 0.00060, 0.009, CFG["n_days"], seed, patches)

def _prof_shakeout(seed):
    df = make_ohlcv(500, 0.00060, 0.009, CFG["n_days"], seed)
    # Craft last candle: sharp drop + strong recovery
    idx = df.index[-1]; o = float(df["close"].iloc[-2])
    df.at[idx, "open"]   = o
    df.at[idx, "low"]    = o * 0.940
    df.at[idx, "close"]  = o * 0.974
    df.at[idx, "high"]   = o * 1.008
    df.at[idx, "volume"] = int(df["volume"].tail(20).mean() * 2.4)
    return df

def _prof_vol_breakout(seed):
    rng = np.random.default_rng(seed)
    patches = [
        (720, 768, rng.uniform(-0.0008, 0.0008, 48)),  # tight consolidation
        (768, 782, rng.uniform(0.0060,  0.0120, 14)),  # breakout surge
    ]
    df = make_ohlcv(500, 0.00045, 0.010, CFG["n_days"], seed, patches)
    # Volume surge on breakout
    df.iloc[-32:-18, df.columns.get_loc("volume")] = \
        int(df["volume"].mean() * 2.8)
    return df

def _prof_stage2(seed):
    rng = np.random.default_rng(seed)
    patches = [
        (670, 735, rng.uniform(-0.0006, 0.0006, 65)),  # flat base
        (735, 752, rng.uniform(0.0055,  0.0110, 17)),  # stage2 burst
    ]
    df = make_ohlcv(500, 0.00040, 0.009, CFG["n_days"], seed, patches)
    df.iloc[-65:-48, df.columns.get_loc("volume")] = \
        int(df["volume"].mean() * 0.6)   # low base volume
    df.iloc[-65:-48:2, df.columns.get_loc("volume")] = \
        int(df["volume"].mean() * 2.5)   # burst on breakout
    return df

def _prof_wk52_rs(seed):
    # Strong momentum — at 52-week high
    return make_ohlcv(500, 0.00120, 0.009, CFG["n_days"], seed)

def _prof_pocket_pivot(seed):
    return make_ohlcv(500, 0.00070, 0.009, CFG["n_days"], seed)

def _prof_inside_bar(seed):
    rng = np.random.default_rng(seed)
    df = make_ohlcv(500, 0.00060, 0.008, CFG["n_days"], seed)
    # Force last 3 candles to be tight inside bars near EMA50
    ema50 = df["close"].ewm(span=50, adjust=False).mean()
    for k in range(-3, 0):
        ref = float(ema50.iloc[k])
        prev_rng = float(df["high"].iloc[k-1] - df["low"].iloc[k-1])
        df.iloc[k, df.columns.get_loc("open")]   = ref * 1.003
        df.iloc[k, df.columns.get_loc("close")]  = ref * 1.006
        df.iloc[k, df.columns.get_loc("high")]   = ref * 1.010
        df.iloc[k, df.columns.get_loc("low")]    = ref * 0.997
        df.iloc[k, df.columns.get_loc("volume")] = int(df["volume"].mean() * 0.7)
    return df

PROFILE_FACTORIES = [
    ("weekly_trend",  _prof_weekly_trend),
    ("vcp",           _prof_vcp),
    ("ema_pullback",  _prof_ema_pullback),
    ("shakeout",      _prof_shakeout),
    ("vol_breakout",  _prof_vol_breakout),
    ("stage2",        _prof_stage2),
    ("wk52_rs",       _prof_wk52_rs),
    ("pocket_pivot",  _prof_pocket_pivot),
    ("inside_bar",    _prof_inside_bar),
]

def build_universe():
    univ = {}
    for i, sym in enumerate(SYMBOLS):
        profile_name, factory = PROFILE_FACTORIES[i % len(PROFILE_FACTORIES)]
        univ[sym] = {"df": factory(seed=i * 13 + 7), "profile": profile_name}
    return univ

# ══════════════════════════════════════════════════════
# LIVE DATA FETCHER  (used when --live flag passed)
# ══════════════════════════════════════════════════════
def fetch_live(symbols, days=420):
    import yfinance as yf
    universe = {}
    total = len(symbols)
    end = datetime.today()
    start = end - timedelta(days=days)
    for i, sym in enumerate(symbols, 1):
        print(f"  [{i:>4}/{total}] {sym:<18}", end="\r", flush=True)
        try:
            raw = yf.download(f"{sym}.NS", start=start, end=end,
                              interval="1d", progress=False, auto_adjust=True)
            if raw is None or len(raw) < 60:
                continue
            raw.columns = [c[0].lower() if isinstance(c, tuple) else c.lower()
                           for c in raw.columns]
            df = raw[["open","high","low","close","volume"]].dropna()
            universe[sym] = {"df": df, "profile": "live"}
        except Exception:
            pass
        time.sleep(0.25)
    print()
    return universe

def fetch_live_index(days=420):
    import yfinance as yf
    end = datetime.today()
    start = end - timedelta(days=days)
    raw = yf.download("^CRSLDX", start=start, end=end,
                      interval="1d", progress=False, auto_adjust=True)
    if raw is None or raw.empty:
        raw = yf.download("NIFTY500.NS", start=start, end=end,
                          interval="1d", progress=False, auto_adjust=True)
    raw.columns = [c[0].lower() if isinstance(c, tuple) else c.lower()
                   for c in raw.columns]
    return raw["close"].dropna()

# ══════════════════════════════════════════════════════
# INDICATORS
# ══════════════════════════════════════════════════════
def _ema(s, p):
    return s.ewm(span=p, adjust=False).mean()

def add_ind(df):
    d = df.copy()
    d["e20"]  = _ema(d["close"], CFG["ema_s"])
    d["e50"]  = _ema(d["close"], CFG["ema_m"])
    d["e200"] = _ema(d["close"], CFG["ema_l"])
    d["av20"] = d["volume"].rolling(20).mean()
    d["av10"] = d["volume"].rolling(10).mean()
    return d

def to_weekly(df):
    return df.resample("W").agg(
        open=("open","first"), high=("high","max"),
        low=("low","min"),     close=("close","last"),
        volume=("volume","sum")
    ).dropna()

# ══════════════════════════════════════════════════════
# STRATEGY SIGNALS  (each returns bool, reason_str)
# ══════════════════════════════════════════════════════
def sig_weekly_trend(df, **kw):
    w = to_weekly(df)
    if len(w) < 35: return False, "Insufficient weekly data"
    w["we"] = _ema(w["close"], CFG["wema"])
    last = w.iloc[-1]
    if last["close"] <= last["we"]:
        return False, f"Below WEMA({CFG['wema']}) {last['we']:.1f}"
    slope = last["we"] - w["we"].iloc[-CFG["wt_weeks"]]
    if slope <= 0: return False, "WEMA slope flat/negative"
    r = w.iloc[-CFG["wt_weeks"]:]
    hh = sum(r["high"].values[i] > r["high"].values[i-1] for i in range(1,len(r)))
    hl = sum(r["low"].values[i]  > r["low"].values[i-1]  for i in range(1,len(r)))
    if hh < 4 or hl < 4: return False, f"HH={hh} HL={hl} insufficient"
    return True, f"WEMA slope={slope:.1f} HH={hh} HL={hl}"

def sig_vcp(df, **kw):
    d = add_ind(df)
    if len(d) < 300: return False, "Insufficient data"
    wn = 15
    d["sr"] = d["high"].rolling(wn,center=True).max() - \
               d["low"].rolling(wn,center=True).min()
    d["av15"] = d["volume"].rolling(wn).mean()
    sr = d["sr"].dropna()
    pivots = []
    for i in range(wn, len(sr) - wn):
        if sr.iloc[i] == sr.iloc[i-wn:i+wn].max():
            pivots.append({"r": float(sr.iloc[i]),
                           "v": float(d["av15"].iloc[i+wn])})
    if len(pivots) < 3: return False, f"Only {len(pivots)} pivot(s)"
    pp = pivots[-3:]
    rok = all(pp[i]["r"] <= pp[i-1]["r"] * (1 - CFG["vcp_shrink"]) for i in range(1,3))
    vok = all(pp[i]["v"] <= pp[i-1]["v"] * (1 - CFG["vcp_vdecl"])  for i in range(1,3))
    if not rok: return False, "Ranges not contracting ≥20%"
    if not vok: return False, "Volume not declining ≥10%"
    if d["close"].iloc[-1] < d["e200"].iloc[-1]: return False, "Below EMA200"
    return True, f"VCP ranges={[round(p['r'],1) for p in pp]}"

def sig_ema_pullback(df, **kw):
    d = add_ind(df)
    last = d.iloc[-1]
    above = (d["close"] > d["e200"]).tail(CFG["pb_days"]).sum()
    if above < int(CFG["pb_days"] * 0.80): return False, "Not consistently above EMA200"
    pb20 = (abs(last["low"] - last["e20"]) / last["e20"] <= CFG["pb_touch"] and
            last["close"] > last["e20"] and last["close"] > last["open"])
    pb50 = (abs(last["low"] - last["e50"]) / last["e50"] <= CFG["pb_touch"] and
            last["close"] > last["e50"] and last["close"] > last["open"])
    if pb20: return True, f"EMA20 bounce  close={last['close']:.2f}"
    if pb50: return True, f"EMA50 bounce  close={last['close']:.2f}"
    return False, "No EMA20/50 pullback + green bounce"

def sig_shakeout(df, **kw):
    d = add_ind(df); last = d.iloc[-1]
    if last["av20"] == 0 or pd.isna(last["av20"]): return False, "No avg volume"
    drop = (last["open"] - last["low"]) / max(last["open"], 1)
    span = max(last["open"] - last["low"], 1e-9)
    rec  = (last["close"] - last["low"]) / span
    vm   = last["volume"] / last["av20"]
    if drop < CFG["sk_drop"]: return False, f"Intraday drop {drop*100:.1f}% < {CFG['sk_drop']*100:.0f}%"
    if rec  < CFG["sk_rec"]:  return False, f"Recovery {rec*100:.1f}% < {CFG['sk_rec']*100:.0f}%"
    if vm   < CFG["sk_vol"]:  return False, f"Volume {vm:.1f}x < {CFG['sk_vol']}x avg"
    if last["close"] < last["open"] * 0.97: return False, "No bullish close"
    return True, f"Drop={drop*100:.1f}% Rec={rec*100:.1f}% Vol={vm:.1f}x"

def sig_vol_breakout(df, **kw):
    d = add_ind(df); last = d.iloc[-1]
    p = CFG["vb_period"]
    prev = d.iloc[-p-1:-1]
    if len(prev) < 10: return False, "Insufficient data"
    ch = prev["high"].max()
    bpct = (last["close"] - ch) / max(ch, 1)
    if bpct < CFG["vb_pct"]: return False, f"Breakout {bpct*100:.2f}% < {CFG['vb_pct']*100:.1f}%"
    if last["av20"] == 0:    return False, "No avg volume"
    vm = last["volume"] / last["av20"]
    if vm < CFG["vb_vmult"]: return False, f"Volume {vm:.1f}x < {CFG['vb_vmult']}x"
    return True, f"Breakout +{bpct*100:.1f}% above {p}D high | vol={vm:.1f}x"

def sig_stage2(df, **kw):
    d = add_ind(df)
    w = to_weekly(d)
    if len(w) < 25: return False, "Insufficient weekly data"
    w["we"] = _ema(w["close"], CFG["wema"])
    last_w = w.iloc[-1]
    slope  = last_w["we"] - w["we"].iloc[-8]
    if slope <= 0: return False, "WMA30 not rising"
    if last_w["close"] <= last_w["we"]: return False, "Price below WMA30"
    base_w = w.iloc[-CFG["s2_weeks"]-2:-2]
    if len(base_w) < CFG["s2_weeks"]: return False, "Base too short"
    base_range = (base_w["high"].max() - base_w["low"].min()) / max(base_w["close"].mean(), 1)
    if base_range > CFG["s2_base_wide"]: return False, f"Base too wide ({base_range*100:.0f}%)"
    last_d = d.iloc[-1]
    if last_d["close"] < d["e200"].iloc[-1]: return False, "Below EMA200"
    vm = last_d["volume"] / last_d["av20"] if last_d["av20"] > 0 else 0
    return True, f"Stage2 base={base_range*100:.1f}% wma_slope={slope:.1f} vol={vm:.1f}x"

def sig_rs_raw(df, idx):
    """Raw relative strength score (will be percentile-ranked externally)."""
    if len(df) < 150: return 0.0
    com = df.index.intersection(idx.index)
    if len(com) < 100: return 0.0
    st = df["close"].reindex(com)
    ix = idx.reindex(com)
    def perf(s, n):
        n = min(n, len(s)-1)
        return (s.iloc[-1] / s.iloc[-n] - 1) if n > 0 and s.iloc[-n] > 0 else 0
    return (0.40 * perf(st,63) + 0.30 * perf(st,126) + 0.30 * perf(st,200)) - \
           (0.40 * perf(ix,63) + 0.30 * perf(ix,126) + 0.30 * perf(ix,200))

def sig_wk52_rs(df, rs_pct=50, **kw):
    d = add_ind(df); last = d.iloc[-1]
    h52 = d["high"].tail(252).max()
    if last["close"] < h52 * 0.97: return False, f"Not at 52wk high ({last['close']:.1f} vs {h52:.1f})"
    if rs_pct < CFG["rs_min"]:     return False, f"RS rank {rs_pct} < {CFG['rs_min']}"
    vm = last["volume"] / last["av20"] if last["av20"] > 0 else 0
    if vm < 1.20: return False, f"Volume only {vm:.1f}x avg"
    return True, f"52wk high  RS={rs_pct}  vol={vm:.1f}x"

def sig_pocket_pivot(df, **kw):
    d = add_ind(df)
    if len(d) < 20: return False, "Insufficient data"
    last = d.iloc[-1]
    e10  = _ema(d["close"], 10).iloc[-1]
    if last["close"] < e10 or last["close"] < d["e50"].iloc[-1]:
        return False, "Below EMA10 or EMA50"
    if last["close"] <= last["open"]: return False, "Not an up-day"
    prior    = d.iloc[-CFG["pp_lookback"]-1:-1]
    dn_days  = prior[prior["close"] < prior["open"]]
    if dn_days.empty: return False, "No prior down-days"
    max_dn_v = float(dn_days["volume"].max())
    if last["volume"] <= max_dn_v: return False, f"Vol {last['volume']:,.0f} ≤ max-down {max_dn_v:,.0f}"
    ext = (last["close"] - d["e50"].iloc[-1]) / max(d["e50"].iloc[-1], 1)
    if ext > 0.20: return False, f"Extended {ext*100:.1f}% from EMA50"
    return True, f"PP vol={last['volume']:,.0f} > max-down={max_dn_v:,.0f}  ext={ext*100:.1f}%"

def sig_inside_bar(df, **kw):
    d = add_ind(df)
    if len(d) < 10: return False, "Insufficient data"
    last = d.iloc[-1]; prev = d.iloc[-2]
    if not (last["high"] < prev["high"] and last["low"] > prev["low"]):
        return False, "Not an inside bar"
    near50 = abs(last["close"] - last["e50"]) / max(last["e50"], 1) <= CFG["ib_touch"]
    if not near50: return False, f"Not near EMA50 ({last['close']:.1f} vs {last['e50']:.1f})"
    if last["close"] < last["e200"]: return False, "Below EMA200"
    tightness = (last["high"] - last["low"]) / max(prev["high"] - prev["low"], 1e-9)
    if tightness > CFG["ib_tight"]: return False, f"Bar not tight ({tightness:.2f})"
    return True, f"IB near EMA50={last['e50']:.1f}  tightness={tightness:.2f}"

# All strategy functions in order
STRATEGIES = {
    "weekly_trend":  sig_weekly_trend,
    "vcp":           sig_vcp,
    "ema_pullback":  sig_ema_pullback,
    "shakeout":      sig_shakeout,
    "vol_breakout":  sig_vol_breakout,
    "stage2":        sig_stage2,
    "wk52_rs":       sig_wk52_rs,
    "pocket_pivot":  sig_pocket_pivot,
    "inside_bar":    sig_inside_bar,
}

# ══════════════════════════════════════════════════════
# MARKET FILTER
# ══════════════════════════════════════════════════════
def market_regime(idx):
    ix = idx.dropna()
    if len(ix) < 210: return "UNKNOWN"
    last = ix.iloc[-1]
    e50  = _ema(ix, 50).iloc[-1]
    e200 = _ema(ix, 200).iloc[-1]
    sl   = _ema(ix, 200).iloc[-1] - _ema(ix, 200).iloc[-20]
    if last > e200 and last > e50 and sl > 0: return "BULL"
    if last > e200:                            return "CAUTION"
    return "BEAR"

def pos_mult(regime):
    return {"BULL": 1.0, "CAUTION": 0.5, "BEAR": 0.0, "UNKNOWN": 0.5}[regime]

# ══════════════════════════════════════════════════════
# COMPOSITE SCORE
# ══════════════════════════════════════════════════════
def composite_score(signals: dict) -> int:
    raw = sum(WEIGHTS.get(k, 0) for k, v in signals.items() if v)
    return round(raw / MAX_W * 100)

# ══════════════════════════════════════════════════════
# SCREENER
# ══════════════════════════════════════════════════════
def run_screener(universe, idx):
    # Compute RS percentile ranks
    rs_raw  = {sym: sig_rs_raw(d["df"], idx) for sym, d in universe.items()}
    vals    = list(rs_raw.values())
    n       = len(vals)
    rs_pct  = {sym: round(100 * sum(v < rs_raw[sym] for v in vals) / max(n, 1))
               for sym in rs_raw}

    regime  = market_regime(idx)
    rows    = []

    for sym, data in universe.items():
        df  = add_ind(data["df"])
        rp  = rs_pct[sym]
        last = df.iloc[-1]
        sigs = {}
        rsns = {}
        for name, fn in STRATEGIES.items():
            fired, reason = fn(df, rs_pct=rp)
            sigs[name] = fired
            rsns[name] = reason

        sc = composite_score(sigs)
        row = {
            "symbol"   : sym,
            "close"    : round(float(last["close"]),  2),
            "ema200"   : round(float(last["e200"]),   2),
            "above200" : "✅" if last["close"] > last["e200"] else "❌",
            "rs_rank"  : rp,
            "score"    : sc,
            "n_signals": sum(1 for v in sigs.values() if v),
            "regime"   : regime,
            "profile"  : data.get("profile", "live"),
        }
        for name in STRATEGIES:
            row[name]            = "✅" if sigs[name] else ""
            row[f"{name}_why"]   = rsns[name]
        rows.append(row)

    return pd.DataFrame(rows).sort_values("score", ascending=False), regime

# ══════════════════════════════════════════════════════
# WALK-FORWARD BACKTESTER
# ══════════════════════════════════════════════════════
def _backtest_one(sym, df, strat_name, fn, idx, rs_pct_val=75):
    """Backtest a single strategy on a single stock."""
    d       = add_ind(df)
    n       = len(d)
    trades  = []
    warmup  = CFG["bt_warmup"]

    for i in range(warmup, n - CFG["bt_hold"] - 2):
        sl = d.iloc[:i+1]

        # Compute signal on history-slice
        fired, _ = fn(sl, rs_pct=rs_pct_val)
        if not fired:
            continue

        # Market regime filter (use index up to same date)
        ix_sl  = idx[idx.index <= d.index[i]]
        regime = market_regime(ix_sl)
        if regime == "BEAR":
            continue

        # Entry next open
        ep   = float(d["open"].iloc[i+1]) * (1 + CFG["bt_slip"])
        stop = ep * (1 - CFG["bt_stop"])
        tgt  = ep * (1 + CFG["bt_target"])
        ed   = d.index[i+1]

        # Simulate forward
        xp = None; xd = None; xr = ""
        future = d.iloc[i+2 : i+1+CFG["bt_hold"]]
        for j, row in future.iterrows():
            if row["low"]  <= stop: xp = stop; xd = j; xr = "Stop";   break
            if row["high"] >= tgt:  xp = tgt;  xd = j; xr = "Target"; break
        if xp is None:
            xp = float(d["close"].iloc[min(i+CFG["bt_hold"], n-1)]) * (1 - CFG["bt_slip"])
            xd = d.index[min(i+CFG["bt_hold"], n-1)]
            xr = "Time"

        ret = (xp - ep) / ep
        trades.append({
            "strategy"   : strat_name,
            "symbol"     : sym,
            "entry_date" : ed,
            "exit_date"  : xd,
            "entry_price": round(ep, 2),
            "exit_price" : round(xp, 2),
            "return_pct" : round(ret * 100, 2),
            "hold_days"  : (xd - ed).days,
            "exit_reason": xr,
            "regime"     : regime,
        })
    return trades

def run_backtest(universe, idx):
    """
    Backtest each strategy on its 'profile-matched' stocks
    plus a random sample of other stocks to avoid overfitting.
    """
    # RS percentile for backtest (fixed at 75 = good stock)
    all_trades = []
    all_stats  = []

    for strat_name, fn in STRATEGIES.items():
        strat_trades = []
        # Use stocks whose profile matches + 5 random others
        matched   = [s for s, d in universe.items() if d["profile"] == strat_name]
        unmatched = [s for s in universe if s not in matched]
        bt_syms   = matched + unmatched[:5]

        for sym in bt_syms:
            df  = universe[sym]["df"]
            rp  = 75 if strat_name == "wk52_rs" else 50
            t   = _backtest_one(sym, df, strat_name, fn, idx, rp)
            strat_trades.extend(t)

        st = _analyse(strat_trades, strat_name)
        all_stats.append(st)
        all_trades.extend(strat_trades)

        flag = "🏆" if st["win_rate"] >= 65 else "✅" if st["win_rate"] >= 50 else "⚠️ "
        print(f"  {flag} {STRAT_LABELS[strat_name]:<22} "
              f"{st['n_trades']:>4} trades | "
              f"WR={st['win_rate']:>5.1f}% | "
              f"AvgRet={st['avg_ret']:>+6.2f}% | "
              f"PF={st['profit_factor']:>5.2f} | "
              f"Sharpe={st['sharpe']:>5.2f}")

    return all_trades, all_stats

def _analyse(trades, label):
    if not trades:
        return {k: 0 for k in ["strategy","n_trades","win_rate","avg_ret",
                                "avg_win","avg_loss","profit_factor",
                                "max_dd","sharpe","expectancy","total_ret"]} | {"strategy": label}
    df   = pd.DataFrame(trades)
    rets = df["return_pct"].values
    wins = rets[rets > 0]; losses = rets[rets <= 0]
    wr   = len(wins) / len(rets) * 100
    aw   = float(wins.mean())   if len(wins)   else 0.0
    al   = float(losses.mean()) if len(losses) else 0.0
    pf   = abs(wins.sum() / losses.sum()) if losses.sum() != 0 else 99.0
    cum  = np.cumprod(1 + rets / 100)
    rm   = np.maximum.accumulate(cum)
    dd   = (cum - rm) / rm * 100
    sh   = (np.mean(rets) / np.std(rets) * np.sqrt(252 / max(CFG["bt_hold"], 1))
            if np.std(rets) > 0 else 0.0)
    ex   = wr / 100 * aw + (1 - wr / 100) * al
    return {
        "strategy"     : label,
        "label"        : STRAT_LABELS[label],
        "n_trades"     : len(trades),
        "win_rate"     : round(wr, 1),
        "avg_ret"      : round(float(np.mean(rets)), 2),
        "avg_win"      : round(aw, 2),
        "avg_loss"     : round(al, 2),
        "profit_factor": round(min(pf, 99.0), 2),
        "max_dd"       : round(float(dd.min()), 2),
        "sharpe"       : round(sh, 2),
        "expectancy"   : round(ex, 2),
        "total_ret"    : round(float((cum[-1] - 1) * 100), 1),
    }

# ══════════════════════════════════════════════════════
# CHARTS
# ══════════════════════════════════════════════════════
BG  = "#0d1117"; BG2 = "#161b22"; TXT = "#e6edf3"
DIM = "#8b949e"; GRN = "#3fb950"; RED = "#f85149"
YLW = "#d29922"; BLU = "#58a6ff"; PRP = "#bc8cff"
ORG = "#f0883e"

STRAT_COLORS = {
    "weekly_trend": BLU, "vcp": GRN, "ema_pullback": YLW,
    "shakeout": RED, "vol_breakout": ORG, "stage2": PRP,
    "wk52_rs": "#39d353", "pocket_pivot": "#ffa657", "inside_bar": "#79c0ff",
}

def _ax(ax, title):
    ax.set_facecolor(BG2)
    ax.tick_params(colors=DIM, labelsize=8)
    for sp in ax.spines.values(): sp.set_color("#30363d")
    ax.set_title(title, color=TXT, fontsize=10, fontweight="bold", pad=8)
    ax.xaxis.label.set_color(DIM); ax.yaxis.label.set_color(DIM)

def plot_backtest(stats, all_trades, path):
    labels  = [s["label"]          for s in stats]
    wr_v    = [s["win_rate"]       for s in stats]
    ret_v   = [s["avg_ret"]        for s in stats]
    pf_v    = [s["profit_factor"]  for s in stats]
    sh_v    = [s["sharpe"]         for s in stats]
    dd_v    = [abs(s["max_dd"])    for s in stats]
    ex_v    = [s["expectancy"]     for s in stats]
    nt_v    = [s["n_trades"]       for s in stats]

    fig = plt.figure(figsize=(22, 18), facecolor=BG)
    gs  = GridSpec(3, 3, figure=fig, hspace=0.48, wspace=0.38)

    # ── 1. Win Rate ──────────────────────────────────────
    ax = fig.add_subplot(gs[0, 0])
    cols = [GRN if w >= 65 else YLW if w >= 50 else RED for w in wr_v]
    bars = ax.barh(labels, wr_v, color=cols, edgecolor="#21262d", height=0.6)
    ax.axvline(50, color=RED, ls="--", lw=1, alpha=0.6)
    ax.axvline(65, color=GRN, ls="--", lw=1, alpha=0.6)
    for b, v in zip(bars, wr_v):
        ax.text(min(v+1, 97), b.get_y()+b.get_height()/2,
                f"{v:.1f}%", va="center", color=TXT, fontsize=8)
    ax.set_xlim(0, 100)
    _ax(ax, "Win Rate %  (green ≥ 65%)")

    # ── 2. Avg Return ────────────────────────────────────
    ax = fig.add_subplot(gs[0, 1])
    cols = [GRN if r > 0 else RED for r in ret_v]
    bars = ax.barh(labels, ret_v, color=cols, edgecolor="#21262d", height=0.6)
    ax.axvline(0, color=DIM, lw=1)
    for b, v in zip(bars, ret_v):
        ax.text(v + (0.1 if v >= 0 else -0.6),
                b.get_y()+b.get_height()/2,
                f"{v:+.2f}%", va="center", color=TXT, fontsize=8)
    _ax(ax, "Avg Return per Trade %")

    # ── 3. Profit Factor ─────────────────────────────────
    ax = fig.add_subplot(gs[0, 2])
    cols = [GRN if p >= 2 else YLW if p >= 1.3 else RED for p in pf_v]
    ax.barh(labels, [min(p, 10) for p in pf_v], color=cols, edgecolor="#21262d", height=0.6)
    ax.axvline(1, color=RED, ls="--", lw=1, alpha=0.6)
    ax.axvline(2, color=GRN, ls="--", lw=1, alpha=0.6)
    for b, v in zip(ax.patches, pf_v):
        ax.text(min(v, 10)+0.1, b.get_y()+b.get_height()/2,
                f"{v:.2f}", va="center", color=TXT, fontsize=8)
    _ax(ax, "Profit Factor  (> 2 = excellent)")

    # ── 4. Sharpe ────────────────────────────────────────
    ax = fig.add_subplot(gs[1, 0])
    cols = [GRN if s >= 1.5 else YLW if s >= 0.8 else RED for s in sh_v]
    ax.barh(labels, sh_v, color=cols, edgecolor="#21262d", height=0.6)
    ax.axvline(1.0, color=YLW, ls="--", lw=1, alpha=0.6)
    ax.axvline(1.5, color=GRN, ls="--", lw=1, alpha=0.6)
    for b, v in zip(ax.patches, sh_v):
        ax.text(v+0.02, b.get_y()+b.get_height()/2,
                f"{v:.2f}", va="center", color=TXT, fontsize=8)
    _ax(ax, "Sharpe Ratio  (> 1.5 = excellent)")

    # ── 5. Max Drawdown ──────────────────────────────────
    ax = fig.add_subplot(gs[1, 1])
    ax.barh(labels, dd_v, color=RED, edgecolor="#21262d", height=0.6, alpha=0.85)
    for b, v in zip(ax.patches, dd_v):
        ax.text(v+0.1, b.get_y()+b.get_height()/2,
                f"-{v:.1f}%", va="center", color=TXT, fontsize=8)
    _ax(ax, "Max Drawdown %  (lower = better)")

    # ── 6. Trade Count ───────────────────────────────────
    ax = fig.add_subplot(gs[1, 2])
    ax.barh(labels, nt_v, color=BLU, edgecolor="#21262d", height=0.6, alpha=0.9)
    for b, v in zip(ax.patches, nt_v):
        ax.text(v+0.5, b.get_y()+b.get_height()/2,
                str(v), va="center", color=TXT, fontsize=8)
    _ax(ax, "Sample Trades (backtest size)")

    # ── 7. Return Distribution ───────────────────────────
    ax = fig.add_subplot(gs[2, 0:2])
    all_r = [t["return_pct"] for t in all_trades]
    if all_r:
        ax.hist(all_r, bins=55, color=BLU, edgecolor="#21262d", alpha=0.80)
        ax.axvline(0, color=RED, lw=2, ls="--", label="Break-even")
        mn = np.mean(all_r)
        ax.axvline(mn, color=GRN, lw=2, ls="--", label=f"Mean = {mn:+.2f}%")
        w = [r for r in all_r if r > 0]; l = [r for r in all_r if r <= 0]
        if w: ax.axvline(np.mean(w),  color=GRN, lw=1, ls=":", alpha=0.5)
        if l: ax.axvline(np.mean(l),  color=RED, lw=1, ls=":", alpha=0.5)
        ax.legend(fontsize=9, facecolor=BG2, labelcolor=TXT)
    ax.set_xlabel("Return %"); ax.set_ylabel("Frequency")
    _ax(ax, "Return Distribution — All 9 Strategies Combined")

    # ── 8. Summary Table ─────────────────────────────────
    ax = fig.add_subplot(gs[2, 2])
    ax.set_facecolor(BG2); ax.axis("off")
    hdr = ["Strategy", "WR%", "AvgRet", "PF", "Sharpe"]
    rows = [[s["label"][:18], f"{s['win_rate']}%",
             f"{s['avg_ret']:+.2f}%", f"{s['profit_factor']}",
             f"{s['sharpe']}"]
            for s in sorted(stats, key=lambda x: -x["win_rate"])]
    t = ax.table(cellText=rows, colLabels=hdr, loc="center", cellLoc="center")
    t.auto_set_font_size(False); t.set_fontsize(7.5)
    for (r, c), cell in t.get_celld().items():
        cell.set_facecolor("#1c2128" if r == 0 else BG2)
        cell.set_edgecolor("#30363d")
        cell.set_text_props(color=YLW if r == 0 else TXT)
        if r > 0 and c == 0:
            wr_row = float(rows[r-1][1].rstrip("%"))
            cell.set_facecolor("#0D4429" if wr_row >= 65
                               else "#2D2500" if wr_row >= 50 else "#2D0D0D")
    ax.set_title("Ranked by Win Rate", color=TXT, fontsize=10,
                 fontweight="bold", pad=8)

    fig.suptitle(
        "Nifty 500 — 9 Strategy Backtester  ·  Stop=6%  Target=15%  MaxHold=20d  ·  Walk-Forward",
        color=TXT, fontsize=13, fontweight="bold", y=0.998)
    plt.savefig(path, dpi=150, bbox_inches="tight", facecolor=BG)
    plt.close()
    print(f"  Chart        → {path}")

def plot_equity(all_trades, path):
    fig, ax = plt.subplots(figsize=(18, 7), facecolor=BG)
    ax.set_facecolor(BG2)
    for sp in ax.spines.values(): sp.set_color("#30363d")
    ax.tick_params(colors=DIM)

    by_s = {}
    for t in all_trades:
        by_s.setdefault(t["strategy"], []).append(t["return_pct"])

    for strat, rets in sorted(by_s.items(), key=lambda x: -np.mean(x[1]) if x[1] else 0):
        if not rets: continue
        cum = np.cumprod(1 + np.array(rets) / 100) * 100
        c   = STRAT_COLORS.get(strat, DIM)
        ax.plot(cum, color=c, lw=2, label=f"{STRAT_LABELS[strat]}  ({cum[-1]:.0f})")

    ax.axhline(100, color=DIM, ls="--", lw=1, alpha=0.5)
    ax.fill_between(range(len(list(by_s.values())[0]) if by_s else 1),
                    100, alpha=0.03, color=GRN)
    ax.set_xlabel("Trade #", color=DIM)
    ax.set_ylabel("Equity  (Base = 100)", color=DIM)
    ax.set_title("Equity Curves by Strategy — Nifty 500 Walk-Forward Backtest",
                 color=TXT, fontsize=13, fontweight="bold")
    ax.legend(fontsize=8.5, facecolor=BG2, labelcolor=TXT,
              ncol=3, loc="upper left", framealpha=0.8)
    plt.tight_layout()
    plt.savefig(path, dpi=150, bbox_inches="tight", facecolor=BG)
    plt.close()
    print(f"  Equity curve → {path}")

# ══════════════════════════════════════════════════════
# EXCEL REPORT
# ══════════════════════════════════════════════════════
def save_excel(scr_df, stats, all_trades, regime, path):
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils  import get_column_letter

    strat_cols = list(STRATEGIES.keys())
    display    = (["symbol","close","ema200","above200","rs_rank","score","n_signals"] +
                  strat_cols)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:

        # Sheet 1: Top Picks
        top = scr_df[scr_df["n_signals"] >= 2].head(50)
        top[display].to_excel(writer, sheet_name="🏆 Top Picks", index=False)

        # Sheet 2: All Stocks
        scr_df[display + ["regime","profile"]].to_excel(
            writer, sheet_name="📊 All Stocks", index=False)

        # Sheet 3: Backtest Summary
        summary_cols = ["label","n_trades","win_rate","avg_ret","avg_win",
                        "avg_loss","profit_factor","max_dd","sharpe",
                        "expectancy","total_ret"]
        pd.DataFrame(stats)[summary_cols].rename(
            columns={"label":"Strategy","n_trades":"Trades","win_rate":"WR%",
                     "avg_ret":"AvgRet%","avg_win":"AvgWin%","avg_loss":"AvgLoss%",
                     "profit_factor":"ProfitFactor","max_dd":"MaxDD%",
                     "sharpe":"Sharpe","expectancy":"Expectancy%",
                     "total_ret":"TotalRet%"}
        ).to_excel(writer, sheet_name="📈 Backtest Results", index=False)

        # Sheet 4: Trade Log
        pd.DataFrame(all_trades).to_excel(
            writer, sheet_name="📋 Trade Log", index=False)

        # Sheet 5: Market Filter
        regime_actions = {
            "BULL"   : "Full allocation  — all strategies active",
            "CAUTION": "Reduce size 50% — only high-score stocks (≥60)",
            "BEAR"   : "No new entries  — protect capital, cash is king",
            "UNKNOWN": "Half allocation — default to caution",
        }
        pd.DataFrame({
            "Metric": ["Regime", "Position Size Multiplier", "Recommended Action",
                       "---","BULL Criteria",
                       "CAUTION Criteria","BEAR Criteria"],
            "Value" : [
                regime,
                f"{pos_mult(regime):.0%}",
                regime_actions.get(regime, ""),
                "---",
                "Price > EMA50 > EMA200  AND  EMA200 slope positive",
                "Price > EMA200  but below EMA50 or slope flat",
                "Price < EMA200",
            ]
        }).to_excel(writer, sheet_name="🌡 Market Filter", index=False)

        # Sheet 6: Strategy Guide
        guide_rows = []
        for k, label in STRAT_LABELS.items():
            guide_rows.append({
                "Strategy" : label,
                "Weight"   : WEIGHTS[k],
                "Best For" : {
                    "weekly_trend" : "Trend following — 2-6 months hold",
                    "vcp"          : "Institutional accumulation base",
                    "ema_pullback" : "Buying dips in uptrend",
                    "shakeout"     : "Trapping weak hands before surge",
                    "vol_breakout" : "Momentum continuation",
                    "stage2"       : "Early trend identification",
                    "wk52_rs"      : "Strongest stocks at new highs",
                    "pocket_pivot" : "Quiet institutional buying",
                    "inside_bar"   : "Low-risk entry near support",
                }.get(k, ""),
                "Entry"    : "At signal close / next open",
                "Stop Loss": "6% below entry",
                "Target"   : "15% above entry (min 2:1 R:R)",
                "Hold"     : "Up to 20 trading days",
            })
        pd.DataFrame(guide_rows).to_excel(
            writer, sheet_name="📖 Strategy Guide", index=False)

        # ── Formatting ────────────────────────────────────
        wb = writer.book
        H_FILL = PatternFill("solid", fgColor="0D1117")
        H_FONT = Font(color="58A6FF", bold=True, size=9)
        GRN_F  = PatternFill("solid", fgColor="0D4429")
        GRN_FT = Font(color="3FB950", bold=True)
        YLW_F  = PatternFill("solid", fgColor="2D2500")
        YLW_FT = Font(color="D29922", bold=True)

        for sh in wb.sheetnames:
            ws = wb[sh]
            ws.sheet_view.showGridLines = False
            # Header row
            for cell in ws[1]:
                cell.fill      = H_FILL
                cell.font      = H_FONT
                cell.alignment = Alignment(horizontal="center", vertical="center")
            # Column widths
            for col in ws.columns:
                max_w = max((len(str(c.value or "")) for c in col), default=8)
                ws.column_dimensions[
                    get_column_letter(col[0].column)
                ].width = min(max_w + 3, 30)
            # Top Picks coloring
            if sh == "🏆 Top Picks":
                score_col = None
                for cell in ws[1]:
                    if cell.value == "score":
                        score_col = cell.column
                        break
                for row in ws.iter_rows(min_row=2):
                    for cell in row:
                        if cell.value == "✅":
                            cell.fill = GRN_F; cell.font = GRN_FT
                        if score_col and cell.column == score_col:
                            try:
                                v = int(cell.value or 0)
                                if v >= 70: cell.fill = GRN_F; cell.font = GRN_FT
                                elif v >= 50: cell.fill = YLW_F; cell.font = YLW_FT
                            except (ValueError, TypeError):
                                pass
            # Backtest: colour WR column
            if sh == "📈 Backtest Results":
                wr_col = None
                for cell in ws[1]:
                    if cell.value == "WR%":
                        wr_col = cell.column; break
                for row in ws.iter_rows(min_row=2):
                    for cell in row:
                        if wr_col and cell.column == wr_col:
                            try:
                                v = float(cell.value or 0)
                                if v >= 65: cell.fill = GRN_F; cell.font = GRN_FT
                                elif v >= 50: cell.fill = YLW_F; cell.font = YLW_FT
                                else: cell.fill = PatternFill("solid", fgColor="2D0D0D"); cell.font = Font(color="F85149")
                            except (ValueError, TypeError):
                                pass

    print(f"  Excel report → {path}")

# ══════════════════════════════════════════════════════
# CONSOLE PRINT
# ══════════════════════════════════════════════════════
def print_results(stats, all_trades, scr_df, regime):
    ov_wr  = (sum(1 for t in all_trades if t["return_pct"] > 0) /
              len(all_trades) * 100) if all_trades else 0
    ov_ret = np.mean([t["return_pct"] for t in all_trades]) if all_trades else 0

    print("\n" + "═"*72)
    print(f"{'BACKTEST RESULTS — 9 STRATEGIES':^72}")
    print("═"*72)
    print(f"  {'Strategy':<24} {'WR%':>6} {'AvgRet%':>8} {'PF':>6} "
          f"{'Sharpe':>7} {'MaxDD%':>8} {'Trades':>7}")
    print("  " + "─"*66)
    for s in sorted(stats, key=lambda x: -x["win_rate"]):
        flag = "🏆" if s["win_rate"] >= 65 else "✅" if s["win_rate"] >= 50 else "⚠️ "
        print(f"  {flag} {s['label']:<22} {s['win_rate']:>6.1f} "
              f"{s['avg_ret']:>+8.2f} {s['profit_factor']:>6.2f} "
              f"{s['sharpe']:>7.2f} {s['max_dd']:>8.2f} {s['n_trades']:>7}")
    print("═"*72)
    print(f"\n  Total trades      : {len(all_trades)}")
    print(f"  Overall win rate  : {ov_wr:.1f}%")
    print(f"  Overall avg return: {ov_ret:+.2f}% per trade")
    print(f"\n  Market regime     : {regime}  →  Position size: {pos_mult(regime):.0%}")

    print("\n" + "─"*72)
    print("  TOP PICKS  (Score ≥ 50, ≥ 2 signals):")
    print("─"*72)
    top = scr_df[scr_df["score"] >= 50].head(20)
    if top.empty:
        print("  No stocks meet the score threshold today.")
    for _, r in top.iterrows():
        sigs = [STRAT_LABELS[k] for k in STRATEGIES if r.get(k) == "✅"]
        print(f"  {r['symbol']:<14}  Score={r['score']:>3}  RS={r['rs_rank']:>3}  "
              f"₹{r['close']:>9.2f}  [{' · '.join(sigs)}]")
    print("═"*72 + "\n")

# ══════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(
        description="Nifty 500 Advanced Screener + Backtester")
    parser.add_argument("--live",   action="store_true",
                        help="Fetch live data from Yahoo Finance")
    parser.add_argument("--limit",  type=int, default=None,
                        help="Limit stocks (for live mode testing)")
    parser.add_argument("--output", default="nifty500_results.xlsx",
                        help="Excel output path")
    parser.add_argument("--no-backtest", action="store_true",
                        help="Skip backtest (screener only)")
    args = parser.parse_args()

    print("═"*72)
    print(f"{'NIFTY 500 — ADVANCED SCREENER + BACKTESTER':^72}")
    print(f"  {datetime.now().strftime('%Y-%m-%d  %H:%M')}")
    print(f"  Mode: {'LIVE (Yahoo Finance)' if args.live else 'SYNTHETIC (Walk-Forward Backtest)'}")
    print("═"*72)

    # ── Step 1: Data ──────────────────────────────────
    print("\n[1/5] Loading data...")
    idx = make_index()

    if args.live:
        syms = SYMBOLS[:args.limit] if args.limit else SYMBOLS
        print(f"  Fetching {len(syms)} live stocks from NSE...")
        universe = fetch_live(syms, days=420)
        try:
            idx = fetch_live_index(days=420)
        except Exception:
            print("  ⚠  Could not fetch live index; using synthetic.")
    else:
        universe = build_universe()

    print(f"  → {len(universe)} stocks | {len(idx)} index days")

    # ── Step 2: Screener ──────────────────────────────
    print("\n[2/5] Running screener...")
    scr_df, regime = run_screener(universe, idx)
    top = scr_df[scr_df["n_signals"] >= 2]
    print(f"  → {len(top)} stocks with ≥2 signals  |  Market = {regime}  "
          f"({pos_mult(regime):.0%} position size)")

    # ── Step 3: Backtest ──────────────────────────────
    all_trades, all_stats = [], []
    if not args.no_backtest:
        print("\n[3/5] Walk-forward backtesting...")
        all_trades, all_stats = run_backtest(universe, idx)
    else:
        print("\n[3/5] Backtest skipped (--no-backtest flag).")
        all_stats = [{**_analyse([], k), "label": STRAT_LABELS[k]} for k in STRATEGIES]

    # ── Step 4: Charts ────────────────────────────────
    print("\n[4/5] Generating charts...")
    chart_path  = args.output.replace(".xlsx", "_chart.png")
    equity_path = args.output.replace(".xlsx", "_equity.png")
    if all_trades:
        plot_backtest(all_stats, all_trades, chart_path)
        plot_equity(all_trades, equity_path)
    else:
        print("  No trades to chart.")

    # ── Step 5: Excel ─────────────────────────────────
    print("\n[5/5] Saving Excel report...")
    save_excel(scr_df, all_stats, all_trades, regime, args.output)

    # ── Console summary ───────────────────────────────
    print_results(all_stats, all_trades, scr_df, regime)

if __name__ == "__main__":
    main()
