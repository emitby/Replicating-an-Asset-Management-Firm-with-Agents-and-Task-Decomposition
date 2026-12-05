"""Out-of-sample test of the monthly top-3 rotation (50/30/20): an 80/20 split and a realistic backtest.

The research pipeline picks its strategies from the whole history, so their results are in-sample:
the winning setting was chosen with the very data it is scored on. This module asks what an investor
would have got without that hindsight.

**The split.** The trading days from the first price to the last completed month end are cut at the
month end at or before the 80% point (`split_date`). Train = the days up to and including that month
end; test = every later day. Signals in the test period may use earlier prices: a moving average at a
test-period month end needs months of history, and that history existed at the time.

**Selection uses train data only** (`select_on_train`), by the Portfolio Manager's rule: the best total
return, with twins (identical return streams) counted once. A second, more robust rule is also tested:
the "region pick", the setting whose 3 x 3 neighbourhood (itself and the cells within one step of MA
and lookback) has the best mean train return. The full-sample winner (MA7-LB9 in the example run) is
reported too, but only as a look-ahead reference: it was chosen using the test years.

**Realistic execution** (`Realism`, `run_realistic`), against the notebook's frictionless version:
- the signal is computed at the month-end close, and the trade happens at the close
  `lag_days` trading days later (you can't trade at the close you computed the signal from);
- every rebalance costs `cost_bps` on the value traded in ETFs, covering bid-ask spread, slippage and
  commission. The value traded is the turnover: the sum over ETFs of |target weight - drifted weight|,
  where the drifted weight is what last month's position has grown into by the trade close. Each month
  the weights are reset to 50/30/20, so there is some turnover even when the three holdings don't
  change; cash moves are free;
- cash earns the 13-week T-bill rate (the quoted yield of the previous day accrues each day) instead of 0%.
Taxes are not modeled. With ``Realism(0, 0, False)`` the engine reproduces `ranking.run_strategy`
exactly (tested), so every difference in the results comes from the three realism switches.
"""

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from strategy.analytics import calendar_monthly, monthly_stats, series_metrics
from strategy.config import CASH, RankingConfig
from strategy.ranking import RankingError, StrategySpec, allocation, daily_rf, drift_returns, grid, id_order, \
    month_ends, monthly_prices, ranked, stream_key

TRAIN_SHARE = 0.8
TOP5 = "TOP5-EW"      # id of the train top-5 line-up held in equal sleeves (the firm's own process, out of sample)


@dataclass(frozen=True)
class Realism:
    """Execution assumptions of a backtest.

    Attributes:
        lag_days: trading days between the month-end signal and the trade (0 = trade at the signal close).
        cost_bps: trading cost in basis points of the value traded in ETFs at each rebalance.
        cash_yield: cash earns the T-bill rate (True) or 0% (False, as in the notebook).
    """
    lag_days: int = 1
    cost_bps: float = 10.0
    cash_yield: bool = True

    def to_dict(self):
        """Plain-dict copy for JSON."""
        return asdict(self)


FRICTIONLESS = Realism(lag_days=0, cost_bps=0.0, cash_yield=False)   # the notebook's assumptions
REALISTIC = Realism()


def split_date(px, train_share=TRAIN_SHARE):
    """The month end that ends the train period.

    Args:
        px: daily prices.
        train_share: share of trading days (up to the last completed month end) that goes to training.

    Returns:
        The last completed month end at or before the `train_share` point of the trading days.

    Raises:
        RankingError: if `train_share` is not strictly between 0 and 1.
    """
    if not 0 < train_share < 1:
        raise RankingError("train_share must be between 0 and 1.")
    ends = month_ends(px)
    days = px.loc[:ends[-1]].index
    cut = days[int(len(days) * train_share) - 1]
    return ends[ends <= cut][-1]


