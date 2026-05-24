"""
SMC Stock Scanner
=================
A high-probability Smart Money Concepts scanner that produces actionable
positional / BTST / multibagger / bearish-options trade plans with entry,
stop-loss, targets, R:R and a confidence score.

Public surface:
    from smc_scanner import scan_symbols, build_report
"""

from .scanner import scan_symbols
from .report import build_report

__all__ = ["scan_symbols", "build_report"]
__version__ = "1.0.0"
