"""
CLI entry point.

Usage
-----
  python -m smc_scanner.main --symbols RELIANCE.NS TCS.NS HDFCBANK.NS \\
                             --output smc_dashboard.html

  # or read symbols from a text file (one per line)
  python -m smc_scanner.main --symbols-file nifty500.txt \\
                             --output smc_dashboard.html
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import List

from .scanner import scan_symbols
from .report import build_report


def _read_symbols_file(path: str) -> List[str]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    return [line.strip() for line in p.read_text().splitlines()
            if line.strip() and not line.startswith("#")]


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="smc_scanner",
                                     description="High-probability SMC scanner")
    parser.add_argument("--symbols", nargs="*", default=[],
                        help="ticker symbols (yfinance format, e.g. RELIANCE.NS)")
    parser.add_argument("--symbols-file", help="text file with one symbol per line")
    parser.add_argument("--output", default="smc_dashboard.html",
                        help="HTML output path")
    parser.add_argument("--include-avoid", action="store_true",
                        help="include AVOID-tagged stocks in the report")
    parser.add_argument("--sleep", type=float, default=0.0,
                        help="seconds to sleep between yfinance calls")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    symbols: List[str] = list(args.symbols)
    if args.symbols_file:
        symbols.extend(_read_symbols_file(args.symbols_file))
    if not symbols:
        parser.error("no symbols provided (use --symbols or --symbols-file)")

    print(f"Scanning {len(symbols)} symbols ...")
    plans = scan_symbols(symbols,
                         include_avoid=args.include_avoid,
                         sleep_between=args.sleep)
    print(f"Got {len(plans)} actionable setups.")

    out = build_report(plans, args.output)
    print(f"Dashboard written to: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