def run_realistic(px, spec, universe=None, realism=REALISTIC, weights=None):
    """Run one strategy with realistic execution.

    Args:
        px: daily adjusted closes of every ETF of the universe, plus ``^IRX`` when cash earns the T-bill rate.
        spec: the strategy (`ranking.StrategySpec`).
        universe: ranked assets in tie-break order (default: `RankingConfig().universe`).
        realism: execution assumptions.
        weights: weight of each rank, best first (default: `RankingConfig().weights`, 50/30/20).

    Returns:
        (net daily returns, held, costs, turnover), all indexed by return day: ``held`` is the holdings
        bought at the last trade before that day, best rank first (e.g. "QQQ/GLD/TLT"); ``costs`` is the
        fraction of the portfolio paid in trading costs that day and ``turnover`` the fraction traded in
        ETFs that day (both 0 except on trade closes). Returns end at the last completed month end, like
        `ranking.run_strategy`.

    Raises:
        RankingError: not enough history for the MA term and lookback.
    """
    universe = RankingConfig().universe if universe is None else tuple(universe)
    weights = tuple(RankingConfig().weights if weights is None else weights)
    picks = ranked(monthly_prices(px, universe), spec, len(weights))
    if len(picks) < 2:
        raise RankingError(f"{spec.id}: not enough history for the MA term and lookback.")
    days = px.index
    end = month_ends(px)[-1]
    # Each ranking is traded at the close `lag_days` after its signal date; rankings that would trade after
    # the data ends are dropped (the last one is the current signal, never held, as in the ranking engine).
    at = days.get_indexer(picks.index) + realism.lag_days
    ok = at < len(days)
    targets = allocation(picks, weights, universe)[ok].set_axis(days[at[ok]])
    labels = pd.Series(["/".join(r) for r in picks.to_numpy()[ok]], index=targets.index)

    rets = px[[t for t in universe if t != CASH]].pct_change()
    # Cash accrues yesterday's quoted T-bill yield (known at the time), or nothing in the notebook version.
    rets[CASH] = daily_rf(px).shift(1).fillna(0.0) if realism.cash_yield else 0.0
    gross, drifted = drift_returns(rets, targets, end)
    # A day's return (previous close -> this close) belongs to the holdings bought at a close *before* it.
    held = labels.reindex(days).ffill().shift(1).loc[gross.index]

    # Turnover at each rebalance close: ETF weight bought or sold to go from the drifted weights back to the
    # targets (cash legs are free). The first trade only sets up the portfolio and is not charged.
    etfs = [t for t in targets.columns if t != CASH]
    turn = (targets[etfs] - drifted[etfs]).abs().sum(axis=1).iloc[1:]
    turnover = turn.reindex(gross.index).fillna(0.0)
    costs = turnover * realism.cost_bps / 1e4
    net = (1 + gross) * (1 - costs) - 1
    return net, held, costs, turnover


def _total(r):
    """Compounded total return of a daily return series."""
    return float((1 + r).prod() - 1)


def run_grid(px, cfg, realism=REALISTIC, extra=()):
    """Run every round-1 grid setting (and any `extra` specs) with the given realism.

    Returns:
        (returns, held, costs, turnover): four DataFrames with one column per strategy id.
    """
    out = {s.id: run_realistic(px, s, cfg.universe, realism, cfg.weights) for s in [*grid(cfg), *extra]}
    return tuple(pd.DataFrame({sid: v[i] for sid, v in out.items()}) for i in range(4))


def neighbourhood_mean(totals, ma, lookback, cfg, radius=1):
    """Mean total return of a grid cell and its neighbours within `radius` steps of MA and lookback."""
    cells = [StrategySpec(m, lb).id for m in cfg.ma_terms for lb in cfg.lookbacks
             if abs(m - ma) <= radius and abs(lb - lookback) <= radius]
    return float(totals[cells].mean())


def select_on_train(train, cfg, n=5):
    """Choose strategies from the train period only.

    Args:
        train: daily returns of every grid setting over the train window (columns: strategy ids).
        cfg: the ranking configuration (for the grid's MA terms and lookbacks).
        n: how many distinct strategies to list.

    Returns:
        A dict: ``winner`` (best train total return), ``top`` (the best `n` distinct return streams, twins
        counted once), ``region`` (the best 3 x 3 neighbourhood mean) and ``totals`` (train total returns).
    """
    totals = (1 + train).prod() - 1
    ranked = sorted(totals.index, key=lambda sid: (-totals[sid], id_order(sid)))
    top, seen = [], set()
    for sid in ranked:
        key = stream_key(train[sid])
        if key not in seen:
            seen.add(key)
            top.append(sid)
        if len(top) == n:
            break
    region_means = {s.id: neighbourhood_mean(totals, s.ma, s.lookback, cfg) for s in grid(cfg)}
    region = max(region_means, key=lambda sid: (region_means[sid], -id_order(sid)[1], -id_order(sid)[2]))
    return {"winner": top[0], "top": top, "region": region, "region_mean": region_means[region],
            "totals": totals}


