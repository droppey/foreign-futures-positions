import pandas as pd
import pytest

from study import backtest as bt


def series(x, start="2020-01-01"):
    return pd.Series(x, pd.bdate_range(start, periods=len(x)), dtype=float)


def test_signal_takes_effect_next_open_and_is_read_every_five_days():
    net = series([0] * 249 + [-9, 9, -9, 9, -9, 9, -9, -9, -9, -9, -9])
    p = bt.positions(net, "relative")
    assert p.index[0] == net.index[250]
    assert p.iloc[:5].tolist() == [-1] * 5 and p.iloc[5:10].tolist() == [1] * 5


def test_follow_and_long():
    net = series([-1] * 255 + [1] * 10)
    assert bt.positions(net, "follow").iloc[:5].tolist() == [-1] * 5
    assert bt.positions(net, "follow").iloc[-1] == 1 and (bt.positions(net, "long") == 1).all()


def test_all_rules_start_same_day():
    net = series(range(-150, 150))
    assert len({bt.positions(net, r).index[0] for r in bt.RULES}) == 1


DAILY, PRICE = series([.01, -.01, .02, float("nan")]), series([10000] * 4)
COST = .00002 + 250 / (10000 * 200)


def test_equity_by_hand():
    pos = series([1, 1, -1, -1])
    free = bt.run(pos, DAILY, PRICE, set(), cost_multiple=0)
    assert free["equity"].tolist() == pytest.approx([1, 1.01, 1.01 * .99, 1.01 * .99 * .98])
    paid = bt.run(pos, DAILY, PRICE, set())["equity"]
    assert paid.iloc[-1] == pytest.approx((1.01 - COST) * .99 * (.98 - 2 * COST) * (1 - COST))
    assert free["flips"] == 1


def test_roll_costs_two_trades():
    paid = bt.run(series([1] * 4), DAILY, PRICE, {PRICE.index[1]})["equity"]
    assert paid.iloc[-1] == pytest.approx((1.01 - COST) * (.99 - 2 * COST) * 1.02 * (1 - COST))


def test_flip_on_roll_day_costs_two_trades():
    paid = bt.run(series([1, -1, -1, -1]), DAILY, PRICE, {PRICE.index[1]})["equity"]
    assert paid.iloc[-1] == pytest.approx((1.01 - COST) * (1.01 - 2 * COST) * .98 * (1 - COST))


def test_max_drawdown_by_hand():
    assert bt.max_drawdown(series([1, 1.2, .9, 1.1])) == pytest.approx(.25)
