"""Performance, risk and portfolio-fit metrics for the final strategies and the benchmarks.

Conventions:
- Returns are simple daily returns, and growth compounds.
- Annualized figures use 252 trading days, and are reported only for windows of
  12 months or more. A one-year window's annual return is its total return.
- Sharpe and Sortino use excess returns over the daily T-bill rate (``rf`` column).
- Beta, correlation and capture ratios are measured against SPY.
- Portfolio fit: correlations of daily returns over the scored window, and a
  blend of SPY with a strategy, rebalanced daily to fixed weights (a
  simplification that the PDF discloses).
- Attribution works on holding months (month-end to month-end), because the
  strategy decides once a month: each asset's weight and contribution (weight x
  the asset's return in each month, summed), the strategy in SPY's worst months,
  and what it held through its maximum drawdown. A month's holdings are written
  best rank first, e.g. "QQQ/GLD/TLT" (50/30/20).
"""

import numpy as np
import pandas as pd

from strategy.config import ANNUALIZE_FROM_MONTHS, BENCHMARKS, TRADING_DAYS, WINDOWS

FIT_ASSETS = ("SPY", "QQQ", "TLT", "GLD")   # correlation partners for the portfolio-fit analysis


def window_slice(df, months):
    """The trailing `months` calendar months of `df` (all of it when months is None)."""
    if months is None:
        return df
    start = df.index.max() - pd.DateOffset(months=months)
    return df.loc[df.index > start]


def max_drawdown(returns):
    """Largest peak-to-trough fall of the compounded return series (a negative number)."""
    equity = (1 + returns).cumprod()
    dd = equity / equity.cummax() - 1
    return float(dd.min()) if len(dd) else float("nan")


def drawdown_series(returns):
    """Daily drawdown from the running peak of the compounded return series."""
    equity = (1 + returns).cumprod()
    return equity / equity.cummax() - 1


def series_metrics(r, rf, annualize, bench=None):
    """Return and risk metrics of one daily return series.

    Args:
        r: daily returns.
        rf: daily risk-free rate (aligned to r; missing days count as 0).
        annualize: add CAGR, volatility, Sharpe, Sortino, max drawdown and Calmar.
        bench: optional benchmark returns for beta, correlation and capture ratios.

    Returns:
        A dict of floats (total_return, days, ... as applicable).
    """
    r = r.dropna()
    rf = rf.reindex(r.index).fillna(0.0)
    n = len(r)
    years = n / TRADING_DAYS
    total = float((1 + r).prod() - 1)
    excess = r - rf
    downside = excess.clip(upper=0)
    m = {"total_return": total, "days": n}
    if annualize:
        cagr = float((1 + total) ** (1 / years) - 1) if years > 0 else float("nan")
        vol = float(r.std() * np.sqrt(TRADING_DAYS))
        dd_dev = float(np.sqrt((downside ** 2).mean()) * np.sqrt(TRADING_DAYS))
        mdd = max_drawdown(r)
        m.update(
            cagr=cagr, volatility=vol,
            sharpe=float(excess.mean() * TRADING_DAYS / vol) if vol > 0 else float("nan"),
            sortino=float(excess.mean() * TRADING_DAYS / dd_dev) if dd_dev > 0 else float("nan"),
            max_drawdown=mdd,
            calmar=float(cagr / abs(mdd)) if mdd < 0 else float("nan"),
        )
    else:
        m["max_drawdown"] = max_drawdown(r)
        m["volatility"] = float(r.std() * np.sqrt(TRADING_DAYS))
    m["hit_rate"] = float((r > 0).mean())
    m["best_day"], m["worst_day"] = float(r.max()), float(r.min())
    if bench is not None:
        b = bench.reindex(r.index)
        var = b.var()
        m["beta"] = float(r.cov(b) / var) if var > 0 else float("nan")
        m["correlation"] = float(r.corr(b))
        up, down = b > 0, b < 0
        m["up_capture"] = float(r[up].mean() / b[up].mean()) if up.any() else float("nan")
        m["down_capture"] = float(r[down].mean() / b[down].mean()) if down.any() else float("nan")
    return m


def compute_window(returns, label, series):
    """Metrics for each of `series` over one trailing window.

    Args:
        returns: daily returns with the series columns plus ``SPY`` and ``rf``.
        label: a key of `config.WINDOWS`.
        series: column names to measure (final strategy ids and benchmarks).

    Returns:
        {"window", "start", "end", "annualized", "series": {name: metrics}}.
    """
    months = WINDOWS[label]
    df = window_slice(returns, months)
    annualize = months is None or months >= ANNUALIZE_FROM_MONTHS
    out = {"window": label, "start": str(df.index.min().date()), "end": str(df.index.max().date()),
           "annualized": annualize, "series": {}}
    for name in series:
        m = series_metrics(df[name], df["rf"], annualize, bench=df["SPY"])
        if months == 12:
            # A one-year window's annual return IS its total return. Annualizing ~250 trading
            # days would give a second, slightly different "1Y return" and confuse readers.
            m["cagr"] = m["total_return"]
            m["calmar"] = m["cagr"] / abs(m["max_drawdown"]) if m["max_drawdown"] < 0 else float("nan")
        out["series"][name] = m
    return out


