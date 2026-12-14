"""Dates and parameters fixed in DESIGN.md before any result was seen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

DATA_START = "2018-06-05"
DATA_END = "2026-11-30"

HOLD = 5            # trading days in the main test
LOOKBACK = 250      # trading days behind the median and the percentile
NW_LAGS = 4
N_SHIFT = 1000
MIN_SHIFT = 50      # trading days
SEED = 20261214

TAX = 0.00002       # futures transaction tax, per side
FEE = 50            # NTD per contract per side
SLIPPAGE = 200      # NTD, one index point
MULTIPLIER = 200    # NTD per index point of the big contract
