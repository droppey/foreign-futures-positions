"""Predictive tests on non-overlapping samples. A result counts only when two different p-values agree."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as sps

from study.config import MIN_SHIFT, N_SHIFT, NW_LAGS, SEED


def _trim(df: pd.DataFrame, step: int = 1, offset: int = 0) -> tuple[pd.DataFrame, int]:
    """The complete rows, and where in them the sampling grid starts.

    The grid is counted from the first day of the data, not of the complete rows, so that a signal with a
    warm-up period (a rolling window) is sampled on the same weeks as the main test.
    """
    ok = df.notna().all(axis=1)
    first = int(ok.to_numpy().argmax())
    df = df.loc[ok.idxmax():ok[::-1].idxmax()]
    if df.isna().any(axis=None):
        raise ValueError(f"gap inside the sample on {df.index[df.isna().any(axis=1)][0]:%Y-%m-%d}")
    return df, (offset - first) % step


def sample(df: pd.DataFrame, step: int, offset: int = 0) -> pd.DataFrame:
    df, start = _trim(df, step, offset)
    return df.iloc[start::step]


def slopes(x: np.ndarray, y: np.ndarray, base: np.ndarray) -> np.ndarray:
    """OLS slope of y on each column of x, with the columns of `base` (constant, control) partialled out."""
    x = x - base @ np.linalg.lstsq(base, x, rcond=None)[0]
    return (x * y[:, None]).sum(0) / (x * x).sum(0)


def is_significant(p_t: float, p_shift: float) -> bool:
    return bool(p_t < .05 and p_shift < .05)


def ols(df: pd.DataFrame, lags: int = NW_LAGS) -> dict:
    """Newey-West regression of df.y on df.x and, if present, df.c."""
    fit = sm.OLS(df.y, sm.add_constant(df.drop(columns="y"))).fit(
        cov_type="HAC", cov_kwds={"maxlags": lags, "use_correction": True}, use_t=True)
    low, high = fit.conf_int().loc["x"]
    return {"b": fit.params["x"], "ci_low": low, "ci_high": high, "p_t": fit.pvalues["x"], "n": len(df)}


def regress(signal: pd.Series, fwd: pd.Series, step: int, offset: int = 0, control: pd.Series | None = None,
            lags: int = NW_LAGS) -> dict:
    cols = {"x": signal, "y": fwd} | ({} if control is None else {"c": control})
    daily, start = _trim(pd.DataFrame(cols), step, offset)
    out = ols(daily.iloc[start::step], lags)
    # Circular shifts keep the signal's slow movement but break its link with later returns.
    # With a control, only the part of the signal it does not explain is shifted: shifting the raw signal
    # would also break their correlation and make the test reject too often.
    x = daily.x.to_numpy()
    if control is not None:
        full = np.column_stack([np.ones(len(daily)), daily.c])
        x = x - full @ np.linalg.lstsq(full, x, rcond=None)[0]
    n, pick = len(daily), np.arange(start, len(daily), step)
    k = np.random.default_rng(SEED).integers(MIN_SHIFT, n - MIN_SHIFT, size=N_SHIFT, endpoint=True)
    shifted = x[(pick[:, None] - k) % n]
    base = np.column_stack([np.ones(len(pick))] + ([] if control is None else [daily.c.to_numpy()[pick]]))
    b = slopes(shifted, daily.y.to_numpy()[pick], base)
    out["p_shift"] = (1 + int((np.abs(b) >= abs(out["b"])).sum())) / (1 + N_SHIFT)
    out["significant"] = is_significant(out["p_t"], out["p_shift"])
    return out


def stambaugh_bias(df: pd.DataFrame) -> dict:
    """Stambaugh's (1999) first-order bias of the slope of df.y on df.x, for an AR(1) regressor.

    The bias comes from return shocks that move with the regressor's own shocks; a circular shift cannot
    show it, because shifting breaks exactly that link.
    """
    x, y = df.x.to_numpy(), df.y.to_numpy()
    lag = np.column_stack([np.ones(len(x) - 1), x[:-1]])
    u = y[:-1] - lag @ np.linalg.lstsq(lag, y[:-1], rcond=None)[0]
    coef = np.linalg.lstsq(lag, x[1:], rcond=None)[0]
    v = x[1:] - lag @ coef
    rho, t = coef[1], len(v)
    # E[rho_hat - rho] = -(1 + 3 rho) / T, and the slope's error is cov(u, v) / var(v) times rho's error
    return {"bias": -np.cov(u, v)[0, 1] / v.var(ddof=1) * (1 + 3 * rho) / t, "rho": rho, "corr": np.corrcoef(u, v)[0, 1]}


def _mean_ci(x: pd.Series) -> dict:
    half = sps.t.ppf(.975, len(x) - 1) * x.sem()
    return {"mean": x.mean(), "ci_low": x.mean() - half, "ci_high": x.mean() + half, "n": len(x)}


def groups(signal: pd.Series, fwd: pd.Series, step: int, k: int = 5) -> list[dict]:
    df = sample(pd.DataFrame({"x": signal, "y": fwd}), step)
    return [{"low": g.x.min(), "high": g.x.max(), **_mean_ci(g.y)}
            for _, g in df.groupby(pd.qcut(df.x, k), observed=True)]


def hedge_split(net: pd.Series, spot: pd.Series, fwd: pd.Series, step: int) -> dict:
    df = sample(pd.DataFrame({"net": net, "spot": spot, "y": fwd}), step)
    df = df[df.net < 0]
    buying, selling = df.y[df.spot > 0], df.y[df.spot < 0]
    return {"buying": _mean_ci(buying), "selling": _mean_ci(selling), "diff": buying.mean() - selling.mean(),
            "p": sps.ttest_ind(buying, selling, equal_var=False).pvalue}
