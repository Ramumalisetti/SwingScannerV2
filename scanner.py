"""
╔══════════════════════════════════════════════════════════════════════╗
║        NSE F&O SMC INSTITUTIONAL SCANNER — Python Backend           ║
║  Smart Money Concepts: BOS · CHoCH · Order Blocks · FVG · LiqGrab  ║
║  Data: Yahoo Finance (yfinance) · Output: HTML Dashboard            ║
╚══════════════════════════════════════════════════════════════════════╝

Usage:
  pip install yfinance pandas numpy anthropic flask requests
  python scanner.py                    # scan all F&O stocks
  python scanner.py --top 20           # scan top 20 by weight
  python scanner.py --sector Pharma    # scan one sector
  python scanner.py --sym RELIANCE,TCS # scan specific stocks
  python scanner.py --serve            # launch Flask web server
  python scanner.py --demo             # run with demo data (no internet)
"""

import argparse
import json
import math
import os
import random
import sys
import time
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# ─── Try importing optional deps ───
try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    YF_AVAILABLE = False
    print("⚠  yfinance not installed. Run: pip install yfinance")

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

# ══════════════════════════════════════════════════════════════════════
#  ALL NSE F&O STOCKS
# ══════════════════════════════════════════════════════════════════════
FNO_STOCKS = [
    # Banking
    {"sym": "HDFCBANK",    "yf": "HDFCBANK.NS",    "sector": "Banking",   "lot": 550,   "weight": 6.24},
    {"sym": "ICICIBANK",   "yf": "ICICIBANK.NS",   "sector": "Banking",   "lot": 700,   "weight": 4.97},
    {"sym": "SBIN",        "yf": "SBIN.NS",        "sector": "Banking",   "lot": 1500,  "weight": 5.16},
    {"sym": "AXISBANK",    "yf": "AXISBANK.NS",    "sector": "Banking",   "lot": 1200,  "weight": 2.17},
    {"sym": "KOTAKBANK",   "yf": "KOTAKBANK.NS",   "sector": "Banking",   "lot": 400,   "weight": 1.95},
    {"sym": "INDUSINDBK",  "yf": "INDUSINDBK.NS",  "sector": "Banking",   "lot": 500,   "weight": 1.10},
    {"sym": "BANKBARODA",  "yf": "BANKBARODA.NS",  "sector": "Banking",   "lot": 5850,  "weight": 0.60},
    {"sym": "PNB",         "yf": "PNB.NS",         "sector": "Banking",   "lot": 8000,  "weight": 0.55},
    {"sym": "CANBK",       "yf": "CANBK.NS",       "sector": "Banking",   "lot": 4700,  "weight": 0.50},
    {"sym": "IDFCFIRSTB",  "yf": "IDFCFIRSTB.NS",  "sector": "Banking",   "lot": 10000, "weight": 0.40},
    {"sym": "FEDERALBNK",  "yf": "FEDERALBNK.NS",  "sector": "Banking",   "lot": 10000, "weight": 0.38},
    {"sym": "BANDHANBNK",  "yf": "BANDHANBNK.NS",  "sector": "Banking",   "lot": 5000,  "weight": 0.35},
    {"sym": "YESBANK",     "yf": "YESBANK.NS",     "sector": "Banking",   "lot": 40000, "weight": 0.30},
    # Finance
    {"sym": "BAJFINANCE",  "yf": "BAJFINANCE.NS",  "sector": "Finance",   "lot": 125,   "weight": 2.95},
    {"sym": "BAJAJFINSV",  "yf": "BAJAJFINSV.NS",  "sector": "Finance",   "lot": 500,   "weight": 1.65},
    {"sym": "SHRIRAMFIN",  "yf": "SHRIRAMFIN.NS",  "sector": "Finance",   "lot": 300,   "weight": 0.72},
    {"sym": "CHOLAFIN",    "yf": "CHOLAFIN.NS",    "sector": "Finance",   "lot": 500,   "weight": 0.60},
    {"sym": "MUTHOOTFIN",  "yf": "MUTHOOTFIN.NS",  "sector": "Finance",   "lot": 750,   "weight": 0.55},
    {"sym": "JIOFIN",      "yf": "JIOFIN.NS",      "sector": "Finance",   "lot": 6250,  "weight": 0.50},
    {"sym": "CDSL",        "yf": "CDSL.NS",        "sector": "Finance",   "lot": 600,   "weight": 0.45},
    {"sym": "MCX",         "yf": "MCX.NS",         "sector": "Finance",   "lot": 800,   "weight": 0.40},
    {"sym": "ANGELONE",    "yf": "ANGELONE.NS",    "sector": "Finance",   "lot": 500,   "weight": 0.38},
    # Insurance
    {"sym": "SBILIFE",     "yf": "SBILIFE.NS",     "sector": "Insurance", "lot": 750,   "weight": 0.62},
    {"sym": "HDFCLIFE",    "yf": "HDFCLIFE.NS",    "sector": "Insurance", "lot": 1100,  "weight": 0.60},
    {"sym": "LICI",        "yf": "LICI.NS",        "sector": "Insurance", "lot": 700,   "weight": 0.58},
    {"sym": "ICICIGI",     "yf": "ICICIGI.NS",     "sector": "Insurance", "lot": 375,   "weight": 0.55},
    {"sym": "ICICIPRULI",  "yf": "ICICIPRULI.NS",  "sector": "Insurance", "lot": 1500,  "weight": 0.50},
    # IT
    {"sym": "TCS",         "yf": "TCS.NS",         "sector": "IT",        "lot": 175,   "weight": 4.65},
    {"sym": "INFY",        "yf": "INFY.NS",        "sector": "IT",        "lot": 400,   "weight": 2.61},
    {"sym": "HCLTECH",     "yf": "HCLTECH.NS",     "sector": "IT",        "lot": 700,   "weight": 1.88},
    {"sym": "WIPRO",       "yf": "WIPRO.NS",       "sector": "IT",        "lot": 1500,  "weight": 1.55},
    {"sym": "TECHM",       "yf": "TECHM.NS",       "sector": "IT",        "lot": 600,   "weight": 1.15},
    {"sym": "LTIM",        "yf": "LTIM.NS",        "sector": "IT",        "lot": 150,   "weight": 0.90},
    {"sym": "MPHASIS",     "yf": "MPHASIS.NS",     "sector": "IT",        "lot": 400,   "weight": 0.70},
    {"sym": "COFORGE",     "yf": "COFORGE.NS",     "sector": "IT",        "lot": 150,   "weight": 0.65},
    {"sym": "PERSISTENT",  "yf": "PERSISTENT.NS",  "sector": "IT",        "lot": 125,   "weight": 0.62},
    {"sym": "OFSS",        "yf": "OFSS.NS",        "sector": "IT",        "lot": 200,   "weight": 0.60},
    {"sym": "KPITTECH",    "yf": "KPITTECH.NS",    "sector": "IT",        "lot": 500,   "weight": 0.55},
    # Energy
    {"sym": "RELIANCE",    "yf": "RELIANCE.NS",    "sector": "Energy",    "lot": 250,   "weight": 9.35},
    {"sym": "ONGC",        "yf": "ONGC.NS",        "sector": "Energy",    "lot": 3850,  "weight": 1.50},
    {"sym": "BPCL",        "yf": "BPCL.NS",        "sector": "Energy",    "lot": 1800,  "weight": 0.75},
    {"sym": "IOC",         "yf": "IOC.NS",         "sector": "Energy",    "lot": 10500, "weight": 0.68},
    {"sym": "HINDPETRO",   "yf": "HINDPETRO.NS",   "sector": "Energy",    "lot": 2700,  "weight": 0.60},
    {"sym": "GAIL",        "yf": "GAIL.NS",        "sector": "Energy",    "lot": 6850,  "weight": 0.58},
    {"sym": "IGL",         "yf": "IGL.NS",         "sector": "Energy",    "lot": 2750,  "weight": 0.50},
    # Power
    {"sym": "NTPC",        "yf": "NTPC.NS",        "sector": "Power",     "lot": 2700,  "weight": 1.25},
    {"sym": "POWERGRID",   "yf": "POWERGRID.NS",   "sector": "Power",     "lot": 3200,  "weight": 1.30},
    {"sym": "ADANIGREEN",  "yf": "ADANIGREEN.NS",  "sector": "Power",     "lot": 500,   "weight": 0.80},
    {"sym": "ADANIPOWER",  "yf": "ADANIPOWER.NS",  "sector": "Power",     "lot": 2100,  "weight": 0.75},
    {"sym": "TATAPOWER",   "yf": "TATAPOWER.NS",   "sector": "Power",     "lot": 3375,  "weight": 0.70},
    {"sym": "SUZLON",      "yf": "SUZLON.NS",      "sector": "Power",     "lot": 14000, "weight": 0.60},
    # Auto
    {"sym": "MARUTI",      "yf": "MARUTI.NS",      "sector": "Auto",      "lot": 37,    "weight": 2.13},
    {"sym": "TATAMOTORS",  "yf": "TATAMOTORS.NS",  "sector": "Auto",      "lot": 1400,  "weight": 1.28},
    {"sym": "EICHERMOT",   "yf": "EICHERMOT.NS",   "sector": "Auto",      "lot": 175,   "weight": 0.90},
    {"sym": "HEROMOTOCO",  "yf": "HEROMOTOCO.NS",  "sector": "Auto",      "lot": 300,   "weight": 0.78},
    {"sym": "BAJAJ-AUTO",  "yf": "BAJAJ-AUTO.NS",  "sector": "Auto",      "lot": 125,   "weight": 0.65},
    {"sym": "M&M",         "yf": "M&M.NS",         "sector": "Auto",      "lot": 700,   "weight": 1.50},
    {"sym": "TVSMOTORS",   "yf": "TVSMOTORS.NS",   "sector": "Auto",      "lot": 350,   "weight": 0.70},
    {"sym": "ASHOKLEY",    "yf": "ASHOKLEY.NS",    "sector": "Auto",      "lot": 5500,  "weight": 0.55},
    # Pharma
    {"sym": "SUNPHARMA",   "yf": "SUNPHARMA.NS",   "sector": "Pharma",    "lot": 700,   "weight": 1.98},
    {"sym": "DRREDDY",     "yf": "DRREDDY.NS",     "sector": "Pharma",    "lot": 125,   "weight": 0.95},
    {"sym": "CIPLA",       "yf": "CIPLA.NS",       "sector": "Pharma",    "lot": 650,   "weight": 0.98},
    {"sym": "DIVISLAB",    "yf": "DIVISLAB.NS",    "sector": "Pharma",    "lot": 200,   "weight": 0.92},
    {"sym": "AUROPHARMA",  "yf": "AUROPHARMA.NS",  "sector": "Pharma",    "lot": 650,   "weight": 0.70},
    {"sym": "LUPIN",       "yf": "LUPIN.NS",       "sector": "Pharma",    "lot": 425,   "weight": 0.68},
    {"sym": "TORNTPHARM",  "yf": "TORNTPHARM.NS",  "sector": "Pharma",    "lot": 500,   "weight": 0.62},
    {"sym": "ALKEM",       "yf": "ALKEM.NS",       "sector": "Pharma",    "lot": 150,   "weight": 0.60},
    {"sym": "GLENMARK",    "yf": "GLENMARK.NS",    "sector": "Pharma",    "lot": 1050,  "weight": 0.55},
    # Healthcare
    {"sym": "APOLLOHOSP",  "yf": "APOLLOHOSP.NS",  "sector": "Healthcare","lot": 175,   "weight": 0.85},
    {"sym": "MAXHEALTH",   "yf": "MAXHEALTH.NS",   "sector": "Healthcare","lot": 700,   "weight": 0.50},
    {"sym": "FORTIS",      "yf": "FORTIS.NS",      "sector": "Healthcare","lot": 3500,  "weight": 0.45},
    # Metal
    {"sym": "TATASTEEL",   "yf": "TATASTEEL.NS",   "sector": "Metal",     "lot": 5500,  "weight": 1.20},
    {"sym": "JSWSTEEL",    "yf": "JSWSTEEL.NS",    "sector": "Metal",     "lot": 1350,  "weight": 1.35},
    {"sym": "HINDALCO",    "yf": "HINDALCO.NS",    "sector": "Metal",     "lot": 2800,  "weight": 1.08},
    {"sym": "COALINDIA",   "yf": "COALINDIA.NS",   "sector": "Metal",     "lot": 4200,  "weight": 1.02},
    {"sym": "VEDL",        "yf": "VEDL.NS",        "sector": "Metal",     "lot": 2800,  "weight": 0.80},
    {"sym": "SAIL",        "yf": "SAIL.NS",        "sector": "Metal",     "lot": 9500,  "weight": 0.55},
    {"sym": "NMDC",        "yf": "NMDC.NS",        "sector": "Metal",     "lot": 5500,  "weight": 0.52},
    # FMCG
    {"sym": "HINDUNILVR",  "yf": "HINDUNILVR.NS",  "sector": "FMCG",      "lot": 300,   "weight": 2.82},
    {"sym": "ITC",         "yf": "ITC.NS",         "sector": "FMCG",      "lot": 3200,  "weight": 0.68},
    {"sym": "NESTLEIND",   "yf": "NESTLEIND.NS",   "sector": "FMCG",      "lot": 40,    "weight": 1.40},
    {"sym": "TATACONSUM",  "yf": "TATACONSUM.NS",  "sector": "FMCG",      "lot": 1100,  "weight": 0.88},
    {"sym": "MARICO",      "yf": "MARICO.NS",      "sector": "FMCG",      "lot": 2000,  "weight": 0.70},
    {"sym": "DABUR",       "yf": "DABUR.NS",       "sector": "FMCG",      "lot": 2750,  "weight": 0.65},
    {"sym": "GODREJCP",    "yf": "GODREJCP.NS",    "sector": "FMCG",      "lot": 1000,  "weight": 0.60},
    # Infra / Realty
    {"sym": "LT",          "yf": "LT.NS",          "sector": "Infra",     "lot": 175,   "weight": 2.80},
    {"sym": "ADANIENT",    "yf": "ADANIENT.NS",    "sector": "Infra",     "lot": 1250,  "weight": 1.60},
    {"sym": "ADANIPORTS",  "yf": "ADANIPORTS.NS",  "sector": "Infra",     "lot": 1250,  "weight": 0.82},
    {"sym": "GMRINFRA",    "yf": "GMRINFRA.NS",    "sector": "Infra",     "lot": 22500, "weight": 0.55},
    {"sym": "DLF",         "yf": "DLF.NS",         "sector": "Realty",    "lot": 1650,  "weight": 0.80},
    {"sym": "GODREJPROP",  "yf": "GODREJPROP.NS",  "sector": "Realty",    "lot": 650,   "weight": 0.70},
    {"sym": "OBEROIRLTY",  "yf": "OBEROIRLTY.NS",  "sector": "Realty",    "lot": 700,   "weight": 0.65},
    {"sym": "PRESTIGE",    "yf": "PRESTIGE.NS",    "sector": "Realty",    "lot": 800,   "weight": 0.60},
    # Cement
    {"sym": "ULTRACEMCO",  "yf": "ULTRACEMCO.NS",  "sector": "Cement",    "lot": 100,   "weight": 1.45},
    {"sym": "GRASIM",      "yf": "GRASIM.NS",      "sector": "Cement",    "lot": 475,   "weight": 1.12},
    {"sym": "AMBUJACEM",   "yf": "AMBUJACEM.NS",   "sector": "Cement",    "lot": 2500,  "weight": 0.80},
    {"sym": "ACC",         "yf": "ACC.NS",         "sector": "Cement",    "lot": 375,   "weight": 0.70},
    # Telecom / Consumer
    {"sym": "BHARTIARTL",  "yf": "BHARTIARTL.NS",  "sector": "Telecom",   "lot": 950,   "weight": 5.65},
    {"sym": "TITAN",       "yf": "TITAN.NS",       "sector": "Consumer",  "lot": 425,   "weight": 1.72},
    {"sym": "ASIANPAINT",  "yf": "ASIANPAINT.NS",  "sector": "Consumer",  "lot": 300,   "weight": 1.05},
    {"sym": "HAVELLS",     "yf": "HAVELLS.NS",     "sector": "Consumer",  "lot": 500,   "weight": 0.75},
    # Retail / FinTech
    {"sym": "TRENT",       "yf": "TRENT.NS",       "sector": "Retail",    "lot": 275,   "weight": 0.70},
    {"sym": "DMART",       "yf": "DMART.NS",       "sector": "Retail",    "lot": 350,   "weight": 0.80},
    {"sym": "ZOMATO",      "yf": "ZOMATO.NS",      "sector": "Retail",    "lot": 3750,  "weight": 0.65},
    {"sym": "JUBLFOOD",    "yf": "JUBLFOOD.NS",    "sector": "Retail",    "lot": 1000,  "weight": 0.55},
    # Chemical
    {"sym": "PIDILITIND",  "yf": "PIDILITIND.NS",  "sector": "Chemical",  "lot": 250,   "weight": 0.80},
    {"sym": "SRF",         "yf": "SRF.NS",         "sector": "Chemical",  "lot": 375,   "weight": 0.70},
    {"sym": "DEEPAKNTR",   "yf": "DEEPAKNTR.NS",   "sector": "Chemical",  "lot": 500,   "weight": 0.65},
    # Defence / PSU
    {"sym": "BEL",         "yf": "BEL.NS",         "sector": "Defence",   "lot": 3500,  "weight": 0.80},
    {"sym": "HAL",         "yf": "HAL.NS",         "sector": "Defence",   "lot": 300,   "weight": 0.75},
    {"sym": "BHEL",        "yf": "BHEL.NS",        "sector": "Defence",   "lot": 5500,  "weight": 0.60},
    {"sym": "IRCTC",       "yf": "IRCTC.NS",       "sector": "PSU",       "lot": 2500,  "weight": 0.65},
    {"sym": "IRFC",        "yf": "IRFC.NS",        "sector": "PSU",       "lot": 4800,  "weight": 0.60},
    {"sym": "PFC",         "yf": "PFC.NS",         "sector": "PSU",       "lot": 2700,  "weight": 0.58},
    {"sym": "REC",         "yf": "REC.NS",         "sector": "PSU",       "lot": 2700,  "weight": 0.55},
    {"sym": "RVNL",        "yf": "RVNL.NS",        "sector": "PSU",       "lot": 3500,  "weight": 0.52},
    # Cap Goods / Agri
    {"sym": "SIEMENS",     "yf": "SIEMENS.NS",     "sector": "CapGoods",  "lot": 275,   "weight": 0.70},
    {"sym": "ABB",         "yf": "ABB.NS",         "sector": "CapGoods",  "lot": 175,   "weight": 0.65},
    {"sym": "UPL",         "yf": "UPL.NS",         "sector": "Agri",      "lot": 2000,  "weight": 0.60},
    {"sym": "PIIND",       "yf": "PIIND.NS",       "sector": "Agri",      "lot": 250,   "weight": 0.55},
    {"sym": "COROMANDEL",  "yf": "COROMANDEL.NS",  "sector": "Agri",      "lot": 500,   "weight": 0.52},
    {"sym": "PAYTM",       "yf": "PAYTM.NS",       "sector": "FinTech",   "lot": 3750,  "weight": 0.45},
]


