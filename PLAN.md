# 1-3 外資台指期空單：實作計畫

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal：** 檢驗外資期貨淨空單水位能不能預測之後一週的台指期報酬，做成可以公開的靜態網站。

**Architecture：** Python 分成下載、部位訊號、期貨報酬、檢定、回測、輸出六個模組，`run.py` 一次跑完，產生 `site/data.js`。`site/index.html` 是不用 build 的單頁網站，用 `<script src="data.js">` 讀資料，用手寫 SVG 畫圖。

**Tech Stack：** Python 3.12（uv）、pandas、statsmodels、pytest；網站是純 HTML/CSS/JS。

**Spec：** `DESIGN.md`（同資料夾，使用者 2026-12-14 已確認）。資料來源和陷阱見 `README.md`。

所有指令都在 `Work/1-3-foreign-futures-positions/` 裡執行。1-1（`../1-1-cbc-rates-financial-stocks/`）只能讀和複製，不能改，也不能 import。

## Global Constraints

- **主要檢定、次要檢定、回測規則以 `DESIGN.md` 為準，看到結果後不能改。** 真的要改，先問使用者，並在網站上寫明是事後加的。
- 期間 2018-06-05 到 2026-11-30；報酬的終點也不能超過 2026-11-30。
- 淨部位 = TX ＋ MTX ÷ 4 ＋ TMF ÷ 20，各為外資多方未平倉口數 − 空方未平倉口數；TMF 在 2024-07-29 以前算 0。
- 第 T 天的訊號 → 第 T+1 天日盤開盤進場 → 持有 h 個交易日 → 第 T+1+h 天開盤出場。
- 每一段報酬的頭尾是同一個契約；最後結算日開盤換到次月。最後結算日從行情檔推得，不用第三個星期三。
- 顯著 = Newey-West（落後 4 期）t 檢定和平移檢定的雙尾 p 值都小於 0.05。平移 1,000 次，至少錯開 50 個交易日，亂數種子 20261214。
- 成本：每次買或賣，期交稅十萬分之二 ＋ 手續費 50 元 ＋ 滑價 200 元，契約價值 = 價格 × 200。
- 報酬存成小數，部位單位是約當大台口數，現貨單位是億元；網站上才轉成百分比和萬口。
- 只用免費資料。原始資料快取在 `data/raw/`，不進 git。SSL 只關 `VERIFY_X509_STRICT`，憑證鏈和網域照樣驗證。
- 網站：純靜態、不連外部資源、不用 fetch、`<html lang="zh-Hant">`、淺色深色跟著系統、手機 390px 好讀、每張圖有文字摘要、註明不是投資建議。
- 不放個資。git 身分設成 `Droppey <26809331+droppey@users.noreply.github.com>`（只設這個 repo）。只做本機 commit，不 push；公開前要先問使用者。

## Review Focus

1. 結算日遇到假日順延（實例：2023-01-30）：照行情檔換月，不能算錯契約。→ Task 3 `test_settlement_follows_data_not_calendar`
2. 某份資料缺了一天，或日期對不上：要報錯並指出是哪一天，不能默默補 0 或往前填。→ Task 2 `test_missing_day_raises`、Task 3 `test_missing_open_raises`
3. 下載失敗時期交所回 HTML、FinMind 回流量限制：要報錯，不能存進快取。→ Task 1 兩個 `not_cached` 測試
4. 換邊和換月剛好同一天：成本算兩次交易，不是四次。→ Task 5 `test_flip_on_roll_day_costs_two_trades`
5. 直接雙擊 `site/index.html` 也要正常顯示。→ Task 7 `test_site_has_no_external_or_fetch`

## 檔案

| 檔案 | 負責 |
|---|---|
| `study/config.py` | 日期、參數 |
| `study/net.py` | 下載、快取、SSL、FinMind、期交所行情檔 |
| `study/signals.py` | 淨部位、5 天變化量、百分位、現貨買賣超 |
| `study/futures.py` | 行情檔解析、結算日、開盤到開盤報酬 |
| `study/stats.py` | 取樣、迴歸、平移檢定、分組 |
| `study/backtest.py` | 規則、成本、績效 |
| `study/export.py` | 組合結果、寫 `data.js` |
| `run.py` | 一個指令跑完 |
| `site/index.html`、`site/data.js` | 網站和資料（都進 git） |
| `tests/` | 每個模組一個測試檔；`test_live.py` 預設跳過 |

