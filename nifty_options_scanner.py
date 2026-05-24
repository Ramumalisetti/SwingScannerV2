"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   NIFTY INTRADAY OPTIONS SCANNER — ATM BULL SPREAD WITH 200 PT WIDTH       ║
║                                                                              ║
║   STRATEGY (Your Exact Rules):                                               ║
║   1. EMA9 crosses above MA9 (Team9 Cross)  → Bullish momentum trigger       ║
║   2. RSI(14) crosses above 50              → Momentum confirmation           ║
║   3. BOTH confirmed → Fire ATM Bull Call Spread (200pt width)                ║
║      - BUY  ATM CE  (e.g. 24000 CE)                                          ║
║      - SELL OTM CE  (ATM + 200, e.g. 24200 CE)                              ║
║                                                                              ║
║   DATA: Yahoo Finance NIFTY 5-min intraday + historical daily               ║
║   AI:   OpenRouter free LLM (DeepSeek-R1) for signal validation             ║
║                                                                              ║
║   USAGE:                                                                     ║
║     pip install yfinance pandas numpy requests flask                         ║
║     python nifty_options_scanner.py --demo                                   ║
║     python nifty_options_scanner.py --live                                   ║
║     python nifty_options_scanner.py --serve                                  ║
║     set OPENROUTER_API_KEY=your_key   (free at openrouter.ai)               ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import argparse
import json
import math
import os
import random
import time
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    YF_AVAILABLE = False
    print("⚠  yfinance not installed. Run: pip install yfinance")

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

# ══════════════════════════════════════════════════════════════════════
#  OPENROUTER CONFIG (Free AI)
# ══════════════════════════════════════════════════════════════════════
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL   = os.environ.get("OPENROUTER_MODEL", "deepseek/deepseek-r1:free")
OPENROUTER_URL     = "https://openrouter.ai/api/v1/chat/completions"

def call_ai(prompt: str, max_tokens=800) -> str:
    if not OPENROUTER_API_KEY or not REQUESTS_AVAILABLE:
        return None
    try:
        resp = requests.post(OPENROUTER_URL, timeout=60, headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/nifty-options-scanner",
            "X-Title": "Nifty Options Scanner",
        }, json={
            "model": OPENROUTER_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.2,
        })
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
        if "</think>" in text:
            text = text[text.rfind("</think>") + 8:].strip()
        return text
    except Exception as e:
        print(f"  ⚠ AI error: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════
#  NIFTY SYMBOLS & OPTION PARAMETERS
# ══════════════════════════════════════════════════════════════════════
NIFTY_SYMBOL    = "^NSEI"
NIFTY_YF        = "^NSEI"
BANKNIFTY_YF    = "^NSEBANK"
SPREAD_WIDTH    = 200        # ATM CE + ATM+200 CE (your preference)
STRIKE_INTERVAL = 50         # NIFTY strikes every 50 points

# Index scan targets — Nifty + BankNifty + FinNifty
INDICES = [
    {"name": "NIFTY 50",    "yf": "^NSEI",    "spread": 200, "interval": 50,  "lot": 75},
    {"name": "BANK NIFTY",  "yf": "^NSEBANK", "spread": 200, "interval": 100, "lot": 30},
    {"name": "FIN NIFTY",   "yf": "NIFTY_FIN_SERVICE.NS", "spread": 200, "interval": 50, "lot": 65},
]


# ══════════════════════════════════════════════════════════════════════
#  TECHNICAL INDICATORS
# ══════════════════════════════════════════════════════════════════════
def ema(series: np.ndarray, period: int) -> np.ndarray:
    """Exponential Moving Average."""
    result = np.full_like(series, np.nan, dtype=float)
    if len(series) < period:
        return result
    k = 2.0 / (period + 1)
    result[period - 1] = series[:period].mean()
    for i in range(period, len(series)):
        result[i] = series[i] * k + result[i - 1] * (1 - k)
    return result


def sma(series: np.ndarray, period: int) -> np.ndarray:
    """Simple Moving Average."""
    result = np.full_like(series, np.nan, dtype=float)
    for i in range(period - 1, len(series)):
        result[i] = series[i - period + 1: i + 1].mean()
    return result


def rsi(series: np.ndarray, period: int = 14) -> np.ndarray:
    """RSI — Wilder smoothing."""
    result = np.full_like(series, np.nan, dtype=float)
    if len(series) < period + 1:
        return result
    deltas = np.diff(series)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    avg_gain = gains[:period].mean()
    avg_loss = losses[:period].mean()
    for i in range(period, len(series)):
        idx = i - period
        avg_gain = (avg_gain * (period - 1) + gains[idx]) / period
        avg_loss = (avg_loss * (period - 1) + losses[idx]) / period
        if avg_loss == 0:
            result[i] = 100.0
        else:
            rs = avg_gain / avg_loss
            result[i] = 100.0 - (100.0 / (1 + rs))
    return result


def macd(series: np.ndarray, fast=12, slow=26, signal=9):
    """MACD line, signal line, histogram."""
    ema_fast = ema(series, fast)
    ema_slow = ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period=14) -> np.ndarray:
    """Average True Range."""
    n = len(closes)
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i],
                    abs(highs[i] - closes[i - 1]),
                    abs(lows[i] - closes[i - 1]))
    result = np.full(n, np.nan)
    if n >= period:
        result[period - 1] = tr[1:period].mean()
        for i in range(period, n):
            result[i] = (result[i - 1] * (period - 1) + tr[i]) / period
    return result