# ══════════════════════════════════════════════════════════════════════
#  DATA FETCHER
# ══════════════════════════════════════════════════════════════════════
def fetch_ohlcv(yf_sym: str, days: int = 75) -> pd.DataFrame:
    """Fetch OHLCV from Yahoo Finance. Returns DataFrame with OHLCV columns."""
    if not YF_AVAILABLE:
        raise ImportError("yfinance not installed")
    ticker = yf.Ticker(yf_sym)
    df = ticker.history(period=f"{days}d", interval="1d", auto_adjust=True)
    if df.empty or len(df) < 10:
        raise ValueError(f"Insufficient data for {yf_sym}")
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df.columns = ["open", "high", "low", "close", "volume"]
    df = df.dropna().reset_index(drop=True)
    return df


def generate_demo_ohlcv(sym: str, base_price: float = None, days: int = 60) -> pd.DataFrame:
    """Generate realistic synthetic OHLCV for demo/testing."""
    rng = random.Random(hash(sym) % 9999)
    np_rng = np.random.default_rng(hash(sym) % 9999)

    # Default base prices by sector
    price_map = {
        "HDFCBANK": 1680, "ICICIBANK": 1280, "SBIN": 820, "AXISBANK": 1180,
        "KOTAKBANK": 1900, "BAJFINANCE": 6800, "TCS": 3500, "INFY": 1850,
        "HCLTECH": 1650, "WIPRO": 620, "RELIANCE": 1310, "ONGC": 270,
        "NTPC": 360, "POWERGRID": 320, "MARUTI": 12500, "TATAMOTORS": 950,
        "SUNPHARMA": 1740, "DRREDDY": 6200, "CIPLA": 1540, "APOLLOHOSP": 6900,
        "TATASTEEL": 155, "JSWSTEEL": 980, "HINDALCO": 660, "COALINDIA": 455,
        "HINDUNILVR": 2350, "ITC": 465, "NESTLEIND": 2320, "LT": 3650,
        "ADANIENT": 2450, "BHARTIARTL": 1860, "TITAN": 3400, "DLF": 920,
        "ULTRACEMCO": 11500, "BEL": 285, "HAL": 4200, "IRCTC": 820,
        "ZOMATO": 245, "TRENT": 6200, "DMART": 4100, "BAJAJ-AUTO": 9200,
    }
    bp = base_price or price_map.get(sym, rng.uniform(300, 5000))

    # Simulate price walk with trend + noise
    closes = [bp]
    trend = rng.uniform(-0.002, 0.003)
    vol_base = bp * 0.015

    for _ in range(days - 1):
        drift = trend + np_rng.normal(0, 0.001)
        change = np_rng.normal(drift, vol_base / bp)
        closes.append(closes[-1] * (1 + change))

    rows = []
    for c in closes:
        spread = c * rng.uniform(0.005, 0.022)
        high = c + spread * rng.uniform(0.3, 1.0)
        low = c - spread * rng.uniform(0.3, 1.0)
        open_ = rng.uniform(low, high)
        vol = int(rng.uniform(500_000, 8_000_000))
        rows.append({"open": open_, "high": high, "low": low, "close": c, "volume": vol})

    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════