---

### Task 1：專案骨架和下載

**Files：** Create `pyproject.toml`、`.python-version`、`.gitignore`、`study/__init__.py`、`study/config.py`、`study/net.py`；Test `tests/test_net.py`

**Interfaces — Produces：**
- `config`：`ROOT`、`RAW`、`DATA_START = "2018-06-05"`、`DATA_END = "2026-11-30"`、`HOLD = 5`、`LOOKBACK = 250`、`NW_LAGS = 4`、`N_SHIFT = 1000`、`MIN_SHIFT = 50`、`SEED = 20261214`、`TAX = 0.00002`、`FEE = 50`、`SLIPPAGE = 200`、`MULTIPLIER = 200`
- `net.finmind(dataset: str, data_id: str, start: str, end: str) -> list[dict]`（`data_id` 是空字串時，網址不帶這個參數）
- `net.taifex_tx() -> list[list[str]]`：期間內所有 TX 列，不含表頭
- 下載都經過 `net._download(url: str, form: dict | None = None) -> bytes`

- [ ] **Step 1：建 repo，先把設計存進歷史。** 這個 commit 早於任何結果，可以證明檢定是事先定好的。

```bash
git init -b main
git config user.name "Droppey"
git config user.email "26809331+droppey@users.noreply.github.com"
git add README.md DESIGN.md PLAN.md
git commit -m "Pre-register design before looking at any returns"
uv init --bare --python 3.12 && uv python pin 3.12
uv add pandas statsmodels && uv add --dev pytest
```

`pyproject.toml` 的 pytest 設定和 `.gitignore` 照 1-1。

- [ ] **Step 2：寫會失敗的測試**
  - `test_finmind_error_is_not_cached`、`test_finmind_empty_success_is_an_error`、`test_finmind_returns_rows_and_caches`、`test_ssl_context_is_not_strict_but_verifies`：照 1-1 的 `tests/test_net.py`
  - `test_finmind_omits_empty_data_id`：網址裡沒有 `data_id`
  - `test_taifex_html_reply_is_not_cached`：`_download` 回 `b"<html>"` → `RuntimeError`，快取資料夾是空的
  - `test_taifex_keeps_only_tx`：假的 CSV 有 TX 和 MTX 列 → 只留 TX

- [ ] **Step 3：** `uv run pytest tests/test_net.py` → FAIL

- [ ] **Step 4：實作。** 從 1-1 的 `study/net.py` 複製後修改。期交所行情 `POST https://www.taifex.com.tw/cht/3/futDataDown`：
  - 2018–2025：`down_type=2&his_year=YYYY`，回傳 zip，裡面一個 CSV。
  - 2026：沒有年度檔，用 `down_type=1&queryStartDate=2026/01/01&queryEndDate=2026/01/31&commodity_id=TX` 逐月抓，回傳 CSV。
  - 編碼 cp950。第一個欄位不是 `交易日期` 就是錯誤回應，丟 `RuntimeError`，不寫快取。
  - 用 `csv` 模組讀，不能用 pandas 直接讀：資料列有 20 欄，表頭只有 19 欄，pandas 會整個錯位。

- [ ] **Step 5：** `uv run pytest tests/test_net.py` → 全部通過。**Commit** `Add cached downloads`

### Task 2：部位訊號

**Files：** Create `study/signals.py`；Test `tests/test_signals.py`

**Interfaces — Produces**（索引都是交易日 `DatetimeIndex`）：
- `net_position(rows_by_contract: dict[str, list[dict]], days) -> pd.Series`，鍵是 `TX`、`MTX`、`TMF`
- `change_5d(net: pd.Series, settlement_days: set[pd.Timestamp]) -> pd.Series`
- `percentile_250(net: pd.Series) -> pd.Series`：當天在過去 250 天（含當天）裡的百分位，0 到 1；不滿 250 天是 NaN
- `spot_5d(rows: list[dict], days) -> pd.Series`：`Foreign_Investor` 的買 − 賣，5 天合計，億元

