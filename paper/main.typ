// Every result below is read from results.json; prose that depends on a result is guarded by an assert.
#let r = json("/results/results.json")
#let T = r.tests.fold((:), (acc, t) => { acc.insert(t.id, t); acc })
#let B = r.backtest
#let HG = r.hedge

// ---------- formatting ----------
#let fmt(x, d: 2) = {
  if x == none { return "—" }
  let y = calc.round(calc.abs(x), digits: d)
  let parts = str(y).split(".")
  let frac = if parts.len() > 1 { parts.at(1) } else { "" }
  while frac.len() < d { frac += "0" }
  let body = if d > 0 { parts.at(0) + "." + frac } else { parts.at(0) }
  if x < 0 and y > 0 { "−" + body } else { body }
}
#let intfmt(n) = {
  let s = str(calc.abs(n))
  let out = ""
  while s.len() > 3 {
    out = "," + s.slice(s.len() - 3) + out
    s = s.slice(0, s.len() - 3)
  }
  (if n < 0 { "−" } else { "" }) + s + out
}
#let pc(x, d: 2) = if x == none { "—" } else { fmt(100 * x, d: d) + "%" }
#let spc(x, d: 2) = if x == none { "—" } else if x > 0 and calc.round(100 * x, digits: d) > 0 { "+" + pc(x, d: d) } else { pc(x, d: d) }
#let pe(p) = if p == none { "—" } else if p < 0.001 { "< 0.001" } else { "= " + fmt(p, d: 3) }
#let pv(p) = if p == none { "—" } else if p < 0.001 { "< 0.001" } else { fmt(p, d: 3) }
#let ci(t) = [[#spc(t.ci_low), #spc(t.ci_high)]]
#let ps(t) = [_t_-test _p_ #pe(t.p_t), shift-test _p_ #pe(t.p_shift)]
#let words = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
#let nw(n) = if n < words.len() { words.at(n) } else { str(n) }
#let citet(key) = cite(key, form: "prose")

// ---------- derived values ----------
#let cost(rule, m: 1) = B.at(rule).costs.at(str(m))
#let years = r.tests.filter(t => t.id.starts-with("year_"))
#let years-sure = years.filter(t => t.ci_low > 0)
#let offsets = range(1, 5).map(k => T.at("offset_" + str(k)))
#let ch-offsets = range(1, 5).map(k => T.at("change_offset_" + str(k)))
#let SB = r.stambaugh
#let year-bias = years.map(t => t.bias).sum() / years.len()
#let year-b = years.map(t => t.b).sum() / years.len()
#let yr(d) = d.slice(0, 4)

// the prose below says these things; stop the build if the results ever disagree
#let M = T.main
#assert(not M.significant and M.p_t > 0.05 and M.p_shift > 0.05 and M.b > 0 and M.ci_low < 0)
#assert(("next_day", "with_spot", "month", "percentile").all(k => not T.at(k).significant and T.at(k).p_t > 0.05))
#assert(offsets.all(t => not t.significant and t.p_t > 0.05))
#assert(T.change.significant and T.change.b > 0)
#assert(ch-offsets.all(t => not t.significant and t.b > 0 and t.b < T.change.b))
#assert(ch-offsets.filter(t => t.p_t < 0.05).len() == 1)
#assert(T.change_daily.significant and T.change_daily.b > 0 and T.change_daily.b < T.change.b)
#assert(not T.vs_past.significant and T.vs_past.p_t > 0.05 and T.vs_past.b > 0 and not T.percentile.significant)
#assert(calc.abs(SB.bias) * 10 < M.b and calc.abs(SB.corr) * 10 < 1 and year-bias < 0 and calc.abs(year-bias) * 5 < year-b)  // "small and points the other way"
#assert(years.all(t => t.b > 0) and years-sure.len() == 1 and T.no_2020.b > 0 and T.no_2020.ci_low < 0 and T.no_2020.p_t == none)
#assert(cost("relative", m: 2).annual_return < 0 and cost("follow", m: 2).annual_return < 0)
#assert(HG.p > 0.05 and HG.buying.mean < HG.selling.mean)
#assert(cost("relative").annual_return < 0 and cost("follow").annual_return < 0 and cost("long").annual_return > 0)
#assert(cost("relative", m: 0).annual_return < 0 and cost("follow", m: 0).annual_return < 0)
#assert(cost("follow").annual_return < cost("relative").annual_return)
#assert(cost("relative").max_drawdown > 2 * cost("long").max_drawdown)
#assert(yr(r.meta.start) == "2018" and yr(r.meta.end) == "2026")  // "eight and a half years"
#assert(B.relative.short_share > 0.5 and r.meta.n_short_days * 2 > r.meta.n_days)

