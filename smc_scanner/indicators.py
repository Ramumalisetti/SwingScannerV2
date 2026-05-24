"""
Lightweight technical indicators used as the SMC confirmation layer.

We deliberately implement RSI / ATR / volume in pure pandas / numpy so the
scanner has no hard dependency on TA-Lib.  All functions return a
pandas.Series indexed identically to the input frame.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import FILTERS


# ---------------------------------------------------------------------------
# RSI (Wilder)
# ---------------------------------------------------------------------------
def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI on a close-price series."""
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    # Wilder smoothing == EMA with alpha = 1/period
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    out = 100.0 - 100.0 / (1.0 + rs)
    return out.fillna(50.0)


# ---------------------------------------------------------------------------
# ATR (Wilder)
# ---------------------------------------------------------------------------
def atr(df: pd.DataFrame, period: int = FILTERS.atr_period) -> pd.Series:
    """Average True Range, Wilder smoothing."""
    high, low, close = df["High"], df["Low"], df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            (high - low).abs(),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


# ---------------------------------------------------------------------------
# Volume context
# ---------------------------------------------------------------------------
def volume_zscore(volume: pd.Series, lookback: int = FILTERS.volume_lookback) -> pd.Series:
    """How many sigmas is today's volume vs trailing window."""
    mean = volume.rolling(lookback).mean()
    std = volume.rolling(lookback).std(ddof=0).replace(0.0, np.nan)
    return ((volume - mean) / std).fillna(0.0)


def volume_spike(volume: pd.Series,
                 lookback: int = FILTERS.volume_lookback,
                 mult: float = FILTERS.volume_spike_mult) -> pd.Series:
    """Boolean series: True when today's volume >= mult * mean(lookback)."""
    avg = volume.rolling(lookback).mean()
    return volume >= (avg * mult)


# ---------------------------------------------------------------------------
# Convenience bundle
# ---------------------------------------------------------------------------
def attach_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with RSI / ATR / volume helpers attached."""
    out = df.copy()
    out["RSI"]            = rsi(out["Close"])
    out["ATR"]            = atr(out)
    out["VOL_Z"]          = volume_zscore(out["Volume"])
    out["VOL_SPIKE"]      = volume_spike(out["Volume"])
    return out
