# Strategy methodology

The strategy is the "Use 3 Assets" strategy of the research notebook `top_n_strategy.ipynb` (cell 17). `strategy/ranking.py` ports it with identical semantics, and `evals/crosscheck_ranking.py` re-implements the notebook's cell independently and checks every monthly return of every strategy against the engine. The notebook's earlier single-ETF "Winning Strategy" (cell 15) is still available as `weights=(1.0,)`.

## The rule

At each **month end**, the last trading day of each completed calendar month:

1. **Universe:** SPY, QQQ, CASH, USO, GLD, TLT and IEF, in that order. CASH is a synthetic asset with a constant price of 1, so it always scores 0% and earns 0%.
2. **Signal:** each asset's simple moving average (SMA) of its last **MA** month-end closes.
3. **Score:** the SMA's % change over the last **LB** months: SMA(today) / SMA(LB months ago) − 1.
4. **Holding:** the three highest-scoring assets at **50%, 30% and 20%** (best first; `RankingConfig.weights`), bought at the month-end close and held to the next month end, when the weights are reset. On an exact tie the asset earlier in the order above ranks higher (a stable sort, as in the notebook), so the order is part of the rule.

Positions are held as shares, so within a month the weights drift with prices; over the month the return is exactly 50% × r₁ + 30% × r₂ + 20% × r₃, the notebook's figure. CASH is one of the three only when fewer than three ETFs have a rising moving average. The last month end's ranking is the **current signal**: it is reported, but not held, because its month has no return yet.

`strategy.ranking.rule_text` is the single wording of this rule. Every agent prompt and the PDF disclosure use it.

The engine produces **daily** returns from the monthly picks, so the daily analytics (volatility, drawdown, correlation, Sharpe) work unchanged. Compounded per month, they equal the notebook's monthly returns exactly: the largest difference across all 230 strategies is 2e-15, floating-point rounding.

## Round 1 grid and round 2 proposals

| Parameter | Round 1 grid | Round 2 proposals (PM) |
|---|---|---|
| MA (SMA term, months) | 1–15 | 1–24 |
| LB (lookback, months) | 1–15 | 1–24 |
| Count | 225 | 5, all new |

The Portfolio Manager is told to propose settings **beyond the grid** (MA or LB of 16+) to test whether the strong region continues past the notebook's edge. A proposal must also have enough history to trade over the whole common window, or code rejects it.

**Twins.** Different settings can make identical rankings every month and so give the same return stream. Code detects twins by hashing each return stream (`ranking.stream_key`). With three holdings twins are rarer: the 225 settings produce 219 distinct streams in the example run. Twins count once when the top 5 is chosen, and a proposal that is a twin of a current member cannot replace anything.

## Comparable scoring

Longer settings need more history before their first pick. The slowest grid cell (MA 15, LB 15) needs 29 month ends. All strategies are scored over the **same window**: from the first trading day after the latest first pick in round 1 to the last completed month end (2017-07-03 to 2026-11-30 in the example run). So every strategy is scored on identical dates, against SPY and QQQ buy & hold over the same dates.

## Metrics

| Metric | Definition |
|---|---|
| Total return | Compounded over the window |
| vs SPY | Total return minus SPY's |
| Annual return (CAGR) | (1 + total)^(252/days) − 1 |
| Volatility | Daily standard deviation × √252 |
| Max drawdown | Largest peak-to-trough fall of the daily equity curve |
| Sharpe | Mean daily excess return over the T-bill rate (^IRX) × 252 / volatility |
| Correlation | Of daily returns over the window |
| 80/20 blend | 80% SPY + 20% strategy, rebalanced daily to fixed weights |

The allocation pages also show the notebook's own table, computed on **monthly** returns (`analytics.monthly_stats`): total return; annualized volatility = standard deviation of monthly returns × √12; biggest drawdown = the lowest month-end value against its running high, floored at the start; and correlation of monthly returns with SPY (undefined for CASH).

## Robustness: the region versus the single best cell

Choosing the best of 225 settings on one history is a **goal seek**: the winning cell is partly the real effect and partly luck. Code gives the agents two checks that separate the two (`views.robustness`).

- **Neighbours.** For each top strategy, the cells within ±1 and ±2 steps of MA and LB: their mean and minimum total return, and the share that beat SPY and QQQ. If the effect is real, a cell's neighbours share it. If the cell is a lucky spike, its neighbours collapse.
- **Halves.** The window is split into two halves, and every cell is ranked separately in each. A real effect should rank well in both. A fitted one fades out of sample.

The Analytics Agent adds **attribution** (`analytics.attribution`): per asset, the months held, average weight, months as the 50% holding, its return while held and its contribution (weight × return, summed over months); behaviour in SPY's 10 worst months; the 3 worst months; and what was held through the max drawdown.

## The Portfolio Manager's rules (enforced in code)

- **Selection:** the top 5 **distinct** strategies by total return over the window, with twins counted once (`ranking.top_n_with_twins`). The PM's selection is accepted only if it matches.
- **Replacement:** a new strategy that beats the weakest of the current top 5 replaces it, repeated until none does (`ranking.apply_replacement`). Twins of current members are skipped.

## Data

- **Source:** adjusted daily closes from Yahoo Finance (yfinance, `auto_adjust=True`) from 2015-01-01, plus the 13-week T-bill yield (^IRX). CASH is added by the engine, never downloaded.
- **Rows kept:** only days on which all six ETFs traded, and only completed sessions.
- **Months:** a month counts only once it has ended. The last row must fall on or after the month's last business day.

## Limitations

- **In-sample selection:** the winners were chosen with hindsight from 230 strategies on one period. The neighbour and half-window checks reduce this risk but don't remove it.
- **No trading costs:** the weights are reset every month, so there is turnover even when the holdings don't change. The out-of-sample test charges 10 bps on it; for MA1-LB8 that is about 310% turnover a year and 1.3 points over the 29-month test.
- **Concentration:** only three holdings, with half the capital in the top-ranked one. USO (oil) was held in 47% of MA1-LB8's months and was the 50% holding in all three of its worst months.
- **Monthly decisions:** nothing is done inside a month, so a crash that starts mid-month is held to the month end.
- **Cash earns 0%:** a real cash position would earn the T-bill rate (CASH averages a 3% weight).
- **Blend:** the blend is rebalanced daily without costs.
