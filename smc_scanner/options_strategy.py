"""
Bear Put Spread builder for high-conviction bearish setups.

We don't have a live option-chain feed inside the scanner, so we emit a
*tradeable plan* the user takes to their broker:

    Buy Put  (ATM / slightly ITM)
    Sell Put (~4% OTM)

Premiums are estimated from a simple IV-as-pct-of-spot heuristic
(config.OPTIONS.iv_premium_pct_*) so the user gets a realistic max-risk /
max-reward / breakeven.  Replace `_estimate_premium` if you wire in NSE
option-chain data later.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any

from .config import OPTIONS


@dataclass
class BearPutSpread:
    expiry_kind:    str        # "weekly" or "monthly"
    long_strike:    float
    short_strike:   float
    long_premium:   float
    short_premium:  float
    net_debit:      float      # max risk per share
    max_reward:     float      # (long-short) - debit
    breakeven:      float      # long_strike - net_debit
    risk_reward:    float
    notes:          str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
def _strike_step(spot: float) -> float:
    return OPTIONS.strike_step_small if spot < 500 else OPTIONS.strike_step


def _round_to_strike(price: float, step: float) -> float:
    return round(price / step) * step


def _estimate_premium(spot: float, strike: float, kind: str = "long") -> float:
    """
    Very rough IV-flat premium estimate:
      premium = spot * iv_pct  +  max(0, intrinsic)
    Good enough for risk/reward sizing, not for execution.
    """
    iv_pct = (OPTIONS.iv_premium_pct_long
              if kind == "long" else OPTIONS.iv_premium_pct_short)
    extrinsic = spot * iv_pct
    intrinsic = max(0.0, strike - spot)         # put intrinsic
    return round(extrinsic + intrinsic, 2)


# ---------------------------------------------------------------------------
def build_bear_put_spread(spot: float,
                          confidence: int,
                          horizon: str = "positional") -> Optional[BearPutSpread]:
    """
    Build a defined-risk bear put spread.

    Parameters
    ----------
    spot        last close
    confidence  score from scoring engine (used only as a sanity gate)
    horizon     "btst" -> weekly expiry; otherwise -> monthly
    """
    if confidence < 70 or spot <= 0:
        return None

    step = _strike_step(spot)

    # Long put: ATM (or slightly ITM if user wants delta>0.5)
    long_target  = spot * (1 + OPTIONS.long_put_offset_pct)
    long_strike  = _round_to_strike(long_target, step)

    # Short put: 4% OTM below spot
    short_target = spot * (1 - OPTIONS.short_put_offset_pct)
    short_strike = _round_to_strike(short_target, step)

    # safety: ensure long > short by at least one step
    if short_strike >= long_strike:
        short_strike = long_strike - step

    long_prem  = _estimate_premium(spot, long_strike, "long")
    short_prem = _estimate_premium(spot, short_strike, "short")
    net_debit  = round(max(0.05, long_prem - short_prem), 2)
    width      = long_strike - short_strike
    max_reward = round(max(0.0, width - net_debit), 2)
    breakeven  = round(long_strike - net_debit, 2)
    rr         = round(max_reward / net_debit, 2) if net_debit else 0.0

    expiry_kind = "weekly" if horizon == "btst" else "monthly"

    return BearPutSpread(
        expiry_kind   = expiry_kind,
        long_strike   = long_strike,
        short_strike  = short_strike,
        long_premium  = long_prem,
        short_premium = short_prem,
        net_debit     = net_debit,
        max_reward    = max_reward,
        breakeven     = breakeven,
        risk_reward   = rr,
        notes = (
            f"Buy {long_strike:g} PE, Sell {short_strike:g} PE "
            f"({expiry_kind}). Debit {net_debit:g}, "
            f"BE {breakeven:g}, max profit {max_reward:g}."
        ),
    )