# ══════════════════════════════════════════════════════════════════════
#  BLACK-SCHOLES FOR OPTION PREMIUM ESTIMATION
# ══════════════════════════════════════════════════════════════════════
def black_scholes_call(S, K, T, r=0.065, sigma=0.15):
    """Black-Scholes call option price. T in years."""
    if T <= 0 or sigma <= 0:
        return max(S - K, 0.0)
    from math import log, sqrt, exp
    try:
        from scipy.stats import norm
        d1 = (log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * sqrt(T))
        d2 = d1 - sigma * sqrt(T)
        return S * norm.cdf(d1) - K * exp(-r * T) * norm.cdf(d2)
    except ImportError:
        # Rough approximation without scipy
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
        d2 = d1 - sigma * math.sqrt(T)
        # Approximate normal CDF
        def ncdf(x):
            return 0.5 * (1 + math.erf(x / math.sqrt(2)))
        return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d2)


def estimate_spread_premiums(spot: float, atm_strike: float, width: int = 200,
                              days_to_expiry: int = 3, iv: float = 0.14):
    """Estimate ATM Bull Call Spread premiums."""
    T = days_to_expiry / 365.0
    buy_strike  = atm_strike
    sell_strike = atm_strike + width

    buy_premium  = black_scholes_call(spot, buy_strike,  T, sigma=iv)
    sell_premium = black_scholes_call(spot, sell_strike, T, sigma=iv)

    net_debit   = buy_premium - sell_premium
    max_profit  = width - net_debit
    max_loss    = net_debit
    breakeven   = buy_strike + net_debit
    reward_risk = max_profit / net_debit if net_debit > 0 else 0

    return {
        "buy_strike":   int(buy_strike),
        "sell_strike":  int(sell_strike),
        "buy_premium":  round(buy_premium, 1),
        "sell_premium": round(sell_premium, 1),
        "net_debit":    round(net_debit, 1),
        "max_profit":   round(max_profit, 1),
        "max_loss":     round(max_loss, 1),
        "breakeven":    round(breakeven, 1),
        "reward_risk":  round(reward_risk, 2),
        "roi_pct":      round(max_profit / net_debit * 100, 1) if net_debit > 0 else 0,
    }


def get_atm_strike(spot: float, interval: int = 50) -> int:
    """Round spot to nearest strike."""
    return int(round(spot / interval) * interval)


# ══════════════════════════════════════════════════════════════════════
#  DATA FETCHER
# ══════════════════════════════════════════════════════════════════════
def fetch_daily(symbol: str, days: int = 60) -> pd.DataFrame:
    """Fetch daily OHLCV from Yahoo Finance."""
    if not YF_AVAILABLE:
        raise ImportError("yfinance not installed")
    ticker = yf.Ticker(symbol)
    df = ticker.history(period=f"{days}d", interval="1d", auto_adjust=True)
    if df.empty or len(df) < 20:
        raise ValueError(f"Insufficient daily data for {symbol}")
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df.columns = ["open", "high", "low", "close", "volume"]
    df = df.dropna().reset_index(drop=True)
    return df


def fetch_intraday(symbol: str, interval: str = "5m") -> pd.DataFrame:
    """Fetch intraday 5-min data (last 5 days) from Yahoo Finance."""
    if not YF_AVAILABLE:
        raise ImportError("yfinance not installed")
    ticker = yf.Ticker(symbol)
    df = ticker.history(period="5d", interval=interval, auto_adjust=True)
    if df.empty or len(df) < 15:
        raise ValueError(f"Insufficient intraday data for {symbol}")
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df.columns = ["open", "high", "low", "close", "volume"]
    df = df.dropna().reset_index(drop=True)
    return df


def generate_demo_data(name: str = "NIFTY", base: float = 24000.0, n: int = 100, intraday: bool = False):
    """Generate realistic synthetic intraday/daily data."""
    rng = np.random.default_rng(abs(hash(name)) % 9999)
    prices = [base]
    vol_base = base * (0.001 if intraday else 0.008)
    for _ in range(n - 1):
        chg = rng.normal(0.0002, vol_base / base)
        prices.append(prices[-1] * (1 + chg))
    rows = []
    for c in prices:
        spread = c * rng.uniform(0.002 if intraday else 0.005, 0.01)
        high = c + spread * rng.uniform(0.3, 1.0)
        low  = c - spread * rng.uniform(0.3, 1.0)
        opn  = float(rng.uniform(low, high))
        vol  = int(rng.uniform(50_000, 500_000))
        rows.append({"open": opn, "high": high, "low": low, "close": c, "volume": vol})
    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════
