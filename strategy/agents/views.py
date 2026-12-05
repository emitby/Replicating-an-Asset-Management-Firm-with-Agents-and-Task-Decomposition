"""Research state helpers and display-ready views shared by the Research, PM, Analytics and Presentation Agents.

The agents only ever see rounded views (`display.display`), and every view is
built here from the same `ctx.scores` table, so all agents quote identical figures.
"""

import pandas as pd

from strategy.agents.display import display
from strategy.config import BENCHMARKS
from strategy.paths import write_json, write_text
from strategy.ranking import daily_rf, score, stream_key

METRIC_COLS = ["total_return", "excess_vs_spy", "cagr", "max_drawdown", "volatility", "sharpe", "corr_spy"]


def add_returns(ctx, results):
    """Add strategy runs to the context and rescore every strategy over the common window.

    Args:
        ctx: the run context (needs prices and, after round 1, window_start).
        results: dict id -> (spec, daily returns).

    Side effects:
        Updates ctx.specs, ctx.returns (strategy columns plus SPY, QQQ and rf) and ctx.scores.
    """
    with ctx.lock:
        existing = {} if ctx.returns is None else {c: ctx.returns[c] for c in ctx.returns.columns if c in ctx.specs}
        series = existing | {sid: rets for sid, (_, rets) in results.items()}
        rf = daily_rf(ctx.prices)
        ctx.scores = score(series, ctx.prices, ctx.window_start, rf)   # raises if any strategy misses a date
        ctx.specs.update({sid: spec for sid, (spec, _) in results.items()})
        frame = pd.DataFrame(series).loc[ctx.window_start:]
        ctx.returns = frame.join(ctx.prices[list(BENCHMARKS)].pct_change()).join(rf.rename("rf"))


def row(ctx, sid, rank=None):
    """Display view of one strategy (or benchmark): its label and rounded metrics."""
    label = ctx.specs[sid].label if sid in ctx.specs else f"{sid} buy & hold"
    out = {"id": sid, "label": label, **display(ctx.scores.loc[sid, METRIC_COLS].to_dict())}
    if rank is not None:
        out = {"rank": rank, **out}
    return out


def ranked(ctx, ids):
    """Display rows for `ids`, best total return first, with their rank among `ids`."""
    order = ctx.scores.loc[list(ids)].sort_values("total_return", ascending=False).index
    return [row(ctx, sid, i + 1) for i, sid in enumerate(order)]


def benchmarks(ctx):
    """Display rows for SPY and QQQ buy & hold."""
    return [row(ctx, b) for b in BENCHMARKS]


def window(ctx):
    """The common scoring window as text, e.g. ``2016-05-02 to 2026-10-28``."""
    return f"{ctx.returns.index.min().date()} to {ctx.returns.index.max().date()}"


def scored_picks(picks, window_start):
    """The picks that were held during the scored window: from the last pick before its start onward.

    The final row of `picks` is the current signal (made at the latest month end, not yet held for a
    full month), so it is excluded.
    """
    first = picks.index[picks.index < window_start][-1]
    return picks.loc[first:].iloc[:-1]


def stream_keys(ctx):
    """Strategy id -> `ranking.stream_key` of its scored returns; equal keys are twins (same picks)."""
    return {sid: stream_key(ctx.returns[sid]) for sid in ctx.specs if sid in ctx.returns.columns}


def holding_detail(ctx, sid):
    """What strategy `sid` held over the scored window, for the agents' ``strategy_detail`` tools.

    Records the average weight of each asset in ``ctx.facts["asset_weight"][sid]`` (full precision), which
    also marks `sid` as shown in detail, so its numbers may be cited (`ranking.citable_ids`).

    Args:
        ctx: the run context; ``ctx.picks[sid]`` must exist.
        sid: the strategy id.

    Returns:
        Display-ready dict: months scored, each asset's average weight and share of months held (at any
        weight), months with any CASH, how many months the set of holdings changed, the last 3 months'
        holdings and the current signal (holdings written best rank first, e.g. "QQQ/GLD/TLT").
    """
    weights = ctx.cfg.ranking.weights
    picks = scored_picks(ctx.picks[sid], ctx.window_start)
    assets = dict.fromkeys(picks.to_numpy().ravel())
    avg = {a: float(sum(w * (picks[k] == a).mean() for k, w in enumerate(weights))) for a in assets}
    held = {a: float((picks == a).any(axis=1).mean()) for a in assets}
    ctx.facts.setdefault("asset_weight", {})[sid] = avg
    sets = picks.apply(frozenset, axis=1)
    current = ctx.picks[sid]
    split = "/".join(f"{w * 100:g}" for w in weights)
    return {"months_held": len(picks), "weights_by_rank": f"{split}%",
            "average_weight_each_asset": {a: f"{v * 100:.1f}%" for a, v in sorted(avg.items(), key=lambda kv: -kv[1])},
            "share_of_months_each_asset_held": {a: f"{held[a] * 100:.1f}%" for a in sorted(avg, key=lambda a: -avg[a])},
            "months_with_changed_holdings": int((sets != sets.shift()).iloc[1:].sum()),
            "last_3_held": {str(d.date()): "/".join(r) for d, r in picks.tail(3).iterrows()},
            "current_signal": {str(current.index[-1].date()): "/".join(current.iloc[-1])}}