def sleeve_returns(df):
    """Daily returns of a portfolio that puts an equal amount in each column at the first date, never rebalanced.

    Each sleeve compounds on its own (so there are no rebalancing trades to cost); the portfolio is their
    average value. The first day's return is the first day of the average.
    """
    equity = (1 + df.fillna(0.0)).cumprod().mean(axis=1)
    return equity.pct_change().fillna(equity.iloc[0] - 1)


def _metrics(r, rf, spy):
    """The reported metrics of one daily return series (see `analytics.series_metrics`)."""
    m = series_metrics(r, rf, annualize=True, bench=spy)
    return {k: m[k] for k in ("total_return", "cagr", "volatility", "sharpe", "max_drawdown", "correlation", "days")}


def monthly_table(rets, held, ids, spy, qqq):
    """Calendar-month returns of strategies `ids` in a window, with the holdings each mostly had, and SPY and QQQ.

    Args:
        rets, held: daily net returns and holdings (columns: strategy ids), restricted to the window.
        ids: the strategies to tabulate.
        spy, qqq: daily benchmark returns over the same days.

    Returns:
        A list of dicts: month ("YYYY-MM"), spy, qqq, and for each id ``{id: {"held", "return"}}``.
    """
    rows = []
    for month, days in rets.groupby(rets.index.to_period("M")).groups.items():
        row = {"month": str(month), "spy": _total(spy.loc[days]), "qqq": _total(qqq.loc[days])}
        for sid in ids:
            row[sid] = {"held": held[sid].loc[days].value_counts().index[0], "return": _total(rets[sid].loc[days])}
        rows.append(row)
    return rows


def _test_stats(test, top5, px, cfg, ids):
    """Monthly statistics (`analytics.monthly_stats`) over the test months, as JSON-ready dicts (NaN -> None).

    Rows: `ids` (deduplicated), the train top 5 in equal sleeves (`TOP5`), then each asset of the universe.
    """
    frame = test[list(dict.fromkeys(ids))].assign(**{TOP5: top5})
    monthly = calendar_monthly(frame, px, list(frame.columns), cfg.universe)
    stats = monthly_stats(monthly)
    return {"months": len(monthly), "first": str(monthly.index[0].date()), "last": str(monthly.index[-1].date()),
            "rows": {sid: {k: (None if v != v else float(v)) for k, v in row.items()}
                     for sid, row in stats.iterrows()}}


def _test_holdings(px, sid, cfg, cut, end):
    """The holdings set at each month end from the split through the one before `end`, best rank first.

    Each list is held over the following month (bought one trading day later under realistic execution).
    """
    picks = ranked(monthly_prices(px, cfg.universe), StrategySpec.from_id(sid), len(cfg.weights))
    picks = picks[(picks.index >= cut) & (picks.index < end)]
    return {str(d.date()): list(r) for d, r in picks.iterrows()}


