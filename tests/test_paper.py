import json

import run
from study.config import RESULTS_JSON, ROOT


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