def growth_of(returns, series, amount=10_000):
    """Final value of `amount` invested in each series over the whole scored window."""
    return {name: float(amount * (1 + returns[name]).prod()) for name in series}


def calendar_year_returns(returns, series):
    """Compounded return of each series in each calendar year (the last year is year-to-date)."""
    yearly = (1 + returns[list(series)]).groupby(returns.index.year).prod() - 1
    return {int(y): {k: float(v) for k, v in row.items()} for y, row in yearly.iterrows()}


def portfolio_fit(returns, prices, strategy_ids, weight):
    """How each final strategy fits next to the asset classes an investor already holds.

    Args:
        returns: daily returns over the scored window (strategy columns, SPY, rf).
        prices: daily prices (for TLT and GLD returns).
        strategy_ids: the final strategies.
        weight: the strategy's share in a SPY + strategy blend (e.g. 0.2 for 80/20).

    Returns:
        {"blend_weight", "correlation": {id: {asset: corr}},
         "blends": {id: metrics of the blend}, "spy": metrics of SPY alone}.
    """
    assets = prices[list(FIT_ASSETS)].pct_change().reindex(returns.index)
    corr = {sid: {a: float(returns[sid].corr(assets[a])) for a in FIT_ASSETS} for sid in strategy_ids}
    rf = returns["rf"]
    blends = {}
    for sid in strategy_ids:
        mix = (1 - weight) * returns["SPY"] + weight * returns[sid]   # rebalanced daily to fixed weights
        blends[sid] = series_metrics(mix, rf, True, bench=returns["SPY"])
    return {"blend_weight": weight, "correlation": corr, "blends": blends,
            "spy": series_metrics(returns["SPY"], rf, True)}


def monthly_returns(daily, picks):
    """Compound daily returns into one return per holding month.

    Args:
        daily: daily returns of one strategy (or benchmark) over the scored window.
        picks: the strategy's month-end picks (`ranking.run_strategy`); each holding month runs
            from one pick date (exclusive) to the next (inclusive).

    Returns:
        A Series indexed by the pick date that opened each month.
    """
    starts = picks.index
    opened = starts[np.searchsorted(starts, daily.index, side="left") - 1]   # last pick strictly before each day
    return (1 + daily).groupby(opened).prod() - 1


def holdings_label(row):
    """One month's holdings, best rank first: ``"QQQ/GLD/TLT"`` (a single ticker for a one-asset strategy)."""
    return "/".join(row)


