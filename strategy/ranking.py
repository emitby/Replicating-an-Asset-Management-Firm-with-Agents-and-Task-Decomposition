"""Monthly top-3 rotation on a moving-average trend (the notebook's "Use 3 Assets" strategy).

Ported from `top_n_strategy.ipynb` (cells 7, 10, 12, 15 and 17), with the same semantics:

- **Monthly prices.** Daily adjusted closes are sampled at each month end (the last
  trading day of each calendar month). A month that is not over yet is excluded.
- **Signal.** For each asset, the simple moving average (SMA) of its last MA_TERM
  month-end closes, the current one included.
- **Ranking.** Each asset's score is its SMA now divided by its SMA LOOKBACK months
  earlier, minus 1. Assets are ranked by score, highest first; on an exact tie the
  asset earlier in the universe order ranks higher (a stable sort, as in the notebook).
- **Weights.** The top 3 assets get 50%, 30% and 20% (`RankingConfig.weights`).
  ``weights=(1.0,)`` holds only the leader, the notebook's single-ETF "Winning Strategy".
- **CASH.** A constant price of 1, so its SMA never moves and its score is always 0%.
  The strategy therefore holds cash exactly when every ETF's SMA has fallen over the
  lookback. Cash earns 0% (interest is ignored, as in the notebook).
- **Holding.** The three positions are bought at the month-end close at their target
  weights and held (as shares, so the weights drift with prices) to the next month-end
  close, where they are reset. The month's return is exactly sum(weight x return), the
  notebook's figure. The engine emits that holding as *daily* returns, so the rest of the pipeline
  (daily risk metrics, drawdowns, correlations) works unchanged; compounded over the
  month they equal the notebook's month-end-to-month-end return exactly. The pick made
  at the latest month end has no completed month yet, so it is reported as the current
  signal but earns nothing in the backtest (the notebook's blank last forward return).
- **Common scoring window.** Longer settings need more months before their first pick
  (the (15, 15) cell needs 29). Every strategy is scored over the same dates: from the
  day after the latest first pick in round 1 to the last completed month end. A round-2
  strategy that could not trade on all those dates is rejected.

Two different settings can make the same ranking every month (for example MA 7 / LB 9 and
MA 9 / LB 7). Their return streams are then identical, so `stream_key` identifies them
and the top-N selection keeps one of each ("twins").

There are no trading costs (as in the notebook); the PDF discloses this.
"""

import hashlib
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from strategy.config import CASH, TRADING_DAYS, RankingConfig

# Columns of the scores table (`score`), in display order.
SCORE_COLS = ["total_return", "excess_vs_spy", "cagr", "max_drawdown", "volatility", "sharpe", "corr_spy"]
_ID_RE = re.compile(r"^MA(\d+)-LB(\d+)$")


class RankingError(ValueError):
    """A strategy specification or dataset that the engine cannot run."""


@dataclass(frozen=True)
class StrategySpec:
    """One strategy: an SMA term and a lookback, both in months.

    Attributes:
        ma: SMA term in months (1 = the month-end close itself).
        lookback: months over which the SMA's % change is ranked.
    """
    ma: int
    lookback: int

    @property
    def id(self):
        """Short stable identifier, e.g. ``MA7-LB9``."""
        return f"MA{self.ma}-LB{self.lookback}"

    @property
    def label(self):
        """Human-readable name used in tables, e.g. ``7m SMA | 9m lookback``."""
        return f"{self.ma}m SMA | {self.lookback}m lookback"

    def to_dict(self):
        """JSON form, including the derived id and label."""
        return {"id": self.id, "label": self.label, "ma": self.ma, "lookback": self.lookback}

    @classmethod
    def from_id(cls, sid):
        """Parse an id produced by `id`.

        Raises:
            RankingError: if the id is malformed.
        """
        m = _ID_RE.match(str(sid))
        if not m:
            raise RankingError(f"Malformed strategy id {sid!r}; expected e.g. 'MA7-LB9'.")
        return cls(int(m.group(1)), int(m.group(2)))


