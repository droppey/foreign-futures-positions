import numpy as np
import pandas as pd
import pytest

from study import signals as sg

DAYS = pd.bdate_range("2024-07-25", periods=8)  # the micro contract lists on the third day, 07-29


def oi(days, long, short, who="外資"):
    return [{"date": f"{d:%Y-%m-%d}", "institutional_investors": who, "long_open_interest_balance_volume": long,
             "short_open_interest_balance_volume": short} for d in days]


def book(days=DAYS):
    return {"TX": oi(days, 100, 300) + oi(days, 9, 1, "投信"), "MTX": oi(days, 40, 0),
            "TMF": oi([d for d in days if d >= sg.TMF_LISTED], 0, 20)}


def test_net_position_combines_contracts_and_tmf_before_listing_is_zero():
    net = sg.net_position(book(), DAYS)
    assert net["2024-07-29"] == -191 and net["2024-07-26"] == -190


@pytest.mark.parametrize("contract", ["TX", "TMF"])
def test_missing_day_raises(contract):
    rows = book()
    rows[contract] = [r for r in rows[contract] if r["date"] != "2024-07-30"]
    with pytest.raises(ValueError, match="2024-07-30"):
        sg.net_position(rows, DAYS)


def test_change_skips_settlement_day():
    steps = [0, 10, 10, 10, -500, 10, 10, 10]
    net = pd.Series(np.cumsum(steps), DAYS, dtype=float)
    ch = sg.change_5d(net, {DAYS[4]})
    assert ch.iloc[:5].isna().all() and ch.iloc[5] == 40


def test_percentile_needs_250_days():
    s = pd.Series(range(260), pd.bdate_range("2020-01-01", periods=260), dtype=float)
    p = sg.percentile_250(s)
    assert p.iloc[:249].isna().all() and p.iloc[249] == 1 and sg.percentile_250(-s).iloc[-1] == 1 / 250


def test_signals_do_not_see_future():
    days = pd.bdate_range("2020-01-01", periods=300)
    a = pd.Series(np.random.default_rng(0).normal(size=300).cumsum(), days)
    b = a.copy()
    b.iloc[271:] = 999
    for f in (sg.percentile_250, lambda s: sg.change_5d(s, {days[260]})):
        pd.testing.assert_series_equal(f(a).iloc[:271], f(b).iloc[:271])


def test_spot_uses_foreign_investor_only():
    rows = [{"date": f"{d:%Y-%m-%d}", "name": n, "buy": b, "sell": 1e8}
            for d in DAYS for n, b in (("Foreign_Investor", 3e8), ("Foreign_Dealer_Self", 9e8))]
    s = sg.spot_5d(rows, DAYS)
    assert s.iloc[:4].isna().all() and s.iloc[4] == 10
    with pytest.raises(ValueError, match="2024-07-25"):
        sg.spot_5d(rows[2:], DAYS)