#metadata((main_sig: T.main.significant, change_sig: T.change.significant, vs_past_sig: T.vs_past.significant)) <headline>

// ---------- layout ----------
#set document(title: "Do Foreign Investors' Short Futures Positions Predict Taiwan's Stock Market?", author: "Droppey")
#set page(paper: "a4", margin: (x: 2.6cm, y: 2.7cm), numbering: "1")
#set text(font: "New Computer Modern", size: 11pt, lang: "en")
#set par(justify: true, first-line-indent: 1.4em, leading: 0.62em, spacing: 0.62em)
#set heading(numbering: (..nums) => nums.pos().map(str).join("."))
#show heading.where(level: 1): it => block(above: 1.5em, below: 0.8em, text(size: 11.5pt, it))
#show heading.where(level: 2): it => block(above: 1.2em, below: 0.7em, text(size: 11pt, style: "italic", weight: "regular", it))
#set footnote.entry(separator: line(length: 4cm, stroke: 0.5pt))
#show figure.caption: set text(size: 9.5pt)
#show figure.caption: set align(left)
#show figure.where(kind: table): set figure.caption(position: top)
#set figure(placement: auto, gap: 0.9em)
#set table(stroke: none, inset: (x: 5pt, y: 3.5pt))
#show table: set text(size: 9.5pt)
#let rule(w) = table.hline(stroke: w)
#let note(body) = block(width: 100%, above: 0.7em, {
  set align(left)
  set par(justify: true, first-line-indent: 0em)
  text(size: 8.5pt, body)
})
#let panel(n, body) = table.cell(colspan: n, align: left, inset: (top: 6pt, bottom: 3pt), emph(body))

#align(center)[
  #text(size: 15pt, weight: "bold")[Do Foreign Investors' Short Futures Positions \ Predict Taiwan's Stock Market?]
  #v(0.9em)
  Droppey#footnote[The accompanying code downloads the raw data, rebuilds every number, table and figure in this paper, and compiles it with one command. Data run from #r.meta.start to #r.meta.end. A companion website in Chinese shows the same results: #link("https://droppey.github.io/foreign-futures-positions/")[droppey.github.io/foreign-futures-positions]\; code at #link("https://github.com/droppey/foreign-futures-positions")[github.com/droppey/foreign-futures-positions].]
  #v(0.3em)
  #text(size: 10pt)[December 2026]
]
#v(0.8em)
#pad(x: 2.2em)[
  #set text(size: 9.8pt)
  #set par(first-line-indent: 0em)
  *Abstract.* Taiwan's futures exchange publishes foreign institutional investors' net position in index futures every day, and market commentary often reads a large net short as a bearish signal. I test that reading on #yr(r.meta.start)–#yr(r.meta.end). The pre-specified main test asks whether the size of the net position predicts the next week's futures return. It does not: each additional 10,000 contracts net short goes with a next-week return lower by #pc(M.b) (95 percent interval #ci(M)), with _t_-test _p_ #pe(M.p_t) and shift-test _p_ #pe(M.p_shift). Shorting the index whenever foreigners were unusually short lost #pc(calc.abs(cost("relative").annual_return), d: 1) a year after costs while holding the index long gained #pc(cost("long").annual_return, d: 1). One other measure points the other way: the five-day change in the position, a secondary test, passes both tests, but not when the weekly sample starts on any of the four other days.
  #v(0.4em)
  *JEL:* G12, G14, G15. #h(1em) *Keywords:* futures positions, foreign investors, return predictability, Taiwan.
]

= Introduction

Every afternoon the Taiwan Futures Exchange reports how many index-futures contracts the three groups of institutional investors hold. The foreign investors' figure draws the most attention. When foreigners are heavily net short, commentary in Taiwan often reads it as a sign that informed money expects a fall. There is some basis for the idea: foreign institutions trade more profitably than domestic investors on the exchange @chuang2019, and in U.S. futures the positions of trader groups are correlated with later returns @wang2003. There is also reason for doubt. Much of the foreign short position may hedge large holdings of Taiwanese stocks: hedging positions do not signal bearish informed trading, and under hedging-pressure theory, net-short hedging can even carry a positive risk premium for long holders @deroon2000.