def leader_mix(picks, window_start):
    """Share of scored months each ETF was the top-ranked pick (display-ready, best first)."""
    led = scored_picks(picks, window_start)[0].value_counts(normalize=True)
    return {t: f"{v * 100:.0f}%" for t, v in led.items()}


def _total(rets):
    """Compounded total return of a daily return series."""
    return float((1 + rets).prod() - 1)


def robustness(ctx, ids, focus):
    """Is a strong grid cell a lucky pick or part of a strong region? Full precision, for `ctx.facts`.

    For each strategy in `focus` (round-1 ids such as the top 5), the round-1 cells within one and
    two steps of its MA term and lookback (itself excluded) are summarized, along with its rank in each
    half of the scored window. A best cell surrounded by weak neighbours, or one that ranks well in only
    one half, is more likely a goal-seeked parameter that happened to fit this history.

    Args:
        ctx: the run context (scores and returns for every id in `ids`).
        ids: the round-1 grid ids.
        focus: ids to report on.

    Returns:
        dict with ``halves`` (the two date ranges), ``grid`` (median total return and shares of cells
        beating SPY and QQQ, per half too) and ``strategies`` (id -> neighbourhood and half-period facts).
    """
    specs = {sid: ctx.specs[sid] for sid in ids}
    total = ctx.scores["total_return"]
    dates = ctx.returns.index
    mid = dates[len(dates) // 2]
    halves = {"first_half": ctx.returns.loc[:mid].iloc[:-1], "second_half": ctx.returns.loc[mid:]}
    half_tot = {h: frame[list(ids) + ["SPY", "QQQ"]].add(1).prod() - 1 for h, frame in halves.items()}
    out = {"halves": {h: f"{f.index[0].date()} to {f.index[-1].date()}" for h, f in halves.items()},
           "grid": {"median_total_return": float(total.loc[ids].median()),
                    "share_beating_spy": float((total.loc[ids] > total["SPY"]).mean()),
                    "share_beating_qqq": float((total.loc[ids] > total["QQQ"]).mean())},
           "strategies": {}}
    for h, t in half_tot.items():
        out["grid"][h] = {"median_total_return": float(t.loc[ids].median()), "spy_total_return": float(t["SPY"]),
                          "qqq_total_return": float(t["QQQ"]),
                          "share_beating_spy": float((t.loc[ids] > t["SPY"]).mean()),
                          "share_beating_qqq": float((t.loc[ids] > t["QQQ"]).mean())}
    for sid in focus:
        s = specs[sid]
        facts = {"label": s.label}
        for radius in (1, 2):
            near = [i for i, o in specs.items() if i != sid
                    and abs(o.ma - s.ma) <= radius and abs(o.lookback - s.lookback) <= radius]
            vals = total.loc[near]
            facts[f"within_{radius}"] = {"cells": len(near), "mean_total_return": float(vals.mean()),
                                         "min_total_return": float(vals.min()),
                                         "share_beating_spy": float((vals > total["SPY"]).mean()),
                                         "share_beating_qqq": float((vals > total["QQQ"]).mean())}
        for h, t in half_tot.items():
            grid_t = t.loc[ids]
            facts[h] = {"total_return": float(t[sid]), "rank": int((grid_t > t[sid]).sum()) + 1,
                        "of": len(ids)}
        out["strategies"][sid] = facts
    return out


def save_research(ctx):
    """Write research.json (specs, scores, rounds) and strategy_returns.csv into the run folder."""
    write_json(ctx.path("research.json"), {
        "window_start": str(ctx.window_start.date()), "window_end": str(ctx.returns.index.max().date()),
        "strategies": {sid: s.to_dict() for sid, s in ctx.specs.items()},
        "scores": {sid: {k: float(v) for k, v in r.items()} for sid, r in ctx.scores.iterrows()},
        "rounds": ctx.research,
        "facts": ctx.facts,
    })
    write_text(ctx.path("strategy_returns.csv"), ctx.returns.to_csv())
