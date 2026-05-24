"""
Convert a scored signal stack into an executable trade plan.

Outputs everything the trader needs for the order ticket:
    direction, entry, stop-loss, T1/T2/T3, R:R, classification,
    reasoning, options plan if bearish high-conviction.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional, List

import pandas as pd

from .config import THRESHOLDS, GEOMETRY, FILTERS
from .scoring import ScoreBreakdown, explain as explain_score
from .options_strategy import build_bear_put_spread, BearPutSpread
from .multibagger import MultibaggerScore


# ---------------------------------------------------------------------------
CATEGORIES = {
    "STRONG_POS":  "Strong Positional Buy",
    "BTST":        "BTST Candidate",
    "SWING":       "Swing / Trend Continuation",
    "MULTIBAGGER": "Multibagger Watch",
    "BEAR_OPT":    "Bearish High Conviction (Options)",
    "AVOID":       "Avoid / No Trade",
}

CATEGORY_BADGE = {
    "STRONG_POS":  "Strong Positional Buy",
    "BTST":        "BTST Candidate",
    "SWING":       "Swing / Trend Continuation",
    "MULTIBAGGER": "Multibagger Watch",
    "BEAR_OPT":    "Bearish Options Trade",
    "AVOID":       "Avoid",
}


@dataclass
class TradePlan:
    symbol:        str
    category:      str
    category_label:str
    direction:     str            # BULL / BEAR / NONE
    score:         int
    confidence:    int
    triggers:      List[str]      = field(default_factory=list)

    last_close:    float          = 0.0
    entry:         Optional[float]= None
    stop_loss:     Optional[float]= None
    target_1:      Optional[float]= None
    target_2:      Optional[float]= None
    target_3:      Optional[float]= None
    rr_t1:         Optional[float]= None
    rr_t2:         Optional[float]= None

    rsi:           Optional[float]= None
    atr:           Optional[float]= None
    vol_spike:     bool           = False

    reason:        str            = ""
    options_plan:  Optional[Dict[str, Any]] = None

    def to_row(self) -> Dict[str, Any]:
        d = asdict(self)
        return d


# ---------------------------------------------------------------------------
def _classify(direction: str,
              score: int,
              vol_spike: bool,
              multibagger: MultibaggerScore) -> str:
    """Map (direction, score, filters) -> category code."""
    if direction == "BULL":
        if score >= THRESHOLDS.strong_positional:
            return "STRONG_POS"
        if score >= THRESHOLDS.btst and vol_spike:
            return "BTST"
        if score >= THRESHOLDS.swing_buy:
            return "SWING"
        if multibagger.is_candidate and score >= THRESHOLDS.multibagger:
            return "MULTIBAGGER"
        if multibagger.is_candidate:
            return "MULTIBAGGER"
        return "AVOID"

    if direction == "BEAR":
        if score >= THRESHOLDS.bearish_strong:
            return "BEAR_OPT"
        return "AVOID"

    # No direction
    if multibagger.is_candidate:
        return "MULTIBAGGER"
    return "AVOID"


# ---------------------------------------------------------------------------
def _bull_entry_levels(df: pd.DataFrame,
                       signals: Dict[str, Any],
                       breakdown: ScoreBreakdown) -> Dict[str, float]:
    """
    Decide entry / SL using SMC structure first, ATR as backstop.

    Preferred entry sources (in priority order):
        1. Bull OB midpoint (retest)
        2. Discount-zone midpoint (retest of 0.5 fib)
        3. Last swing-low pullback
        4. Current close (breakout entry)

    Stop-loss is the deepest of:
        - structural invalidation (OB low, swing low)
        - entry - 1.5 * ATR
    """
    last_close = float(df["Close"].iloc[-1])
    atr_now    = float(df["ATR"].iloc[-1])
    entry      = last_close
    sl_options: List[float] = []

    if signals.get("BULL_OB"):
        ob_low  = signals["bull_ob_low"]
        ob_high = signals["bull_ob_high"]
        entry   = (ob_low + ob_high) / 2.0
        sl_options.append(ob_low * 0.995)

    elif signals.get("DISCOUNT_ZONE") and signals.get("range_low"):
        rng_l = signals["range_low"]
        rng_h = signals["range_high"]
        # entry mid-discount
        entry = rng_l + (rng_h - rng_l) * 0.25
        sl_options.append(rng_l * 0.995)

    if signals.get("choch_level"):
        sl_options.append(signals["choch_level"] * 0.995)
    if signals.get("bos_level"):
        sl_options.append(signals["bos_level"] * 0.995)

    sl_options.append(entry - FILTERS.atr_sl_mult * atr_now)

    sl = min([s for s in sl_options if s and s > 0], default=entry * 0.97)
    return {"entry": round(entry, 2), "stop_loss": round(sl, 2),
            "atr": round(atr_now, 2)}


# ---------------------------------------------------------------------------
def build_plan(symbol: str,
               df: pd.DataFrame,
               signals: Dict[str, Any],
               breakdown: ScoreBreakdown,
               multibagger: MultibaggerScore) -> TradePlan:

    last_close = float(df["Close"].iloc[-1])
    rsi_val    = float(df["RSI"].iloc[-1])
    atr_val    = float(df["ATR"].iloc[-1])
    vol_spike  = bool(df["VOL_SPIKE"].iloc[-1])

    category = _classify(breakdown.direction, breakdown.score,
                         vol_spike, multibagger)

    plan = TradePlan(
        symbol=symbol,
        category=category,
        category_label=CATEGORY_BADGE[category],
        direction=breakdown.direction,
        score=breakdown.score,
        confidence=breakdown.confidence,
        triggers=breakdown.triggers,
        last_close=round(last_close, 2),
        rsi=round(rsi_val, 1),
        atr=round(atr_val, 2),
        vol_spike=vol_spike,
        reason=explain_score(breakdown),
    )

    # --- bullish trade plan --------------------------------------------------
    if category in ("STRONG_POS", "BTST", "SWING"):
        levels = _bull_entry_levels(df, signals, breakdown)
        entry  = levels["entry"]
        sl     = levels["stop_loss"]
        risk   = max(0.01, entry - sl)

        t1 = round(entry * (1 + GEOMETRY.target_1_pct), 2)
        t2 = round(entry * (1 + GEOMETRY.target_2_pct), 2)
        t3 = round(entry * (1 + GEOMETRY.target_3_pct), 2)

        rr_t1 = round((t1 - entry) / risk, 2)
        rr_t2 = round((t2 - entry) / risk, 2)

        # If R:R to T1 is junk, demote
        if rr_t1 < GEOMETRY.min_rr_t1:
            plan.reason += f" | demoted: R:R {rr_t1} < {GEOMETRY.min_rr_t1}"
            plan.category = "AVOID"
            plan.category_label = CATEGORY_BADGE["AVOID"]
            return plan

        plan.entry      = entry
        plan.stop_loss  = sl
        plan.target_1   = t1
        plan.target_2   = t2
        plan.target_3   = t3
        plan.rr_t1      = rr_t1
        plan.rr_t2      = rr_t2

    # --- bearish high-conviction options plan -------------------------------
    elif category == "BEAR_OPT":
        horizon = "btst" if vol_spike and breakdown.score < 80 else "positional"
        spread = build_bear_put_spread(spot=last_close,
                                       confidence=breakdown.score,
                                       horizon=horizon)
        if spread:
            plan.options_plan = spread.to_dict()
            # cash levels = informational entry/SL on the spot (for chart)
            plan.entry     = round(last_close, 2)
            plan.stop_loss = round(last_close * 1.025, 2)   # 2.5% adverse move
            plan.target_1  = round(last_close * 0.97, 2)
            plan.target_2  = round(last_close * 0.95, 2)
            plan.target_3  = round(last_close * 0.92, 2)
            plan.rr_t1     = spread.risk_reward
            plan.rr_t2     = spread.risk_reward

    # --- multibagger watch (no execution levels) -----------------------------
    elif category == "MULTIBAGGER":
        plan.entry = round(last_close, 2)
        plan.stop_loss = round(last_close * 0.92, 2)   # wide invalidation
        plan.target_1 = round(last_close * 1.25, 2)
        plan.target_2 = round(last_close * 1.50, 2)
        plan.target_3 = round(last_close * 2.00, 2)
        plan.reason  += f" | Long-term: {multibagger.reason}"

    return plan
