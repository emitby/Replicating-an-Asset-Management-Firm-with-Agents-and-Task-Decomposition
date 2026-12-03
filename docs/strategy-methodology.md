# Strategy methodology

The strategy is the "Winning Strategy" of the research notebook `download_prices_momentum.ipynb`. `strategy/ranking.py` ports it with identical semantics, and `evals/crosscheck_ranking.py` re-implements the notebook's cell independently and checks every monthly return of every strategy against the engine.

## The rule

At each **month end**, the last trading day of each completed calendar month:

1. **Universe:** SPY, QQQ, CASH, USO, GLD, TLT and IEF, in that order. CASH is a synthetic asset with a constant price of 1, so it always scores 0% and earns 0%.
2. **Signal:** each asset's simple moving average (SMA) of its last **MA** month-end closes.
3. **Score:** the SMA's % change over the last **LB** months: SMA(today) / SMA(LB months ago) − 1.
4. **Holding:** 100% in the highest-scoring asset, bought at the month-end close and held to the next month end. On an exact tie the first asset in the order above wins (pandas `idxmax`), so the order is part of the rule.

The strategy therefore holds CASH only when every ETF's moving average is falling. The last month end's pick is the **current signal**: it is reported, but not held, because its month has no return yet.

`strategy.ranking.rule_text` is the single wording of this rule. Every agent prompt and the PDF disclosure use it.

The engine produces **daily** returns from the monthly picks, so the daily analytics (volatility, drawdown, correlation, Sharpe) work unchanged. Compounded per month, they equal the notebook's monthly returns exactly: the largest difference across all 225 grid cells is 4e-14, floating-point rounding.

## Round 1 grid and round 2 proposals

| Parameter | Round 1 grid | Round 2 proposals (PM) |
|---|---|---|
| MA (SMA term, months) | 1–15 | 1–24 |
| LB (lookback, months) | 1–15 | 1–24 |
| Count | 225 | 5, all new |

The Portfolio Manager is told to propose settings **beyond the grid** (MA or LB of 16+) to test whether the strong region continues past the notebook's edge. A proposal must also have enough history to trade over the whole common window, or code rejects it.

**Twins.** Different settings can make identical picks every month. MA7-LB9 and MA9-LB7, for example, give the same return stream. Code detects twins by hashing each return stream (`ranking.stream_key`). The 225 settings produce 186 distinct streams in the example run. Twins count once when the top 5 is chosen, and a proposal that is a twin of a current member cannot replace anything.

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

## Robustness: the region versus the single best cell

Choosing the best of 225 settings on one history is a **goal seek**: the winning cell is partly the real effect and partly luck. Code gives the agents two checks that separate the two (`views.robustness`).

- **Neighbours.** For each top strategy, the cells within ±1 and ±2 steps of MA and LB: their mean and minimum total return, and the share that beat SPY and QQQ. If the effect is real, a cell's neighbours share it. If the cell is a lucky spike, its neighbours collapse.
- **Halves.** The window is split into two halves, and every cell is ranked separately in each. A real effect should rank well in both. A fitted one fades out of sample.

The Analytics Agent adds **attribution** (`analytics.attribution`): months held and compounded return per asset; behaviour in SPY's 10 worst months; the 3 worst months; and what was held through the max drawdown.

## The Portfolio Manager's rules (enforced in code)

- **Selection:** the top 5 **distinct** strategies by total return over the window, with twins counted once (`ranking.top_n_with_twins`). The PM's selection is accepted only if it matches.
- **Replacement:** a new strategy that beats the weakest of the current top 5 replaces it, repeated until none does (`ranking.apply_replacement`). Twins of current members are skipped.

## Data

- **Source:** adjusted daily closes from Yahoo Finance (yfinance, `auto_adjust=True`) from 2015-01-01, plus the 13-week T-bill yield (^IRX). CASH is added by the engine, never downloaded.
- **Rows kept:** only days on which all six ETFs traded, and only completed sessions.
- **Months:** a month counts only once it has ended. The last row must fall on or after the month's last business day.

## Limitations

- **In-sample selection:** the winners were chosen with hindsight from 230 strategies on one period. The neighbour and half-window checks reduce this risk but don't remove it.
- **No trading costs:** the leaders switch asset 9–29 times in about 9.4 years, so costs would be small but not zero.
- **Concentration:** the strategy holds a single asset each month, and USO (oil) is held in 30–36% of months. Every finalist's worst month came while it held USO.
- **Monthly decisions:** nothing is done inside a month, so a crash that starts mid-month is held to the month end.
- **Cash earns 0%:** a real cash position would earn the T-bill rate.
- **Blend:** the blend is rebalanced daily without costs.
