import pandas as pd
import pytest

from study import futures as ft


def row(day, month, price, session="一般"):
    r = [""] * 20
    r[0], r[1], r[2], r[3], r[17] = day, "TX", month + "  ", str(price), session
    return r


def table(prices):
    return pd.DataFrame(prices, index=pd.to_datetime(["2023-01-17", "2023-01-30", "2023-01-31", "2023-02-01"]), dtype=float)


NAN = float("nan")


def test_filters_night_spread_and_weekly():
    o = ft.day_prices([row("2018/01/02", "201801", 100), row("2018/01/02", "201801", 7, "盤後"),
                      row("2018/01/02", "201801/201802", 5), row("2018/01/02", "201801W1", 6),
                      row("2018/01/02", "201802", "-")])
    assert o.loc["2018-01-02", "201801"] == 100 and pd.isna(o.loc["2018-01-02", "201802"])
    assert list(o.columns) == ["201801", "201802"]


def test_settlement_follows_data_not_calendar_and_last_day_is_not_one():
    o = table({"202301": [100, 100, NAN, NAN], "202302": [90, 90, 90, 90]})
    assert ft.settlement_days(o) == {pd.Timestamp("2023-01-30")}


def test_roll_has_no_fake_return():
    o = table({"202301": [100, 100, NAN, NAN], "202302": [90, 90, 90, 90]})
    s = ft.settlement_days(o)
    r = ft.open_to_open(o, s)
    assert r.iloc[:3].tolist() == [0, 0, 0] and pd.isna(r.iloc[3])
    assert ft.entry_price(o, s).tolist() == [100, 90, 90, 90]


def test_missing_open_raises():
    o = table({"202301": [100, NAN, 100, 100], "202302": [90, 90, 90, 90]})
    with pytest.raises(ValueError, match="2023-01-30"):
        ft.open_to_open(o, set())


def test_forward_return_starts_next_open():
    d = pd.Series([.5, .01, .02, .03, .04, .05, .06, NAN], pd.bdate_range("2024-01-01", periods=8))
    assert ft.forward_return(d, 1).iloc[0] == pytest.approx(.01)
    five = ft.forward_return(d, 5)
    assert five.iloc[0] == pytest.approx(1.01 * 1.02 * 1.03 * 1.04 * 1.05 - 1)
    assert five.iloc[1] == pytest.approx(1.02 * 1.03 * 1.04 * 1.05 * 1.06 - 1) and five.iloc[2:].isna().all()
    d.iloc[0] = -.9
    assert ft.forward_return(d, 5).iloc[0] == five.iloc[0]
