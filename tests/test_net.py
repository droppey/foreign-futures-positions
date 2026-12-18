import http.client
import io
import ssl
import urllib.error
import zipfile

import pytest

from study import net

ARGS = ("TaiwanStockPrice", "TAIEX", "2018-06-05", "2026-11-30")
HEAD = "交易日期,契約,到期月份(週別),開盤價\n"
CSV = (HEAD + "2018/06/05,TX,201806  ,100,\n2018/06/05,MTX,201806  ,100,\n").encode("cp950")


@pytest.fixture
def raw(tmp_path, monkeypatch):
    monkeypatch.setattr(net, "RAW", tmp_path)
    return tmp_path


def reply(monkeypatch, body):
    calls = []
    monkeypatch.setattr(net, "_download", lambda url, form=None: calls.append((url, form)) or body)
    return calls


@pytest.mark.parametrize("body", [b'{"msg": "upper limit", "status": 402}', b'{"msg": "success", "data": []}'])
def test_finmind_error_or_empty_is_not_cached(raw, monkeypatch, body):
    reply(monkeypatch, body)
    with pytest.raises(RuntimeError):
        net.finmind(*ARGS)
    assert list(raw.iterdir()) == []


def test_finmind_returns_rows_and_caches(raw, monkeypatch):
    calls = reply(monkeypatch, b'{"msg": "success", "data": [{"date": "2018-06-05"}]}')
    rows = net.finmind(*ARGS)
    assert rows == net.finmind(*ARGS) == [{"date": "2018-06-05"}]
    assert len(calls) == 1 and "data_id=TAIEX" in calls[0][0]


def test_finmind_omits_empty_data_id(raw, monkeypatch):
    calls = reply(monkeypatch, b'{"msg": "success", "data": [{"date": "2018-06-05"}]}')
    net.finmind("TaiwanStockTotalInstitutionalInvestors", "", *ARGS[2:])
    assert "data_id" not in calls[0][0]


def test_taifex_html_reply_is_not_cached(raw, monkeypatch):
    reply(monkeypatch, b"<html>")
    with pytest.raises(RuntimeError):
        net.taifex_tx()
    assert list(raw.iterdir()) == []


def test_taifex_keeps_only_tx(raw, monkeypatch):
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("2018_fut.csv", CSV)
    calls = []
    monkeypatch.setattr(net, "_download", lambda url, form=None: calls.append(form) or (
        z.getvalue() if form["down_type"] == "2" else CSV))
    rows = net.taifex_tx()
    assert {r[1] for r in rows} == {"TX"} and rows[0][3] == "100"
    assert [f["his_year"] for f in calls if "his_year" in f] == [str(y) for y in range(2018, 2026)]
    months = [(f["queryStartDate"], f["queryEndDate"]) for f in calls if "queryStartDate" in f]
    assert len(months) == 11 and months[1] == ("2026/02/01", "2026/02/28") and months[-1][1] == "2026/11/30"


def test_ssl_context_is_not_strict_but_verifies():
    ctx = net.ssl_context()
    assert not ctx.verify_flags & ssl.VERIFY_X509_STRICT
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname


@pytest.mark.parametrize("exc", [http.client.IncompleteRead(b""), urllib.error.URLError("reset")])
def test_broken_download_is_retried_then_reported(monkeypatch, exc):
    class Reply(io.BytesIO):
        def read(self):
            tries.append(1)
            if len(tries) < fail_until:
                raise exc
            return b"ok"

    monkeypatch.setattr(net.time, "sleep", lambda s: None)
    monkeypatch.setattr(net.urllib.request, "urlopen", lambda *a, **k: Reply())
    tries, fail_until = [], 3
    assert net._download("https://x.invalid") == b"ok"
    tries, fail_until = [], 99
    with pytest.raises(type(exc)):
        net._download("https://x.invalid")
    assert len(tries) == 3
