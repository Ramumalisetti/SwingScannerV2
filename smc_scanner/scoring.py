"""
Weighted 0-100 scoring engine + smart-logic gating.

The score is *only* meaningful after the gating step: if the active
signal set isn't one of the allowed combinations (config.ALLOWED_*_COMBOS)
the trade is rejected outright -- single-signal and FVG-only setups
never make it through.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Any

from .config import (
    SIGNAL_WEIGHTS, SCORE_CAP,
    ALLOWED_BULL_COMBOS, ALLOWED_BEAR_COMBOS,
    MIN_STRONG_SIGNALS, FVG_STANDALONE_BLOCKED,
    FILTERS,
)


STRONG_BULL = {"DISCOUNT_ZONE", "CHOCH_BULL", "BULL_OB", "BOS_BULL"}
STRONG_BEAR = {"PREMIUM_ZONE", "CHOCH_BEAR", "BEAR_OB", "BOS_BEAR", "SUPPLY_REJECT"}


# ---------------------------------------------------------------------------
@dataclass
class ScoreBreakdown:
    direction: str            # "BULL", "BEAR" or "NONE"
    raw_points: int = 0
    score: int = 0            # capped 0-100
    confidence: int = 0       # alias of score, displayed as %
    triggers: List[str] = field(default_factory=list)
    bonuses: List[str] = field(default_factory=list)
    rejected_reason: str = ""

    @property
    def is_valid(self) -> bool:
        return self.direction != "NONE" and not self.rejected_reason


# ---------------------------------------------------------------------------
def _active(signals: Dict[str, Any], keys: set) -> List[str]:
    """Return the subset of `keys` that are truthy in `signals`."""
    return [k for k in keys if signals.get(k)]


def _combo_match(active: List[str], combos: Tuple[Tuple[str, ...], ...]) -> bool:
    """True if `active` is a superset of any allowed combo."""
    aset = set(active)
    return any(set(combo).issubset(aset) for combo in combos)


# ---------------------------------------------------------------------------
def score_signals(signals: Dict[str, Any],
                  rsi_value: float,
                  vol_spike: bool,
                  htf_aligned: bool = False) -> ScoreBreakdown:
    """
    Apply weights + gating rules and produce a ScoreBreakdown.

    Parameters
    ----------
    signals      output of signals.detect_all
    rsi_value    most recent RSI reading
    vol_spike    True if today's volume crossed FILTERS.volume_spike_mult
    htf_aligned  True if higher-timeframe trend agrees with the setup
    """

    # ----- decide candidate direction --------------------------------------
    bull_active = _active(signals, STRONG_BULL)
    bear_active = _active(signals, STRONG_BEAR)

    if not bull_active and not bear_active:
        # only FVG fired (or nothing): reject
        return ScoreBreakdown(direction="NONE",
                              rejected_reason="No strong SMC signals")

    direction = "BULL" if len(bull_active) >= len(bear_active) else "BEAR"
    strong_active = bull_active if direction == "BULL" else bear_active
    fvg_key = "FVG_BULL" if direction == "BULL" else "FVG_BEAR"
    fvg_present = bool(signals.get(fvg_key))
    combos = ALLOWED_BULL_COMBOS if direction == "BULL" else ALLOWED_BEAR_COMBOS

    # ----- gating ---------------------------------------------------------
    triggers = list(strong_active)
    if fvg_present:
        triggers.append(fvg_key)

    if FVG_STANDALONE_BLOCKED and triggers == [fvg_key]:
        return ScoreBreakdown(direction="NONE",
                              triggers=triggers,
                              rejected_reason="FVG-only setup blocked")

    if len(strong_active) < MIN_STRONG_SIGNALS:
        return ScoreBreakdown(direction="NONE",
                              triggers=triggers,
                              rejected_reason=(
                                  f"Need >= {MIN_STRONG_SIGNALS} strong signals, "
                                  f"got {len(strong_active)}"))

    if not _combo_match(triggers, combos):
        return ScoreBreakdown(direction="NONE",
                              triggers=triggers,
                              rejected_reason="Signal combo not in allowlist")

    # ----- weighted points ------------------------------------------------
    raw = sum(SIGNAL_WEIGHTS.get(k, 0) for k in triggers)
    bonuses: List[str] = []

    # RSI sweet-spot (only relevant for bullish entries)
    if direction == "BULL":
        if FILTERS.rsi_bull_sweet_low <= rsi_value <= FILTERS.rsi_bull_sweet_high:
            raw += SIGNAL_WEIGHTS["RSI_SWEET_SPOT"]
            bonuses.append("RSI 40-60 sweet-spot")
        elif rsi_value > FILTERS.rsi_overbought:
            # heavy penalty: chasing
            raw -= 12
            bonuses.append("RSI > 70 (penalty)")
    else:
        if rsi_value > FILTERS.rsi_overbought:
            raw += 4
            bonuses.append("RSI > 70 (bearish kicker)")

    if vol_spike:
        raw += SIGNAL_WEIGHTS["VOLUME_SPIKE"]
        bonuses.append("Volume spike (institutional)")

    if htf_aligned:
        raw += SIGNAL_WEIGHTS["HTF_TREND_ALIGN"]
        bonuses.append("HTF trend aligned")

    score = max(0, min(SCORE_CAP, int(round(raw))))

    return ScoreBreakdown(
        direction=direction,
        raw_points=raw,
        score=score,
        confidence=score,
        triggers=triggers,
        bonuses=bonuses,
    )


# ---------------------------------------------------------------------------
def explain(breakdown: ScoreBreakdown) -> str:
    """Human-readable 'why this trade' string."""
    if not breakdown.is_valid:
        return f"Rejected: {breakdown.rejected_reason or 'no setup'}"
    parts = []
    if breakdown.triggers:
        parts.append("Signals: " + " + ".join(breakdown.triggers))
    if breakdown.bonuses:
        parts.append("Filters: " + ", ".join(breakdown.bonuses))
    parts.append(f"Confidence {breakdown.confidence}%")
    return " | ".join(parts)
