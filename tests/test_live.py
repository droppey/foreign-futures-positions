"""Cross-check FinMind against TAIFEX, which offers the last three years only."""
import csv
import io
import random
from datetime import date, timedelta

import pytest

from study import net
from study.config import DATA_END, DATA_START

URL = "https://www.taifex.com.tw/cht/3/futContractsDateDown"


@pytest.mark.live
@pytest.mark.parametrize("finmind_id, taifex_id", [("TX", "TXF"), ("MTX", "MXF"), ("TMF", "TMF")])
def test_foreign_open_interest_matches_taifex(finmind_id, taifex_id):
    start = date.today() - timedelta(days=3 * 365 - 5)
    if start > date.fromisoformat(DATA_END):
        pytest.skip("期交所只留三年，已經查不到研究期間的資料")
    body = net._download(URL, {"queryStartDate": f"{start:%Y/%m/%d}", "queryEndDate": DATA_END.replace("-", "/"),
                               "commodityId": taifex_id}).decode("cp950")
    official = {}
    for r in csv.DictReader(io.StringIO(body)):
        if r["身份別"].startswith("外資"):
            official[r["日期"].replace("/", "-")] = (int(r["多方未平倉口數"]), int(r["空方未平倉口數"]))
    ours = {r["date"]: (r["long_open_interest_balance_volume"], r["short_open_interest_balance_volume"])
            for r in net.finmind("TaiwanFuturesInstitutionalInvestors", finmind_id, DATA_START, DATA_END)
            if r["institutional_investors"] == "外資"}
    assert official, f"no TAIFEX rows returned for {taifex_id}"
    for day in random.sample(sorted(official), min(10, len(official))):
        assert ours[day] == official[day], day
