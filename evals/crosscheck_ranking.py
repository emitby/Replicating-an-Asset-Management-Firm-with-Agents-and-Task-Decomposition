"""Independent cross-check: the research notebook's own code, re-run against the pipeline's results.

`notebook_monthly_returns` reproduces `top_n_strategy.ipynb` cells 7, 10, 12 and 17
(month-end sampling with the "no partial closes" rule, the rolling SMA, the lookback
% change, CASH as a constant price, the stable argsort that ranks the top 3, the
50/30/20 weights and the one-period forward return) almost verbatim. With
``weights=(1.0,)`` it runs cell 15 instead (``idxmax`` for the single leader). It deliberately imports nothing from
`strategy.ranking`, so a bug in the engine can't hide in a shared helper (lesson:
an independent implementation is cheap insurance).

The notebook works in monthly returns and the pipeline in daily returns, so the
pipeline's daily returns are compounded into the notebook's holding months before
comparing. The check also confirms that the pipeline scores exactly the notebook's
common periods (the months where every grid setting has a pick).
"""

import re

import numpy as np
import pandas as pd

_ID = re.compile(r"^MA(\d+)-LB(\d+)$")


def _period_close(close, now):
    """Notebook cell 7: last close of each month; drop the last row if its month isn't over at `now`."""
    period_close = close.groupby(close.index.to_period("M")).tail(1)
    last = period_close.index[-1]
    if now < last.to_period("M").end_time:
        period_close = period_close.iloc[:-1]
    return period_close


def notebook_monthly_returns(close, universe, ma, lookback, now, weights=(0.5, 0.3, 0.2)):
    """Monthly forward returns of holding the top-ranked assets at `weights`, computed the notebook's way.

    Args:
        close: daily adjusted closes of the ETFs (no CASH column).
        universe: ranked tickers in the notebook's order, including ``"CASH"``.
        ma: SMA term in months.
        lookback: lookback in months.
        now: the time the data was taken (decides whether the last month is complete).
        weights: weight of each rank, best first (cell 17's TOP3_WEIGHTS); ``(1.0,)`` runs cell 15.

    Returns:
        A Series of plain (not 1 +) forward returns indexed by the month end of each pick.
    """
    period_close = _period_close(close, now).copy()
    fwd_ret = period_close.shift(-1) / period_close - 1
    period_close["CASH"] = 1.0               # cell 12: constant price, so its SMA return is always 0
    fwd_ret["CASH"] = 0.0
    fwd_ret.loc[fwd_ret.index[-1], "CASH"] = float("nan")
    tickers = list(universe)
    sma_g = period_close[tickers].rolling(ma).mean()
    ranked = (sma_g / sma_g.shift(lookback) - 1).dropna()
    if len(weights) == 1:                    # cell 15: 100% in the leader
        leader = ranked.idxmax(axis=1)
        return pd.Series([fwd_ret.at[d, t] for d, t in leader.items()], index=leader.index).dropna()
    # cell 17: weights on the top len(weights) ranked tickers; a stable sort keeps ties in universe order
    order = np.argsort(-ranked.to_numpy(), axis=1, kind="stable")[:, :len(weights)]
    w = np.zeros(ranked.shape)
    np.put_along_axis(w, order, np.asarray(weights), axis=1)
    w = pd.DataFrame(w, index=ranked.index, columns=tickers)
    return (w * fwd_ret.loc[w.index, tickers]).sum(axis=1, skipna=False).dropna()


def _to_months(daily, ends):
    """Compound daily returns into holding months labelled by the month end that opened them."""
    opened = ends[np.searchsorted(ends, daily.index, side="left") - 1]
    return (1 + daily).groupby(opened).prod() - 1


def crosscheck(prices, returns, universe, grid_ids=None, tol=1e-10, weights=(0.5, 0.3, 0.2)):
    """Compare every strategy column of the pipeline's saved returns with the notebook implementation.

    Args:
        prices: the run's prices.csv.
        returns: the run's strategy_returns.csv (strategy columns plus SPY, QQQ, rf).
        universe: ranked tickers in tie-break order (with ``"CASH"``).
        grid_ids: the round-1 ids; the notebook's common periods are those where all of them have a
            pick. Default: every strategy column.
        tol: maximum absolute difference in any monthly return.
        weights: weight of each rank, best first (the run's `RankingConfig.weights`).

    Returns:
        {"checked": n, "max_abs_diff": float, "mismatched": [ids], "same_months": bool,
         "months": int}.
    """
    etfs = [t for t in universe if t != "CASH"]
    close = prices[etfs].dropna()
    now = close.index[-1] + pd.Timedelta(days=1)   # prices hold completed sessions up to the day before the run
    ids = [c for c in returns.columns if c not in ("SPY", "QQQ", "rf")]
    ref = {}
    for sid in ids:
        m = _ID.match(sid)
        ref[sid] = notebook_monthly_returns(close, universe, int(m.group(1)), int(m.group(2)), now, weights)
    common = pd.DataFrame({sid: ref[sid] for sid in (grid_ids or ids)}).dropna().index   # notebook: grid_rets.dropna()
    ends = _period_close(close, now).index
    worst, bad = 0.0, []
    for sid in ids:
        ours = _to_months(returns[sid].dropna(), ends)
        diff = float((ours - ref[sid].reindex(ours.index)).abs().max(skipna=False))   # a missing month fails
        worst = max(worst, diff)
        if not diff <= tol:
            bad.append(sid)
    months = _to_months(returns[ids[0]].dropna(), ends).index
    return {"checked": len(ids), "max_abs_diff": worst, "mismatched": bad,
            "same_months": bool(months.equals(common)), "months": len(months)}