欄位：`institutional_investors == "外資"`、`long_open_interest_balance_volume`、`short_open_interest_balance_volume`。

- [ ] **Step 1：寫會失敗的測試**
  - `test_net_position_combines_contracts`：TX 多 100 空 300、MTX 多 40 空 0、TMF 多 0 空 20 → −191
  - `test_tmf_before_listing_is_zero`
  - `test_missing_day_raises`：TX 少一天，或 TMF 在 2024-07-29 以後少一天 → `ValueError`，訊息有那個日期
  - `test_change_skips_settlement_day`：每天 +10，結算日那天跳 −500 → 包含它的 5 天變化是 40
  - `test_signals_do_not_see_future`：改掉第 T 天以後的所有部位，三種訊號在第 T 天以前（含）都不變
  - `test_spot_uses_foreign_investor_only`：同一天另有 `Foreign_Dealer_Self` → 不計入

- [ ] **Step 2：** 跑 → FAIL。**Step 3：** 實作。**Step 4：** 跑 → 通過。**Step 5：Commit** `Add position signals`

### Task 3：期貨報酬

**Files：** Create `study/futures.py`；Test `tests/test_futures.py`

**Interfaces — Produces：**
- `day_opens(rows: list[list[str]]) -> pd.DataFrame`：列是日期，欄是到期月份，值是日盤開盤價。只留 `交易時段`（第 18 欄）是 `一般`、到期月份去空白後符合 `^\d{6}$` 的列；`-` 當成缺值
- `settlement_days(opens) -> set[pd.Timestamp]`：當天最近月的契約，在下一個交易日已經沒有列，這天就是最後結算日
- `open_to_open(opens, settlements) -> pd.Series`：索引 d 的值是 d 開盤到下一個交易日開盤的報酬；最後一天是 NaN
- `entry_price(opens, settlements) -> pd.Series`：d 開盤時要持有的契約的開盤價
- `forward_return(daily: pd.Series, hold: int) -> pd.Series`：索引 T 的值是 T+1 開盤到 T+1+hold 開盤的報酬，不夠長是 NaN

- [ ] **Step 1：寫會失敗的測試**
  - `test_filters_night_spread_and_weekly`：盤後、`201801/201802`、`201801W1` 都被濾掉
  - `test_settlement_follows_data_not_calendar`：202301 最後一列在 2023-01-30 → 那天是結算日
  - `test_last_day_of_data_is_not_settlement`
  - `test_roll_has_no_fake_return`：近月一直 100、次月一直 90 → 每天報酬都是 0
  - `test_missing_open_raises`：要用的契約那天沒有開盤價 → `ValueError`，訊息有日期
  - `test_forward_return_starts_next_open`：每天報酬不同，手算核對 hold = 1 和 5；改掉索引 T 的日報酬（T 開盤到 T+1 開盤），結果不變

- [ ] **Step 2：** 跑 → FAIL。**Step 3：** 實作。**Step 4：** 跑 → 通過。**Step 5：Commit** `Add rolled futures returns`

### Task 4：檢定

**Files：** Create `study/stats.py`；Test `tests/test_stats.py`

**Interfaces — Produces：**
- `regress(signal: pd.Series, fwd: pd.Series, step: int, offset: int = 0, control: pd.Series | None = None) -> dict`：鍵 `b, ci_low, ci_high, p_t, p_shift, n, significant`
- `groups(signal, fwd, step, k=5) -> list[dict]`：由空單最多到最少，每組 `low, high, mean, ci_low, ci_high, n`
- `hedge_split(net, spot, fwd, step) -> dict`：只看 `net < 0`；`buying`（現貨 > 0）、`selling`（現貨 < 0）各有 `mean, ci_low, ci_high, n`，加上差距 `diff, p`（Welch t 檢定）

平移檢定在**每天**的訊號上做，再取樣，這樣每次錯開的天數才是任意的：