def run_oos(px, cfg=None, reference="MA7-LB9", train_share=TRAIN_SHARE, realism=REALISTIC):
    """The whole out-of-sample study.

    Args:
        px: daily prices of the run (prices.csv: the ETFs and ``^IRX``).
        cfg: ranking configuration (default `RankingConfig()`).
        reference: the full-sample winner to show as a look-ahead reference.
        train_share: share of trading days used for training.
        realism: execution assumptions of the realistic backtest.

    Returns:
        (summary, daily): ``summary`` is a JSON-ready dict (split, selection, metrics per window including
        the train top 5 held in equal sleeves (`TOP5`), realism bridge, rank stability, monthly test table,
        ``allocation_test``: the holdings set at each test-period month end, best first, per strategy, and
        ``test_stats``: the notebook's monthly statistics over the test months for the train winner, the train
        top 5, the reference and every asset of the universe);
        ``daily`` holds the daily net returns over the whole scored history of the strategies shown, plus
        SPY, QQQ and rf, for the charts.
    """
    cfg = cfg or RankingConfig()
    cut = split_date(px, train_share)
    rets, held, costs, turnover = run_grid(px, cfg, realism, extra=[StrategySpec.from_id(reference)])
    start = rets[[s.id for s in grid(cfg)]].apply(lambda c: c.first_valid_index()).max()
    end = rets.index[-1]
    rf = daily_rf(px)
    bench = px[["SPY", "QQQ"]].pct_change()
    train = rets.loc[start:cut]
    test = rets.loc[rets.index > cut]
    pick = select_on_train(train[[s.id for s in grid(cfg)]], cfg)
    winner, region = pick["winner"], pick["region"]
    shown = list(dict.fromkeys([winner, region, *pick["top"], reference]))

    def window(df, lo, hi):
        return {sid: _metrics(df[sid].loc[lo:hi], rf, bench["SPY"]) for sid in df.columns}

    bench_train, bench_test = bench.loc[start:cut], bench.loc[bench.index > cut].loc[:end]
    # The firm's own process out of sample: the train top 5, an equal sleeve each from the start of each window.
    top5_train = sleeve_returns(train[pick["top"]]).rename(TOP5).to_frame()
    top5_test = sleeve_returns(test[pick["top"]]).rename(TOP5).to_frame()
    metrics = {
        "train": {**window(train[shown], start, cut), **window(top5_train, None, None),
                  **window(bench_train, start, cut)},
        "test": {**window(test[shown], None, None), **window(top5_test, None, None),
                 **window(bench_test, None, None)},
    }
    years = len(test) / 252
    for sid in shown:
        # Turnover a year: the share of the portfolio traded in ETFs per year (one full replacement = 100%).
        metrics["test"][sid]["turnover"] = float(turnover[sid].loc[test.index].sum() / years)
        metrics["test"][sid]["cost_drag"] = _total(test[sid]) - _total(
            (1 + test[sid]) / (1 - costs[sid].loc[test.index]) - 1)

    # Realism bridge over the test period, for the train winner and the reference: notebook rules, then each
    # realism switch added in turn (cash yield, trading lag, costs). The last step is the realistic result.
    steps = [("Notebook rules (trade at the signal close, no costs, cash 0%)", FRICTIONLESS),
             ("+ cash earns the T-bill rate", Realism(0, 0.0, True)),
             (f"+ trade {realism.lag_days} day after the signal", Realism(realism.lag_days, 0.0, True)),
             (f"+ {realism.cost_bps:g} bps on the value traded at each rebalance (realistic)", realism)]
    bridge = []
    for label, rz in steps:
        row = {"step": label}
        for sid in dict.fromkeys([winner, reference]):
            r = run_realistic(px, StrategySpec.from_id(sid), cfg.universe, rz, cfg.weights)[0]
            row[sid] = _total(r.loc[r.index > cut])
        bridge.append(row)

    grid_ids = [s.id for s in grid(cfg)]
    train_tot, test_tot = pick["totals"], (1 + test[grid_ids]).prod() - 1
    spy_test, qqq_test = _total(bench_test["SPY"]), _total(bench_test["QQQ"])
    stability = {
        "rank_correlation": float(train_tot.rank().corr(test_tot.rank())),
        "test_median": float(test_tot.median()),
        "share_beating_spy": float((test_tot > spy_test).mean()),
        "share_beating_qqq": float((test_tot > qqq_test).mean()),
        "test_percentile": {sid: float((test_tot < test_tot[sid]).mean()) for sid in shown if sid in test_tot},
        "test_rank": {sid: int((test_tot > test_tot[sid]).sum()) + 1 for sid in shown if sid in test_tot},
        "train_total": {sid: float(v) for sid, v in train_tot.items()},
        "test_total": {sid: float(v) for sid, v in test_tot.items()},
        "test_best": str(test_tot.idxmax()),
    }

    summary = {
        "train_share": train_share,
        "realism": realism.to_dict(),
        "split": {"train_start": str(start.date()), "train_end": str(cut.date()),
                  "test_start": str(test.index[0].date()), "test_end": str(end.date()),
                  "train_days": int(len(train)), "test_days": int(len(test)),
                  "data_start": str(px.index[0].date())},
        "selection": {"winner": winner, "region": region, "region_mean": pick["region_mean"],
                      "top": pick["top"], "reference": reference, "shown": shown},
        "metrics": metrics,
        "bridge": bridge,
        "stability": stability,
        "monthly_test": monthly_table(test, held.loc[test.index], list(dict.fromkeys([winner, reference])),
                                      bench_test["SPY"], bench_test["QQQ"]),
        "labels": {**{sid: StrategySpec.from_id(sid).label for sid in shown},
                   TOP5: "Train top 5, equal sleeves"},
        "weights": list(cfg.weights),
        "test_stats": _test_stats(test, top5_test[TOP5], px, cfg, [winner, reference, region]),
        "allocation_test": {sid: _test_holdings(px, sid, cfg, cut, end)
                            for sid in dict.fromkeys([winner, reference, region])},
    }
    daily = rets.loc[start:end, shown].join(bench.loc[start:end]).assign(rf=rf.loc[start:end])
    return summary, daily
