# 外資台指期空單變多，台股真的會跌嗎？

用 2018–2026 年的每日資料，檢驗一個很流行的說法：外資台指期淨空單越多，之後台股越弱。

**結果網站：<https://droppey.github.io/foreign-futures-positions/>**

## 結論

看不出外資空單的絕對數量能預測之後一週的台股：空單每多 1 萬口，之後一週報酬平均低 0.03%，不顯著（p = 0.51 和 0.45）。照空單多寡做空，每年平均賠 6.7%，同期一直做多是賺 23.5%。

有兩個值得用新資料再驗證的線索，都不是主要檢定：

- **5 天變化量**（事先定好的次要檢定）通過了顯著標準，空單每多 1 萬口，之後一週報酬平均低 0.70%。但事後換 4 種取樣起點，四種都沒有同時通過兩種檢定；五種起點合起來算是低 0.39%，有通過。
- **同一年內的高低**（事後檢查）：扣掉當年平均後，空單每多 1 萬口，之後一週報酬平均低 0.43%，有通過檢定。但當年平均要到年底才知道，當時無法照做；改用當時看得到的過去 250 天百分位，就不顯著。

這是研究練習，不是投資建議。

## 做法

- **訊號**：外資淨部位 = 台指期 ＋ 小台 ÷ 4 ＋ 微台 ÷ 20，單位是約當大台口數。
- **進場時間**：部位在收盤後才公布，所以從隔天日盤開盤算起，持有 5 個交易日。
- **報酬**：近月台指期開盤到開盤，最後結算日換月，每段報酬的頭尾是同一個契約。
- **檢定**：期間不重疊的迴歸（Newey-West），加上平移檢定（把訊號隨機錯開 1,000 次）。兩個 p 值都小於 0.05 才算顯著。
- **回測**：扣期交稅、手續費和滑價，並把成本加倍再算一次。

主要檢定、次要檢定和回測規則在看到結果之前就寫定，見 [`DESIGN.md`](DESIGN.md) 和第一個 commit。之後的修改都在文件裡註明時間和原因。實作計畫是 [`PLAN.md`](PLAN.md)。

## 資料

| 資料 | 來源 |
|---|---|
| 外資期貨未平倉 | FinMind `TaiwanFuturesInstitutionalInvestors`（`TX`、`MTX`、`TMF`，2018-06-05 起） |
| 外資現貨買賣超 | FinMind `TaiwanStockTotalInstitutionalInvestors`，取 `Foreign_Investor` |
| 加權指數 | FinMind `TaiwanStockPrice`（`TAIEX`） |
| 台指期每日行情 | 期交所 `futDataDown`：2018–2025 年是年度檔，2026 年逐月下載 |
| 對帳 | 期交所 `futContractsDateDown`，只提供最近三年 |

資料期間 2018-06-05 到 2026-11-30。原始資料不放進 repo（轉載授權不明）：`run.py` 會下載並快取在 `data/raw/`，repo 裡只有算好的結果 `site/data.js`。

處理時要小心的地方：

- 三種契約的部位會互抵，只看台指期會看錯。
- 契約金額會跟著指數變大，所以用口數。
- 最後結算日的未平倉不含到期契約，那天的變化不能算。
- 結算日會因為假日順延（例如 2023-01-30），要從行情檔判斷。
- 期交所的年度檔每列比表頭多一欄，直接用 pandas 讀會錯位。
- 加權指數 9:00 的開盤值多半還沒反映隔夜漲跌，不適合拿來算報酬。

## 論文

英文 working paper：[`site/foreign-futures-positions.pdf`](site/foreign-futures-positions.pdf)（[線上版](https://droppey.github.io/foreign-futures-positions/foreign-futures-positions.pdf)）。內容和網站是同一份結果，另外加上文獻、方法細節，以及事先定好和事後才加的檢查各自的 commit。

論文裡的數字全部從 `results/results.json` 讀進來（`run.py` 寫網站資料時同時寫出這份檔案），結論句旁邊有檢查，結果改變時編譯會失敗。只重編 PDF：

```bash
uv run python run.py paper
```

## 怎麼跑

需要 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync                              # 安裝套件
uv run python run.py                 # 抓資料、檢查、算結果，寫出 site/data.js、results/results.json、論文的圖和 PDF
uv run python run.py --check-only    # 只做資料檢查
uv run pytest                        # 不連網的測試
uv run pytest -m live                # 連網對帳：抽樣比對 FinMind 和期交所的部位
```

網站不需要伺服器，用瀏覽器直接打開 `site/index.html` 就能看。

## 檔案

- `study/`：下載與快取、部位訊號、期貨報酬、檢定、回測、輸出
- `run.py`：跑完整個研究
- `paper/`：論文原稿（Typst）、參考文獻和圖；PDF 輸出到 `site/`
- `results/results.json`：論文讀的結果
- `site/`：結果網站，單一 HTML 加手寫 SVG 圖表，不連外部資源
- `tests/`：測試