This paper tests the reading directly. The question, fixed before any return was computed, is whether the level of foreign investors' net position in index futures predicts the return on index futures over the next five trading days. The answer is no. The slope has the expected sign but is tiny and far from significant, and trading on the signal would have lost money in a market that rose strongly.

One clue points the other way, and I report it in the results. The five-day change in the position, a secondary test, passes both significance tests, but not when the weekly sampling starts on any of the four other days. It is a lead to test on new data, not a finding. The level measured against its average over the past 250 trading days, a check added after the results, does not pass.

= Data

*Positions.* The daily open interest of foreign institutional investors in Taiwan index futures comes from FinMind (`TaiwanFuturesInstitutionalInvestors`), which republishes the exchange's figures. The net position is long minus short open interest in contracts, combining the three sizes of the index contract in big-contract equivalents: the big contract, the mini contract divided by four and the micro contract, listed in July 2024, divided by twenty. A negative value is a net short. Foreigners were net short on #intfmt(r.meta.n_short_days) of #intfmt(r.meta.n_days) trading days (@fig-series).

*Returns.* The return is that of the front-month big contract from one day's open to the next day's open, chained over five days. On each final settlement day the position moves to the next month at the open, so every return compares two prices of the same contract. Futures returns are tradable and already reflect expected dividends. Daily TAIEX closing prices, from FinMind (`TaiwanStockPrice`), are used only to check the futures returns, which correlate closely with them, and for @fig-series.

*Spot flows.* Foreign investors' net purchases of listed Taiwanese equities come from FinMind (`TaiwanStockTotalInstitutionalInvestors`), keeping only `Foreign_Investor` (excluding foreign proprietary dealers) and summing daily net buying over the previous five trading days.

*Timing.* The positions are published after the close. A position observed on day _t_ is therefore matched to the return from the open of day _t_ + 1.

#figure(
  image("fig1_series.svg", width: 100%),
  caption: [Foreign investors' net position in Taiwan index futures, in 10,000 big-contract equivalents, and the TAIEX, #yr(r.meta.start)–#yr(r.meta.end).],
) <fig-series>

= Method <sec-method>

Each test regresses the forward return on a signal, return = _a_ + _b_ × signal. The level is measured in 10,000 contracts, so _b_ is the return difference per 10,000 contracts. If more shorts predict lower returns, _b_ is positive. For the main test the sample takes every fifth trading day, so that five-day returns do not overlap, and the standard errors are Newey–West with four lags @newey1987.

The net position moves slowly, which causes two problems. Slopes on a slow-moving regressor vary more by chance than the usual formula allows, and when return shocks move with the regressor's own shocks, the slope is also biased in small samples @stambaugh1999. The second test addresses the first problem. It shifts the whole signal series by a random number of days, at least fifty, wrapping the end around to the start, and re-estimates the slope 1,000 times. The shift keeps the signal's persistence but breaks its link with later returns, so the shifted slopes show how far a slope strays by chance when the two are unrelated. It cannot show the bias, because the shift also breaks the link between the two series' shocks; I estimate the bias separately with Stambaugh's first-order formula. The shift-test _p_-value is one plus the number of shifted slopes at least as large in absolute value as the actual one, divided by 1,001, so it is never below one in 1,001. When a control variable is included, only the part of the signal it does not explain is shifted. A result counts as significant only if both _p_-values are below 0.05.

The design document, committed before any return was computed (commit a7d8da8), names one main test and four secondary or reference tests: the level against the next day's return, the five-day change against the next week, the level controlling for foreigners' net purchases of stocks over the previous five days, and, for reference only, the level against the next twenty days. Because settlement-day open interest drops the expiring contract, the five-day change sets the daily position change on each final settlement day to zero before summing daily changes over five trading days. It also splits net-short days by whether foreigners bought or sold stocks over the previous five days, to separate hedging from bearish positions. It lists the robustness checks: the four other starting days for the weekly sampling, each year separately, the sample without 2020, and the level replaced by its percentile within the past 250 days. The residual shift with a control was added in the commit that wrote the tests, before the results commit, after simulated data showed that shifting the raw signal rejected too often. The design document noted that with about 410 weekly observations, only a correlation near 0.14 would be detected 80 percent of the time.

