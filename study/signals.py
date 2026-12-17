"""What was known after the close of day T: foreign investors' futures position and their spot buying."""
import pandas as pd

from study.config import LOOKBACK

CONTRACT_SIZE = {"TX": 1, "MTX": 1 / 4, "TMF": 1 / 20}  # in big contracts
TMF_LISTED = pd.Timestamp("2024-07-29")


def _require(s: pd.Series, days: pd.DatetimeIndex, what: str) -> pd.Series:
    if s.index.has_duplicates:
        raise ValueError(f"{what}: duplicate day {s.index[s.index.duplicated()][0]:%Y-%m-%d}")
    s = s.reindex(days)
    if s.isna().any():
        raise ValueError(f"{what}: no data on {s.index[s.isna()][0]:%Y-%m-%d}")
    return s


def net_position(rows_by_contract: dict[str, list[dict]], days: pd.DatetimeIndex) -> pd.Series:
    """Long minus short open interest of 外資, in big-contract equivalents. Negative means net short."""
    total = pd.Series(0.0, days)
    for contract, size in CONTRACT_SIZE.items():
        rows = [r for r in rows_by_contract[contract] if r["institutional_investors"] == "外資"]
        # a list, not a dict, so that a day listed twice reaches the duplicate check instead of overwriting
        net = pd.Series([r["long_open_interest_balance_volume"] - r["short_open_interest_balance_volume"] for r in rows],
                        pd.to_datetime([r["date"] for r in rows]), dtype=float)
        listed = days[days >= TMF_LISTED] if contract == "TMF" else days
        total = total.add(_require(net, listed, contract) * size, fill_value=0)
    return total


def change_5d(net: pd.Series, settlement_days: set[pd.Timestamp]) -> pd.Series:
    """Five-day change without settlement days, when expiring contracts drop out of open interest."""
    step = net.diff()
    step[step.index.isin(settlement_days)] = 0
    return step.rolling(5).sum()


def percentile_250(net: pd.Series) -> pd.Series:
    return net.rolling(LOOKBACK).rank(pct=True)


def spot_5d(rows: list[dict], days: pd.DatetimeIndex) -> pd.Series:
    """Foreign investors' net buying of listed shares over five days, in NTD 100 million."""
    rows = [r for r in rows if r["name"] == "Foreign_Investor"]
    s = pd.Series([(r["buy"] - r["sell"]) / 1e8 for r in rows], pd.to_datetime([r["date"] for r in rows]), dtype=float)
    return _require(s, days, "spot").rolling(5).sum()