def rule_text(cfg: RankingConfig):
    """The single authoritative plain-language description of the strategy rule.

    Used by every agent prompt and by the PDF's methodology disclosure, so a rule change
    can't leave a stale description anywhere.
    """
    etfs = ", ".join(cfg.etfs)
    n = len(cfg.weights)
    if n == 1:
        hold = "holds 100% in the single top-scored asset until the next month end"
        cash = "the strategy holds cash (earning 0%) only when every ETF's moving average has fallen"
    else:
        split = "/".join(f"{w * 100:g}" for w in cfg.weights)
        hold = (f"holds the {n} top-scored assets at {split}% (best first), bought at the month-end close and "
                "reset to those weights at the next month end")
        cash = ("CASH (earning 0%) is one of the held assets whenever it ranks in the top "
                f"{n}, that is, when fewer than {n} ETFs have a rising moving average")
    return (f"At each month end, each of {len(cfg.etfs)} ETFs ({etfs}) and CASH is scored by the % change of its "
            f"MA_TERM-month simple moving average of month-end closes over the last LOOKBACK months. The strategy "
            f"{hold}. CASH has a constant price, so its score is always 0%: {cash}. No trading costs are modeled.")


def grid(cfg: RankingConfig):
    """All round-1 strategies, in table order (MA term, then lookback).

    Args:
        cfg: the ranking configuration.

    Returns:
        A list of `StrategySpec`, `cfg.grid_size` long.
    """
    return [StrategySpec(m, lb) for m in cfg.ma_terms for lb in cfg.lookbacks]


def id_order(sid):
    """Sort key for ids: numeric (MA, lookback) for strategy ids, so MA2 sorts before MA10."""
    m = _ID_RE.match(str(sid))
    return (0, int(m.group(1)), int(m.group(2)), "") if m else (1, 0, 0, str(sid))


def month_ends(px):
    """Last trading day of each completed calendar month.

    The final month in the data counts only if its last row is the month's last business
    day; otherwise that month isn't over yet (the notebook's "no partial closes" rule).

    Args:
        px: daily prices indexed by date.

    Returns:
        A DatetimeIndex of month-end trading days.
    """
    ends = px.groupby(px.index.to_period("M")).tail(1).index
    last = ends[-1]
    if last < last + pd.offsets.BMonthEnd(0):   # the final month stops before its last business day
        ends = ends[:-1]
    return ends


def monthly_prices(px, universe):
    """Month-end closes of the universe, with CASH as a constant price of 1.

    Args:
        px: daily adjusted closes containing every ETF of `universe`.
        universe: ranked assets in tie-break order (may include ``CASH``).

    Returns:
        A DataFrame indexed by month end, columns in `universe` order.
    """
    monthly = px.loc[month_ends(px), [t for t in universe if t != CASH]].copy()
    monthly[CASH] = 1.0
    return monthly[list(universe)]


def ranked(monthly, spec, n):
    """The top-`n` assets at each month end that has a full SMA and lookback history, best first.

    The sort is stable, so tied assets keep the universe order: the same tie-break as the notebook
    (``idxmax`` for the leader, ``np.argsort(kind="stable")`` for the top 3).

    Args:
        monthly: output of `monthly_prices`.
        spec: the strategy.
        n: how many ranks to return.

    Returns:
        A DataFrame indexed by month end; column k holds the (k+1)-th ranked ticker.
    """
    sma = monthly.rolling(spec.ma).mean()
    scores = (sma / sma.shift(spec.lookback) - 1).dropna()
    order = np.argsort(-scores.to_numpy(), axis=1, kind="stable")[:, :n]
    return pd.DataFrame(scores.columns.to_numpy()[order], index=scores.index)


def leaders(monthly, spec):
    """The top-scored asset at each month end (the notebook's TOP_ETF column): rank 1 of `ranked`."""
    return ranked(monthly, spec, 1)[0]