Three checks came later and are labelled post hoc throughout. After the change test passed, its four other starting days were run (commit 1ebab77). After an independent reviewer judged that this understated the contrary evidence, two more were added (commit 9ca8a5c): the change test using every day with overlapping returns and ten Newey–West lags, and the level minus its calendar-year mean. A year's mean is known only at the year's end, so that second check used later data, and its shift test was not valid for it, because shifting moved the later data away. After an outside audit of the published version I replaced it with the level minus its mean over the past 250 trading days, which uses only data known at the time. The calendar-year version passed both tests; the replacement does not. The audit also led to two smaller corrections. Signals that need a warm-up period, the percentile and the spot flows, are now sampled on the same days as the main test, not on days counted from the end of their warm-up; this reversed the order of the two groups in the hedging split. And the backtest's share of days short now counts only the days it held a position. The many tests here are exactly the setting in which some pass by chance @simmons2011 @harvey2016.

A trading rule illustrates the main signal. Every fifth day it goes short one unit of notional value, without leverage, if the net position is below its median over the past 250 days, and long otherwise. A second rule, also decided every fifth day, shorts whenever foreigners are net short. Both are compared with always holding the contract long. Costs are a transaction tax of two hundred-thousandths of the contract value per side, a fee of 50 NT dollars per side, and one index point of slippage. Each switch of direction and each roll counts as two trades. The backtest is an illustration, not a further test.

= Results

== The main test

The slope is #pc(M.b) per 10,000 contracts (95 percent interval #ci(M)\; #ps(M)\; #intfmt(M.n) weeks). The sign matches the popular reading, but the effect is small next to a weekly return that often moves by several percent, and neither test comes close to rejecting. The same holds for the next day, the next twenty days, with spot flows as a control, with the percentile instead of the level, and on each of the four other starting days; without 2020, where no _p_-value is computed, the interval still includes zero (@tab-tests). Year by year, the slope is positive in all #nw(years.len()) years, but its interval excludes zero only in #years-sure.map(t => t.id.slice(5)).join(", "). A year has fewer than fifty weeks, and in so short a sample the Stambaugh bias could push every slope the same way. By his first-order AR(1) formula it averages #pc(year-bias, d: 3) across the years, against an average slope of #pc(year-b): it is small and points the other way, so concurrent one-week shock correlation does not explain the pattern. That first-order check, however, captures only same-week shocks between returns and positions; it does not rule out multi-week delayed feedback in which sustained rallies gradually expand foreign hedge shorts within a calendar year, where single-year OLS implicitly demeans by the end-of-year average. In the full sample the one-week return shocks and position shocks are almost uncorrelated (#fmt(SB.corr)), and the first-order bias in the main slope is #pc(SB.bias, d: 3).

#let trow(t, name) = (name, spc(t.b), [#spc(t.ci_low), #spc(t.ci_high)], pv(t.p_t), pv(t.p_shift), intfmt(t.n))
#figure(
  block(width: 100%)[#table(
    columns: (1fr, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right),
    rule(0.8pt),
    table.header([Signal → return window], [Slope _b_], [95% interval], [_t_ _p_], [Shift _p_], [_n_]),
    rule(0.5pt),
    panel(6)[Main test],
    ..trow(T.main, "Level → next week"),
    panel(6)[Secondary and reference tests],
    ..trow(T.next_day, "Level → next day"), ..trow(T.change, "5-day change → next week"),
    ..trow(T.with_spot, "Level → next week, spot flows controlled"), ..trow(T.month, "Level → next 20 days (reference)"),
    panel(6)[Robustness],
    ..range(1, 5).map(k => trow(T.at("offset_" + str(k)), "Level, sampling starts " + str(k) + " day" + if k > 1 { "s" } else { "" } + " later")).flatten(),
    ..years.map(t => trow(t, "Level, " + t.id.slice(5) + " only")).flatten(),
    ..trow(T.no_2020, "Level, without 2020"), ..trow(T.percentile, "Percentile within 250 days"),
    panel(6)[Post hoc checks],
    ..range(1, 5).map(k => trow(T.at("change_offset_" + str(k)), "5-day change, sampling starts " + str(k) + " day" + if k > 1 { "s" } else { "" } + " later")).flatten(),
    ..trow(T.change_daily, "5-day change, every day (overlapping)"), ..trow(T.vs_past, "Level minus its past 250-day mean"),
    rule(0.8pt),
  )
  #note[Slopes are returns per 10,000 big-contract equivalents, except the percentile row (per unit of percentile rank). For single years and the sample without 2020, neither _p_-value is computed. Newey–West standard errors with four lags, ten for the overlapping daily row. Significant means both _p_-values below 0.05.]],
  caption: [Every predictive regression.],
) <tab-tests>

