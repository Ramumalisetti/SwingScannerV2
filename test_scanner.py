"""
Smoke test for the smc_scanner package.

Generates 3 synthetic OHLCV series:
  - 'BULLSETUP'  : downtrend -> CHoCH -> rally with pullback (entry day)
  - 'BEARSETUP'  : uptrend  -> CHoCH bear -> supply rejection
  - 'CHOPPY'     : sideways noise (should be REJECTED)

Then runs scan_symbols(...) with the pre-fetched dict so the test does
not need internet, prints the resulting trade plans, and writes the HTML
dashboard to outputs/smc_dashboard.html.
"""

from __future__ import annotations
import sys, os
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from smc_scanner import scan_symbols, build_report


def _frame(prices, vol_mult=None, seed=7):
    n = len(prices)
    rng = np.random.default_rng(seed)
    open_  = prices + rng.normal(0, 0.4, n)
    high   = np.maximum(open_, prices) + np.abs(rng.normal(0, 0.6, n))
    low    = np.minimum(open_, prices) - np.abs(rng.normal(0, 0.6, n))
    close  = prices
    vol = (rng.integers(800_000, 1_200_000, n)).astype(float)
    if vol_mult is not None:
        vol[-1] *= vol_mult
    idx = pd.date_range("2024-09-01", periods=n, freq="B")
    return pd.DataFrame({"Open": open_, "High": high, "Low": low,
                         "Close": close, "Volume": vol}, index=idx)


def make_bull_setup(n=220):
    # Final close lands deep inside the discount zone to trigger DZ+OB+CHoCH
    t = np.arange(n)
    drop   = np.linspace(200, 140, 90)
    bottom = np.linspace(140, 142, 20)
    leg1   = np.linspace(142, 175, 35)
    pull1  = np.linspace(175, 160, 20)
    leg2   = np.linspace(160, 200, 30)         # impulsive BOS leg
    pull2  = np.linspace(200, 172, n - 195)    # deep retrace into discount
    prices = np.concatenate([drop, bottom, leg1, pull1, leg2, pull2])
    prices = prices + np.sin(t / 6) * 1.2
    return _frame(prices, vol_mult=2.4, seed=11)


def make_bear_setup(n=220):
    t = np.arange(n)
    rally = np.linspace(120, 220, 130)
    top   = np.linspace(220, 218, 30)
    drop_ = np.linspace(218, 175, n - 160)
    prices = np.concatenate([rally, top, drop_])
    prices = prices + np.sin(t / 6) * 2.0
    return _frame(prices, vol_mult=2.0, seed=23)


def make_choppy(n=220):
    t = np.arange(n)
    prices = 100 + np.sin(t / 4) * 3 + np.random.default_rng(2).normal(0, 1.5, n)
    return _frame(prices, seed=2)


def main():
    data = {
        "BULLSETUP": make_bull_setup(),
        "BEARSETUP": make_bear_setup(),
        "CHOPPY":    make_choppy(),
    }
    plans = scan_symbols(data, include_avoid=True)
    print("Got %d plans" % len(plans))
    print("-" * 60)
    for p in plans:
        print("%-10s score=%3d dir=%-4s cat=%s" % (
            p.symbol, p.score, p.direction, p.category_label))
        print("  triggers :", p.triggers)
        print("  entry=%s sl=%s t1=%s t2=%s t3=%s rr1=%s" % (
            p.entry, p.stop_loss, p.target_1, p.target_2, p.target_3, p.rr_t1))
        if p.options_plan:
            print("  options  :", p.options_plan["notes"])
        print("  reason   :", p.reason)
        print()

    out = build_report(plans, "outputs/smc_dashboard.html")
    print("Wrote", out)

if __name__ == "__main__":
    main()