def allocation(picks, weights, universe):
    """Target weights at each month end: weights[k] on the (k+1)-th ranked asset, 0 elsewhere.

    Args:
        picks: ranked tickers per month end (`ranked`, or the picks returned by `run_strategy`).
        weights: weight of each rank, best first (e.g. 0.5, 0.3, 0.2).
        universe: the columns of the result, in universe order.

    Returns:
        A DataFrame (month end x asset); each row sums to sum(weights).
    """
    cols = list(universe)
    w = np.zeros((len(picks), len(cols)))
    for k, wt in enumerate(weights):
        w[np.arange(len(picks)), [cols.index(t) for t in picks[k]]] += wt
    return pd.DataFrame(w, index=picks.index, columns=cols)


def drift_returns(asset_rets, targets, end):
    """Daily returns of a portfolio reset to target weights at given closes and left to drift in between.

    At each trade close the portfolio is set to that row's weights; until the next trade it holds the
    resulting number of shares, so each position grows with its own asset. Over one holding period the
    return is therefore exactly sum(weight x asset return), the notebook's monthly figure; the daily
    returns in between are those of the drifting sleeves.

    Args:
        asset_rets: daily simple returns (close to close) of every asset in `targets`' columns, indexed
            by trading day; CASH included as a column.
        targets: target weights, indexed by trade date (a trading day in `asset_rets`); one row per trade.
        end: the last day to return (trades on or after it are never held).

    Returns:
        (returns, drifted): daily portfolio returns from the day after the first trade through `end`, and
        the weights each trade replaced (the previous portfolio drifted to that close; zeros for the first
        trade), which give the turnover of each rebalance.
    """
    days = asset_rets.index
    R = asset_rets[targets.columns].to_numpy()
    W = targets.to_numpy()
    pos = days.get_indexer(targets.index)
    stop = days.get_loc(end)
    out = np.full(len(days), np.nan)
    drifted = np.zeros_like(W)
    for k, a in enumerate(pos):
        if a >= stop:
            break
        b = min(pos[k + 1] if k + 1 < len(pos) else stop, stop)
        growth = np.cumprod(1 + R[a + 1:b + 1], axis=0)       # each asset's growth since the trade close
        value = growth @ W[k]                                  # portfolio value, 1 at the trade close
        out[a + 1:b + 1] = value / np.concatenate([[1.0], value[:-1]]) - 1
        if k + 1 < len(pos):
            drifted[k + 1] = W[k] * growth[-1] / value[-1]
    first = pos[0] + 1
    return (pd.Series(out[first:stop + 1], index=days[first:stop + 1]),
            pd.DataFrame(drifted, index=targets.index, columns=targets.columns))


def run_strategy(px, spec, universe=None, weights=None):
    """Run one strategy over the full price history.

    Args:
        px: daily adjusted closes containing every ETF of the universe (no missing values).
        spec: the strategy to run.
        universe: ranked assets in tie-break order (default: `RankingConfig().universe`).
        weights: weight of each rank, best first (default: `RankingConfig().weights`, 50/30/20 on the
            top 3). ``(1.0,)`` holds only the leader, the notebook's "Winning Strategy".

    Returns:
        (daily returns, picks): picks is a DataFrame with one row per month end that has a
        ranking; column k is the (k+1)-th ranked asset (the last row is the current signal, not yet held).

    Raises:
        RankingError: a non-positive MA term or lookback, more ranks than assets, or not enough
            history for one held month.
    """
    universe = RankingConfig().universe if universe is None else tuple(universe)
    weights = tuple(RankingConfig().weights if weights is None else weights)
    if spec.ma < 1 or spec.lookback < 1:
        raise RankingError("The MA term and the lookback must be at least 1 month.")
    if len(weights) > len(universe):
        raise RankingError(f"Can't hold the top {len(weights)} of {len(universe)} assets.")
    picks = ranked(monthly_prices(px, universe), spec, len(weights))
    if len(picks) < 2:
        raise RankingError(f"{spec.id}: not enough history for the MA term and lookback.")
    rets = px[[t for t in universe if t != CASH]].pct_change()
    rets[CASH] = 0.0                                            # cash earns nothing, as in the notebook
    daily, _ = drift_returns(rets, allocation(picks, weights, universe), picks.index[-1])
    return daily, picks


def common_start(returns):
    """First date on which every strategy in `returns` (a dict id -> daily returns) has a return."""
    return max(r.index[0] for r in returns.values())