```text
先切掉訊號或報酬是 NaN 的頭尾，剩 N 個連續交易日；中間還有 NaN 就報錯
k 從 [50, N − 50] 隨機抽 → 訊號 = np.roll(訊號, k)，報酬和控制變數不動
每隔 step 天取樣 → 重算 b
p = (1 + 隨機 |b| ≥ 真實 |b| 的次數) ÷ (1 + 1000)
```

- [ ] **Step 1：寫會失敗的測試**
  - `test_sampling_does_not_overlap`：step 5、offset 2 取到的位置是 2、7、12…
  - `test_recovers_known_slope`：報酬 = 0.5 × 訊號 ＋ 小雜訊 → b 在 0.45–0.55，`significant` 是 True
  - `test_false_positive_rate`：訊號是很慢的 AR(1)（係數 0.98）、報酬是無關的雜訊，2,000 天重複 200 次 → `significant` 的比例不超過 0.09
  - `test_needs_both_p_values`：一個 p 是 0.01、另一個是 0.2 → False
  - `test_control_removes_confounder`：報酬只跟控制變數有關，訊號和控制變數相關 → 沒有控制時顯著，加入後不顯著
  - `test_same_seed_same_result`
  - `test_groups_are_ordered_and_complete`：五組 n 加起來等於樣本數，第一組訊號最低
  - `test_hedge_split_uses_only_net_short`

- [ ] **Step 2：** 跑 → FAIL。**Step 3：** 實作（t 檢定用 statsmodels `OLS.fit(cov_type="HAC", cov_kwds={"maxlags": 4})`）。**Step 4：** 跑 → 通過。**Step 5：Commit** `Add predictive tests`

### Task 5：回測

**Files：** Create `study/backtest.py`；Test `tests/test_backtest.py`

**Interfaces — Produces：**
- `positions(net: pd.Series, rule: str) -> pd.Series`：每天開盤後持有的方向（1 或 −1）。`rule` 是 `"relative"`（淨部位低於過去 250 天中位數就 −1，否則 1）、`"follow"`（淨部位 < 0 就 −1，否則 1）、`"long"`（一直 1）。三種規則都從第一個滿 250 天的 T 開始，每 5 天決定一次，T+1 開始生效
- `run(pos, daily, price, settlements, cost_multiple: float = 1) -> dict`：`equity`（每日淨值）、`annual_return`、`annual_vol`、`max_drawdown`、`flips`

每天淨值 = 前一天 ×（1 ＋ 方向 × 日報酬 − 成本）。一次交易的成本比例 = 0.00002 ＋ 250 ÷（價格 × 200）。進場和最後出場各一次；換邊、換月、或兩者同一天，都是兩次。年化報酬用實際日曆天數，波動乘 √245。

- [ ] **Step 1：寫會失敗的測試**
  - `test_signal_takes_effect_next_open`
  - `test_decides_every_five_days`：中間幾天訊號翻來翻去，方向不變
  - `test_all_rules_start_same_day`
  - `test_equity_by_hand`：3 天、價格 10,000、報酬 1%、−1%、2%，手算核對有成本和 `cost_multiple=0` 兩種
  - `test_flip_on_roll_day_costs_two_trades`
  - `test_max_drawdown_by_hand`：淨值 1、1.2、0.9、1.1 → 0.25

- [ ] **Step 2：** 跑 → FAIL。**Step 3：** 實作。**Step 4：** 跑 → 通過。**Step 5：Commit** `Add backtest`

### Task 6：跑真實資料，輸出結果

**Files：** Create `study/export.py`、`run.py`、`tests/test_live.py`、`site/data.js`（產生）；Test `tests/test_export.py`

**Interfaces — Produces：** `window.STUDY`，鍵是 `meta`（起訖日、交易日數）、`tests`（每項 `id, label, role, b, ci_low, ci_high, p_t, p_shift, n, significant`）、`groups`、`hedge`、`series`（每日 `date, net, taiex`）、`backtest`（三種規則，各有 `cost_multiple` 0、1、2 的績效；淨值只放 1 倍）。`clean` 和 `write_data_js` 從 1-1 複製。