#  SMC ENGINE
# ══════════════════════════════════════════════════════════════════════
def compute_smc(df: pd.DataFrame) -> dict:
    """
    Full SMC pattern detection from OHLCV DataFrame.
    Returns dict with patterns, signals, smcScore, and price metrics.
    """
    if df is None or len(df) < 15:
        return None

    n = len(df)
    opens  = df["open"].values
    highs  = df["high"].values
    lows   = df["low"].values
    closes = df["close"].values
    vols   = df["volume"].values

    signals    = []
    smc_score  = 0

    # ── Swing High/Low detection (ZigZag) ──
    def swing_highs(period=4):
        out = []
        for i in range(period, n - period):
            window = highs[i - period: i + period + 1]
            if highs[i] == window.max():
                out.append({"idx": i, "price": highs[i]})
        return out

    def swing_lows(period=4):
        out = []
        for i in range(period, n - period):
            window = lows[i - period: i + period + 1]
            if lows[i] == window.min():
                out.append({"idx": i, "price": lows[i]})
        return out

    s_highs = swing_highs()
    s_lows  = swing_lows()

    # ── 1. Break of Structure (BOS) ──
    if s_highs:
        prev_sh = s_highs[-1]["price"]
        if closes[-1] > prev_sh:
            signals.append({"type": "BOS", "dir": "BULL", "label": "BOS↑",
                "desc": f"Bullish BOS — closed above swing high ₹{prev_sh:.2f}"})
            smc_score += 30

    if s_lows:
        prev_sl = s_lows[-1]["price"]
        if closes[-1] < prev_sl:
            signals.append({"type": "BOS", "dir": "BEAR", "label": "BOS↓",
                "desc": f"Bearish BOS — closed below swing low ₹{prev_sl:.2f}"})
            smc_score -= 30

    # ── 2. Change of Character (CHoCH) ──
    if len(s_highs) >= 2 and len(s_lows) >= 2:
        h1, h2 = s_highs[-2]["price"], s_highs[-1]["price"]
        l1, l2 = s_lows[-2]["price"],  s_lows[-1]["price"]
        if h2 > h1 and l2 > l1 and closes[-1] < l2:
            signals.append({"type": "CHoCH", "dir": "BEAR", "label": "CHoCH↓",
                "desc": f"Uptrend broken — first lower low at ₹{closes[-1]:.2f}"})
            smc_score -= 22
        if h2 < h1 and l2 < l1 and closes[-1] > h2:
            signals.append({"type": "CHoCH", "dir": "BULL", "label": "CHoCH↑",
                "desc": f"Downtrend broken — first higher high at ₹{closes[-1]:.2f}"})
            smc_score += 22

    # ── 3. Order Block ──
    for i in range(max(0, n - 15), n - 3):
        c_open, c_close, c_low, c_high = opens[i], closes[i], lows[i], highs[i]
        # Bullish OB: bearish candle before strong rally
        if c_close < c_open:
            rally = [(opens[j], closes[j]) for j in range(i+1, min(i+4, n))]
            if len(rally) == 3 and all(c > o for o, c in rally):
                rise = (rally[-1][1] - c_close) / c_close
                if rise > 0.012 and lows[-1] <= c_high and highs[-1] >= c_low:
                    signals.append({"type": "OB", "dir": "BULL", "label": "Bull OB 📦",
                        "desc": f"Bullish OB ₹{c_low:.2f}–₹{c_high:.2f} retesting"})
                    smc_score += 28
                    break
        # Bearish OB: bullish candle before strong drop
        if c_close > c_open:
            drop = [(opens[j], closes[j]) for j in range(i+1, min(i+4, n))]
            if len(drop) == 3 and all(c < o for o, c in drop):
                fall = (c_close - drop[-1][1]) / c_close
                if fall > 0.012 and lows[-1] <= c_high and highs[-1] >= c_low:
                    signals.append({"type": "OB", "dir": "BEAR", "label": "Bear OB 📦",
                        "desc": f"Bearish OB ₹{c_low:.2f}–₹{c_high:.2f} supply"})
                    smc_score -= 25
                    break

    # ── 4. Fair Value Gap (FVG) ──
    for i in range(max(0, n - 20), n - 2):
        c1_high, c1_low = highs[i], lows[i]
        c3_low,  c3_high = lows[i+2],  highs[i+2]
        if c3_low > c1_high and (c3_low - c1_high) / c1_high > 0.003:
            in_gap = c1_high < closes[-1] < c3_low
            signals.append({"type": "FVG", "dir": "BULL", "label": "FVG↑ 🕳️",
                "desc": f"Bullish FVG ₹{c1_high:.2f}–₹{c3_low:.2f}{' (price in gap)' if in_gap else ''}"})
            smc_score += 18 if in_gap else 10
            break
        if c3_high < c1_low and (c1_low - c3_high) / c1_low > 0.003:
            in_gap = c3_high < closes[-1] < c1_low
            signals.append({"type": "FVG", "dir": "BEAR", "label": "FVG↓ 🕳️",
                "desc": f"Bearish FVG ₹{c3_high:.2f}–₹{c1_low:.2f}{' (price in gap)' if in_gap else ''}"})
            smc_score -= 15 if in_gap else 8
            break

    # ── 5. Liquidity Grab / Stop Hunt ──
    r20_high = highs[-20:-1].max() if n >= 20 else highs[:-1].max()
    r20_low  = lows[-20:-1].min()  if n >= 20 else lows[:-1].min()
    mid_last = (lows[-1] + highs[-1]) / 2
    if lows[-1] < r20_low and closes[-1] > mid_last:
        signals.append({"type": "LIQ", "dir": "BULL", "label": "LiqGrab↑ 💧",
            "desc": f"Buy-side stop hunt below ₹{r20_low:.2f} — bullish reversal"})
        smc_score += 25
    if highs[-1] > r20_high and closes[-1] < mid_last:
        signals.append({"type": "LIQ", "dir": "BEAR", "label": "LiqGrab↓ 💧",
            "desc": f"Sell-side stop hunt above ₹{r20_high:.2f} — bearish reversal"})
        smc_score -= 22

    # ── 6. Volume Imbalance ──
    avg_vol  = vols[-20:].mean() if n >= 20 else vols.mean()
    vol_ratio = vols[-1] / avg_vol if avg_vol > 0 else 1.0
    if vol_ratio > 1.8:
        if closes[-1] > opens[-1]:
            signals.append({"type": "VOL", "dir": "BULL", "label": f"Vol {vol_ratio:.1f}x 📊",
                "desc": f"Institutional buying — {vol_ratio:.1f}x avg volume"})
            smc_score += 15
        else:
            signals.append({"type": "VOL", "dir": "BEAR", "label": f"Vol {vol_ratio:.1f}x 📊",
                "desc": f"Institutional selling — {vol_ratio:.1f}x avg volume"})
            smc_score -= 12

    # ── 7. Discount / Premium Zone ──
    r_high = highs[-20:].max() if n >= 20 else highs.max()
    r_low  = lows[-20:].min()  if n >= 20 else lows.min()
    eq     = (r_high + r_low) / 2
    if closes[-1] < eq * 0.995 and smc_score > 0:
        pct = (eq - closes[-1]) / eq * 100
        signals.append({"type": "ZONE", "dir": "BULL", "label": "Discount🟢",
            "desc": f"Discount zone — {pct:.1f}% below equilibrium ₹{eq:.2f}"})
        smc_score += 10
    if closes[-1] > eq * 1.005 and smc_score < 0:
        pct = (closes[-1] - eq) / eq * 100
        signals.append({"type": "ZONE", "dir": "BEAR", "label": "Premium🔴",
            "desc": f"Premium zone — {pct:.1f}% above equilibrium"})
        smc_score -= 8

    # ── Confluence bonus ──
    bull_sigs = sum(1 for s in signals if s["dir"] == "BULL")
    bear_sigs = sum(1 for s in signals if s["dir"] == "BEAR")
    if abs(bull_sigs - bear_sigs) >= 2:
        smc_score += 10 if bull_sigs > bear_sigs else -10

    smc_score = max(-100, min(100, round(smc_score)))

    pct_change = ((closes[-1] - closes[-2]) / closes[-2] * 100) if len(closes) > 1 else 0

    return {
        "patterns":    [s["label"] for s in signals],
        "signals":     signals,
        "smcScore":    smc_score,
        "lastClose":   round(float(closes[-1]), 2),
        "prevClose":   round(float(closes[-2]), 2) if len(closes) > 1 else 0,
        "pctChange":   round(float(pct_change), 2),
        "high":        round(float(highs[-1]), 2),
        "low":         round(float(lows[-1]), 2),
        "open":        round(float(opens[-1]), 2),
        "volume":      int(vols[-1]),
        "avgVol":      int(avg_vol),
        "volRatio":    round(float(vol_ratio), 1),
        "dayRange":    round(float((highs[-1] - lows[-1]) / lows[-1] * 100), 2),
        "bullSignals": bull_sigs,
        "bearSignals": bear_sigs,
        "equilibrium": round(float(eq), 2),
        "rangeHigh":   round(float(r_high), 2),
        "rangeLow":    round(float(r_low), 2),
    }


