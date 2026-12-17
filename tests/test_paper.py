import json
import re

import typst

import run
from study.config import PAPER, RESULTS_JSON, ROOT

MAIN = PAPER / "main.typ"
# Decimals main.typ may contain: set values (test level, power target, p display floor, and the detectable
# correlation of 0.14 that DESIGN.md computed in advance, and an assert threshold of half).
SET_DECIMALS = {"0.05", "0.8", "0.001", "0.14", "0.5"}
# Whole-number percentages that are set values: test level, interval width, power and figure widths.
SET_PERCENTS = {"5", "80", "95", "100"}
REQUIRED = {"newey1987", "stambaugh1999", "welch2008", "deroon2000", "chuang2019"}


def _results() -> dict:
    return json.loads(RESULTS_JSON.read_text(encoding="utf-8"))


def test_results_json_matches_data_js():
    js = (ROOT / "site" / "data.js").read_text(encoding="utf-8")
    assert _results() == json.loads(js[js.index("{"):js.rindex("}") + 1])


def test_paper_compiles(tmp_path):
    out = tmp_path / "paper.pdf"
    run.paper(out)
    assert out.read_bytes().startswith(b"%PDF")


def test_pdf_is_deterministic(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    run.paper(a)
    run.paper(b)
    assert a.read_bytes() == b.read_bytes()



def _query(label: str) -> list:
    return json.loads(typst.query(str(MAIN), f"<{label}>", root=str(ROOT), ignore_system_fonts=True))


def test_every_reference_has_url_or_doi():
    entries = re.split(r"\n(?=@)", (PAPER / "refs.bib").read_text(encoding="utf-8").strip())
    keys = {re.match(r"@\w+\{([^,]+),", e).group(1) for e in entries}
    assert REQUIRED <= keys, REQUIRED - keys
    assert 8 <= len(keys) <= 15
    missing = [e.split(",", 1)[0] for e in entries if not re.search(r"^\s*(url|doi)\s*=", e, re.M)]
    assert not missing, missing


def test_no_result_numbers_typed_by_hand():
    text = MAIN.read_text(encoding="utf-8")
    assert 'json("/results/results.json")' in text
    decimals = set(re.findall(r"(?<![\w.])\d*\.\d+(?![\d.]|pt|mm|cm|em|fr)", text))
    assert decimals <= SET_DECIMALS, decimals - SET_DECIMALS
    percents = set(re.findall(r"(?<![\w.])(\d+)\s*%", text))
    assert percents <= SET_PERCENTS, percents - SET_PERCENTS


def test_headline_verdicts_match_results():
    t = {x["id"]: x for x in _results()["tests"]}
    meta = _query("headline")[0]["value"]
    assert meta == {k + "_sig": t[k]["significant"] for k in ("main", "change", "within_year")}
    assert meta["main_sig"] is False   # the published site's wording
