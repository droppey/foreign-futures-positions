import json

import numpy as np
import pandas as pd
import pytest

import run
from study import export

IDS = (["main", "next_day", "change", "with_spot", "month"] + [f"offset_{i}" for i in range(1, 5)]
       + [f"year_{y}" for y in range(2018, 2027)] + ["no_2020", "percentile"] + [f"change_offset_{i}" for i in range(1, 5)] + ["change_daily", "vs_past"])


@pytest.fixture(scope="module")
def payload():
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2018-06-05", "2026-11-30")
    s = lambda x: pd.Series(x, days, dtype=float)
    daily = s(rng.normal(0, .01, len(days)))
    daily.iloc[-1] = np.nan
    return export.build(net=s(rng.normal(-1000, 9000, len(days))), spot=s(rng.normal(size=len(days))), daily=daily,
                        price=s(np.full(len(days), 15000)), settlements=set(days[10::21]), taiex=s(range(len(days))))


def test_every_registered_test_is_exported(payload):
    assert [t["id"] for t in payload["tests"]] == IDS


def test_years_have_no_p_values(payload):
    for t in payload["tests"]:
        assert (t["p_t"] is None) == (t["id"][5:].isdigit() or t["id"] == "no_2020")


def test_data_js_is_valid_json_without_nan(payload, tmp_path):
    export.write_data_js(export.clean(payload), tmp_path / "data.js")
    text = (tmp_path / "data.js").read_text(encoding="utf-8")
    data = json.loads(text.removeprefix("window.STUDY = ").removesuffix(";\n"))
    assert "NaN" not in text and data["tests"][0]["b"] != 0
    assert set(data) == {"meta", "tests", "stambaugh", "groups", "hedge", "series", "backtest"}


def test_checks_stop_on_bad_data():
    days = pd.bdate_range("2024-01-01", periods=60)
    x = pd.Series(np.random.default_rng(1).normal(size=60), days)
    good = {days[12], days[32], days[52]}
    run.check(x, x, good)
    with pytest.raises(ValueError, match="相關係數"):
        run.check(x, -x, good)
    with pytest.raises(ValueError, match="2024-02"):
        run.check(x, x, good - {days[32]})