def stream_key(rets):
    """A fingerprint of a return stream: equal keys mean the two strategies made the same picks.

    Args:
        rets: daily returns over the scored window.

    Returns:
        A short hex digest of the returns rounded to 12 decimals (float noise is ignored).
    """
    return hashlib.sha256(rets.round(12).to_numpy().tobytes()).hexdigest()[:16]


def score(returns, prices, start, rf):
    """Risk and return of each strategy and benchmark over the common window.

    Args:
        returns: dict id -> daily returns. All strategies end at the same last month end.
        prices: daily prices (benchmarks SPY and QQQ are taken from here).
        start: first scored date (from `common_start` of round 1).
        rf: daily risk-free rate (``^IRX / 100 / 252``), aligned to the price index.

    Returns:
        A DataFrame indexed by id with total_return, excess_vs_spy (total-return
        difference vs SPY buy & hold), cagr, max_drawdown, volatility, sharpe and corr_spy
        (correlation of daily returns with SPY's).

    Raises:
        RankingError: if a strategy has no return on some scored date.
    """
    frame = pd.DataFrame(returns).loc[start:]
    missing = [c for c in frame.columns if frame[c].isna().any()]
    if missing:
        raise RankingError(f"Not scored on the common window (insufficient history): {missing}.")
    bench = prices[["SPY", "QQQ"]].pct_change().loc[frame.index]
    frame = frame.join(bench)
    out = pd.DataFrame({
        "total_return": (1 + frame).prod() - 1,
        "cagr": (1 + frame).prod() ** (TRADING_DAYS / len(frame)) - 1,
        "max_drawdown": ((1 + frame).cumprod() / (1 + frame).cumprod().cummax() - 1).min(),
        "volatility": frame.std() * TRADING_DAYS ** 0.5,
    })
    excess = frame.sub(rf.reindex(frame.index).fillna(0.0), axis=0)
    out["sharpe"] = excess.mean() * TRADING_DAYS / out["volatility"]
    out["excess_vs_spy"] = out["total_return"] - out.at["SPY", "total_return"]
    out["corr_spy"] = frame.corrwith(frame["SPY"])   # daily-return correlation with SPY over the same dates
    return out[SCORE_COLS]


def daily_rf(prices):
    """Daily risk-free rate from the 13-week T-bill yield (% annualized): ``^IRX / 100 / 252``."""
    return prices["^IRX"] / 100 / TRADING_DAYS


def _ranked_ids(scores, ids=None):
    """Strategy ids best total return first; ties broken by (MA, lookback) for determinism."""
    rows = scores.drop(index=["SPY", "QQQ"], errors="ignore")
    if ids is not None:
        rows = rows.loc[list(ids)]
    return sorted(rows.index, key=lambda i: (-rows.at[i, "total_return"], id_order(i)))


def top_n(scores, n, ids=None, keys=None):
    """The n best *distinct* strategies by total return.

    Args:
        scores: output of `score`; benchmark rows are ignored.
        n: how many to keep.
        ids: restrict to these strategy ids (default: every non-benchmark row).
        keys: optional id -> `stream_key`. A strategy whose key matches an already-kept one makes the
            same picks (a twin), so it is skipped (user decision: the top 5 are distinct strategies).

    Returns:
        A list of ids, best first.
    """
    return top_n_with_twins(scores, n, ids, keys)[0]


def top_n_with_twins(scores, n, ids=None, keys=None):
    """Like `top_n`, also returning the twins skipped for each kept strategy.

    Returns:
        (ids, twins): ids best first; twins maps each kept id to the ids with the same stream
        that ranked among the candidates (only those met before the n-th pick).
    """
    kept, twins, seen = [], {}, {}
    for sid in _ranked_ids(scores, ids):
        key = keys.get(sid) if keys else None
        if key is not None and key in seen:
            twins[seen[key]].append(sid)
            continue
        if len(kept) == n:
            break
        kept.append(sid)
        twins[sid] = []
        if key is not None:
            seen[key] = sid
    return kept, twins


