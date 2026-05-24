"""
Central configuration for the SMC scanner.

All weights, thresholds and filter values are kept here so the rest of
the code stays declarative.  Tweak this file to retune the system; do NOT
sprinkle magic numbers across modules.
"""

from dataclasses import dataclass, field
from typing import Dict, Tuple


# ---------------------------------------------------------------------------
# 1. SIGNAL WEIGHTS (drive the 0-100 score)
# ---------------------------------------------------------------------------
# Anchored to the user's real-world hit-rate data:
#   Discount + CHoCH ~100%, Bull OB ~99%, BOS ~85%, FVG-only ~52%.

SIGNAL_WEIGHTS: Dict[str, int] = {
    # --- High weight (independently tradable when paired) -----------------
    "DISCOUNT_ZONE":   28,
    "CHOCH_BULL":      26,
    "BULL_OB":         24,
    "BOS_BULL":        18,

    # --- Bearish counterparts (used for bearish conviction) ---------------
    "PREMIUM_ZONE":    28,
    "CHOCH_BEAR":      26,
    "BEAR_OB":         24,
    "BOS_BEAR":        18,
    "SUPPLY_REJECT":   15,

    # --- Confirmation-only (never solo) ------------------------------------
    "FVG_BULL":         8,
    "FVG_BEAR":         8,

    # --- Filter bonuses (small kickers) ------------------------------------
    "RSI_SWEET_SPOT":   6,    # 40-60 for bullish
    "VOLUME_SPIKE":     8,
    "HTF_TREND_ALIGN":  6,    # higher-timeframe HH/HL
}

# Cap so a really clean stack pushes into the 90s without overflowing.
SCORE_CAP: int = 100


# ---------------------------------------------------------------------------
# 2. SMART LOGIC RULES
# ---------------------------------------------------------------------------
# Allowed bullish combinations.  At least one of these MUST trigger or the
# trade is rejected.  Single-signal and FVG-only setups are blocked.

ALLOWED_BULL_COMBOS: Tuple[Tuple[str, ...], ...] = (
    ("BOS_BULL", "CHOCH_BULL"),
    ("CHOCH_BULL", "DISCOUNT_ZONE"),
    ("BULL_OB", "BOS_BULL"),
    ("BULL_OB", "DISCOUNT_ZONE"),
    ("BULL_OB", "CHOCH_BULL"),
    ("BOS_BULL", "CHOCH_BULL", "FVG_BULL"),    # FVG only as confirmation
)

ALLOWED_BEAR_COMBOS: Tuple[Tuple[str, ...], ...] = (
    ("BOS_BEAR", "CHOCH_BEAR"),
    ("CHOCH_BEAR", "PREMIUM_ZONE"),
    ("BEAR_OB", "BOS_BEAR"),
    ("BEAR_OB", "SUPPLY_REJECT"),
    ("BOS_BEAR", "CHOCH_BEAR", "FVG_BEAR"),
)

MIN_STRONG_SIGNALS: int = 2          # at least 2 high-weight signals
FVG_STANDALONE_BLOCKED: bool = True  # FVG can never be the sole reason


# ---------------------------------------------------------------------------
# 3. CLASSIFICATION THRESHOLDS
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Thresholds:
    strong_positional: int = 75   # 🔥 Strong Positional Buy
    swing_buy:         int = 60   # 📈 Swing / Trend continuation
    btst:              int = 65   # ⚡ BTST candidate (needs vol-spike)
    multibagger:       int = 55   # 💎 Accumulation / Breakout watch
    bearish_strong:    int = 70   # 🔻 Bearish High-Conviction (options)
    rejection:         int = 50   # below = ❌ Avoid

THRESHOLDS = Thresholds()


# ---------------------------------------------------------------------------
# 4. INDICATOR FILTERS
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FilterConfig:
    # RSI ----------------------------------------------------------------
    rsi_overbought:        float = 70.0
    rsi_oversold:          float = 30.0
    rsi_bull_sweet_low:    float = 40.0
    rsi_bull_sweet_high:   float = 60.0

    # Volume -------------------------------------------------------------
    volume_lookback:       int   = 20
    volume_spike_mult:     float = 1.8     # today >= 1.8x 20-d avg

    # ATR ----------------------------------------------------------------
    atr_period:            int   = 14
    atr_sl_mult:           float = 1.5     # SL = entry - 1.5*ATR (bull)

    # Swing-point detection ----------------------------------------------
    swing_lookback:        int   = 3       # pivot uses 3 bars each side

FILTERS = FilterConfig()


# ---------------------------------------------------------------------------
# 5. TRADE-PLAN GEOMETRY
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TradeGeometry:
    target_1_pct: float = 0.03     # +3%
    target_2_pct: float = 0.05     # +5%
    target_3_pct: float = 0.08     # +8% trailing target
    min_rr_t1:    float = 1.2      # reject if R:R to T1 < 1.2
    min_rr_t2:    float = 2.0      # prefer >=2 to T2

GEOMETRY = TradeGeometry()


# ---------------------------------------------------------------------------
# 6. OPTIONS (Bear Put Spread)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class OptionsConfig:
    # Long put: ATM or 1 strike ITM.   Short put: 3-5% OTM below.
    long_put_offset_pct:   float = 0.00     # 0 = ATM; +ve = ITM above spot
    short_put_offset_pct:  float = 0.04     # 4% OTM
    iv_premium_pct_long:   float = 0.022    # rough IV-weighted premium
    iv_premium_pct_short:  float = 0.010
    strike_step:           float = 50.0     # NSE 50-rupee strike grid (>=Rs1000)
    strike_step_small:     float = 5.0      # for sub-Rs500 names

    # Expiry selection
    weekly_btst_dte_max:   int   = 7
    monthly_pos_dte_max:   int   = 30

OPTIONS = OptionsConfig()


# ---------------------------------------------------------------------------
# 7. MULTIBAGGER LOGIC
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MultibaggerConfig:
    consolidation_lookback:   int   = 60     # 60-bar squeeze window
    consolidation_range_pct:  float = 0.18   # high/low band <= 18%
    htf_trend_lookback:       int   = 200    # 200d trend
    breakout_volume_mult:     float = 2.0

MULTIBAGGER = MultibaggerConfig()


# ---------------------------------------------------------------------------
# 8. DATA / RUNTIME
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RuntimeConfig:
    daily_lookback_bars:  int  = 250
    intraday_interval:    str  = "1d"     # scanner is built on daily bars
    market:               str  = "NSE"    # cosmetic only
    risk_free_rate:       float = 0.07

RUNTIME = RuntimeConfig()
