"""The "Out of Sample Testing" PDF: the top strategy under an 80/20 split with realistic execution.

Built by code only, from a finished run's saved prices (`build_oos_from_run`); no agent or API call.
The study itself is `strategy.oos.run_oos`; this module saves its results next to the run
(``oos/oos.json``, ``oos/daily_returns.csv``), draws the charts, and lays out the pages:

1. Summary: the split, what was chosen on train data, and the out-of-sample results in five tiles.
2. How the test was set up: the timeline with the test period shaded, the selection rule, the realism rules.
3. Results table: every strategy shown, in the train and test periods.
4. Test period: growth of $10,000 and drawdowns.
5. Test-period allocation (50/30/20 on the top 3) and the notebook's return / volatility / drawdown /
   correlation table for each strategy and asset.
6. What realism costs, and the month-by-month test record.
7. Does in-sample rank predict out-of-sample rank? (all 225 settings).
8. Conclusions, limitations and disclosures.

Every sentence with a number is assembled here from the study's results, and every verdict word
("beat", "trailed") is computed, so a rebuild on another run can't carry stale claims.
"""

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402
import pandas as pd  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from strategy.analytics import drawdown_series  # noqa: E402
from strategy.charts import allocation_frame, assert_cache_confined, draw_allocation  # noqa: E402
from strategy.config import RankingConfig  # noqa: E402
from strategy.oos import TOP5, run_oos, sleeve_returns  # noqa: E402
from strategy.paths import confine, read_json, write_json  # noqa: E402
from strategy.pdf import AUTHOR, GREY, LIGHT, NAVY, PAGE_H, PAGE_W, Deck, _p, _safe, num, pct  # noqa: E402

OOS_TITLE = "Out of Sample Testing"
OUT_NAME = "Out of Sample Testing.pdf"
FOOTER = ("Hypothetical backtest, not actual trading. Train-period results are in-sample. Test-period results are "
          "out of sample only for strategies chosen on the train period; the full-sample top strategy was chosen "
          "using the test years too. Costs modeled at {bps:g} bps of the value traded; no taxes. Past performance does not "
          "guarantee future results.")
# Series colours, by role, matching the main deck's palette (navy, green, purple; SPY orange, QQQ black).
ROLE_COLORS = {"winner": "#1f4e79", "top5": "#2e9e6b", "reference": "#7030a0", "region": "#bf9000",
               "SPY": "#c55a11", "QQQ": "#000000"}


def build_oos_from_run(run_dir, out_name=OUT_NAME):
    """Run the out-of-sample study on a finished run's prices and build the PDF.

    Args:
        run_dir: a finished run folder with prices.csv and pm.json (the top strategy is the PM's first final pick).
        out_name: the PDF's file name inside the run folder.

    Returns:
        The PDF path.

    Side effects:
        Writes ``oos/oos.json``, ``oos/daily_returns.csv``, ``oos/*.png`` and the PDF inside the run folder.
    """
    run_dir = confine(run_dir)
    px = pd.read_csv(run_dir / "prices.csv", index_col=0, parse_dates=True)
    manifest = read_json(run_dir / "manifest.json") if (run_dir / "manifest.json").exists() else {}
    fields = RankingConfig.__dataclass_fields__
    cfg = RankingConfig(**{k: tuple(v) if isinstance(v, list) else v
                           for k, v in manifest.get("strategy_params", {}).items() if k in fields})
    reference = read_json(run_dir / "pm.json")["final"]["final"][0]
    summary, daily = run_oos(px, cfg, reference)
    out = confine(run_dir / "oos")
    out.mkdir(exist_ok=True)
    write_json(out / "oos.json", summary)
    daily.to_csv(out / "daily_returns.csv")
    charts = render_charts(summary, daily, out)
    return OosReport(summary, charts, run_dir.name).build(run_dir / out_name)


# ------------------------------------------------------------------ charts

def _roles(summary):
    """Strategy id -> role ("winner", "top5", "reference", ...) for the series drawn, in drawing order."""
    sel = summary["selection"]
    roles = {sel["winner"]: "winner", TOP5: "top5"}
    roles.setdefault(sel["reference"], "reference")
    return {**roles, "SPY": "SPY", "QQQ": "QQQ"}


def _name(summary, sid):
    """Short legend name for a series."""
    sel = summary["selection"]
    if sid == TOP5:
        return "Train top 5, equal sleeves"
    if sid == sel["winner"]:
        return f"{sid}: train winner"
    if sid == sel["reference"]:
        return f"{sid}: full-sample top (look-ahead)"
    if sid == sel["region"]:
        return f"{sid}: train region pick"
    return f"{sid} buy & hold" if sid in ("SPY", "QQQ") else sid


def _style_axes(ax):
    """Recessive grid and spines, shared by every chart."""
    ax.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bfbfbf")
    ax.tick_params(colors="#404040", labelsize=8)


def _second(summary):
    """The second strategy charted next to the train winner: the look-ahead reference, or the region pick
    when the reference *is* the train winner (the full-sample top was also the best on train data)."""
    sel = summary["selection"]
    return sel["region"] if sel["reference"] == sel["winner"] else sel["reference"]