# ══════════════════════════════════════════════════════════════════════
#  MAIN SCAN RUNNER
# ══════════════════════════════════════════════════════════════════════
def run_scan(stocks: list, demo: bool = False, verbose: bool = True) -> list:
    """Scan a list of stocks. Returns list of result dicts."""
    results = []
    total = len(stocks)

    for idx, stock in enumerate(stocks):
        sym  = stock["sym"]
        pct  = int((idx + 1) / total * 100)
        bar  = "█" * (pct // 5) + "░" * (20 - pct // 5)
        if verbose:
            print(f"\r  [{bar}] {pct:3d}%  {sym:<14}", end="", flush=True)

        try:
            if demo:
                df = generate_demo_ohlcv(sym)
            else:
                df = fetch_ohlcv(stock["yf"])

            smc = compute_smc(df)
            result = {**stock, "smc": smc, "smcScore": smc["smcScore"] if smc else 0, "error": None}

            if verbose and smc:
                sc = smc["smcScore"]
                pats = " ".join(smc["patterns"][:2]) if smc["patterns"] else "—"
                print(f"\r  ✓ {sym:<14} Score: {sc:+4d}  {pats:<30}", flush=True)

        except Exception as e:
            result = {**stock, "smc": None, "smcScore": -999, "error": str(e)}
            if verbose:
                print(f"\r  ✗ {sym:<14} {str(e)[:40]}", flush=True)

        results.append(result)
        if not demo:
            time.sleep(0.15)  # rate limit buffer

    if verbose:
        print()
    return results


# ══════════════════════════════════════════════════════════════════════
#  HTML GENERATOR
# ══════════════════════════════════════════════════════════════════════
def sentiment_label(score: int) -> tuple:
    if score >= 50:  return "STRONG BULL", "#00e5a0"
    if score >= 20:  return "BULLISH",      "#4ade80"
    if score >= -10: return "NEUTRAL",      "#f5c842"
    if score >= -40: return "BEARISH",      "#f97316"
    return "STRONG BEAR", "#f56060"

def sig_icon(t: str) -> str:
    return {"BOS":"⚡","CHoCH":"🔄","OB":"📦","FVG":"🕳️","LIQ":"💧","VOL":"📊","ZONE":"⚖️"}.get(t, "●")

def chip_class(label: str) -> str:
    if any(x in label for x in ["↑","Bull","Discount"]): return "chip-b"
    if any(x in label for x in ["↓","Bear","Premium"]):  return "chip-r"
    return "chip-n"


def build_html(results: list, scan_meta: dict) -> str:
    valid   = [r for r in results if r["smc"] and r["smcScore"] != -999]
    errors  = [r for r in results if r.get("error")]
    bull    = sum(1 for r in valid if r["smcScore"] >= 20)
    bear    = sum(1 for r in valid if r["smcScore"] <= -20)
    strong  = sum(1 for r in valid if r["smcScore"] >= 50)
    avg_sc  = round(sum(r["smcScore"] for r in valid) / len(valid)) if valid else 0
    sorted_r = sorted(valid, key=lambda r: r["smcScore"], reverse=True)

    # ── Build rows HTML ──
    rows_html = ""
    for i, r in enumerate(sorted_r):
        rank = i + 1
        smc  = r["smc"]
        sent_label, sent_color = sentiment_label(r["smcScore"])
        up    = smc["pctChange"] >= 0
        chg_c = "#00e5a0" if up else "#f56060"
        sc_c  = "#00e5a0" if r["smcScore"] >= 0 else "#f56060"
        rank_icon = ["🥇","🥈","🥉"][rank-1] if rank <= 3 else f"#{rank}"

        chips_html = "".join(
            f'<span class="chip {chip_class(p)}">{p}</span>'
            for p in smc["patterns"][:4]
        ) if smc["patterns"] else '<span class="chip chip-n">NO SIGNAL</span>'

        sig_rows = "".join(
            f'<div class="sig-row"><span class="sig-icon">{sig_icon(s["type"])}</span>'
            f'<span class="sig-txt" style="color:{"#00e5a0" if s["dir"]=="BULL" else "#f56060" if s["dir"]=="BEAR" else "#f5c842"}">'
            f'{s["desc"]}</span></div>'
            for s in smc["signals"]
        ) if smc["signals"] else '<div style="color:#304560;font-size:11px">No SMC confluence detected</div>'

        mini_stats = "".join(
            f'<div class="ms-card"><div class="ms-lbl">{l}</div><div class="ms-val" style="color:{c}">{v}</div></div>'
            for l, v, c in [
                ("SMC Score",    f'{r["smcScore"]:+d}', sc_c),
                ("Equilibrium",  f'₹{smc["equilibrium"]}', "#2d7ff9"),
                ("Day High",     f'₹{smc["high"]}', "#00e5a0"),
                ("Day Low",      f'₹{smc["low"]}', "#f56060"),
                ("Vol Ratio",    f'{smc["volRatio"]}x', "#f5c842" if float(smc["volRatio"]) >= 1.8 else "#304560"),
                ("Day Range",    f'{smc["dayRange"]}%', "#9d7cfc"),
                ("Bull Signals", smc["bullSignals"],   "#00e5a0"),
                ("Bear Signals", smc["bearSignals"],   "#f56060"),
            ]
        )

        rows_html += f"""
        <div class="result-row" id="row-{r['sym']}" data-score="{r['smcScore']}"
             data-sector="{r['sector']}" data-sent="{'BULL' if r['smcScore']>=20 else 'BEAR' if r['smcScore']<=-20 else 'NEUTRAL'}">
          <div class="row-main" onclick="toggleRow('{r['sym']}')">
            <div class="rank">{rank_icon}</div>
            <div class="col-sym">
              <div class="sym">{r['sym']}</div>
              <div class="sec-tag">{r['sector']} · {r['lot']}</div>
            </div>
            <div class="score" style="color:{sc_c}">{r['smcScore']:+d}</div>
            <div class="col-chips">{chips_html}</div>
            <div class="col-price">
              <div class="price">₹{smc['lastClose']}</div>
              <div class="pct-chg" style="color:{chg_c}">{'+' if up else ''}{smc['pctChange']}%</div>
            </div>
            <div class="sent-badge" style="background:{sent_color}18;color:{sent_color};border:1px solid {sent_color}30">{sent_label}</div>
            <div class="vol-cell" style="color:{'#f5c842' if float(smc['volRatio'])>=1.8 else '#304560'}">{smc['volRatio']}x</div>
            <div class="expand-icon" id="icon-{r['sym']}">▼</div>
          </div>
          <div class="row-detail" id="detail-{r['sym']}" style="display:none">
            <div class="detail-grid">
              <div>
                <div class="detail-title">SMC Signals ({len(smc['signals'])} detected)</div>
                <div class="sig-list">{sig_rows}</div>
              </div>
              <div class="mini-stats-grid">{mini_stats}</div>
            </div>
          </div>
        </div>"""

    # ── Error rows ──
    err_html = ""
    if errors:
        err_html = f'<div style="font-family:monospace;font-size:10px;color:#304560;padding:8px 12px;margin-top:8px">' \
                   f'⚠ {len(errors)} stocks failed to fetch: {", ".join(r["sym"] for r in errors[:10])}{"..." if len(errors)>10 else ""}</div>'

    scan_time_str = scan_meta.get("scan_time", datetime.now().strftime("%d %b %Y, %I:%M %p"))
    mode_str = "DEMO DATA" if scan_meta.get("demo") else "LIVE YAHOO FINANCE"
    total_scanned = len(valid)
    sectors = sorted(set(r["sector"] for r in valid))

    sector_buttons = "".join(
        f'<button class="fb" onclick="filterSector(this,&quot;{s}&quot;)">{s}</button>'
        for s in sectors
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NSE F&O SMC Scanner — {scan_time_str}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}
:root{{
  --bg:#04060c;--s1:#080c18;--s2:#0b1020;--b1:#131d2e;--b2:#1a2840;
  --tx:#c8daf5;--mu:#304560;--dm:#1a2535;
  --g:#00e5a0;--b:#2d7ff9;--y:#f5c842;--r:#f56060;--o:#f97316;--p:#9d7cfc;
  --mono:'JetBrains Mono',monospace;--dis:'Orbitron',monospace;--body:'Rajdhani',sans-serif;
}}
html{{scroll-behavior:smooth;}}
body{{background:var(--bg);font-family:var(--body);color:var(--tx);min-height:100vh;font-size:15px;}}
body::after{{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;
  background:repeating-linear-gradient(0deg,transparent,transparent 3px,rgba(0,229,160,.006) 3px,rgba(0,229,160,.006) 4px);}}
.wrap{{max-width:1200px;margin:0 auto;padding:14px 12px 60px;position:relative;z-index:1;}}

/* HEADER */
.hdr{{text-align:center;padding:24px 0 18px;border-bottom:1px solid var(--b1);margin-bottom:18px;
  background:radial-gradient(ellipse 70% 100% at 50% 0%,rgba(45,127,249,.05) 0%,transparent 70%);}}
.badge{{font-family:var(--mono);font-size:9px;letter-spacing:.2em;color:var(--g);
  border:1px solid rgba(0,229,160,.2);padding:3px 10px;border-radius:20px;display:inline-flex;align-items:center;gap:5px;margin-bottom:8px;}}
.dot{{width:6px;height:6px;border-radius:50%;background:var(--g);}}
h1{{font-family:var(--dis);font-size:clamp(16px,4vw,36px);font-weight:900;letter-spacing:.1em;
  background:linear-gradient(90deg,#fff 0%,#2d7ff9 35%,#00e5a0 70%,#9d7cfc 100%);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}}
.hdr-sub{{font-family:var(--mono);font-size:10px;color:var(--mu);letter-spacing:.08em;margin-top:5px;line-height:1.7;}}
.scan-meta{{display:flex;justify-content:center;gap:20px;margin-top:10px;flex-wrap:wrap;}}
.meta-item{{font-family:var(--mono);font-size:9px;color:var(--mu);letter-spacing:.1em;
  padding:3px 10px;border:1px solid var(--b2);border-radius:4px;}}
.meta-item span{{color:var(--g);font-weight:600;}}

/* STATS */
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin-bottom:16px;}}
.stat{{background:var(--s1);border:1px solid var(--b1);border-radius:8px;padding:10px 12px;text-align:center;}}
.stat-lbl{{font-family:var(--mono);font-size:8px;color:var(--mu);text-transform:uppercase;letter-spacing:.14em;margin-bottom:4px;}}
.stat-val{{font-family:var(--dis);font-size:22px;font-weight:700;}}

/* CONTROLS */
.controls{{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px;}}
.ctrl-label{{font-family:var(--mono);font-size:8px;color:var(--mu);letter-spacing:.14em;text-transform:uppercase;white-space:nowrap;}}
.fb{{padding:6px 12px;border-radius:5px;border:1px solid var(--b2);background:var(--s1);
  color:var(--mu);font-family:var(--mono);font-size:9px;letter-spacing:.07em;cursor:pointer;
  transition:all .14s;text-transform:uppercase;white-space:nowrap;}}
.fb:hover,.fb.on{{border-color:var(--b);color:var(--b);background:rgba(45,127,249,.07);}}
.search-box{{padding:7px 13px;border-radius:5px;border:1px solid var(--b2);background:var(--s1);
  color:var(--tx);font-family:var(--mono);font-size:11px;outline:none;transition:border-color .14s;
  min-width:150px;}}
.search-box:focus{{border-color:var(--b);}}
.search-box::placeholder{{color:var(--mu);}}

/* TABLE HEADER */
.tbl-head{{display:grid;grid-template-columns:42px 130px 80px 1fr 100px 130px 80px 28px;
  gap:8px;padding:7px 12px;font-family:var(--mono);font-size:8px;text-transform:uppercase;
  letter-spacing:.12em;color:var(--mu);border-bottom:1px solid var(--b1);margin-bottom:4px;}}

/* RESULT ROWS */
.results{{display:flex;flex-direction:column;gap:5px;}}
.result-row{{background:var(--s1);border:1px solid var(--b1);border-radius:8px;overflow:hidden;}}
.row-main{{display:grid;grid-template-columns:42px 130px 80px 1fr 100px 130px 80px 28px;
  gap:8px;padding:10px 12px;align-items:center;cursor:pointer;transition:background .14s;}}
.row-main:hover{{background:var(--s2);}}
.rank{{font-family:var(--dis);font-size:11px;color:var(--mu);text-align:center;}}
.sym{{font-family:var(--dis);font-size:14px;font-weight:700;color:#fff;letter-spacing:.04em;}}
.sec-tag{{font-family:var(--mono);font-size:8px;color:var(--mu);margin-top:2px;letter-spacing:.05em;}}
.score{{font-family:var(--dis);font-size:18px;font-weight:900;}}
.col-chips{{display:flex;flex-wrap:wrap;gap:3px;}}
.chip{{font-family:var(--mono);font-size:8px;padding:2px 6px;border-radius:3px;font-weight:600;letter-spacing:.04em;white-space:nowrap;}}
.chip-b{{background:rgba(0,229,160,.1);color:#00e5a0;border:1px solid rgba(0,229,160,.2);}}
.chip-r{{background:rgba(245,96,96,.1);color:#f56060;border:1px solid rgba(245,96,96,.2);}}
.chip-n{{background:rgba(245,200,66,.08);color:#f5c842;border:1px solid rgba(245,200,66,.14);}}
.price{{font-family:var(--mono);font-size:13px;font-weight:600;}}
.pct-chg{{font-family:var(--mono);font-size:10px;margin-top:2px;}}
.sent-badge{{padding:5px 9px;border-radius:5px;font-family:var(--dis);font-size:8px;font-weight:700;letter-spacing:.06em;text-align:center;white-space:nowrap;}}
.vol-cell{{font-family:var(--mono);font-size:9px;text-align:right;}}
.expand-icon{{color:var(--mu);font-size:10px;text-align:center;font-family:var(--mono);transition:transform .18s;}}

/* DETAIL */
.row-detail{{border-top:1px solid var(--b1);padding:14px 12px;background:rgba(4,6,12,.7);}}
.detail-grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:0;}}
@media(max-width:640px){{.detail-grid,.tbl-head,.row-main{{grid-template-columns:1fr;}}}}
.detail-title{{font-family:var(--mono);font-size:8px;color:var(--mu);text-transform:uppercase;letter-spacing:.14em;margin-bottom:8px;}}
.sig-list{{display:flex;flex-direction:column;gap:6px;}}
.sig-row{{display:flex;gap:7px;align-items:flex-start;}}
.sig-icon{{font-size:13px;flex-shrink:0;}}
.sig-txt{{font-family:var(--mono);font-size:10px;line-height:1.5;}}
.mini-stats-grid{{display:grid;grid-template-columns:1fr 1fr;gap:6px;}}
.ms-card{{background:var(--s2);border:1px solid var(--b1);border-radius:5px;padding:7px 9px;}}
.ms-lbl{{font-family:var(--mono);font-size:7px;color:var(--mu);text-transform:uppercase;letter-spacing:.12em;margin-bottom:2px;}}
.ms-val{{font-family:var(--mono);font-size:12px;font-weight:600;}}

/* SECTOR BARS */
.sector-section{{background:var(--s1);border:1px solid var(--b1);border-radius:10px;padding:14px 16px;margin-bottom:14px;}}
.sector-title{{font-family:var(--mono);font-size:9px;color:var(--mu);text-transform:uppercase;letter-spacing:.16em;margin-bottom:12px;}}
.sector-bars{{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;}}
.sector-bar{{display:flex;flex-direction:column;gap:4px;}}
.sb-label{{display:flex;justify-content:space-between;font-family:var(--mono);font-size:9px;}}
.sb-track{{height:5px;background:var(--b2);border-radius:3px;overflow:hidden;}}
.sb-fill{{height:100%;border-radius:3px;}}

/* DISCLAIMER */
.disclaimer{{text-align:center;font-family:var(--mono);font-size:9px;color:#0f1c2a;margin-top:32px;line-height:2;letter-spacing:.04em;}}

/* PRINT */
@media print{{body{{background:#fff;color:#000;}} .hdr,.stats,.controls,.disclaimer{{color:#000;}}}}

/* SCROLLBAR */
::-webkit-scrollbar{{width:4px;height:4px;}}
::-webkit-scrollbar-track{{background:var(--b1);}}
::-webkit-scrollbar-thumb{{background:var(--b2);border-radius:2px;}}
</style>
</head>
<body>
<div class="wrap">

  <!-- HEADER -->
  <div class="hdr">
    <div class="badge"><span class="dot"></span>NSE F&O · SMC SCANNER · PYTHON</div>
    <h1>NSE F&O SMC INSTITUTIONAL SCANNER</h1>
    <div class="hdr-sub">
      Smart Money Concepts · Order Blocks · FVG · BOS · CHoCH · Liquidity Grabs · Volume Imbalance<br>
      Data Source: {mode_str} · Scan: {scan_time_str}
    </div>
    <div class="scan-meta">
      <div class="meta-item">STOCKS SCANNED <span>{total_scanned}</span></div>
      <div class="meta-item">MODE <span>{mode_str}</span></div>
      <div class="meta-item">GENERATED <span>{scan_time_str}</span></div>
    </div>
  </div>

  <!-- STATS -->
  <div class="stats">
    <div class="stat"><div class="stat-lbl">Scanned</div><div class="stat-val" style="color:var(--b)">{total_scanned}</div></div>
    <div class="stat"><div class="stat-lbl">Bullish</div><div class="stat-val" style="color:var(--g)">{bull}</div></div>
    <div class="stat"><div class="stat-lbl">Bearish</div><div class="stat-val" style="color:var(--r)">{bear}</div></div>
    <div class="stat"><div class="stat-lbl">Strong Bull</div><div class="stat-val" style="color:var(--y)">{strong}</div></div>
    <div class="stat"><div class="stat-lbl">Avg Score</div><div class="stat-val" style="color:{'var(--g)' if avg_sc>=0 else 'var(--r)'}">{avg_sc:+d}</div></div>
    <div class="stat"><div class="stat-lbl">Errors</div><div class="stat-val" style="color:var(--mu)">{len(errors)}</div></div>
  </div>

  <!-- SECTOR BARS -->
  <div class="sector-section">
    <div class="sector-title">⚡ SECTOR SMART MONEY FLOW</div>
    <div class="sector-bars">
      {''.join(
        f'<div class="sector-bar">'
        f'<div class="sb-label"><span>{sec}</span><span style="color:{"var(--g)" if avg_sec>=0 else "var(--r)"}">avg {avg_sec:+d}</span></div>'
        f'<div class="sb-track"><div class="sb-fill" style="width:{min(100,max(0,(avg_sec+100)/2))}%;background:{"#00e5a0" if avg_sec>=0 else "#f56060"}"></div></div>'
        f'</div>'
        for sec in sectors
        for sec_stocks in [[r for r in valid if r["sector"]==sec]]
        for avg_sec in [round(sum(r["smcScore"] for r in sec_stocks)/len(sec_stocks)) if sec_stocks else 0]
      )}
    </div>
  </div>

  <!-- CONTROLS -->
  <div class="controls">
    <span class="ctrl-label">Filter:</span>
    <button class="fb on" onclick="filterSent(this,'ALL')">ALL</button>
    <button class="fb" onclick="filterSent(this,'BULL')">BULL</button>
    <button class="fb" onclick="filterSent(this,'BEAR')">BEAR</button>
    <button class="fb" onclick="filterStrong(this)">STRONG (≥50)</button>
    <input type="text" class="search-box" placeholder="Search symbol…" oninput="searchStocks(this.value)">
    <span class="ctrl-label" style="margin-left:auto">Sort:</span>
    <button class="fb on" onclick="sortResults(this,'score')">Score</button>
    <button class="fb" onclick="sortResults(this,'change')">% Change</button>
    <button class="fb" onclick="sortResults(this,'vol')">Volume</button>
  </div>
  <div class="controls" style="margin-bottom:14px;gap:4px">
    <span class="ctrl-label">Sector:</span>
    <button class="fb on" onclick="filterSector(this,'ALL')">ALL</button>
    {sector_buttons}
  </div>

  <!-- TABLE HEADER -->
  <div class="tbl-head">
    <div>#</div><div>STOCK</div><div>SCORE</div><div>SMC PATTERNS</div>
    <div>PRICE</div><div>SENTIMENT</div><div>VOLUME</div><div></div>
  </div>

  <!-- RESULTS -->
  <div class="results" id="results-container">
    {rows_html}
  </div>
  {err_html}

  <div class="disclaimer">
    DATA: {mode_str} · SMC PATTERNS COMPUTED VIA PYTHON BLACK-SCHOLES ENGINE · {total_scanned} NSE F&O STOCKS<br>
    FOR EDUCATIONAL PURPOSES ONLY · NOT SEBI REGISTERED RESEARCH · CONDUCT YOUR OWN DUE DILIGENCE
  </div>
</div>

<script>
// ── Toggle row detail ──
function toggleRow(sym) {{
  const det  = document.getElementById('detail-' + sym);
  const icon = document.getElementById('icon-' + sym);
  if (det.style.display === 'none') {{
    det.style.display = 'block';
    icon.style.transform = 'rotate(180deg)';
  }} else {{
    det.style.display = 'none';
    icon.style.transform = '';
  }}
}}

// ── Filter helpers ──
let activeFilters = {{ sent: 'ALL', sector: 'ALL', search: '', sort: 'score', strong: false }};

function applyFilters() {{
  const rows = document.querySelectorAll('.result-row');
  let visible = [];
  rows.forEach(row => {{
    const sent   = row.dataset.sent;
    const sector = row.dataset.sector;
    const sym    = row.querySelector('.sym').textContent.toLowerCase();
    const score  = parseInt(row.dataset.score);
    let show = true;
    if (activeFilters.strong && score < 50) show = false;
    else if (!activeFilters.strong && activeFilters.sent !== 'ALL' && sent !== activeFilters.sent) show = false;
    if (activeFilters.sector !== 'ALL' && sector !== activeFilters.sector) show = false;
    if (activeFilters.search && !sym.includes(activeFilters.search.toLowerCase())) show = false;
    row.style.display = show ? '' : 'none';
    if (show) visible.push(row);
  }});
  // Re-sort visible
  const container = document.getElementById('results-container');
  visible.sort((a, b) => {{
    if (activeFilters.sort === 'score')  return parseInt(b.dataset.score) - parseInt(a.dataset.score);
    return 0;
  }});
  visible.forEach(r => container.appendChild(r));
}}

function filterSent(btn, val) {{
  document.querySelectorAll('.controls .fb').forEach(b => {{ if(b.onclick.toString().includes('filterSent')) b.classList.remove('on'); }});
  btn.classList.add('on');
  activeFilters.sent = val;
  activeFilters.strong = false;
  applyFilters();
}}
function filterStrong(btn) {{
  document.querySelectorAll('.controls .fb').forEach(b => b.classList.remove('on'));
  btn.classList.add('on');
  activeFilters.strong = true;
  applyFilters();
}}
function filterSector(btn, val) {{
  document.querySelectorAll('.controls:nth-of-type(2) .fb').forEach(b => b.classList.remove('on'));
  btn.classList.add('on');
  activeFilters.sector = val;
  applyFilters();
}}
function searchStocks(val) {{
  activeFilters.search = val;
  applyFilters();
}}
function sortResults(btn, val) {{
  document.querySelectorAll('.controls .fb').forEach(b => {{ if(b.onclick.toString().includes('sortResults')) b.classList.remove('on'); }});
  btn.classList.add('on');
  activeFilters.sort = val;
  applyFilters();
}}
</script>
</body>
</html>"""


# ══════════════════════════════════════════════════════════════════════
#  FLASK SERVER (optional)
# ══════════════════════════════════════════════════════════════════════
def run_flask_server(results: list, scan_meta: dict, port: int = 5000):
    try:
        from flask import Flask, send_file
        import io
    except ImportError:
        print("Flask not installed. Run: pip install flask")
        return

    app = Flask(__name__)
    html_content = build_html(results, scan_meta)

    @app.route("/")
    def index():
        return html_content

    @app.route("/refresh")
    def refresh():
        print("\n🔄 Refreshing scan data...")
        new_results = run_scan(FNO_STOCKS, demo=scan_meta.get("demo", False))
        new_meta = {**scan_meta, "scan_time": datetime.now().strftime("%d %b %Y, %I:%M %p")}
        return build_html(new_results, new_meta)

    print(f"\n🌐 Flask server running at http://localhost:{port}")
    print("   Press Ctrl+C to stop\n")
    webbrowser.open(f"http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)


# ══════════════════════════════════════════════════════════════════════
#  CLI ENTRY POINT
# ══════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(description="NSE F&O SMC Institutional Scanner")
    parser.add_argument("--top",    type=int,   default=None,  help="Scan top N stocks by index weight")
    parser.add_argument("--sector", type=str,   default=None,  help="Scan only this sector (e.g. Pharma)")
    parser.add_argument("--sym",    type=str,   default=None,  help="Comma-separated symbols (e.g. RELIANCE,TCS)")
    parser.add_argument("--demo",   action="store_true",       help="Use synthetic demo data (no internet)")
    parser.add_argument("--serve",  action="store_true",       help="Launch Flask web server")
    parser.add_argument("--port",   type=int,   default=5000,  help="Flask server port (default 5000)")
    parser.add_argument("--output", type=str,   default=None,  help="Save HTML to this file path")
    parser.add_argument("--open",   action="store_true",       help="Auto-open HTML in browser")
    args = parser.parse_args()

    print("""
╔══════════════════════════════════════════════════════════════╗
║    NSE F&O SMC INSTITUTIONAL SCANNER — Python Edition       ║
╚══════════════════════════════════════════════════════════════╝""")

    # Build stock list
    stock_list = FNO_STOCKS.copy()
    if args.sym:
        syms = [s.strip().upper() for s in args.sym.split(",")]
        stock_list = [s for s in FNO_STOCKS if s["sym"] in syms]
        print(f"  Scanning {len(stock_list)} specified stocks: {', '.join(syms)}")
    elif args.sector:
        stock_list = [s for s in FNO_STOCKS if s["sector"].lower() == args.sector.lower()]
        print(f"  Scanning {len(stock_list)} stocks in sector: {args.sector}")
    elif args.top:
        stock_list = sorted(FNO_STOCKS, key=lambda s: s["weight"], reverse=True)[:args.top]
        print(f"  Scanning top {args.top} stocks by index weight")
    else:
        print(f"  Scanning all {len(stock_list)} F&O stocks")

    if args.demo:
        print("  Mode: DEMO (synthetic data — no internet required)")
    elif not YF_AVAILABLE:
        print("  ⚠  yfinance not installed — switching to demo mode")
        args.demo = True
    else:
        print("  Mode: LIVE (Yahoo Finance)")

    print(f"\n  Starting scan at {datetime.now().strftime('%I:%M %p')}...\n")
    start_t = time.time()
    results = run_scan(stock_list, demo=args.demo)
    elapsed = time.time() - start_t

    valid = [r for r in results if r["smc"]]
    bull  = sum(1 for r in valid if r["smcScore"] >= 20)
    bear  = sum(1 for r in valid if r["smcScore"] <= -20)
    top5  = sorted(valid, key=lambda r: r["smcScore"], reverse=True)[:5]

    print(f"\n  ✅ Scan complete in {elapsed:.1f}s")
    print(f"  📊 {len(valid)} scanned · {bull} bullish · {bear} bearish\n")
    print("  ── TOP 5 SMC SETUPS ──────────────────────────────")
    for r in top5:
        smc = r["smc"]
        pats = " ".join(smc["patterns"][:3]) if smc["patterns"] else "—"
        print(f"  {r['sym']:<14} Score: {r['smcScore']:+4d}  ₹{smc['lastClose']:<10.2f}  {pats}")
    print("  ──────────────────────────────────────────────────")

    scan_meta = {
        "scan_time": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "demo": args.demo,
        "elapsed": round(elapsed, 1),
    }

    # Save HTML
    out_path = args.output or f"smc_report_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
    html = build_html(results, scan_meta)
    Path(out_path).write_text(html, encoding="utf-8")
    print(f"\n  💾 HTML report saved: {out_path}")

    if args.open or not args.serve:
        abs_path = Path(out_path).resolve()
        print(f"  🌐 Opening in browser...")
        webbrowser.open(f"file://{abs_path}")

    if args.serve:
        run_flask_server(results, scan_meta, port=args.port)


if __name__ == "__main__":
    main()
