"""
Long-term 'accumulation / breakout' detector.

Tags a stock as a multibagger watchlist candidate when:
  * higher timeframe shows HH/HL on rolling pivots (200d window)
  * recent 60-bar range squeezed into <= 18% width
  * latest bar breaks the squeeze on >= 2x average volume
  * volatility (ATR / price) was contracting before expansion
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any

import numpy as np
import pandas as pd

from .config import MULTIBAGGER, FILTERS
from .indicators import atr


@dataclass
class MultibaggerScore:
    is_candidate: bool
    quality: int          # 0-100
    reason: str


def evaluate(df: pd.DataFrame) -> MultibaggerScore:
    cfg = MULTIBAGGER
    if len(df) < max(cfg.htf_trend_lookback, cfg.consolidation_lookback) + 5:
        return MultibaggerScore(False, 0, "insufficient history")

    close = df["Close"]
    high  = df["High"]
    low   = df["Low"]
    vol   = df["Volume"]

    # --- trend (HH/HL on 200d) -------------------------------------------
    htf = df.iloc[-cfg.htf_trend_lookback:]
    rolling_max = htf["High"].rolling(20).max()
    rolling_min = htf["Low"].rolling(20).min()
    recent_max = float(rolling_max.iloc[-1])
    earlier_max = float(rolling_max.iloc[-60]) if len(rolling_max) >= 60 else float("nan")
    recent_min = float(rolling_min.iloc[-1])
    earlier_min = float(rolling_min.iloc[-60]) if len(rolling_min) >= 60 else float("nan")
    htf_uptrend = (recent_max > earlier_max) and (recent_min > earlier_min)

    # --- consolidation (60-bar squeeze) ----------------------------------
    box = df.iloc[-cfg.consolidation_lookback:]
    box_high = float(box["High"].max())
    box_low  = float(box["Low"].min())
    box_pct  = (box_high - box_low) / box_low if box_low > 0 else 1.0
    squeezed = box_pct <= cfg.consolidation_range_pct

    # --- volatility contraction ------------------------------------------
    atr_series = atr(df) / close
    atr_now    = float(atr_series.iloc[-1])
    atr_then   = float(atr_series.iloc[-cfg.consolidation_lookback])
    contracting = atr_now <= atr_then  # range tightening

    # --- breakout w/ volume ----------------------------------------------
    last_close = float(close.iloc[-1])
    breakout = last_close > box_high * 0.999
    avg_vol  = float(vol.rolling(cfg.consolidation_lookback).mean().iloc[-1])
    vol_pop  = float(vol.iloc[-1]) >= avg_vol * cfg.breakout_volume_mult

    score = 0
    score += 30 if htf_uptrend  else 0
    score += 25 if squeezed     else 0
    score += 15 if contracting  else 0
    score += 20 if breakout     else 0
    score += 10 if vol_pop      else 0

    is_candidate = score >= 60 and htf_uptrend and (squeezed or breakout)
    reason_bits = []
    if htf_uptrend: reason_bits.append("HH/HL on 200d")
    if squeezed:    reason_bits.append(f"squeeze {box_pct*100:.1f}%")
    if contracting: reason_bits.append("vol contracting")
    if breakout:    reason_bits.append("breakout printed")
    if vol_pop:     reason_bits.append("volume expansion")
    reason = ", ".join(reason_bits) or "no accumulation pattern"
    return MultibaggerScore(is_candidate, score, reason)