def _test_frame(summary, daily):
    """Daily test-period returns of the charted series, with the train top 5 as equal sleeves from the test start."""
    cut = pd.Timestamp(summary["split"]["train_end"])
    test = daily.loc[daily.index > cut]
    frame = test[[s for s in _roles(summary) if s != TOP5]].copy()
    frame[TOP5] = sleeve_returns(test[summary["selection"]["top"]])
    return frame[list(_roles(summary))]


def render_charts(summary, daily, out):
    """Draw the charts (timeline, test growth and drawdowns, bridge, rank stability, test allocations) into `out`.

    Returns:
        {name: path}.
    """
    assert_cache_confined()
    roles = _roles(summary)
    paths = {}

    def save(fig, name):
        path = confine(out / f"{name}.png")
        fig.savefig(path, dpi=200, bbox_inches="tight")
        plt.close(fig)
        paths[name] = path

    def line_style(sid):
        role = roles[sid]
        return {"color": ROLE_COLORS[role], "linewidth": 1.4 if role in ("SPY", "QQQ") else 1.8,
                "linestyle": "--" if role == "reference" else "-"}

    # 1. Timeline: growth of $10,000 over the whole history, test period shaded.
    cut = pd.Timestamp(summary["split"]["train_end"])
    fig, ax = plt.subplots(figsize=(6.6, 4.3))
    for sid in [s for s in roles if s != TOP5]:
        ax.plot(10_000 * (1 + daily[sid]).cumprod(), label=_name(summary, sid), **line_style(sid))
    ax.axvspan(cut, daily.index[-1], color="#eef3f8", zorder=0)
    ax.axvline(cut, color="#595959", linewidth=0.9)
    ax.text(cut, ax.get_ylim()[1], "  test (20%)", va="top", ha="left", fontsize=8, color="#404040")
    ax.text(cut, ax.get_ylim()[1], "train (80%)  ", va="top", ha="right", fontsize=8, color="#404040")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.set_title("Growth of $10,000, whole history (log scale)", fontsize=10, loc="left")
    _style_axes(ax)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    save(fig, "timeline")

    # 2 and 3. Test period: growth of $10,000, then drawdowns (two charts: one y-axis each).
    frame = _test_frame(summary, daily)

    def date_axis(ax):
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7)))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    for sid in frame:
        ax.plot(10_000 * (1 + frame[sid]).cumprod(), label=_name(summary, sid), **line_style(sid))
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.set_title("Test period: growth of $10,000", fontsize=10, loc="left")
    date_axis(ax)
    _style_axes(ax)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    save(fig, "test_growth")

    fig, ax = plt.subplots(figsize=(6.0, 5.0))
    for sid in frame:
        ax.plot(drawdown_series(frame[sid]), label=_name(summary, sid), **line_style(sid))
    date_axis(ax)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax.set_title("Test period: drawdown from the running peak", fontsize=10, loc="left")
    _style_axes(ax)
    ax.legend(fontsize=7.5, frameon=False, loc="lower left")
    save(fig, "test_drawdowns")

    # 4. Realism bridge: test-period total return under each set of assumptions, both strategies.
    sel = summary["selection"]
    ids = list(dict.fromkeys([sel["winner"], sel["reference"]]))
    steps = [b["step"].replace(" (", "\n(") for b in summary["bridge"]]
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    h = 0.38
    for k, sid in enumerate(ids):
        vals = [b[sid] for b in summary["bridge"]]
        ys = [i + (k - (len(ids) - 1) / 2) * h for i in range(len(steps))]
        ax.barh(ys, vals, height=h * 0.9, color=ROLE_COLORS[roles.get(sid, "reference")], label=_name(summary, sid))
        for y, v in zip(ys, vals):
            ax.text(v, y, f" {v * 100:.1f}%", va="center", fontsize=7.5, color="#222222")
    ax.set_yticks(range(len(steps)), steps, fontsize=7.5)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax.set_xlim(0, max(max(b[s] for s in ids) for b in summary["bridge"]) * 1.22)
    ax.set_title("Test-period total return as realism is added", fontsize=10, loc="left", pad=22)
    _style_axes(ax)
    ax.grid(False, axis="y")
    ax.legend(fontsize=7.5, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)
    save(fig, "bridge")

    # 5. Rank stability: train vs test total return of every grid setting.
    st = summary["stability"]
    train_tot, test_tot = pd.Series(st["train_total"]), pd.Series(st["test_total"])
    mt = summary["metrics"]["test"]
    fig, ax = plt.subplots(figsize=(6.2, 4.3))
    ax.scatter(train_tot, test_tot[train_tot.index], s=12, color="#bfbfbf", label="All 225 settings", zorder=2)
    marks = [(s, "top5", "Train top 5") for s in sel["top"] if s not in (sel["winner"], sel["reference"])]
    marks += [(sel["region"], "region", f"{sel['region']}: train region pick"),
              (sel["reference"], "reference", _name(summary, sel["reference"])),
              (sel["winner"], "winner", _name(summary, sel["winner"]))]
    shown_labels = set()
    for sid, role, label in marks:
        if sid in train_tot:
            ax.scatter(train_tot[sid], test_tot[sid], s=46, color=ROLE_COLORS[role], edgecolor="white", linewidth=1.2,
                       zorder=3, label=None if label in shown_labels else label)
            shown_labels.add(label)
    lo, hi = sorted(("SPY", "QQQ"), key=lambda b: mt[b]["total_return"])
    for b, va in ((lo, "top"), (hi, "bottom")):
        ax.axhline(mt[b]["total_return"], color=ROLE_COLORS[b], linewidth=1, linestyle=":")
        ax.text(ax.get_xlim()[0], mt[b]["total_return"], f" {b} test {mt[b]['total_return'] * 100:.1f}%",
                fontsize=7.5, va=va, color=ROLE_COLORS[b])
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Train-period total return", fontsize=8.5)
    ax.set_ylabel("Test-period total return", fontsize=8.5)
    ax.set_title(f"Train rank vs test rank: rank correlation {st['rank_correlation']:.2f}", fontsize=10, loc="left")
    _style_axes(ax)
    ax.legend(fontsize=7.2, frameon=False, loc="upper left")
    save(fig, "rank_stability")

    # Test-period allocation of the train winner and of the reference (the notebook's stacked-area chart).
    weights = summary.get("weights", RankingConfig().weights)
    for role, sid in (("winner", summary["selection"]["winner"]), ("second", _second(summary))):
        fig, ax = plt.subplots(figsize=(6.2, 3.0))
        alloc = allocation_frame(summary["allocation_test"][sid], weights, RankingConfig().universe)
        draw_allocation(ax, alloc, summary["split"]["test_end"], _name(summary, sid), fontsize=7.5)
        ax.title.set_fontsize(10)
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7)))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        ax.tick_params(labelsize=7.5)
        save(fig, f"alloc_{role}")
    return paths


