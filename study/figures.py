"""The paper's three figures, as SVG files whose bytes do not change between runs."""
import io
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

BLUE = "#257de0"   # categorical slot 1
ORANGE = "#f47230" # categorical slot 2 (below 3:1 on white, so it is always named by the legend)
INK, INK2 = "#191919", "#666666"
GRID, AXIS = "#e7e7e7", "#c2c2c2"
DASH = (0, (6, 4))
STYLE = {
    "svg.hashsalt": "foreign-futures-positions", "svg.fonttype": "path",
    "font.family": "DejaVu Sans", "font.size": 8.5, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
    "legend.frameon": False, "legend.fontsize": 8,
}
def _save(fig, out: Path) -> None:
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", metadata={"Date": None}, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(buf.getvalue().replace(b"\r\n", b"\n"))


# Weekly tests whose slope is in the same unit (return per 10,000 contracts), grouped by role.
FOREST = {
    "main": "Level (main test)", "with_spot": "Level, controlling for spot flows",
    "offset_1": "Level, start +1 day", "offset_2": "Level, start +2 days", "offset_3": "Level, start +3 days",
    "offset_4": "Level, start +4 days", "no_2020": "Level, without 2020",
    "change": "5-day change (secondary)",
    "change_offset_1": "5-day change, start +1 day", "change_offset_2": "5-day change, start +2 days",
    "change_offset_3": "5-day change, start +3 days", "change_offset_4": "5-day change, start +4 days",
    "change_daily": "5-day change, every day (overlapping)", "vs_past": "Level minus its past 250-day mean",
}
POST_HOC = {"change_offset_1", "change_offset_2", "change_offset_3", "change_offset_4", "change_daily", "vs_past"}
RULES = (("long", "Always long", INK, "-"), ("relative", "Short when shorts exceed their 250-day median", BLUE, "-"),
         ("follow", "Short when foreigners are net short", ORANGE, DASH))


def series(res: dict, out: Path) -> None:
    """Figure 1: foreign investors' net TX position and the TAIEX."""
    s = res["series"]
    x = pd.to_datetime(s["date"])
    with plt.rc_context(STYLE):
        fig, (top, bottom) = plt.subplots(2, 1, figsize=(6.5, 3.8), sharex=True, gridspec_kw={"hspace": 0.25})
        net = np.array(s["net"], dtype=float) / 1e4
        top.axhline(0, color=AXIS, linewidth=0.8)
        top.plot(x, net, color=BLUE, linewidth=1)
        top.set_title("Foreign net position, 10,000 big-contract equivalents (below 0 = net short)", loc="left",
                      fontsize=8.5)
        bottom.plot(x, s["taiex"], color=INK, linewidth=1)
        bottom.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
        bottom.set_title("TAIEX", loc="left", fontsize=8.5)
        _save(fig, out)


def tests(res: dict, out: Path) -> None:
    """Figure 2: slope and 95% interval of every weekly test in contract units, post hoc checks marked."""
    by_id = {t["id"]: t for t in res["tests"]}
    ids = list(FOREST)
    y = np.arange(len(ids))[::-1]
    with plt.rc_context(STYLE | {"axes.grid.axis": "x"}):
        fig, ax = plt.subplots(figsize=(6.5, 3.9))
        ax.axvline(0, color=AXIS, linewidth=0.8)
        for yi, i in zip(y, ids):
            t = by_id[i]
            post = i in POST_HOC
            color = ORANGE if post else BLUE
            ax.plot([100 * t["ci_low"], 100 * t["ci_high"]], [yi, yi], color=color, linewidth=1.4)
            ax.plot(100 * t["b"], yi, "s" if post else "o", color=color, markersize=4.5)
        ax.set_yticks(y, [FOREST[i] + (" *" if i in POST_HOC else "") for i in ids])
        ax.set_xlabel("Next-week return per 10,000 contracts (percent), 95% interval")
        _save(fig, out)


def backtest(res: dict, out: Path) -> None:
    """Figure 3: growth of 1 under each trading rule, after normal costs, log scale."""
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(6.5, 2.9))
        for key, label, color, style in RULES:
            b = res["backtest"][key]
            ax.plot(pd.to_datetime(b["dates"]), b["equity"], color=color, linewidth=1.4, linestyle=style, label=label)
        ax.set_yscale("log")
        ax.set_yticks([0.5, 1, 2, 4, 8], ["0.5", "1", "2", "4", "8"])
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, max(hi, 8.5))
        ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.axhline(1, color=AXIS, linewidth=0.8)
        ax.set_ylabel("Value of 1 invested (log scale)")
        ax.legend(loc="upper left")
        _save(fig, out)


def draw_all(res: dict, out_dir: Path) -> list[Path]:
    files = [Path(out_dir) / n for n in ("fig1_series.svg", "fig2_tests.svg", "fig3_backtest.svg")]
    for draw, f in zip((series, tests, backtest), files):
        draw(res, f)
    return files