def citable_ids(scores, round1_ids, keys, pm, facts, n_top=20, n_bottom=5):
    """The strategies whose metrics agents are shown, and so may cite.

    Agents never see the full 225-row grid: they see the best `n_top` and worst `n_bottom` distinct
    round-1 strategies, the top 5, the proposals, the final line-up, and any strategy they asked
    about with ``strategy_detail`` (recorded in ``facts["asset_weight"]``). Restricting the numeric
    guardrail to these keeps it tight: indexing every grid cell's figures made about a quarter of
    invented one-decimal percentages match some real value by coincidence (measured 24.8% vs 6.8%).

    Args:
        scores: output of `score`.
        round1_ids: the round-1 grid ids present in `scores`.
        keys: id -> `stream_key`, so twins count once in the top/bottom lists.
        pm: the Portfolio Manager's decisions so far (top5, proposals, final).
        facts: computed facts shown to agents (``asset_weight`` keys are strategies shown in detail).
        n_top, n_bottom: how many distinct round-1 strategies agents are shown from each end.

    Returns:
        A set of ids, including SPY and QQQ.
    """
    distinct = top_n(scores, len(round1_ids), round1_ids, keys) if round1_ids else []
    ids = set(distinct[:n_top]) | set(distinct[-n_bottom:]) | {"SPY", "QQQ"}
    ids |= {p["id"] for p in pm.get("top5", [])} | {p["id"] for p in pm.get("proposals", [])}
    ids |= set((pm.get("final") or {}).get("final", []))
    ids |= set(facts.get("asset_weight", {}))
    return ids


def apply_replacement(scores, top_ids, new_ids, keys=None):
    """Round-2 rule (user decision): a new strategy that beats the weakest of the current top
    strategies on total return replaces it. Repeated until no new strategy beats the weakest,
    so the result is the best len(top_ids) distinct strategies of the union.

    Args:
        scores: output of `score` covering every id in both lists.
        top_ids: the round-1 top strategies.
        new_ids: the round-2 strategies.
        keys: optional id -> `stream_key`; a new strategy that is a twin of a current member is skipped.

    Returns:
        dict with ``final`` (ids, best first) and ``replacements`` (a list of
        {"added", "removed", "added_total_return", "removed_total_return"} in the order applied).
    """
    current = list(top_ids)
    replacements = []
    order = lambda i: (scores.at[i, "total_return"], [-x for x in id_order(i)[1:3]])
    for new in sorted(new_ids, key=lambda i: (-scores.at[i, "total_return"], id_order(i))):
        if keys and keys.get(new) in {keys.get(c) for c in current}:
            continue
        weakest = min(current, key=order)
        if scores.at[new, "total_return"] > scores.at[weakest, "total_return"]:
            current[current.index(weakest)] = new
            replacements.append({"added": new, "removed": weakest,
                                 "added_total_return": float(scores.at[new, "total_return"]),
                                 "removed_total_return": float(scores.at[weakest, "total_return"])})
    final = sorted(current, key=lambda i: (-scores.at[i, "total_return"], id_order(i)))
    return {"final": final, "replacements": replacements}


def validate_proposal(spec, cfg, existing_ids):
    """Check a round-2 parameter set before it is run.

    Args:
        spec: the proposed strategy.
        cfg: ranking configuration (bounds on the MA term and lookback).
        existing_ids: ids already run (round 1 and earlier proposals).

    Raises:
        RankingError: MA term or lookback out of bounds, or a duplicate.
    """
    lo, hi = cfg.ma_range
    if not lo <= spec.ma <= hi:
        raise RankingError(f"The MA term must be {lo}-{hi} months.")
    lo, hi = cfg.lookback_range
    if not lo <= spec.lookback <= hi:
        raise RankingError(f"The lookback must be {lo}-{hi} months.")
    if spec.id in existing_ids:
        raise RankingError(f"{spec.id} was already run; propose a new parameter set (round 1 covered MA "
                           f"{min(cfg.ma_terms)}-{max(cfg.ma_terms)} x lookback "
                           f"{min(cfg.lookbacks)}-{max(cfg.lookbacks)}).")