# ------------------------------------------------------------------ text

def _vs(x, spy, qqq):
    """A computed verdict phrase: whether `x` beat or trailed SPY and QQQ."""
    beat = [n for n, v in (("SPY", spy), ("QQQ", qqq)) if x > v]
    if len(beat) == 2:
        return "beating both SPY and QQQ"
    if not beat:
        return "trailing both SPY and QQQ"
    return f"beating {beat[0]} but trailing {'QQQ' if beat[0] == 'SPY' else 'SPY'}"


def _pp(a, b):
    """The difference a - b of two fractions, in percentage points."""
    return f"{(a - b) * 100:.1f} percentage points"


class OosReport:
    """Lays out the "Out of Sample Testing" pages from a `run_oos` summary and its rendered charts."""

    def __init__(self, summary, charts, run_name):
        self.s = summary
        self.charts = charts
        self.run_name = run_name
        sel = summary["selection"]
        self.w, self.r, self.region = sel["winner"], sel["reference"], sel["region"]
        self.same = self.w == self.r            # the full-sample top was also the best on train data
        self.second = _second(summary)
        self.train, self.test = summary["metrics"]["train"], summary["metrics"]["test"]
        self.st = summary["stability"]

    # ---- facts used by several pages

    def train_rank(self, sid):
        """Rank of `sid` among the 225 settings by train total return (ties share a rank)."""
        tot = pd.Series(self.st["train_total"])
        return int((tot > tot[sid]).sum()) + 1

    def months(self):
        """Number of calendar months in the test period."""
        return len(self.s["monthly_test"])

    def largest_holding(self, sid):
        """(asset, average test-period weight, test months held at any weight) of `sid`'s largest test holding."""
        weights = self.s.get("weights", RankingConfig().weights)
        alloc = allocation_frame(self.s["allocation_test"][sid], weights, RankingConfig().universe)
        avg = alloc.mean()
        asset = avg.idxmax()
        return asset, float(avg[asset]), int((alloc[asset] > 0).sum())

    def headline(self):
        """The summary bullets (all computed)."""
        sp, s, t = self.s["split"], self.test, self.train
        spy, qqq = s["SPY"]["total_return"], s["QQQ"]["total_return"]
        w, r = self.w, self.r
        t5 = s[TOP5]
        out = [
            f"<b>The split.</b> Train {sp['train_start']} to {sp['train_end']} ({sp['train_days']:,} trading days, "
            f"80%); test {sp['test_start']} to {sp['test_end']} ({sp['test_days']:,} days, 20%, {self.months()} "
            "months). Every choice below was made with train data only, except the look-ahead reference.",
            f"<b>The top strategy, chosen on train data:</b> {w} was the best of 225 settings in training "
            f"({pct(t[w]['total_return'])}). Out of sample it returned <b>{pct(s[w]['total_return'])}</b>, "
            f"{_vs(s[w]['total_return'], spy, qqq)} ({pct(spy)} and {pct(qqq)}), and ranked "
            f"{self.st['test_rank'][w]} of 225 in the test period.",
            f"<b>The firm's process, out of sample:</b> holding the train top 5 in equal sleeves returned "
            f"<b>{pct(t5['total_return'])}</b>, {_vs(t5['total_return'], spy, qqq)}, with a Sharpe of "
            f"{num(t5['sharpe'])} (SPY {num(s['SPY']['sharpe'])}, QQQ {num(s['QQQ']['sharpe'])}) and a max drawdown "
            f"of {pct(t5['max_drawdown'])} (SPY {pct(s['SPY']['max_drawdown'])}).",
            (f"<b>{r} is also the full-sample top strategy:</b> the research pipeline chose it on the whole "
             "history, and it was already the best setting on train data alone, so here the look-ahead reference and "
             f"the out-of-sample answer are the same strategy. The region pick, {self.region}, returned "
             f"{pct(s[self.region]['total_return'])} in the test period." if self.same else
             f"<b>{r}, the full-sample top strategy,</b> returned {pct(s[r]['total_return'])} in the test period with "
             f"realistic execution. Its settings were chosen with the test years in view, so this is a look-ahead "
             f"reference, not an out-of-sample result. "
             + (f"On train data alone it was #{self.s['selection']['top'].index(r) + 1} of the train top 5 distinct "
                "strategies, so it is part of the line-up above." if r in self.s["selection"]["top"] else
                f"On train data alone it ranked {self.train_rank(r)} of 225.")),
            f"<b>{self.realism_verdict()}:</b> the 1-day lag and {self.s['realism']['cost_bps']:g} bps costs "
            + (f"{self.realism_change(w)}." if self.same else
               f"{self.realism_change(w)}, and {self.realism_change(r)}."),
        ]
        return out

    def realism_change(self, sid):
        """"took X percentage points off" or "added X percentage points to" sid's test return (notebook -> realistic)."""
        d = self.s["bridge"][-1][sid] - self.s["bridge"][0][sid]
        return (f"took {abs(d) * 100:.1f} percentage points off {sid}'s test return" if d < 0
                else f"added {d * 100:.1f} percentage points to {sid}'s test return")

    def realism_verdict(self):
        """Computed heading for the realism cost: small (under 3 points for both strategies) or not."""
        b0, b1 = self.s["bridge"][0], self.s["bridge"][-1]
        worst = max(b0[sid] - b1[sid] for sid in (self.w, self.r))
        return "Realism costs little at a monthly pace" if worst < 0.03 else "Realism takes a real bite"

    def conclusions(self):
        """The conclusion bullets: computed findings first, then the fixed limitations."""
        s, st, w, r = self.test, self.st, self.w, self.r
        spy, qqq = s["SPY"]["total_return"], s["QQQ"]["total_return"]
        rc = st["rank_correlation"]
        strength = "barely" if rc < 0.3 else ("partly" if rc < 0.6 else "largely")
        big, big_w, big_n = self.largest_holding(w)
        t5, wt = s[TOP5]["total_return"], s[w]["total_return"]
        out = [
            f"<b>In-sample rank {strength} predicted out-of-sample rank</b> (rank correlation {num(rc)} across the "
            f"225 settings). The single best train setting, {w}, finished {st['test_rank'][w]} of 225 out of sample."
            + (" Choosing one cell from a large search is mostly a bet on noise." if rc < 0.3 else ""),
            f"<b>The family as a whole:</b> {pct(st['share_beating_spy'], 0)} of all 225 settings beat SPY in the "
            f"test period and {pct(st['share_beating_qqq'], 0)} beat QQQ; the median setting returned "
            f"{pct(st['test_median'])}, against {pct(spy)} for SPY and {pct(qqq)} for QQQ.",
            (f"<b>A line-up beat the single winner:</b> the train top 5 in equal sleeves returned {pct(t5)} against "
             f"{pct(wt)} for {w} alone. Spreading across settings that hold different assets at different times "
             "averages out the luck of any one cell." if t5 > wt else
             f"<b>The single winner beat the line-up:</b> {w} returned {pct(wt)} against {pct(t5)} for the train "
             "top 5 in equal sleeves."),
            f"<b>The region pick</b> ({self.region}, the best 3 x 3 neighbourhood in training) returned "
            f"{pct(s[self.region]['total_return'])} out of sample, {_vs(s[self.region]['total_return'], spy, qqq)}.",
            f"<b>The test period is short and concentrated:</b> {self.months()} months, and {w} held {big} in "
            f"{big_n} of them (an average weight of {pct(big_w, 0)}). A few holdings decide the result, so it says "
            "little about the next two years.",
        ]
        return out

    LIMITATIONS = [
        "One split, one history: a different cut date would choose different settings and give different results.",
        "Costs are an estimate: 10 bps of the value traded covers spreads and slippage for these liquid ETFs in "
        "normal markets, but USO and TLT can cost more in stress. No taxes, which would hit a strategy that "
        "rebalances every month.",
        "Execution is at the close one trading day after the signal; a real order could fill at a worse price.",
        "Adjusted closes assume dividends are reinvested at the close; ETF expense ratios are already in the prices.",
        "The equal-sleeve line-up is never rebalanced, so it has no rebalancing costs; its sleeves drift apart.",
        "Hypothetical results with hindsight in the design of the test itself (the 225-setting grid, the universe "
        "and the 80/20 split were chosen after seeing the data). Not investment advice.",
    ]

    # ---- layout helpers

    def _header(self, c, title):
        Deck._header(None, c, title)

    def _footer(self, c, page, total):
        c.setStrokeColor(colors.HexColor("#d9d9d9"))
        c.line(0.6 * inch, 0.62 * inch, PAGE_W - 0.6 * inch, 0.62 * inch)
        Deck._flow(c, 0.6 * inch, 0.12 * inch, PAGE_W - 1.6 * inch, 0.48 * inch,
                   [_p(FOOTER.format(bps=self.s["realism"]["cost_bps"]), "small")])
        c.setFont("Helvetica", 8)
        c.setFillColor(GREY)
        c.drawRightString(PAGE_W - 0.6 * inch, 0.3 * inch, f"{page} / {total}")

    def _bullets(self, items, style="body_big"):
        flow = [_p(t, style) for t in items]
        for para in flow:
            para.bulletText = "•"
            para.style = para.style.clone("b", leftIndent=14, bulletIndent=0)
        return flow

    def _image(self, c, name, x, y, w, h):
        c.drawImage(str(self.charts[name]), x, y, width=w, height=h, preserveAspectRatio=True, anchor="c")

    # ---- pages

    def build(self, path):
        """Draw every page to `path` (confined to the project) and return it."""
        path = confine(path)
        c = canvas.Canvas(str(path), pagesize=(PAGE_W, PAGE_H))
        c.setTitle(OOS_TITLE)
        c.setAuthor(AUTHOR)
        pages = [self.page_summary, self.page_setup, self.page_results, self.page_test_charts,
                 self.page_allocation, self.page_realism, self.page_rank, self.page_conclusions]
        for i, page in enumerate(pages, start=1):
            page(c)
            self._footer(c, i, len(pages))
            c.showPage()
        c.save()
        return path

    def page_summary(self, c):
        """Page 1: title band, five result tiles (test-period total return) and the headline bullets."""
        c.setFillColor(NAVY)
        c.rect(0, PAGE_H - 1.55 * inch, PAGE_W, 1.55 * inch, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 28)
        c.drawString(0.6 * inch, PAGE_H - 0.85 * inch, OOS_TITLE)
        c.setFont("Helvetica", 12.5)
        c.drawString(0.6 * inch, PAGE_H - 1.2 * inch,
                     f"The top strategy on an 80/20 split, with realistic execution  |  run {self.run_name}")
        tiles = [(self.w, "Top strategy, chosen on train data"), (TOP5, "Train top 5, equal sleeves"),
                 (self.second, "Train region pick" if self.same else "Full-sample top (look-ahead)"),
                 ("SPY", "SPY buy & hold"), ("QQQ", "QQQ buy & hold")]
        gap = 0.15 * inch
        tw = (PAGE_W - 1.2 * inch - 4 * gap) / 5
        top, th = PAGE_H - 1.8 * inch, 1.18 * inch
        for i, (sid, label) in enumerate(tiles):
            x = 0.6 * inch + i * (tw + gap)
            c.setFillColor(LIGHT)
            c.roundRect(x, top - th, tw, th, 6, fill=1, stroke=0)
            m = self.test[sid]
            c.setFillColor(GREY)
            c.setFont("Helvetica", 8)
            c.drawString(x + 0.12 * inch, top - 0.2 * inch, label)
            c.setFont("Helvetica-Bold", 8)
            c.drawString(x + 0.12 * inch, top - 0.34 * inch, "" if sid in (TOP5, "SPY", "QQQ") else sid)
            c.setFillColor(NAVY)
            c.setFont("Helvetica-Bold", 22)
            c.drawString(x + 0.12 * inch, top - 0.7 * inch, pct(m["total_return"]))
            c.setFillColor(colors.HexColor("#404040"))
            c.setFont("Helvetica", 8)
            c.drawString(x + 0.12 * inch, top - 0.9 * inch, f"{pct(m['cagr'])} a year  |  Sharpe {num(m['sharpe'])}")
            c.drawString(x + 0.12 * inch, top - 1.04 * inch, f"max drawdown {pct(m['max_drawdown'])}")
        c.setFillColor(GREY)
        c.setFont("Helvetica-Oblique", 8)
        c.drawString(0.6 * inch, top - th - 0.17 * inch,
                     f"Test-period total return, {self.s['split']['test_start']} to {self.s['split']['test_end']}, "
                     "realistic execution (1-day lag, costs, cash earns T-bills).")
        Deck._flow(c, 0.6 * inch, 0.75 * inch, PAGE_W - 1.2 * inch, top - th - 0.35 * inch - 0.75 * inch,
                   self._bullets(self.headline(), "body"))

    def page_setup(self, c):
        """Page 2: how the test was set up, with the timeline chart."""
        self._header(c, "How the Test Was Set Up: Train on 80%, Test on the Last 20%")
        rz, sp = self.s["realism"], self.s["split"]
        items = [
            f"<b>Data:</b> adjusted daily closes from {sp['data_start']} to {sp['test_end']} (the last completed "
            "month end). Train days start when every grid setting has enough history to trade.",
            f"<b>Split:</b> the month end at or before 80% of the trading days ({sp['train_end']}). Test-period "
            "signals may use earlier prices: that history existed at the time.",
            "<b>Selection, train data only:</b> all 225 settings (MA 1-15 x lookback 1-15) run with realistic "
            "execution. Top strategy = best train total return; the firm's line-up = the top 5 distinct return "
            "streams (twins once); region pick = best mean of a setting and its neighbours within one step.",
            f"<b>Realistic execution:</b> trade at the close {rz['lag_days']} trading day after the month-end "
            f"signal; each month the top 3 are reset to {self.split()}, and {rz['cost_bps']:g} bps is paid on the "
            "value traded in ETFs (turnover; cash moves are free); cash earns the 13-week T-bill rate. No taxes.",
            f"<b>Look-ahead reference:</b> {self.r}, the research pipeline's top strategy, chosen on the full "
            "history. Run with the same realistic rules, but not out of sample"
            + (" (in this run it is also the train winner)." if self.same else "."),
        ]
        text_w = 4.0 * inch
        Deck._flow(c, 0.6 * inch, 0.8 * inch, text_w, PAGE_H - 2.1 * inch, self._bullets(items, "body"))
        x = 0.6 * inch + text_w + 0.2 * inch
        self._image(c, "timeline", x, 0.8 * inch, PAGE_W - 0.6 * inch - x, PAGE_H - 2.1 * inch)

    def _role(self, sid):
        """'Selected by' text for a results-table row."""
        sel = self.s["selection"]
        parts = []
        if sid == self.w:
            parts.append("Train winner")
        elif sid in sel["top"]:
            parts.append(f"Train top 5, #{sel['top'].index(sid) + 1}")
        if sid == self.region:
            parts.append("train region pick")
        if sid == self.r:
            parts.append("full-sample top too" if sid == self.w else "full sample (look-ahead)")
        return "; ".join(parts)

    def page_results(self, c):
        """Page 3: every strategy's train and test results in one table."""
        self._header(c, "Results: Train (In-Sample) vs Test (Out of Sample)")
        head = ["Strategy", "Selected by", "Train total", "Train ann.", "Test total", "Test ann.", "Test vol.",
                "Test max DD", "Test Sharpe", "Corr. SPY", "Test rank", "Turnover\na year", "Cost drag"]
        data, bold = [head], []
        rows = [self.w, TOP5, *[s for s in self.s["selection"]["shown"] if s != self.w], "SPY", "QQQ"]
        for r, sid in enumerate(rows, start=1):
            tr, te = self.train[sid], self.test[sid]
            name = self.s["labels"].get(sid, f"{sid} buy & hold") if sid not in ("SPY", "QQQ") else f"{sid} buy & hold"
            role = "the firm's process" if sid == TOP5 else ("benchmark" if sid in ("SPY", "QQQ")
                                                                    else self._role(sid))
            rank = self.st["test_rank"].get(sid)
            data.append([f"{sid}" if sid not in (TOP5, "SPY", "QQQ") else name, role, pct(tr["total_return"]),
                         pct(tr["cagr"]), pct(te["total_return"]), pct(te["cagr"]), pct(te["volatility"]),
                         pct(te["max_drawdown"]), num(te["sharpe"]), num(te["correlation"]),
                         f"{rank} / 225" if rank else "", pct(te["turnover"], 0) if "turnover" in te else "",
                         pct(te["cost_drag"], 2) if "cost_drag" in te else ""])
            if sid in (self.w, TOP5):
                bold.append(r)
        widths = [1.6, 1.8, 0.68, 0.66, 0.68, 0.66, 0.62, 0.74, 0.7, 0.62, 0.66, 0.58, 0.66]
        t = Deck._table(data, [w * inch for w in widths], font=7.8, pad=2.4, bold_rows=bold)
        t.setStyle([("ALIGN", (1, 0), (1, -1), "LEFT")])
        tw, th = t.wrapOn(c, PAGE_W, PAGE_H)
        y = PAGE_H - 1.35 * inch
        t.drawOn(c, (PAGE_W - tw) / 2, y - th)
        sp = self.s["split"]
        Deck._flow(c, 0.6 * inch, 0.75 * inch, PAGE_W - 1.2 * inch, y - th - 0.95 * inch, [_p(
            f"Train {sp['train_start']} to {sp['train_end']}; test {sp['test_start']} to {sp['test_end']}. All "
            "strategy figures use realistic execution. Ann. = annualized return. Corr. SPY = correlation of daily "
            "returns with SPY in the test period. Test rank = rank of the setting's test total return among the 225 "
            "grid settings. Turnover a year = value traded in ETFs per year as a share of the portfolio (replacing "
            "every holding once = 200%: sell 100%, buy 100%); cost drag = test total return lost to trading costs. The equal-sleeve line-up starts each period with 20% in each of the train top 5 and "
            "is not rebalanced. Bold: the two out-of-sample answers to \"what would the top strategy have done\".",
            "small")])

    def page_test_charts(self, c):
        """Page 4: test-period growth and drawdowns, side by side."""
        self._header(c, "The Test Period: Growth of $10,000 and Drawdowns")
        w = (PAGE_W - 1.2 * inch - 0.3 * inch) / 2
        top, bottom = PAGE_H - 1.3 * inch, 1.55 * inch
        self._image(c, "test_growth", 0.6 * inch, bottom, w, top - bottom)
        self._image(c, "test_drawdowns", 0.6 * inch + w + 0.3 * inch, bottom, w, top - bottom)
        s = self.test
        dd = {sid: s[sid]["max_drawdown"] for sid in dict.fromkeys((self.w, TOP5, self.r, "SPY", "QQQ"))}
        deepest = min(dd, key=dd.get)
        Deck._flow(c, 0.6 * inch, 0.75 * inch, PAGE_W - 1.2 * inch, 0.75 * inch, self._bullets([
            f"Max drawdowns in the test period: {self.w} {pct(dd[self.w])}, the train top 5 {pct(dd[TOP5])}, "
            + ("" if self.same else f"{self.r} {pct(dd[self.r])}, ")
            + f"SPY {pct(dd['SPY'])} and QQQ {pct(dd['QQQ'])}. The deepest was "
            f"{'the train top 5' if deepest == TOP5 else deepest}"
            + (": rotation did not reduce drawdowns out of sample." if deepest not in ("SPY", "QQQ")
               else ": the rotation strategies fell less than that benchmark."),
        ], "body"))

    def split(self):
        """The rank weights as text, e.g. "50/30/20"."""
        return "/".join(f"{w * 100:g}" for w in self.s.get("weights", RankingConfig().weights))

    def page_allocation(self, c):
        """Page 5: test-period allocations (two stacked-area charts) and the notebook's statistics table."""
        self._header(c, f"The Test Period: Allocation ({self.split()} on the Top 3) and Each Holding's Return, "
                        "Volatility, Drawdown and Correlation")
        gap = 0.3 * inch
        w = (PAGE_W - 1.2 * inch - gap) / 2
        top, chart_h = PAGE_H - 1.25 * inch, 2.75 * inch
        self._image(c, "alloc_winner", 0.6 * inch, top - chart_h, w, chart_h)
        self._image(c, "alloc_second", 0.6 * inch + w + gap, top - chart_h, w, chart_h)
        ts = self.s["test_stats"]
        head = ["Test months, same dates", "Total return", "Annualized\nvolatility", "Biggest\ndrawdown",
                "Correlation\nwith SPY", f"Average weight\nin {self.w}"]
        weights = self.s.get("weights", RankingConfig().weights)
        avg = allocation_frame(self.s["allocation_test"][self.w], weights, RankingConfig().universe).mean()
        strategies = [sid for sid in ts["rows"] if sid == TOP5 or sid in (self.w, self.r, self.region)]
        data, bold = [head], [1]
        for sid, row in ts["rows"].items():
            label = (_name(self.s, sid) if sid in strategies else
                     "CASH (0%, constant)" if sid == "CASH" else f"{sid} buy & hold")
            data.append([label, pct(row["total_return"]), pct(row["volatility"]), pct(row["max_drawdown"]),
                         num(row["corr_spy"]), "" if sid in strategies else pct(float(avg.get(sid, 0.0)), 0)])
        full_w = PAGE_W - 1.2 * inch
        t = Deck._table(data, [3.1 * inch] + [(full_w - 3.1 * inch) / 5] * 5, font=7.8, pad=1.6, bold_rows=bold)
        t.setStyle([("ALIGN", (0, 0), (0, -1), "LEFT"),
                    ("LINEABOVE", (0, len(strategies) + 1), (-1, len(strategies) + 1), 1.2, NAVY)])
        y = top - chart_h - 0.12 * inch
        tw, th = t.wrapOn(c, PAGE_W, PAGE_H)
        t.drawOn(c, 0.6 * inch, y - th)
        y -= th + 0.05 * inch
        Deck._flow(c, 0.6 * inch, 0.7 * inch, full_w, max(y - 0.7 * inch, 0.2 * inch), [_p(
            f"{ts['months']} test months, {ts['first'][:7]} to {ts['last'][:7]}, month-end closes; strategies with "
            "realistic execution. The research notebook's definitions: total return compounds the monthly returns; "
            "annualized volatility = standard deviation of monthly returns x &radic;12; biggest drawdown = the lowest "
            "month-end value against its previous high (or the start); correlation of monthly returns with SPY (n/a "
            "for CASH). Charts: weights set at each month end, before the next day's trade.", "small")])

    def page_realism(self, c):
        """Page 5: the realism bridge chart and the month-by-month test record."""
        self._header(c, "What Realism Costs, and the Test Period Month by Month")
        left_w = 4.6 * inch
        top, bottom = PAGE_H - 1.3 * inch, 0.8 * inch
        chart_h = 3.4 * inch
        self._image(c, "bridge", 0.6 * inch, top - chart_h, left_w, chart_h)
        b = self.s["bridge"]
        sign = lambda d: f"{'+' if d >= 0 else '-'}{abs(d) * 100:.1f} pts"
        items = [f"<b>{sid}:</b> {pct(b[0][sid])} under the notebook's rules, {pct(b[-1][sid])} with realistic "
                 f"execution. Cash yield {sign(b[1][sid] - b[0][sid])}, one-day lag {sign(b[2][sid] - b[1][sid])}, "
                 f"costs {sign(b[3][sid] - b[2][sid])}." for sid in dict.fromkeys([self.w, self.r])]
        items.append("Costs always cost; the one-day lag can help or hurt, because it moves each trade to a "
                     "different price. A gain from the lag is timing luck, not an edge. Cash yield matters only in "
                     "months when CASH is one of the three holdings.")
        Deck._flow(c, 0.6 * inch, bottom, left_w, top - chart_h - 0.15 * inch - bottom, self._bullets(items, "body"))
        ids = list(dict.fromkeys([self.w, self.r]))
        head = ["Month", *[f"{sid} held" for sid in ids], *ids, "SPY", "QQQ"]
        data = [head]
        for row in self.s["monthly_test"]:
            data.append([row["month"], *[row[sid]["held"] for sid in ids], *[pct(row[sid]["return"]) for sid in ids],
                         pct(row["spy"]), pct(row["qqq"])])
        x = 0.6 * inch + left_w + 0.25 * inch
        avail = PAGE_W - 0.6 * inch - x
        col = avail / len(head)
        for font in (7.4, 7.0, 6.6, 6.2, 5.8):
            t = Deck._table(data, [col] * len(head), font=font, pad=font / 7)
            tw, th = t.wrapOn(c, PAGE_W, PAGE_H)
            if th <= top - bottom:
                break
        t.drawOn(c, x, top - th)

    def page_rank(self, c):
        """Page 6: does in-sample rank predict out-of-sample rank? Scatter plus the facts."""
        self._header(c, "Does In-Sample Rank Predict Out-of-Sample Rank?")
        st, s = self.st, self.test
        best = st["test_best"]
        items = [
            f"<b>Rank correlation {num(st['rank_correlation'])}</b> between the 225 settings' train and test total "
            "returns: 1 would mean the train ranking carried over exactly, 0 that it told you nothing.",
            f"<b>The train winner {self.w}</b> ranked {st['test_rank'][self.w]} of 225 out of sample "
            f"(better than {pct(st['test_percentile'][self.w], 0)} of settings).",
            f"<b>The best test setting</b> was {best} ({pct(st['test_total'][best])}), which ranked "
            f"{self.train_rank(best)} of 225 in training.",
            (f"<b>The region pick {self.region}</b> ranked {self.train_rank(self.region)} of 225 in training and "
             f"{st['test_rank'][self.region]} in the test period." if self.same else
             f"<b>{self.r}</b> (look-ahead reference) ranked {self.train_rank(self.r)} of 225 in training (ties "
             f"share a rank) and {st['test_rank'][self.r]} in the test period."),
            f"<b>Across the grid,</b> {pct(st['share_beating_spy'], 0)} of settings beat SPY's test return of "
            f"{pct(s['SPY']['total_return'])}, and the median setting returned {pct(st['test_median'])}.",
        ]
        text_w = 3.7 * inch
        Deck._flow(c, 0.6 * inch, 0.8 * inch, text_w, PAGE_H - 2.1 * inch, self._bullets(items, "body"))
        x = 0.6 * inch + text_w + 0.2 * inch
        self._image(c, "rank_stability", x, 0.8 * inch, PAGE_W - 0.6 * inch - x, PAGE_H - 2.1 * inch)

    def page_conclusions(self, c):
        """Page 7: findings, limitations and disclosures."""
        self._header(c, "Conclusions and Limitations")
        w = (PAGE_W - 1.2 * inch - 0.35 * inch) / 2
        top, bottom = PAGE_H - 1.3 * inch, 0.8 * inch
        Deck._flow(c, 0.6 * inch, bottom, w, top - bottom,
                   [_p("What the out-of-sample test shows", "h2"), *self._bullets(self.conclusions(), "body")])
        Deck._flow(c, 0.6 * inch + w + 0.35 * inch, bottom, w, top - bottom,
                   [_p("Limitations", "h2"), *self._bullets([_safe(t) for t in self.LIMITATIONS], "body"),
                    _p("<font color='#c55a11'><b>Important:</b></font> all results are hypothetical backtests on "
                       "historical data, produced by code from a run of an AI agent pipeline. Not actual trading, "
                       "not an offer, and not investment advice.", "body")])
