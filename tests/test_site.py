import json
import re

from study.config import ROOT

HTML = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
JS = (ROOT / "site" / "data.js").read_text(encoding="utf-8")
DATA = json.loads(JS.removeprefix("window.STUDY = ").removesuffix(";\n"))
TESTS = {t["id"]: t for t in DATA["tests"]}


def test_site_has_no_external_or_fetch():
    assert '<script src="data.js"></script>' in HTML
    assert not re.search(r'<(script|img|link|iframe)[^>]+(src|href)="(https?:)?//', HTML)
    assert "@import" not in HTML and "fetch(" not in HTML and "XMLHttpRequest" not in HTML


def test_lang_viewport_and_dark_mode():
    assert '<html lang="zh-Hant">' in HTML and 'name="viewport"' in HTML and "prefers-color-scheme" in HTML


def test_headline_numbers_exist_in_data():
    head = re.search(r'<h1 class="headline">(.*?)</h1>', HTML, re.S).group(1)
    rule, long = (DATA["backtest"][r]["costs"]["1"]["annual_return"] for r in ("relative", "long"))
    assert f"賠 {-rule * 100:.1f}%" in head and f"賺 {long * 100:.1f}%" in head
    assert "看不出" in head and TESTS["main"]["significant"] is False
    assert set(re.findall(r"\d+(?:\.\d+)?%", head)) == {f"{-rule * 100:.1f}%", f"{long * 100:.1f}%"}


def test_prose_about_the_change_test_holds():
    assert TESTS["change"]["significant"] and not any(TESTS[f"change_offset_{k}"]["significant"] for k in range(1, 5))
    assert "事後檢查" in HTML and "四種都沒有同時通過" in HTML
    assert TESTS["change_offset_4"]["p_t"] < .05 < TESTS["change_offset_4"]["p_shift"]
    assert TESTS["change_daily"]["significant"] and not TESTS["vs_past"]["significant"]
    assert not TESTS["percentile"]["significant"]


def test_readme_numbers_match_data():
    for key in ("main", "change", "change_daily", "vs_past"):
        assert f"低 {TESTS[key]['b'] * 100:.2f}%" in README


def test_2022_story_holds():
    year = {}
    for rule, b in DATA["backtest"].items():
        last = {d[:4]: e for d, e in zip(b["dates"], b["equity"])}
        year[rule] = last["2022"] / last["2021"] - 1
    assert year["long"] < 0 < year["follow"] and year["relative"] < 0


def test_required_notes():
    for phrase in ["不是投資建議", "0.14", "台股在上漲", "只有 FinMind", "很多機構", "新加坡", "沒有找到期交所原文",
                   "事後才知道"]:
        assert phrase in HTML, phrase


def test_prose_about_single_years_and_groups_holds():
    years = [t for k, t in TESTS.items() if k.startswith("year_")]
    assert len(years) == 9 and all(t["b"] > 0 for t in years)
    assert [t["id"] for t in years if t["ci_low"] > 0] == ["year_2024"]
    means = [g["mean"] for g in DATA["groups"]]
    assert sorted(means)[-2] == means[1]  # 「第 2 組……報酬卻是第二高」
    net = dict(zip(DATA["series"]["date"], DATA["series"]["net"]))
    last = {d[:4]: v for d, v in zip(DATA["series"]["date"], DATA["series"]["taiex"])}
    assert min(net, key=net.get).startswith("2026") and last["2026"] > last["2025"]


def test_site_links_paper():
    assert 'href="foreign-futures-positions.pdf"' in HTML
    assert (ROOT / "site" / "foreign-futures-positions.pdf").stat().st_size > 50_000


def test_yearly_stambaugh_sign_matches_table2():
    m = re.search(r'\$\("s-year2"\)\.textContent\s*=\s*([^\n]+)', HTML)
    assert m, "#s-year2 assignment missing"
    expr = m.group(1)
    assert '-avg("bias")' in expr and '-avg("b")' in expr
    assert not re.search(r'(?<!-)avg\("', expr), f"un-negated avg() in #s-year2: {expr}"
    years = [t for k, t in TESTS.items() if k.startswith("year_")]
    avg_b = sum(t["b"] for t in years) / len(years)
    avg_bias = sum(t["bias"] for t in years) / len(years)
    assert -avg_b < 0 < -avg_bias