def attribution(returns, picks, strategy_ids, prices, weights, n_stress=10):
    """Where each strategy's return came from, and how it behaved when SPY fell.

    Answers two questions with computed data: what drove the outperformance (which assets were
    held, at what weight, and what they contributed), and whether the rotation limited drawdowns
    (its returns in SPY's worst months, its own worst months, and what it held through its maximum
    drawdown).

    An asset's contribution is the sum over holding months of (its weight x its month-end-to-month-end
    return). The strategy's monthly return is exactly the sum of its holdings' weighted returns, so the
    contributions add up to the sum of the strategy's monthly returns (not its compounded total).

    Args:
        returns: daily returns over the scored window (strategy columns, SPY, QQQ).
        picks: id -> month-end picks DataFrame (column k = the (k+1)-th ranked asset).
        strategy_ids: the strategies to analyze.
        prices: daily adjusted closes of the ETFs (CASH is not a column; it earns 0%).
        weights: weight of each rank, best first (`RankingConfig.weights`).
        n_stress: how many of SPY's worst months to report.

    Returns:
        {id: {"by_asset": {asset: {"months", "share_of_months", "average_weight", "months_as_top",
                                   "contribution", "return_while_held"}} (largest contribution first),
              "spy_worst_months": {"months", "spy_avg_return", "strategy_avg_return", "strategy_positive",
                                   "detail": [{"month", "spy", "strategy", "held"}]},
              "worst_months": [{"month", "return", "held", "spy"}] (3 worst),
              "max_drawdown": {"depth", "peak", "trough", "held"}}}.
        Months are labelled by the month in which the holding period ends (e.g. "2022-06"); "held" is
        `holdings_label` of that month's holdings.
    """
    out = {}
    for sid in strategy_ids:
        p = picks[sid]
        strat = monthly_returns(returns[sid], p)
        spy = monthly_returns(returns["SPY"], p).reindex(strat.index)
        p = p.reindex(strat.index)
        held = p.apply(holdings_label, axis=1)
        opens = list(strat.index)
        closes = opens[1:] + [returns.index[-1]]
        close_of = dict(zip(opens, closes))
        month = lambda d: close_of[d].strftime("%Y-%m")   # label a holding month by the month it closes in
        # Each asset's return over each holding month (open close to next close); CASH earns 0%
        asset_ret = pd.DataFrame({t: prices[t].reindex(closes).to_numpy() / prices[t].reindex(opens).to_numpy() - 1
                                  for t in prices.columns}, index=strat.index)
        by_asset = {}
        for asset in dict.fromkeys(p.to_numpy().ravel()):
            w = sum(wt * (p[k] == asset) for k, wt in enumerate(weights))   # weight per month (0 if not held)
            r = asset_ret[asset] if asset in asset_ret else pd.Series(0.0, index=strat.index)
            on = w > 0
            by_asset[asset] = {"months": int(on.sum()), "share_of_months": float(on.mean()),
                               "average_weight": float(w.mean()), "months_as_top": int((p[0] == asset).sum()),
                               "contribution": float((w * r).sum()),
                               "return_while_held": float((1 + r[on]).prod() - 1)}
        worst_spy = spy.nsmallest(n_stress).index
        stress = {"months": len(worst_spy), "spy_avg_return": float(spy[worst_spy].mean()),
                  "strategy_avg_return": float(strat[worst_spy].mean()),
                  "strategy_positive": int((strat[worst_spy] > 0).sum()),
                  "detail": [{"month": month(d), "spy": float(spy[d]), "strategy": float(strat[d]), "held": held[d]}
                             for d in worst_spy]}
        worst = [{"month": month(d), "return": float(strat[d]), "held": held[d], "spy": float(spy[d])}
                 for d in strat.nsmallest(3).index]
        equity = (1 + returns[sid]).cumprod()
        trough = (equity / equity.cummax() - 1).idxmin()
        peak = equity.loc[:trough].idxmax()
        # Holding months that overlap the fall: opened before the trough and closed after the peak
        during = [held[o] for o, c in zip(opens, closes) if o < trough and c > peak]
        out[sid] = {"by_asset": dict(sorted(by_asset.items(), key=lambda kv: -kv[1]["contribution"])),
                    "spy_worst_months": stress, "worst_months": worst,
                    "max_drawdown": {"depth": float(equity.loc[trough] / equity.loc[peak] - 1),
                                     "peak": str(peak.date()), "trough": str(trough.date()),
                                     "held": list(dict.fromkeys(during))}}
    return out


def calendar_monthly(returns, prices, ids, assets):
    """Month-end-to-month-end returns over a window that starts the day after a month end and ends on one.

    Strategy months are the daily returns compounded by calendar month: the window's months are exactly the
    holding months. Asset months come from the month-end closes (the close before the window included);
    CASH, which has no price column, earns 0%.

    Args:
        returns: daily returns (columns include `ids`), from the first day after a month end to a month end.
        prices: daily closes of the ETFs, covering the window and the month end before it.
        ids: strategy (or benchmark) columns of `returns`.
        assets: assets of the universe, in order (CASH included).

    Returns:
        A DataFrame (month x [ids..., assets...]) of plain monthly returns, indexed by month-end date.
    """
    months = returns.index.to_period("M")
    strat = (1 + returns[list(ids)]).groupby(months).prod() - 1
    closes = prices.loc[:returns.index[-1]].groupby(prices.loc[:returns.index[-1]].index.to_period("M")).last()
    etf = closes.pct_change().reindex(strat.index)
    out = pd.concat([strat, *[etf[[a]] if a in etf else pd.DataFrame({a: 0.0}, index=strat.index)
                              for a in assets]], axis=1)
    out.index = returns.index.to_series().groupby(months).max().to_numpy()
    return out


def monthly_stats(monthly, bench="SPY"):
    """The notebook's per-series table: total return, annualized volatility, biggest drawdown, correlation.

    Same definitions as `top_n_strategy.ipynb` (cells 15 and 17), on monthly returns:
    total return = prod(1 + r) - 1; annualized volatility = std(r) x sqrt(12); biggest drawdown = the lowest
    growth / running peak - 1, with the running peak floored at the starting 1 (a fall below the start counts);
    correlation = correlation of monthly returns with `bench` (undefined, NaN, for CASH's constant 0%).

    Args:
        monthly: plain monthly returns, one column per series (`calendar_monthly`).
        bench: the column correlations are measured against.

    Returns:
        A DataFrame indexed by series with columns total_return, volatility, max_drawdown, corr_spy.
    """
    growth = (1 + monthly).cumprod()
    flat = monthly.std() == 0          # a constant series (CASH): correlation undefined, not a warning
    corr = monthly.loc[:, ~flat].corrwith(monthly[bench]).reindex(monthly.columns)
    return pd.DataFrame({"total_return": growth.iloc[-1] - 1, "volatility": monthly.std() * np.sqrt(12),
                         "max_drawdown": (growth / growth.cummax().clip(lower=1) - 1).min(), "corr_spy": corr})


def report_series(final_ids):
    """Column order used by every analytics table and chart: the final strategies, then the benchmarks."""
    return [*final_ids, *BENCHMARKS]
