"""Trading the signal with one unit of the big contract, after costs."""
import numpy as np
import pandas as pd

from study.config import FEE, HOLD, LOOKBACK, MULTIPLIER, SLIPPAGE, TAX

RULES = ("relative", "follow", "long")


def positions(net: pd.Series, rule: str) -> pd.Series:
    """Direction held from each day's open. Decided after the close every fifth day, in force from the next open."""
    short = {"relative": net < net.rolling(LOOKBACK).median(), "follow": net < 0,
             "long": pd.Series(False, net.index)}[rule]
    decided = pd.Series(np.where(short, -1.0, 1.0), net.index).iloc[LOOKBACK - 1::HOLD]
    return decided.reindex(net.index).ffill().shift(1).dropna()


def max_drawdown(equity: pd.Series) -> float:
    return float((1 - equity / equity.cummax()).max())


def run(pos: pd.Series, daily: pd.Series, price: pd.Series, settlements: set[pd.Timestamp],
        cost_multiple: float = 1) -> dict:
    days = pos.index.intersection(daily.dropna().index)
    end = daily.index[daily.index.get_loc(days[-1]) + 1]  # the last position is closed at this open
    pos, side_cost = pos[days], cost_multiple * (TAX + (FEE + SLIPPAGE) / (price * MULTIPLIER))
    flips = pos.diff().fillna(0) != 0
    trades = pd.Series(np.where(flips | days.isin(settlements), 2, 0), days)
    trades.iloc[0] = 1  # opening the first position, whatever day it is
    r = pos * daily[days] - trades * side_cost[days]
    equity = pd.Series(np.r_[1, (1 + r).cumprod()], days.append(pd.DatetimeIndex([end])))
    equity.iloc[-1] *= 1 - side_cost[end]
    years = (end - days[0]).days / 365.25
    return {"equity": equity, "annual_return": equity.iloc[-1] ** (1 / years) - 1,
            "annual_vol": equity.pct_change().std() * np.sqrt(245),
            "max_drawdown": max_drawdown(equity), "flips": int(flips.sum())}