`tests` 的 `id`：
- `main`
- 次要：`next_day`、`change`、`with_spot`
- 參考：`month`
- 穩健性：`offset_1` 到 `offset_4`、`year_2018` 到 `year_2026`、`no_2020`、`percentile`

逐年和排除 2020 年：先照主要檢定取樣，再篩選，樣本太少所以只報 `b`、信賴區間和 `n`，p 值和 `significant` 放 null。

- [ ] **Step 1：寫會失敗的測試**：`test_every_registered_test_is_exported`（`id` 集合跟上面完全一樣）、`test_data_js_is_valid_json`、`test_no_nan`

- [ ] **Step 2：實作 `export.py` 和 `run.py`。** `run.py` 先做檢查，任何一項不過就停，不印也不輸出結果：
  - 部位、現貨、行情、加權指數的交易日完全一致
  - 期貨日報酬和加權指數開盤到開盤報酬的相關係數 ≥ 0.95
  - 最後結算日每個月剛好一天

- [ ] **Step 3：** `uv run python run.py --check-only`（只做檢查）→ 印出 `檢查通過`。不過的話先查原因，不能放寬門檻。**Commit** `Add pipeline with sanity checks`

- [ ] **Step 4：** `uv run python run.py` → 產生 `site/data.js`；再跑一次，檔案完全相同。

- [ ] **Step 5：`tests/test_live.py`**：隨機抽 10 個 2023-12-14 以後的日期，FinMind 外資 TX、MTX 多空未平倉跟期交所 `futContractsDateDown` 一致。網站只給最近三年，範圍用執行當天往前算。`uv run pytest -m live` → 通過。**Commit** `Add results`

### Task 7：網站

**Files：** Create `site/index.html`；Test `tests/test_site.py`

**Interfaces — Consumes：** Task 6 的 `window.STUDY`

- [ ] **Step 1：把主要結果告訴使用者，附上結論草稿，等確認。** 草稿要寫明顯不顯著；不顯著時寫「看不出」，不能寫「證明沒有」。等回覆時可以先做其他區塊，標題放草稿。

- [ ] **Step 2：寫會失敗的測試**
  - `test_site_has_no_external_or_fetch`：沒有 `http` 開頭的 `src`、`<link href>`、`@import`，也沒有 `fetch(`
  - `test_lang_and_viewport`
  - `test_headline_numbers_exist_in_data`：標題裡每個數字都能從 `data.js` 算出來
  - `test_required_notes`：有「不是投資建議」、有「0.14」的檢定力說明、有每一條 `DESIGN.md` 第 10 節的限制

- [ ] **Step 3：實作。** 先讀 dataviz skill。版面照 `DESIGN.md` 第 8 節，顏色、字級和間距沿用 1-1 的 `site/index.html`，兩個網站看起來是同一系列；標題用系統字型，不做字型子集。
  - 圖 1：五組的平均報酬加 95% 信賴區間，圖說寫明分組界線是事後才知道的
  - 圖 2：淨部位和加權指數上下兩格、共用時間軸，不用雙 Y 軸；可以選年份
  - 圖 3：買現貨、賣現貨兩組，加信賴區間
  - 圖 4：三條淨值線，旁邊放績效表，包含成本加倍
  - 檢定表：主要、次要、參考、穩健性分開，全部列出

- [ ] **Step 4：** `uv run pytest` → 全部通過。用瀏覽器直接開檔案，看 1280px 和 390px、淺色和深色，沒有水平捲動、文字重疊或 console 錯誤。**Commit** `Add site`

### Task 8：收尾

- [ ] **Step 1：** README 改成給外人看的版本，結構照 1-1：結論、做法、資料、怎麼跑、檔案。原本的資料陷阱保留在「資料」一節。
- [ ] **Step 2：** 刪掉 `data/raw/`，從頭跑 `uv sync`、`uv run python run.py`、`uv run pytest`、`uv run pytest -m live` → 都成功，`site/data.js` 沒有變化。
- [ ] **Step 3：** 檢查 repo 裡沒有個資（真實 email、使用者資料夾路徑）。**Commit** `Write public README`
- [ ] **Step 4：** 問使用者要不要公開、網站上放什麼名字。
