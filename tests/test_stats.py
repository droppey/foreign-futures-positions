import numpy as np
import pandas as pd
import pytest

from study import stats as st


def series(x):
    return pd.Series(x, pd.bdate_range("2018-01-01", periods=len(x)), dtype=float)


def ar1(rng, n, rho=.98):
    x = np.zeros(n)
    for i, e in enumerate(rng.normal(size=n)):
        x[i] = rho * x[i - 1] + e
    return x


def test_sampling_does_not_overlap():
    s = series(range(20))
    s.iloc[[0, 19]] = np.nan  # trimmed first, so position 0 is the value 1
    assert st.sample(pd.DataFrame({"s": s}), step=5, offset=2).s.tolist() == [3, 8, 13, 18]


def test_gap_inside_raises():
    s = series(range(20))
    s.iloc[7] = np.nan
    with pytest.raises(ValueError, match=f"{s.index[7]:%Y-%m-%d}"):
        st.sample(pd.DataFrame({"s": s}), step=5)


def test_recovers_known_slope():
    rng = np.random.default_rng(1)
    x = rng.normal(size=1000)
    r = st.regress(series(x), series(.5 * x + rng.normal(scale=.5, size=1000)), step=5)
    assert .4 < r["b"] < .6 and r["ci_low"] < .5 < r["ci_high"] and r["significant"] and r["n"] == 200


def test_false_positive_rate():
    rng = np.random.default_rng(2)
    hits = [st.regress(series(ar1(rng, 2000)), series(rng.normal(size=2000)), step=5)["significant"] for _ in range(200)]
    assert np.mean(hits) <= .09


@pytest.mark.parametrize("p_t, p_shift, expected", [(.01, .2, False), (.2, .01, False), (.01, .01, True)])
def test_needs_both_p_values(p_t, p_shift, expected):
    assert st.is_significant(p_t, p_shift) is expected


def test_control_removes_confounder():
    rng = np.random.default_rng(3)
    plain, controlled = [], []
    for _ in range(200):
        c = rng.normal(size=2000)
        x, y = c + rng.normal(size=2000), c + rng.normal(size=2000)
        plain.append(st.regress(series(x), series(y), step=5)["significant"])
        controlled.append(st.regress(series(x), series(y), step=5, control=series(c))["significant"])
    assert np.mean(plain) > .95 and np.mean(controlled) <= .07


def test_shift_statistic_matches_the_regression():
    rng = np.random.default_rng(4)
    x, y, c = rng.normal(size=(3, 300))
    b = st.slopes(x[:, None], y, np.column_stack([np.ones(300), c]))[0]
    assert b == pytest.approx(st.regress(series(x), series(y), step=1, control=series(c))["b"])


def test_same_seed_same_result():
    rng = np.random.default_rng(5)
    x, y = series(ar1(rng, 600)), series(rng.normal(size=600))
    assert st.regress(x, y, step=5) == st.regress(x, y, step=5)


def test_groups_are_ordered_and_complete():
    x = series(np.random.default_rng(6).permutation(500))
    g = st.groups(x, x * 2, step=5)
    assert len(g) == 5 and sum(i["n"] for i in g) == 100
    assert [i["low"] for i in g] == sorted(i["low"] for i in g) and g[0]["mean"] < g[-1]["mean"]
    assert g[0]["ci_low"] < g[0]["mean"] < g[0]["ci_high"]


def test_hedge_split_uses_only_net_short():
    n = 400
    net = series([-1, 1] * (n // 2))
    spot = series([5, 5, -5, -5] * (n // 4))
    fwd = series([.02, 9, -.02, 9] * (n // 4)) + np.random.default_rng(7).normal(scale=1e-4, size=n)
    h = st.hedge_split(net, spot, fwd, step=1)
    assert h["buying"]["n"] == h["selling"]["n"] == 100
    assert h["diff"] == pytest.approx(.04, abs=1e-3) and h["p"] < .01