#  TEAM9 CROSS ENGINE  (Your Core Strategy)
# ══════════════════════════════════════════════════════════════════════
def compute_team9_signals(df: pd.DataFrame, index_name: str) -> dict:
    """
    YOUR EXACT RULES:
    ─────────────────
    BULLISH SIGNAL:
      1. EMA9 crosses ABOVE MA9  (Team9 Cross ↑)
      2. RSI(14) crosses ABOVE 50 (Bullish momentum)
      → Fire: ATM Bull Call Spread (BUY ATM CE + SELL ATM+200 CE)

    BEARISH SIGNAL (inverse):
      1. EMA9 crosses BELOW MA9
      2. RSI(14) crosses BELOW 50
      → Fire: ATM Bear Put Spread (BUY ATM PE + SELL ATM-200 PE)
    """
    if df is None or len(df) < 20:
        return None

    closes = df["close"].values.astype(float)
    highs  = df["high"].values.astype(float)
    lows   = df["low"].values.astype(float)
    vols   = df["volume"].values.astype(float)
    n = len(closes)

    # ── Core Indicators ──
    ema9_arr  = ema(closes, 9)
    ma9_arr   = sma(closes, 9)
    ema21_arr = ema(closes, 21)
    ma50_arr  = sma(closes, 50) if n >= 50 else sma(closes, min(n // 2, 20))
    rsi14     = rsi(closes, 14)
    macd_line, signal_line, macd_hist = macd(closes)
    atr14     = atr(highs, lows, closes, 14)

    # ── Latest values ──
    last_ema9   = ema9_arr[-1]
    last_ma9    = ma9_arr[-1]
    prev_ema9   = ema9_arr[-2] if n > 2 else last_ema9
    prev_ma9    = ma9_arr[-2]  if n > 2 else last_ma9
    last_rsi    = rsi14[-1]
    prev_rsi    = rsi14[-2]    if n > 2 else last_rsi
    last_macd   = macd_line[-1] if not np.isnan(macd_line[-1]) else 0
    last_signal = signal_line[-1] if not np.isnan(signal_line[-1]) else 0
    last_atr    = atr14[-1] if not np.isnan(atr14[-1]) else closes[-1] * 0.01
    last_close  = closes[-1]

    # ── Team9 Cross Detection ──
    # EMA9 crossed above MA9 (current bar: EMA9 > MA9, prev bar: EMA9 <= MA9)
    team9_bull_cross = (prev_ema9 <= prev_ma9) and (last_ema9 > last_ma9)
    team9_bear_cross = (prev_ema9 >= prev_ma9) and (last_ema9 < last_ma9)

    # Current state (EMA9 already above MA9, bullish zone)
    team9_bull_zone  = last_ema9 > last_ma9
    team9_bear_zone  = last_ema9 < last_ma9

    # ── RSI Cross Detection ──
    rsi_bull_cross  = (prev_rsi <= 50) and (last_rsi > 50)  # Fresh cross above 50
    rsi_bear_cross  = (prev_rsi >= 50) and (last_rsi < 50)  # Fresh cross below 50

    rsi_bull_zone   = last_rsi > 50
    rsi_bear_zone   = last_rsi < 50

    # ── MACD Confirmation ──
    macd_bull = last_macd > last_signal
    macd_bear = last_macd < last_signal

    # ── Volume confirmation ──
    avg_vol  = vols[-20:].mean() if n >= 20 else vols.mean()
    vol_ratio = vols[-1] / avg_vol if avg_vol > 0 else 1.0

    # ══ SIGNAL LOGIC ══
    signal_type  = "NEUTRAL"
    signal_score = 0
    triggers     = []
    alert_level  = "WATCH"

    # ── BULLISH SPREAD SIGNAL ──
    if team9_bull_cross and rsi_bull_cross:
        signal_type  = "BULL_SPREAD"
        signal_score = 100
        alert_level  = "FIRE NOW 🚀"
        triggers.append("✅ EMA9 crossed ABOVE MA9 (Team9 Bull Cross)")
        triggers.append("✅ RSI(14) crossed ABOVE 50 (Bullish momentum confirmed)")
        triggers.append("→ TRADE: BUY ATM CE + SELL ATM+200 CE")

    elif team9_bull_cross and rsi_bull_zone:
        signal_type  = "BULL_SPREAD"
        signal_score = 85
        alert_level  = "STRONG BUY 📈"
        triggers.append("✅ EMA9 crossed ABOVE MA9 (Team9 Bull Cross)")
        triggers.append("⚡ RSI already above 50 (bullish zone)")
        triggers.append("→ TRADE: BUY ATM CE + SELL ATM+200 CE")

    elif team9_bull_zone and rsi_bull_cross:
        signal_type  = "BULL_SPREAD"
        signal_score = 80
        alert_level  = "BUY SIGNAL 📈"
        triggers.append("⚡ EMA9 above MA9 (bullish zone)")
        triggers.append("✅ RSI(14) crossed ABOVE 50 (fresh momentum)")
        triggers.append("→ TRADE: BUY ATM CE + SELL ATM+200 CE")

    # ── BEARISH SPREAD SIGNAL ──
    elif team9_bear_cross and rsi_bear_cross:
        signal_type  = "BEAR_SPREAD"
        signal_score = -100
        alert_level  = "FIRE NOW 🔻"
        triggers.append("✅ EMA9 crossed BELOW MA9 (Team9 Bear Cross)")
        triggers.append("✅ RSI(14) crossed BELOW 50 (Bearish momentum confirmed)")
        triggers.append("→ TRADE: BUY ATM PE + SELL ATM-200 PE")

    elif team9_bear_cross and rsi_bear_zone:
        signal_type  = "BEAR_SPREAD"
        signal_score = -85
        alert_level  = "STRONG SELL 📉"
        triggers.append("✅ EMA9 crossed BELOW MA9 (Team9 Bear Cross)")
        triggers.append("⚡ RSI already below 50 (bearish zone)")
        triggers.append("→ TRADE: BUY ATM PE + SELL ATM-200 PE")

    # ── WATCH states ──
    else:
        if team9_bull_zone and rsi_bull_zone:
            signal_score = 50
            alert_level  = "BULLISH ZONE"
            triggers.append("👀 EMA9 > MA9 (watching for RSI cross)")
            triggers.append(f"👀 RSI = {last_rsi:.1f} (needs to stay > 50)")
        elif team9_bear_zone and rsi_bear_zone:
            signal_score = -50
            alert_level  = "BEARISH ZONE"
            triggers.append("👀 EMA9 < MA9 (watching for RSI cross)")
            triggers.append(f"👀 RSI = {last_rsi:.1f} (needs to drop below 50)")
        else:
            signal_score = 0
            alert_level  = "MIXED / WAIT"
            triggers.append("⏳ No clear Team9 cross yet")

    # Add MACD context
    if macd_bull and signal_score > 0:
        signal_score = min(100, signal_score + 10)
        triggers.append(f"✅ MACD bullish ({last_macd:.1f} > {last_signal:.1f})")
    elif macd_bear and signal_score < 0:
        signal_score = max(-100, signal_score - 10)
        triggers.append(f"✅ MACD bearish ({last_macd:.1f} < {last_signal:.1f})")

    if vol_ratio >= 1.5:
        triggers.append(f"📊 Volume surge: {vol_ratio:.1f}x avg (institutional interest)")

    # ── Option Spread Calculation ──
    atm_strike = get_atm_strike(last_close, 50)
    spread_info = estimate_spread_premiums(last_close, atm_strike, width=200, days_to_expiry=3)

    # For bear spread
    bear_spread_info = None
    if signal_type == "BEAR_SPREAD":
        bear_atm = atm_strike
        T = 3 / 365.0
        buy_pe_strike  = bear_atm
        sell_pe_strike = bear_atm - 200
        buy_pe  = black_scholes_call(last_close, buy_pe_strike,  T, sigma=0.14)
        sell_pe = black_scholes_call(last_close, sell_pe_strike, T, sigma=0.14)
        net_d   = buy_pe - sell_pe
        bear_spread_info = {
            "buy_strike":  int(buy_pe_strike),
            "sell_strike": int(sell_pe_strike),
            "net_debit":   round(net_d, 1),
            "max_profit":  round(200 - net_d, 1),
            "breakeven":   round(buy_pe_strike - net_d, 1),
        }

    # EMA9 vs MA9 gap
    gap_pct = abs(last_ema9 - last_ma9) / last_ma9 * 100 if last_ma9 > 0 else 0

    return {
        "index":         index_name,
        "spot":          round(last_close, 2),
        "signal_type":   signal_type,
        "signal_score":  signal_score,
        "alert_level":   alert_level,
        "triggers":      triggers,
        "ema9":          round(last_ema9, 2),
        "ma9":           round(last_ma9, 2),
        "ema9_ma9_gap":  round(gap_pct, 3),
        "team9_bull":    team9_bull_cross,
        "team9_bear":    team9_bear_cross,
        "team9_zone":    "BULL" if team9_bull_zone else "BEAR",
        "rsi":           round(last_rsi, 1),
        "rsi_bull_cross": rsi_bull_cross,
        "rsi_bear_cross": rsi_bear_cross,
        "rsi_zone":      "BULL" if rsi_bull_zone else "BEAR",
        "macd":          round(last_macd, 2),
        "macd_signal":   round(last_signal, 2),
        "macd_bull":     macd_bull,
        "atr":           round(last_atr, 2),
        "vol_ratio":     round(vol_ratio, 1),
        "atm_strike":    atm_strike,
        "spread_200":    spread_info,
        "bear_spread":   bear_spread_info,
        "candles":       int(len(df)),
    }


# ══════════════════════════════════════════════════════════════════════
#  AI SIGNAL VALIDATION
# ══════════════════════════════════════════════════════════════════════
def ai_validate_signal(sig: dict) -> str:
    """Use AI to validate and explain the options trade."""
    prompt = f"""You are an expert Nifty options trader. Analyze this intraday signal:

Index: {sig['index']}
Spot: ₹{sig['spot']}
Signal: {sig['signal_type']} | Score: {sig['signal_score']} | Alert: {sig['alert_level']}

TEAM9 CROSS:
- EMA9: {sig['ema9']} | MA9: {sig['ma9']} | Gap: {sig['ema9_ma9_gap']}%
- Bull Cross Fresh: {sig['team9_bull']} | Zone: {sig['team9_zone']}

RSI:
- RSI(14): {sig['rsi']} | Bull Cross Fresh: {sig['rsi_bull_cross']} | Zone: {sig['rsi_zone']}

MACD: {sig['macd']} vs Signal {sig['macd_signal']} (Bullish: {sig['macd_bull']})
ATR(14): {sig['atr']} | Volume: {sig['vol_ratio']}x avg

PROPOSED TRADE (Bull Call Spread 200pt):
- BUY  {sig['atm_strike']} CE @ ₹{sig['spread_200']['buy_premium']}
- SELL {sig['spread_200']['sell_strike']} CE @ ₹{sig['spread_200']['sell_premium']}
- Net Debit: ₹{sig['spread_200']['net_debit']}
- Max Profit: ₹{sig['spread_200']['max_profit']} | Max Loss: ₹{sig['spread_200']['max_loss']}
- Breakeven: {sig['spread_200']['breakeven']} | R:R = 1:{sig['spread_200']['reward_risk']}

In 3-4 sentences: Is this a HIGH QUALITY setup? What is the key risk? What exit plan?
Be direct. No preamble."""

    return call_ai(prompt, max_tokens=400)


# ══════════════════════════════════════════════════════════════════════
#  SCAN RUNNER
# ══════════════════════════════════════════════════════════════════════
def run_scan(demo: bool = False) -> list:
    results = []
    print(f"\n  Scanning {len(INDICES)} indices for Team9 Cross + RSI50 signals...\n")

    for idx in INDICES:
        name = idx["name"]
        print(f"  Processing {name}...", end=" ", flush=True)
        try:
            if demo:
                base_prices = {"NIFTY 50": 24000, "BANK NIFTY": 52000, "FIN NIFTY": 23000}
                df_5m  = generate_demo_data(name, base_prices.get(name, 24000), n=120, intraday=True)
                df_day = generate_demo_data(name, base_prices.get(name, 24000), n=60,  intraday=False)
            else:
                df_5m  = fetch_intraday(idx["yf"], "5m")
                df_day = fetch_daily(idx["yf"], 60)

            sig = compute_team9_signals(df_5m, name)
            if sig:
                # Add daily context
                day_closes = df_day["close"].values.astype(float)
                sig["daily_trend"] = "UP"   if day_closes[-1] > day_closes[-5]  else "DOWN"
                sig["weekly_rsi"]  = round(float(rsi(day_closes, 14)[-1]), 1)
                sig["ema50_daily"] = round(float(sma(day_closes, 50)[-1]) if len(day_closes) >= 50 else day_closes[-1], 2)
                sig["above_ema50"] = day_closes[-1] > sig["ema50_daily"]

                # AI validation for strong signals
                ai_note = None
                if abs(sig["signal_score"]) >= 80 and OPENROUTER_API_KEY:
                    print("🤖 AI validating...", end=" ", flush=True)
                    ai_note = ai_validate_signal(sig)
                sig["ai_note"] = ai_note

                results.append(sig)
                sc_color = "🟢" if sig["signal_score"] > 0 else "🔴" if sig["signal_score"] < 0 else "⚪"
                print(f"{sc_color} {sig['alert_level']} | RSI={sig['rsi']} | EMA9={'>' if sig['team9_zone']=='BULL' else '<'}MA9")
            else:
                print("❌ Insufficient data")

        except Exception as e:
            print(f"❌ Error: {e}")
            results.append({"index": name, "error": str(e), "signal_score": 0, "signal_type": "ERROR"})

        if not demo:
            time.sleep(0.5)

    return results


# ══════════════════════════════════════════════════════════════════════
#  HTML DASHBOARD GENERATOR
# ══════════════════════════════════════════════════════════════════════
def build_html(results: list, scan_meta: dict) -> str:
    valid = [r for r in results if "error" not in r]
    scan_time = scan_meta.get("scan_time", datetime.now().strftime("%d %b %Y, %I:%M %p"))
    mode_str  = "DEMO DATA" if scan_meta.get("demo") else "LIVE YAHOO FINANCE"

    fire_signals = [r for r in valid if abs(r.get("signal_score", 0)) >= 80]
    bull_count   = sum(1 for r in valid if r.get("signal_score", 0) > 0)
    bear_count   = sum(1 for r in valid if r.get("signal_score", 0) < 0)

    # Build signal cards
    cards_html = ""
    sorted_results = sorted(valid, key=lambda x: abs(x.get("signal_score", 0)), reverse=True)

    for r in sorted_results:
        sc    = r.get("signal_score", 0)
        stype = r.get("signal_type", "NEUTRAL")
        alert = r.get("alert_level", "WATCH")
        spot  = r.get("spot", 0)
        atm   = r.get("atm_strike", 0)
        sp200 = r.get("spread_200", {})
        rsi_v = r.get("rsi", 50)
        ema9  = r.get("ema9", 0)
        ma9   = r.get("ma9", 0)
        trgs  = r.get("triggers", [])
        ai    = r.get("ai_note", "")
        daily = r.get("daily_trend", "—")
        wrsi  = r.get("weekly_rsi", "—")

        is_bull  = stype == "BULL_SPREAD"
        is_bear  = stype == "BEAR_SPREAD"
        is_fire  = abs(sc) >= 80
        sc_color = "#00e5a0" if sc > 0 else "#f56060" if sc < 0 else "#f5c842"
        card_border = "#00e5a0" if is_bull else "#f56060" if is_bear else "#304560"
        glow = f"box-shadow: 0 0 20px {card_border}40;" if is_fire else ""

        triggers_html = "".join(
            f'<div style="font-size:12px;padding:3px 0;color:{"#00e5a0" if "✅" in t else "#f5c842" if "⚡" in t else "#c8daf5"}">{t}</div>'
            for t in trgs
        )

        spread_html = ""
        if sp200 and stype in ("BULL_SPREAD", "NEUTRAL"):
            spread_html = f"""
            <div style="background:#0b1020;border:1px solid #1a2840;border-radius:8px;padding:12px;margin-top:12px">
              <div style="font-family:'JetBrains Mono',monospace;font-size:9px;color:#304560;text-transform:uppercase;letter-spacing:.12em;margin-bottom:8px">
                📊 ATM BULL CALL SPREAD — 200 PT WIDTH
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
                <div style="background:#131d2e;border-radius:5px;padding:8px">
                  <div style="font-size:9px;color:#304560;font-family:'JetBrains Mono',monospace">BUY CE STRIKE</div>
                  <div style="font-size:18px;font-weight:700;color:#00e5a0;font-family:'Orbitron',monospace">{sp200.get('buy_strike','—')}</div>
                  <div style="font-size:10px;color:#c8daf5">Premium: ₹{sp200.get('buy_premium','—')}</div>
                </div>
                <div style="background:#131d2e;border-radius:5px;padding:8px">
                  <div style="font-size:9px;color:#304560;font-family:'JetBrains Mono',monospace">SELL CE STRIKE</div>
                  <div style="font-size:18px;font-weight:700;color:#f97316;font-family:'Orbitron',monospace">{sp200.get('sell_strike','—')}</div>
                  <div style="font-size:10px;color:#c8daf5">Premium: ₹{sp200.get('sell_premium','—')}</div>
                </div>
                <div style="background:#131d2e;border-radius:5px;padding:8px">
                  <div style="font-size:9px;color:#304560;font-family:'JetBrains Mono',monospace">NET DEBIT</div>
                  <div style="font-size:16px;font-weight:700;color:#f5c842;font-family:'JetBrains Mono',monospace">₹{sp200.get('net_debit','—')}</div>
                </div>
                <div style="background:#131d2e;border-radius:5px;padding:8px">
                  <div style="font-size:9px;color:#304560;font-family:'JetBrains Mono',monospace">MAX PROFIT</div>
                  <div style="font-size:16px;font-weight:700;color:#00e5a0;font-family:'JetBrains Mono',monospace">₹{sp200.get('max_profit','—')}</div>
                </div>
                <div style="background:#131d2e;border-radius:5px;padding:8px">
                  <div style="font-size:9px;color:#304560;font-family:'JetBrains Mono',monospace">BREAKEVEN</div>
                  <div style="font-size:14px;font-weight:700;color:#2d7ff9;font-family:'JetBrains Mono',monospace">{sp200.get('breakeven','—')}</div>
                </div>
                <div style="background:#131d2e;border-radius:5px;padding:8px">
                  <div style="font-size:9px;color:#304560;font-family:'JetBrains Mono',monospace">REWARD : RISK</div>
                  <div style="font-size:14px;font-weight:700;color:#9d7cfc;font-family:'JetBrains Mono',monospace">1 : {sp200.get('reward_risk','—')}</div>
                </div>
              </div>
            </div>"""

        ai_html = ""
        if ai:
            ai_html = f"""
            <div style="background:#080c18;border:1px solid #1a2840;border-left:3px solid #9d7cfc;
                        border-radius:6px;padding:10px 12px;margin-top:10px">
              <div style="font-size:9px;color:#9d7cfc;font-family:'JetBrains Mono',monospace;
                           text-transform:uppercase;letter-spacing:.1em;margin-bottom:5px">🤖 AI ANALYSIS (DeepSeek)</div>
              <div style="font-size:11px;color:#c8daf5;line-height:1.6">{ai}</div>
            </div>"""

        cards_html += f"""
        <div style="background:#080c18;border:2px solid {card_border};border-radius:12px;
                    padding:18px;margin-bottom:16px;{glow}">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px">
            <div>
              <div style="font-family:'Orbitron',monospace;font-size:22px;font-weight:900;color:#fff">
                {r.get('index','—')}
              </div>
              <div style="font-family:'JetBrains Mono',monospace;font-size:11px;color:#304560;margin-top:2px">
                Spot: ₹{spot:,.2f} | ATM: {atm} | Daily: {daily} | W-RSI: {wrsi}
              </div>
            </div>
            <div style="text-align:right">
              <div style="font-family:'Orbitron',monospace;font-size:13px;font-weight:700;
                          color:{card_border};padding:6px 14px;border:1px solid {card_border}40;
                          border-radius:6px;background:{card_border}12">{alert}</div>
              <div style="font-family:'JetBrains Mono',monospace;font-size:22px;font-weight:900;
                          color:{sc_color};margin-top:4px">{sc:+d}</div>
            </div>
          </div>

          <!-- INDICATOR STRIP -->
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin:12px 0">
            <div style="background:#0b1020;border:1px solid {'#00e5a040' if ema9>ma9 else '#f5606040'};
                        border-radius:5px;padding:5px 10px;font-family:'JetBrains Mono',monospace;font-size:10px">
              <span style="color:#304560">EMA9 </span>
              <span style="color:{'#00e5a0' if ema9>ma9 else '#f56060'}">{ema9}</span>
              <span style="color:#304560"> {'>' if ema9>ma9 else '<'} MA9 </span>
              <span style="color:{'#00e5a0' if ema9>ma9 else '#f56060'}">{ma9}</span>
            </div>
            <div style="background:#0b1020;border:1px solid {'#00e5a040' if rsi_v>50 else '#f5606040'};
                        border-radius:5px;padding:5px 10px;font-family:'JetBrains Mono',monospace;font-size:10px">
              <span style="color:#304560">RSI </span>
              <span style="color:{'#00e5a0' if rsi_v>50 else '#f56060'};font-weight:700">{rsi_v}</span>
              <span style="color:#304560"> {'> 50 ↑' if rsi_v>50 else '< 50 ↓'}</span>
            </div>
            <div style="background:#0b1020;border:1px solid #1a2840;
                        border-radius:5px;padding:5px 10px;font-family:'JetBrains Mono',monospace;font-size:10px">
              <span style="color:#304560">MACD </span>
              <span style="color:{'#00e5a0' if r.get('macd_bull') else '#f56060'}">
                {'BULL' if r.get('macd_bull') else 'BEAR'}
              </span>
            </div>
            <div style="background:#0b1020;border:1px solid #1a2840;
                        border-radius:5px;padding:5px 10px;font-family:'JetBrains Mono',monospace;font-size:10px">
              <span style="color:#304560">VOL </span>
              <span style="color:{'#f5c842' if r.get('vol_ratio',1)>=1.5 else '#304560'}">{r.get('vol_ratio',1):.1f}x</span>
            </div>
          </div>

          <!-- TRIGGERS -->
          <div style="background:#0b1020;border:1px solid #1a2840;border-radius:6px;padding:10px 12px">
            {triggers_html if triggers_html else '<div style="color:#304560;font-size:11px">No trigger active</div>'}
          </div>

          {spread_html}
          {ai_html}
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nifty Options Scanner — Team9 Cross + RSI50 Strategy</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}
body{{background:#04060c;color:#c8daf5;font-family:'Rajdhani',sans-serif;min-height:100vh;}}
body::after{{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;
  background:repeating-linear-gradient(0deg,transparent,transparent 3px,rgba(0,229,160,.004) 3px,rgba(0,229,160,.004) 4px);}}
.wrap{{max-width:900px;margin:0 auto;padding:20px 16px 60px;position:relative;z-index:1;}}
.hdr{{text-align:center;padding:28px 0 20px;margin-bottom:20px;
  background:radial-gradient(ellipse 80% 120% at 50% 0%,rgba(0,229,160,.06),transparent 70%);}}
.badge{{display:inline-flex;align-items:center;gap:5px;font-family:'JetBrains Mono',monospace;
  font-size:9px;letter-spacing:.2em;color:#00e5a0;border:1px solid #00e5a020;
  padding:3px 12px;border-radius:20px;margin-bottom:8px;}}
.dot{{width:6px;height:6px;border-radius:50%;background:#00e5a0;animation:pulse 1.5s infinite;}}
@keyframes pulse{{0%,100%{{opacity:1;}}50%{{opacity:.3;}}}}
h1{{font-family:'Orbitron',monospace;font-size:clamp(16px,3.5vw,32px);font-weight:900;
  background:linear-gradient(90deg,#fff,#00e5a0 50%,#2d7ff9);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px;margin:16px 0;}}
.stat{{background:#080c18;border:1px solid #131d2e;border-radius:8px;padding:10px;text-align:center;}}
.stat-l{{font-family:'JetBrains Mono',monospace;font-size:8px;color:#304560;text-transform:uppercase;letter-spacing:.12em;}}
.stat-v{{font-family:'Orbitron',monospace;font-size:20px;font-weight:700;margin-top:3px;}}
::-webkit-scrollbar{{width:3px;}} ::-webkit-scrollbar-track{{background:#131d2e;}} ::-webkit-scrollbar-thumb{{background:#1a2840;}}
.disc{{text-align:center;font-family:'JetBrains Mono',monospace;font-size:9px;color:#0f1c2a;margin-top:30px;line-height:2;}}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div class="badge"><span class="dot"></span>NIFTY INTRADAY OPTIONS · TEAM9 CROSS · LIVE</div>
    <h1>NIFTY OPTIONS SCANNER</h1>
    <div style="font-family:'JetBrains Mono',monospace;font-size:10px;color:#304560;margin-top:6px;line-height:1.8">
      EMA9 × MA9 Cross + RSI(14) Cross 50 → ATM Bull/Bear Spread (200 pt width)<br>
      Data: {mode_str} · Scan: {scan_time}
    </div>
  </div>

  <div class="stats">
    <div class="stat"><div class="stat-l">Fire Signals</div><div class="stat-v" style="color:#f5c842">{len(fire_signals)}</div></div>
    <div class="stat"><div class="stat-l">Bull Spread</div><div class="stat-v" style="color:#00e5a0">{bull_count}</div></div>
    <div class="stat"><div class="stat-l">Bear Spread</div><div class="stat-v" style="color:#f56060">{bear_count}</div></div>
    <div class="stat"><div class="stat-l">Strategy</div><div class="stat-v" style="color:#2d7ff9;font-size:10px;margin-top:6px">TEAM9+RSI50</div></div>
    <div class="stat"><div class="stat-l">Spread Width</div><div class="stat-v" style="color:#9d7cfc">200 pts</div></div>
  </div>

  <!-- STRATEGY RULES BOX -->
  <div style="background:#080c18;border:1px solid #1a2840;border-left:3px solid #2d7ff9;
              border-radius:8px;padding:14px;margin-bottom:18px">
    <div style="font-family:'JetBrains Mono',monospace;font-size:9px;color:#2d7ff9;
                 text-transform:uppercase;letter-spacing:.14em;margin-bottom:8px">📋 YOUR STRATEGY RULES</div>
    <div style="font-size:12px;line-height:1.8;color:#c8daf5">
      <b>ENTRY CONDITION (BULLISH):</b><br>
      1️⃣ EMA9 crosses above MA9 (Team9 Bull Cross) + 2️⃣ RSI(14) crosses above 50<br>
      → <span style="color:#00e5a0">FIRE: BUY ATM CE + SELL (ATM+200) CE</span><br><br>
      <b>ENTRY CONDITION (BEARISH):</b><br>
      1️⃣ EMA9 crosses below MA9 + 2️⃣ RSI(14) crosses below 50<br>
      → <span style="color:#f56060">FIRE: BUY ATM PE + SELL (ATM-200) PE</span>
    </div>
  </div>

  {cards_html}

  <div class="disc">
    {mode_str} · TEAM9 CROSS + RSI50 STRATEGY · 200pt ATM SPREAD<br>
    EDUCATIONAL ONLY · NOT SEBI REGISTERED · VERIFY PREMIUMS WITH YOUR BROKER · TRADE WITH RISK MANAGEMENT
  </div>
</div>
</body>
</html>"""


# ══════════════════════════════════════════════════════════════════════
#  FLASK SERVER (optional)
# ══════════════════════════════════════════════════════════════════════
def run_flask_server(results, scan_meta, port=5001):
    try:
        from flask import Flask
    except ImportError:
        print("Flask not installed. Run: pip install flask"); return
    app = Flask(__name__)
    html = build_html(results, scan_meta)

    @app.route("/")
    def index(): return html

    @app.route("/refresh")
    def refresh():
        new_results = run_scan(demo=scan_meta.get("demo", False))
        new_meta = {**scan_meta, "scan_time": datetime.now().strftime("%d %b %Y, %I:%M %p")}
        return build_html(new_results, new_meta)

    print(f"\n🌐 Flask server: http://localhost:{port}  (Ctrl+C to stop)\n")
    webbrowser.open(f"http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)


# ══════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(description="Nifty Options Scanner — Team9 Cross + RSI50")
    parser.add_argument("--demo",  action="store_true", help="Use synthetic data (no internet)")
    parser.add_argument("--live",  action="store_true", help="Use live Yahoo Finance data")
    parser.add_argument("--serve", action="store_true", help="Launch Flask web server")
    parser.add_argument("--port",  type=int, default=5001)
    parser.add_argument("--output", type=str, default=None)
    args = parser.parse_args()

    print("""
╔══════════════════════════════════════════════════════════╗
║   NIFTY OPTIONS SCANNER — TEAM9 CROSS + RSI50          ║
║   ATM Bull/Bear Spread · 200 Point Width               ║
╚══════════════════════════════════════════════════════════╝""")

    use_demo = args.demo or not YF_AVAILABLE
    if use_demo:
        print("  Mode: DEMO (synthetic data)")
    else:
        print("  Mode: LIVE (Yahoo Finance 5-min intraday)")

    start = time.time()
    results = run_scan(demo=use_demo)
    elapsed = time.time() - start

    # Print console summary
    fire = [r for r in results if abs(r.get("signal_score", 0)) >= 80]
    print(f"\n  ✅ Scan complete in {elapsed:.1f}s")
    print(f"  🔥 {len(fire)} FIRE signal(s) detected\n")
    print("  ── SIGNALS ─────────────────────────────────────────")
    for r in results:
        if "error" not in r:
            sc = r.get("signal_score", 0)
            alert = r.get("alert_level", "—")
            rsi_v = r.get("rsi", 0)
            atm   = r.get("atm_strike", 0)
            nd    = r.get("spread_200", {}).get("net_debit", "—")
            print(f"  {r['index']:<15} {alert:<18} RSI={rsi_v:5.1f}  ATM={atm}  NetDebit=₹{nd}")
    print("  ─────────────────────────────────────────────────────")

    scan_meta = {"scan_time": datetime.now().strftime("%d %b %Y, %I:%M %p"), "demo": use_demo}
    out_path = args.output or f"nifty_options_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
    html = build_html(results, scan_meta)
    Path(out_path).write_text(html, encoding="utf-8")
    print(f"\n  💾 HTML saved: {out_path}")

    if not args.serve:
        webbrowser.open(f"file://{Path(out_path).resolve()}")
    else:
        run_flask_server(results, scan_meta, port=args.port)


if __name__ == "__main__":
    main()
