"""Run the whole study: downloads → signals → returns → checks → tests → site/data.js → paper.

`run.py --check-only` stops after the checks; `run.py paper` only compiles the PDF.
"""
import sys
from pathlib import Path

import pandas as pd
import typst

from study import export, figures, futures, net, signals
from study.config import DATA_END, DATA_START, PAPER, PDF, PDF_TIMESTAMP, RESULTS_JSON, ROOT

OUT = ROOT / "site" / "data.js"
MIN_CORRELATION = .95


def load() -> dict:
    taiex_rows = net.finmind("TaiwanStockPrice", "TAIEX", DATA_START, DATA_END)
    taiex = pd.DataFrame(taiex_rows).set_index("date")[["close"]].astype(float)
    taiex.index = pd.to_datetime(taiex.index)
    days = taiex.index
    rows = net.taifex_tx()
    opens = futures.day_prices(rows).loc[DATA_START:DATA_END]
    closes = futures.day_prices(rows, futures.CLOSE).loc[DATA_START:DATA_END]
    if not opens.index.equals(days):
        raise ValueError(f"期貨和加權指數的交易日不同：{sorted(opens.index.symmetric_difference(days))[:5]}")
    settlements = futures.settlement_days(opens)
    oi = {c: net.finmind("TaiwanFuturesInstitutionalInvestors", c, DATA_START, DATA_END) for c in signals.CONTRACT_SIZE}
    spot_rows = net.finmind("TaiwanStockTotalInstitutionalInvestors", "", DATA_START, DATA_END)
    for name, rows in {**oi, "現貨": spot_rows}.items():
        extra = {r["date"] for r in rows} - {f"{d:%Y-%m-%d}" for d in days}
        if extra:
            raise ValueError(f"{name} 有加權指數沒有的日期：{sorted(extra)[:5]}")
    return {"net": signals.net_position(oi, days), "spot": signals.spot_5d(spot_rows, days),
            "daily": futures.open_to_open(opens, settlements), "price": futures.entry_price(opens, settlements),
            "settlements": settlements,
            "taiex": taiex, "future_closes": futures.open_to_open(closes, settlements)}


def check(future: pd.Series, index: pd.Series, settlements: set[pd.Timestamp]) -> None:
    corr = future.corr(index)
    if not corr >= MIN_CORRELATION:
        raise ValueError(f"期貨和加權指數日報酬的相關係數只有 {corr:.3f}")
    per_month = pd.Series(1, pd.DatetimeIndex(sorted(settlements))).resample("MS").sum()
    months = pd.date_range(future.index[0].replace(day=1), future.index[-1], freq="MS")
    per_month = per_month.reindex(months, fill_value=0)
    if (per_month != 1).any():
        raise ValueError(f"最後結算日不是每月一天：{[f'{m:%Y-%m}' for m in per_month.index[per_month != 1]]}")
    print(f"檢查通過：相關係數 {corr:.3f}，{len(settlements)} 個結算日")


def main() -> None:
    data = load()
    taiex = data.pop("taiex")
    # Closes, because the index open is struck before most shares have traded and misses half the overnight move.
    check(data.pop("future_closes"), taiex.close.shift(-1) / taiex.close - 1, data["settlements"])
    if "--check-only" in sys.argv:
        return
    payload = export.build(**data, taiex=taiex.close)
    clean = export.clean(payload)
    export.write_data_js(clean, OUT)
    export.write_json(clean, RESULTS_JSON)
    figures.draw_all(clean, PAPER)
    for t in payload["tests"]:
        p = "" if t["p_t"] is None else f"  t 檢定 p={t['p_t']:.3f}  平移 p={t['p_shift']:.3f}  顯著={t['significant']}"
        print(f"{t['role']} {t['label']}：b={t['b']:+.3%} [{t['ci_low']:+.3%}, {t['ci_high']:+.3%}]  n={t['n']}{p}")
    print(f"wrote {OUT.relative_to(ROOT).as_posix()}")


def paper(output: Path = PDF) -> None:
    # Typst's bundled fonts only and a fixed timestamp, so the same results give the same PDF bytes anywhere.
    typst.compile(str(PAPER / "main.typ"), output=str(output), root=str(ROOT),
                  timestamp=PDF_TIMESTAMP, ignore_system_fonts=True)
    print(f"wrote {output.relative_to(ROOT).as_posix() if output.is_relative_to(ROOT) else output}")


if __name__ == "__main__":
    if sys.argv[1:] != ["paper"]:
        main()
    if sys.argv[1:] in ([], ["paper"]):  # --check-only stops before the paper
        paper()
