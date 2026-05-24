"""
Smart Money Concepts signal detection.

Every detector below returns a small dict describing whether the signal is
present *on the most recent bar* plus the structural levels we need later
(swing high/low, OB high/low, FVG bounds, ...).  The scanner consumes this
dict in scoring.py / trade_planner.py.

We intentionally keep the detectors simple and inspectable; SMC is more
about *structure* than precision, so we operate on confirmed swing pivots
rather than wick-by-wick analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

import numpy as np
import pandas as pd

from .config import FILTERS


# ---------------------------------------------------------------------------
# Swing-point detection
# ---------------------------------------------------------------------------
@dataclass
class Swing:
    idx: int
    price: float
    kind: str   # "H" or "L"


def find_swings(df: pd.DataFrame, lookback: int = FILTERS.swing_lookback) -> List[Swing]:
    """
    Classic fractal pivots: a high is a swing-high if it's the strict max
    of the window [-lookback, +lookback].  Same for lows.

    Returns chronologically-ordered Swing list.
    """
    highs = df["High"].values
    lows  = df["Low"].values
    n = len(df)
    swings: List[Swing] = []

    for i in range(lookback, n - lookback):
        window_h = highs[i - lookback : i + lookback + 1]
        window_l = lows[i - lookback : i + lookback + 1]
        if highs[i] == window_h.max() and (window_h == highs[i]).sum() == 1:
            swings.append(Swing(i, float(highs[i]), "H"))
        if lows[i] == window_l.min() and (window_l == lows[i]).sum() == 1:
            swings.append(Swing(i, float(lows[i]),  "L"))

    swings.sort(key=lambda s: s.idx)
    return swings


# ---------------------------------------------------------------------------
# BOS  /  CHoCH
# ---------------------------------------------------------------------------
def detect_bos_choch(df: pd.DataFrame, swings: List[Swing]) -> Dict[str, Any]:
    """
    Walk recent swings to find the most recent BOS and CHoCH.

    BOS-bull = current close breaks the most recent confirmed swing-high
               while structure was already up (HH/HL).
    CHoCH-bull = first higher-high after a series of lower-highs (the
               *change* of character from down -> up).
    Bearish counterparts mirror the logic.

    Returns flags + the broken level (used as invalidation reference).
    """
    out: Dict[str, Any] = {
        "BOS_BULL": False, "BOS_BEAR": False,
        "CHOCH_BULL": False, "CHOCH_BEAR": False,
        "bos_level": None, "choch_level": None,
    }
    if len(swings) < 4 or df.empty:
        return out

    last_close = float(df["Close"].iloc[-1])
    highs = [s for s in swings if s.kind == "H"]
    lows  = [s for s in swings if s.kind == "L"]
    if len(highs) < 2 or len(lows) < 2:
        return out

    # --- BOS --------------------------------------------------------------
    last_high = highs[-1]
    last_low  = lows[-1]
    if last_close > last_high.price:
        out["BOS_BULL"]  = True
        out["bos_level"] = last_high.price
    if last_close < last_low.price:
        out["BOS_BEAR"]  = True
        out["bos_level"] = last_low.price

    # --- CHoCH ------------------------------------------------------------
    # bullish CHoCH: prior trend made lower-highs, now we just printed a
    # higher-high vs the previous high.
    if len(highs) >= 3 and highs[-1].price > highs[-2].price > highs[-3].price * 0.999:
        # we need the *previous* leg to have been down (LH-LH or LL-LL)
        if highs[-3].price > highs[-2].price * 0.999 - 1e-9:
            pass  # this branch deliberately rare; rely on lows below
    if len(lows) >= 3 and len(highs) >= 2:
        prior_down = lows[-2].price < lows[-3].price and highs[-2].price < highs[-3].price
        if prior_down and last_close > highs[-2].price:
            out["CHOCH_BULL"] = True
            out["choch_level"] = lows[-1].price   # invalidation = recent low

    if len(highs) >= 3 and len(lows) >= 2:
        prior_up = highs[-2].price > highs[-3].price and lows[-2].price > lows[-3].price
        if prior_up and last_close < lows[-2].price:
            out["CHOCH_BEAR"] = True
            out["choch_level"] = highs[-1].price

    return out


# ---------------------------------------------------------------------------
# Order Blocks
# ---------------------------------------------------------------------------
def detect_order_blocks(df: pd.DataFrame, lookback: int = 30) -> Dict[str, Any]:
    """
    Bull OB = last bearish candle BEFORE an impulsive bullish move that broke
              structure.  We approximate: scan the last `lookback` bars and
              find the last red candle followed within 5 bars by a
              close > red-candle-high with body >= 1.2x ATR-equivalent.

    Bear OB = mirror.

    Returns OB high/low (the entry-retest zone) and a boolean flag.
    """
    out: Dict[str, Any] = {
        "BULL_OB": False, "BEAR_OB": False,
        "bull_ob_high": None, "bull_ob_low": None,
        "bear_ob_high": None, "bear_ob_low": None,
    }
    if len(df) < lookback + 5:
        return out

    window = df.iloc[-lookback:].reset_index(drop=True)
    body = (window["Close"] - window["Open"]).abs()
    avg_body = body.rolling(10).mean().bfill()

    for i in range(len(window) - 5):
        o, h, l, c = window.loc[i, ["Open", "High", "Low", "Close"]]
        # need a meaningful body
        if abs(c - o) < 0.3 * avg_body.iloc[i]:
            continue

        # --- Bullish OB --------------------------------------------------
        if c < o:  # red candle
            future = window.iloc[i + 1 : i + 6]
            if (future["Close"] > h).any() and not out["BULL_OB"]:
                impulse = future["Close"].max() - c
                if impulse >= 1.2 * avg_body.iloc[i]:
                    out["BULL_OB"] = True
                    out["bull_ob_high"] = float(h)
                    out["bull_ob_low"]  = float(l)

        # --- Bearish OB --------------------------------------------------
        if c > o:  # green candle
            future = window.iloc[i + 1 : i + 6]
            if (future["Close"] < l).any() and not out["BEAR_OB"]:
                impulse = c - future["Close"].min()
                if impulse >= 1.2 * avg_body.iloc[i]:
                    out["BEAR_OB"] = True
                    out["bear_ob_high"] = float(h)
                    out["bear_ob_low"]  = float(l)

    return out


# ---------------------------------------------------------------------------
# Discount / Premium zone (Fib 0.5)
# ---------------------------------------------------------------------------
def detect_zone(df: pd.DataFrame, swings: List[Swing]) -> Dict[str, Any]:
    """
    Tag the *current* close as being inside a discount zone (lower 50% of
    the most recent swing range) or premium zone (upper 50%).

    For SMC, a discount-zone retest is one of the highest-probability
    bullish setups when paired with CHoCH or Bull OB.
    """
    out = {
        "DISCOUNT_ZONE": False, "PREMIUM_ZONE": False,
        "range_high": None, "range_low": None,
    }
    if len(swings) < 2 or df.empty:
        return out

    # use the last swing-high and last swing-low to define the active range
    last_high = next((s for s in reversed(swings) if s.kind == "H"), None)
    last_low  = next((s for s in reversed(swings) if s.kind == "L"), None)
    if not last_high or not last_low:
        return out

    rng_h, rng_l = last_high.price, last_low.price
    if rng_h <= rng_l:
        return out
    mid = (rng_h + rng_l) / 2.0
    last_close = float(df["Close"].iloc[-1])

    out["range_high"] = rng_h
    out["range_low"]  = rng_l
    if last_close <= mid:
        out["DISCOUNT_ZONE"] = True
    if last_close >= mid:
        out["PREMIUM_ZONE"] = True
    return out


# ---------------------------------------------------------------------------
# Fair Value Gap
# ---------------------------------------------------------------------------
def detect_fvg(df: pd.DataFrame, lookback: int = 10) -> Dict[str, Any]:
    """
    Bullish FVG: 3-candle pattern where candle1.high < candle3.low (gap up).
    Bearish FVG: candle1.low > candle3.high (gap down).
    The gap region itself becomes a potential reaction zone.
    Only flagged if printed within `lookback` bars and not yet filled.
    """
    out = {"FVG_BULL": False, "FVG_BEAR": False,
           "fvg_bull_high": None, "fvg_bull_low": None,
           "fvg_bear_high": None, "fvg_bear_low": None}
    if len(df) < 4:
        return out

    window = df.iloc[-(lookback + 2):]
    rows = list(window.itertuples(index=False))
    last_close = float(df["Close"].iloc[-1])

    for i in range(len(rows) - 2):
        c1, c2, c3 = rows[i], rows[i + 1], rows[i + 2]

        # Bull FVG: c1.high < c3.low  → gap region [c1.high, c3.low]
        if c1.High < c3.Low and not out["FVG_BULL"]:
            gap_low, gap_high = c1.High, c3.Low
            # not yet filled if last_close > gap_high (still above) or
            # currently retesting inside the gap.
            if last_close >= gap_low:
                out["FVG_BULL"] = True
                out["fvg_bull_low"]  = float(gap_low)
                out["fvg_bull_high"] = float(gap_high)

        # Bear FVG: c1.low > c3.high
        if c1.Low > c3.High and not out["FVG_BEAR"]:
            gap_low, gap_high = c3.High, c1.Low
            if last_close <= gap_high:
                out["FVG_BEAR"] = True
                out["fvg_bear_low"]  = float(gap_low)
                out["fvg_bear_high"] = float(gap_high)

    return out


# ---------------------------------------------------------------------------
# Supply rejection (extra bearish kicker)
# ---------------------------------------------------------------------------
def detect_supply_rejection(df: pd.DataFrame, swings: List[Swing]) -> bool:
    """Recent close failed to hold above a former swing-high → supply hit."""
    if len(swings) < 2 or len(df) < 3:
        return False
    last_high = next((s for s in reversed(swings) if s.kind == "H"), None)
    if not last_high:
        return False
    recent = df.iloc[-3:]
    pierced = (recent["High"] > last_high.price).any()
    closed_below = float(recent["Close"].iloc[-1]) < last_high.price
    return bool(pierced and closed_below)


# ---------------------------------------------------------------------------
# Master detector
# ---------------------------------------------------------------------------
def detect_all(df: pd.DataFrame) -> Dict[str, Any]:
    """Run every SMC detector and merge the results into one flat dict."""
    swings = find_swings(df)
    out: Dict[str, Any] = {"swings": swings}
    out.update(detect_bos_choch(df, swings))
    out.update(detect_order_blocks(df))
    out.update(detect_zone(df, swings))
    out.update(detect_fvg(df))
    out["SUPPLY_REJECT"] = detect_supply_rejection(df, swings)
    return out