Foreigners who were short while buying stocks look like hedgers; those short while selling stocks look like bears. On net-short days, the next-week return was #pc(HG.buying.mean) after five days of foreign net buying (_n_ = #intfmt(HG.buying.n)) and #pc(HG.selling.mean) after net selling (_n_ = #intfmt(HG.selling.n)). The two are close, and returns after selling were not lower, so the split gives no support to the bearish reading (_p_ #pe(HG.p)). In the first version of this paper, which sampled these days from a different starting day, the order was the other way round; neither order is significant.

== Evidence in the other direction

The five-day change, a secondary test, passes both tests. A week in which foreigners added 10,000 contracts of shorts was followed by a return lower by #pc(T.change.b) (#ps(T.change)). The result depends on the sampling day. Starting the weekly sample on each of the four other days gives slopes between #pc(calc.min(..ch-offsets.map(t => t.b))) and #pc(calc.max(..ch-offsets.map(t => t.b))), and none passes both tests (@fig-tests). Using every day with overlapping returns gives #pc(T.change_daily.b), which does pass (#ps(T.change_daily)).

Measuring the level against what was normal before, rather than as a raw number, does not help. The level minus its mean over the past 250 trading days, a post hoc check, gives #pc(T.vs_past.b) per 10,000 contracts (#ps(T.vs_past)). The percentile within the past 250 days, the version decided in advance, is not significant either (_t_-test _p_ #pe(T.percentile.p_t)). An earlier version of this paper reported a significant slope for the level minus its calendar-year mean; that measure used data from later in the year, and it is withdrawn (@sec-method).

#figure(
  image("fig2_tests.svg", width: 100%),
  caption: [Slope and 95 percent interval for every test of the next week's return measured per 10,000 contracts, including the overlapping daily version of the change test. Circles were specified in advance; squares, marked \*, are post hoc checks.],
) <fig-tests>

== Trading on the level

Trading on the level lost money (@fig-backtest). The rule that shorts when foreigners are unusually short was short #pc(B.relative.short_share, d: 0) of the time and returned #pc(cost("relative").annual_return, d: 1) a year after costs, with a maximum drawdown of #pc(cost("relative").max_drawdown, d: 0). Shorting whenever foreigners were net short returned #pc(cost("follow").annual_return, d: 1). Holding the contract long returned #pc(cost("long").annual_return, d: 1). Costs are not the reason: before costs the two short rules return #pc(cost("relative", m: 0).annual_return, d: 1) and #pc(cost("follow", m: 0).annual_return, d: 1), and at double costs, the check fixed in advance, #pc(cost("relative", m: 2).annual_return, d: 1) and #pc(cost("follow", m: 2).annual_return, d: 1). In a market that rose this much, any rule that is often short loses, so the backtest mostly measures the cost of being short, not the signal's information.

#figure(
  image("fig3_backtest.svg", width: 100%),
  caption: [Value of one unit invested under each rule, after normal costs, from the first day with 250 days of history. Log scale.],
) <fig-backtest>

= Limitations

The sample covers eight and a half years, most of them rising. Positions before December 2023 come only from FinMind; a sample of days was checked against archived exchange pages, and before April 2019 there is no second source. "Foreign investors" add up many institutions that hedge, arbitrage or speculate, and the total cannot separate them. Positions held offshore, such as on the Singapore exchange, are not seen. The publication time after 3 p.m. was reported by futures brokers, not found in an exchange document; entering at the next open leaves a margin. Many tests were run, and the one that passes among the later checks is the kind of result that multiple testing produces @harvey2016; among the many predictors of the equity premium that looked good in sample, most failed later @welch2008.

= Conclusion

The level of foreign investors' net short position in Taiwan index futures did not predict the next week's return over #yr(r.meta.start)–#yr(r.meta.end), and trading on it lost money in a rising market. A larger short is not, on this evidence, a reason to expect a fall. The five-day change in the position carries more information than the level itself, but the result is fragile to the sampling day and should be tested on data from after #r.meta.end before anyone relies on it. Studies of the three institutional groups' trading in this market, such as #citet(<lai2014>), give a broader picture than one position series can.

// hayagriva prints "41 : 156" for a volume without an issue, and "?." after a title ending in "?"
#show bibliography: it => { show "?.": "?"; show regex("\d : \d"): m => m.text.replace(" : ", ": "); it }
#bibliography("refs.bib", title: "References", style: "chicago-author-date")
