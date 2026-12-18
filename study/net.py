"""Downloads with a local cache, so a rerun never asks the same server twice."""
import calendar
import csv
import http.client
import io
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from study.config import RAW

FINMIND = "https://api.finmindtrade.com/api/v4/data"
TAIFEX_DAILY = "https://www.taifex.com.tw/cht/3/futDataDown"


def ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    # TW exchange certs lack a Subject Key Identifier; Python 3.13+ strict mode rejects them.
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return ctx


def _download(url: str, form: dict | None = None) -> bytes:
    body = urllib.parse.urlencode(form).encode() if form else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):  # TAIFEX sometimes drops the connection halfway through a yearly file
        time.sleep(1 + 4 * attempt)  # be polite to free services
        try:
            with urllib.request.urlopen(req, timeout=120, context=ssl_context()) as r:
                return r.read()
        except (http.client.IncompleteRead, ConnectionError, TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise


def _write(cache: Path, data: bytes) -> None:
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_name(cache.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, cache)  # an interrupted write never leaves half a file behind


def finmind(dataset: str, data_id: str, start: str, end: str) -> list[dict]:
    cache = RAW / f"finmind_{dataset}_{data_id}_{start}_{end}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))["data"]
    query = {"dataset": dataset, "data_id": data_id, "start_date": start, "end_date": end}
    body = _download(f"{FINMIND}?{urllib.parse.urlencode({k: v for k, v in query.items() if v})}")
    payload = json.loads(body)
    rows = payload.get("data") or []
    if payload.get("msg") != "success" or not rows:
        # Never cache this: a rate-limit reply would otherwise be read back as "no data" forever.
        raise RuntimeError(f"FinMind {dataset} {data_id}: msg={payload.get('msg')!r}, rows={len(rows)}")
    _write(cache, body)
    return rows


def _taifex_rows(body: bytes, what: str) -> list[list[str]]:
    if body[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            body = z.read(z.namelist()[0])
    # csv, not pandas: yearly files have one more field per row than in the header, which shifts pandas' columns
    rows = [r for r in csv.reader(io.StringIO(body.decode("cp950", "replace"))) if len(r) > 1]
    if not rows or rows[0][0] != "交易日期":
        raise RuntimeError(f"TAIFEX {what}: the reply is not a price file")
    return rows[1:]


def taifex_tx() -> list[list[str]]:
    """Every TX row of 2018-01 to 2026-11. 2026 has no yearly file yet, so it comes month by month."""
    wanted = [(str(y), {"down_type": "2", "his_year": str(y)}) for y in range(2018, 2026)]
    wanted += [(f"2026-{m:02}", {"down_type": "1", "commodity_id": "TX", "queryStartDate": f"2026/{m:02}/01",
                                 "queryEndDate": f"2026/{m:02}/{calendar.monthrange(2026, m)[1]}"})
               for m in range(1, 12)]
    out = []
    for name, form in wanted:
        cache = RAW / f"taifex_fut_{name}.bin"
        body = cache.read_bytes() if cache.exists() else _download(TAIFEX_DAILY, form)
        rows = _taifex_rows(body, name)
        if not cache.exists():
            _write(cache, body)
        out += [r for r in rows if r[1].strip() == "TX"]
    return out
