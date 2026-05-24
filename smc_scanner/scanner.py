"""
End-to-end orchestration: data -> signals -> indicators -> score -> plan.

`scan_symbols` accepts:
    * a list of tickers (will fetch via yfinance), or
    * a dict of {symbol: DataFrame} for offline / pre-fetched usage.

DataFrames must have columns: Open / High / Low / Close / Volume on a
daily timeframe and a DatetimeIndex.
"""

from __future__ import annotations

from typing import Dict, List, Iterable, Union, Optional
import logging
import time

import pandas as pd

from .config import RUNTIME
from .indicators import attach_indicators
from .signals import detect_all
from .scoring import score_signals
from .multibagger import evaluate as eval_multibagger
from .trade_planner import build_plan, TradePlan


log = logging.getLogger("smc_scanner")
SymbolSource = Union[List[str], Dict[str, pd.DataFrame]]


# ---------------------------------------------------------------------------
def _fetch_yf(symbol: str, bars: int = RUNTIME.daily_lookback_bars) -> Optional[pd.DataFrame]:
    """Fetch daily OHLCV via yfinance (lazy import so it's optional)."""
    try:
        import yfinance as yf
    except ImportError as e:
        raise RuntimeError(
            "yfinance not installed. `pip install yfinance` or pass pre-fetched "
            "DataFrames via the data= argument."
        ) from e

    period = f"{max(bars, 250) + 50}d"
    df = yf.download(symbol, period=period, interval=RUNTIME.intraday_interval,
                     progress=False, auto_adjust=False)
    if df is None or df.empty:
        return None
    # yfinance >= 0.2 returns multi-index columns when group_by='ticker'
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    return df


def _detect_htf_alignment(df: pd.DataFrame) -> bool:
    """Quick check: 50d > 200d SMA == bullish HTF trend."""
    if len(df) < 200:
        return False
    sma50  = df["Close"].rolling(50).mean().iloc[-1]
    sma200 = df["Close"].rolling(200).mean().iloc[-1]
    return bool(sma50 > sma200)


# ---------------------------------------------------------------------------
def scan_one(symbol: str, df: pd.DataFrame) -> Optional[TradePlan]:
    """Run the full pipeline on a single symbol."""
    if df is None or df.empty or len(df) < 60:
        return None

    df_ind = attach_indicators(df)
    signals = detect_all(df_ind)
    rsi_val = float(df_ind["RSI"].iloc[-1])
    vol_spike = bool(df_ind["VOL_SPIKE"].iloc[-1])
    htf = _detect_htf_alignment(df_ind)

    breakdown = score_signals(signals, rsi_val, vol_spike, htf_aligned=htf)
    mb = eval_multibagger(df_ind)

    return build_plan(symbol, df_ind, signals, breakdown, mb)


# ---------------------------------------------------------------------------
def scan_symbols(source: SymbolSource,
                 include_avoid: bool = False,
                 sleep_between: float = 0.0) -> List[TradePlan]:
    """
    Scan a list of tickers (or pre-fetched frames) and return TradePlans
    sorted by score descending.

    Parameters
    ----------
    source         list[str] or {symbol: DataFrame}
    include_avoid  if False (default), drop AVOID-tagged plans
    sleep_between  pause between yf calls; useful when scanning >100 names
    """
    plans: List[TradePlan] = []

    if isinstance(source, dict):
        items: Iterable = source.items()
    else:
        items = ((s, None) for s in source)

    for symbol, df in items:
        try:
            if df is None:
                df = _fetch_yf(symbol)
                if sleep_between:
                    time.sleep(sleep_between)
            plan = scan_one(symbol, df)
            if not plan:
                continue
            if not include_avoid and plan.category == "AVOID":
                continue
            plans.append(plan)
        except Exception as exc:                 # don't kill the whole scan
            log.warning("scan_one(%s) failed: %s", symbol, exc)

    plans.sort(key=lambda p: p.score, reverse=True)
    return plans
