"""Run every analysis registered in DESIGN.md and write the site data file."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from study import backtest, stats
from study.config import DATA_END, DATA_START, HOLD, LOOKBACK
from study.futures import forward_return
from study.signals import change_5d, percentile_250


def build(net: pd.Series, spot: pd.Series, daily: pd.Series, price: pd.Series, settlements: set[pd.Timestamp],
          taiex: pd.Series) -> dict:
    level = net / 1e4  # slopes are per 10,000 big-contract equivalents
    week = forward_return(daily, HOLD)
    tests = []

    def add(id_, role, label, result):
        tests.append({"id": id_, "role": role, "label": label, "p_t": None, "p_shift": None, "significant": None} | result)

    add("main", "主要", "空單水位 → 之後一週", stats.regress(level, week, HOLD))
    add("next_day", "次要", "空單水位 → 隔天", stats.regress(level, forward_return(daily, 1), 1))
    add("change", "次要", "空單 5 天變化 → 之後一週", stats.regress(change_5d(level, settlements), week, HOLD))
    add("with_spot", "次要", "空單水位 → 之後一週，控制現貨買賣超", stats.regress(level, week, HOLD, control=spot))
    add("month", "參考", "空單水位 → 之後 20 天", stats.regress(level, forward_return(daily, 20), 20))
    for k in range(1, HOLD):
        add(f"offset_{k}", "穩健性", f"取樣起點往後 {k} 天", stats.regress(level, week, HOLD, offset=k))
    weekly = stats.sample(pd.DataFrame({"x": level, "y": week}), HOLD)

    def without_p(df):
        return {k: v for k, v in stats.ols(df).items() if k != "p_t"}

    for year, df in weekly.groupby(weekly.index.year):
        add(f"year_{year}", "穩健性", f"只看 {year} 年", without_p(df) | {"bias": stats.stambaugh_bias(df)["bias"]})
    add("no_2020", "穩健性", "排除 2020 年", without_p(weekly[weekly.index.year != 2020]))
    add("percentile", "穩健性", "改用過去 250 天的百分位", stats.regress(percentile_250(net), week, HOLD))
    for k in range(1, HOLD):  # added after seeing that "change" was significant; not part of the registered tests
        add(f"change_offset_{k}", "事後檢查", f"空單 5 天變化，取樣起點往後 {k} 天",
            stats.regress(change_5d(level, settlements), week, HOLD, offset=k))
    # Every start at once: the five-day returns overlap, so the standard errors need more lags.
    add("change_daily", "事後檢查", "空單 5 天變化，每天取一筆（期間重疊）",
        stats.regress(change_5d(level, settlements), week, 1, lags=2 * HOLD))
    # Only the past 250 days: an earlier version subtracted the calendar year's mean, which uses later days.
    add("vs_past", "事後檢查", "空單水位，扣掉過去 250 天平均",
        stats.regress(level - level.rolling(LOOKBACK).mean(), week, HOLD))

    trading = {}
    for rule in backtest.RULES:
        pos = backtest.positions(net, rule)
        runs = {m: backtest.run(pos, daily, price, settlements, m) for m in (0, 1, 2)}
        equity = runs[1]["equity"]
        held = pos[pos.index.intersection(daily.dropna().index)]  # the days the backtest actually holds
        trading[rule] = {"dates": [f"{d:%Y-%m-%d}" for d in equity.index], "equity": equity.tolist(),
                         "short_share": float((held < 0).mean()),
                         "costs": {str(m): {k: v for k, v in r.items() if k != "equity"} for m, r in runs.items()}}
    return {
        "meta": {"start": DATA_START, "end": DATA_END, "n_days": len(net), "n_short_days": int((net < 0).sum())},
        "tests": tests,
        "stambaugh": stats.stambaugh_bias(weekly),
        "groups": stats.groups(net, week, HOLD),
        "hedge": stats.hedge_split(net, spot, week, HOLD),
        "series": {"date": [f"{d:%Y-%m-%d}" for d in net.index], "net": net.round().tolist(), "taiex": taiex.tolist()},
        "backtest": trading,
    }


def clean(obj):
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return None if np.isnan(obj) else round(float(obj), 6)
    return obj


def write_data_js(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    path.write_text(f"window.STUDY = {body};\n", encoding="utf-8", newline="\n")


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=1)
    path.write_bytes((body + "\n").encode("utf-8"))
