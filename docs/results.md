# Results

All results are **hypothetical, in-sample backtests** with no trading costs. They cover the common window **2017-07-03 to 2026-11-30** (the last completed month end). They come from the example run `20261205-131812-eval1`, whose deck is [example/presentation.pdf](example/presentation.pdf). The scorers `research_reproducible` and `notebook_crosscheck` reproduce every number from the saved prices; the second uses an independent copy of the notebook's code (`top_n_strategy.ipynb`, cell 17, "Use 3 Assets").

The strategy is described in [strategy-methodology.md](strategy-methodology.md). In one line: at each month end, rank SPY, QQQ, USO, GLD, TLT, IEF and cash by how fast their MA-month moving average rose over the last LB months, and hold the **top 3 at 50%, 30% and 20%** until the next month end.

Round 1 is deterministic, so every run sees the same 225 results and the same top 5. Round 2 depends on what the Portfolio Manager Agent proposes. In the example run every proposal went beyond the 15 × 15 grid, none beat the weakest finalist, and the final line-up was the round-1 top 5.

## Round 1: the 225-cell grid

| | |
|---|---|
| Settings tested | 225 (MA 1–15 × LB 1–15), giving 219 distinct return streams |
| Beat SPY (249.6%) | **152 of 225** (67.6%) |
| Beat QQQ (407.7%) | 2 of 225 (MA1-LB8 and MA8-LB1) |
| Grid median | 268.4% |
| Strongest region | MA 5–9 and LB 5–9. Median by MA term peaks at 309.2% (MA 7); by lookback at 310.6% (LB 8) |
| Weakest region | The slowest settings: MA14-LB15 returned 136.4% and MA15-LB14 138.5% |

## The top 5, twins counted once

| Strategy | Total return | vs SPY | Annual | Max DD | Vol. | Sharpe | Corr. SPY |
|---|---|---|---|---|---|---|---|
| MA1-LB8 | 442.2% | +192.6% | 19.7% | −29.9% | 17.1% | 0.99 | 0.38 |
| MA8-LB1 | 432.5% | +182.8% | 19.5% | −29.9% | 17.1% | 0.98 | 0.38 |
| MA9-LB1 | 379.6% | +130.0% | 18.2% | −30.1% | 16.8% | 0.93 | 0.37 |
| MA6-LB6 | 376.6% | +127.0% | 18.1% | −32.3% | 16.9% | 0.92 | 0.55 |
| MA2-LB8 | 376.0% | +126.3% | 18.1% | −29.9% | 17.0% | 0.91 | 0.50 |
| **SPY** buy & hold | 249.6% | — | 14.3% | −33.7% | 18.6% | 0.67 | 1.00 |
| **QQQ** buy & hold | 407.7% | +158.1% | 18.9% | −35.1% | 23.5% | 0.74 | 0.93 |

These are the notebook's figures: its cell 17 reports MA1-LB8 at 442.2%, MA8-LB1 at 432.5% and MA9-LB1 at 379.6% over the same 113 months.

## The notebook's table: return, volatility, drawdown and correlation

The PDFs carry the notebook's own per-series table, computed on **monthly** returns (113 holding months). Daily-return figures elsewhere differ slightly.

| Over the same months | Total return | Annualized volatility | Biggest drawdown | Correlation with SPY | Average weight in MA1-LB8 |
|---|---|---|---|---|---|
| MA1-LB8 | 442.2% | 14.6% | −25.5% | 0.41 | |
| SPY | 249.6% | 15.8% | −23.9% | 1.00 | 18% |
| QQQ | 407.7% | 19.7% | −32.6% | 0.91 | 28% |
| CASH | 0.0% | 0.0% | 0.0% | n/a | 3% |
| USO | 80.9% | 43.8% | −84.6% | 0.23 | 21% |
| GLD | 181.4% | 15.9% | −31.3% | 0.16 | 21% |
| TLT | −14.3% | 13.8% | −47.6% | 0.18 | 7% |
| IEF | 8.0% | 6.7% | −23.2% | 0.18 | 3% |

## Top 3 against the single-ETF version

The previous version of the project held only the leader (the notebook's "Winning Strategy", still available as `weights=(1.0,)`). Its best setting, MA7-LB9, returned 586.3% with a −42.2% max drawdown, 27.4% volatility and a Sharpe of 0.79. Spreading across the top 3 gives up return for a much smoother ride: MA1-LB8 returned 442.2% with a −29.9% drawdown, 17.1% volatility and a Sharpe of 0.99. Its drawdown is now **shallower than SPY's (−33.7%) and QQQ's (−35.1%)**, and its volatility is below SPY's.

## Does the clustering offset the luck of a goal-seeked parameter?

Picking the best of 225 settings on one history is a goal seek, so the top cell's 442.2% is an upper-biased estimate.

**1. The neighbours are strong.** Every finalist's neighbourhood beats SPY on average:

| Strategy | Cells within ±1 | Mean | Min | Beat SPY | Cells within ±2 | Mean | Min | Beat SPY | Rank, 1st half | Rank, 2nd half |
|---|---|---|---|---|---|---|---|---|---|---|
| MA1-LB8 | 5 | 317.0% | 242.3% | 80% | 14 | 291.9% | 209.0% | 64% | 1 | 2 |
| MA8-LB1 | 5 | 325.2% | 238.1% | 80% | 14 | 291.9% | 200.7% | 64% | 7 | 1 |
| MA9-LB1 | 5 | 350.9% | 231.9% | 80% | 14 | 297.9% | 231.9% | 71% | 64 | 3 |
| MA6-LB6 | 8 | 347.4% | 279.2% | 100% | 24 | 317.4% | 171.0% | 96% | 14 | 10 |
| MA2-LB8 | 8 | 318.4% | 242.3% | 75% | 19 | 297.4% | 209.0% | 74% | 9 | 14 |

**2. The neighbourhood mean is the better estimate.** The cells around MA1-LB8 average 292–317%, not 442%. Read that way, roughly 125–150 percentage points of the winner's return is luck of the exact cell. What remains still beats SPY. MA6-LB6 sits in the most even region: all 8 neighbours within one step beat SPY, and so did 96% of the 24 within two.

**3. The halves.** Unlike the single-ETF winner, MA1-LB8 ranked near the top in both halves (1, then 2). The grid as a whole did not: 81% of settings beat SPY in the first half (2017-07 to 2022-03) but only 35% in the second (2022-03 to 2026-11), when SPY returned 87.3% and the grid median 80.9%.

**What clustering cannot fix.** Neighbouring cells use the same history, so they're not independent tests. Clustering protects against cell-level luck, not period-level luck: if the 2021–2022 oil rally and the 2025 gold rally were one-offs, the whole region shrinks together.

## Why it beat SPY and QQQ

It is **cross-asset trend following** with three holdings. MA1-LB8's contributions (each month's weight × the asset's return, summed over the 113 months):

| Asset | Months held | Average weight | Months as the 50% holding | Return while held | Contribution |
|---|---|---|---|---|---|
| USO | 53 | 20.8% | 41 | 205.7% | 60.3 pts |
| QQQ | 90 | 27.9% | 31 | 273.0% | 51.4 pts |
| GLD | 68 | 20.9% | 26 | 137.6% | 37.1 pts |
| SPY | 81 | 17.5% | 2 | 112.5% | 21.1 pts |
| TLT | 22 | 6.5% | 9 | 20.1% | 7.8 pts |
| IEF | 13 | 3.3% | 2 | 12.0% | 2.6 pts |
| CASH | 12 | 3.1% | 2 | 0.0% | 0.0 pts |

| Year | MA1-LB8 | SPY | QQQ |
|---|---|---|---|
| 2017 (from July) | 10.9% | 11.5% | 13.6% |
| 2018 | −7.1% | −4.6% | −0.1% |
| 2019 | 14.4% | 31.2% | 39.0% |
| 2020 | 27.9% | 18.3% | 48.4% |
| 2021 | 43.3% | 28.7% | 27.4% |
| 2022 | 4.2% | −18.2% | −32.6% |
| 2023 | 16.3% | 26.2% | 54.9% |
| 2024 | 23.5% | 24.9% | 25.6% |
| 2025 | 33.4% | 17.7% | 20.8% |
| 2026 YTD | 25.8% | 8.3% | 7.5% |

- **It owned oil while oil trended.** USO was the 50% holding in 41 months and rose 205.7% over the months it was held; it was the largest holding all through 2021 and 2022.
- **It got out of stocks when they stopped trending.** In 2022 it gained 4.2% while QQQ fell 32.6% and SPY 18.2%.
- **It caught other rallies.** Gold in 2025, and Treasuries in the Covid crash: in 2020-03 it held TLT/GLD/QQQ and gained 1.7% while SPY fell 12.5%.

The record is still **lumpy**: it lost to SPY in 2018, 2019, 2023 and 2024.

## Is it better at minimizing drawdowns?

**Yes, modestly, in this sample.** Every finalist's max drawdown (−29.9% to −32.3%) was shallower than SPY's (−33.7%) and QQQ's (−35.1%). In SPY's 10 worst months (SPY averaged −8.0%), MA1-LB8 averaged −2.4% and was positive in 3 of them.

Its losses still come from what it holds, mostly oil. The max drawdown (2018-10-03 to 2018-12-24) was spent in USO/QQQ/SPY and then QQQ/SPY/IEF, and the three worst months (−11.3% in 2026-11, −11.2% in 2026-06, −10.8% in 2018-11) all had USO as the 50% holding. As a sleeve, an 80% SPY + 20% MA1-LB8 blend returned 15.7% a year against 14.3% for SPY alone, with volatility of 16.5% vs 18.6% and a max drawdown of −29.2% vs −33.7%.

## Round 2: the PM's proposals

| Proposal | Total return | Result |
|---|---|---|
| MA2-LB16 | 278.6% | Best proposal; below the bar |
| MA16-LB2 | 270.4% | Below the bar |
| MA16-LB1 | 227.3% | Below SPY |
| MA1-LB16 | 226.0% | Below SPY |
| MA6-LB18 | 215.0% | Below SPY |

The bar was MA2-LB8's 376.0%, so no replacement happened. As in the single-ETF version, signals much slower than the grid's did worse.

## Out of sample: an 80/20 split with realistic execution

Everything above is in-sample. `run.ps1 oos runs/<id>` (`strategy/oos.py`, `strategy/oos_pdf.py`) asks what an investor would have got without that hindsight. The results are in [Out of Sample Testing.pdf](<example/Out of Sample Testing.pdf>).

- **Split:** train 2017-07-05 to 2024-06-28 (80% of the trading days), test 2024-07-01 to 2026-11-30 (607 days, 29 months).
- **Selection on train data only:** all 225 settings, with the PM's rule (best total return, twins once).
- **Realistic execution:**
  - trade at the close one trading day after the month-end signal;
  - reset to 50/30/20 every month, paying 10 bps on the value traded in ETFs (turnover; cash moves are free);
  - cash earns the T-bill rate;
  - no taxes.

| Test period (out of sample) | Total return | Annual | Max DD | Sharpe |
|---|---|---|---|---|
| MA1-LB8, the best train setting | 74.7% | 26.1% | −18.8% | 1.10 |
| Train top 5 held in equal sleeves (the firm's process) | 63.0% | 22.5% | −18.8% | 0.98 |
| MA6-LB6, the train region pick | 55.9% | 20.3% | −19.4% | 0.88 |
| SPY buy & hold | 38.2% | 14.4% | −18.8% | 0.64 |
| QQQ buy & hold | 39.0% | 14.6% | −22.8% | 0.53 |

- **The train winner is also the full-sample winner.** MA1-LB8 was the best setting on train data alone, so here the out-of-sample answer and the look-ahead reference are the same strategy. Out of sample it ranked 3 of 225.
- **Train rank partly predicted test rank** (rank correlation 0.35, against 0.05 for the single-ETF version). 94% of all 225 settings beat SPY in the test period, and the median setting returned 50.8%.
- **Drawdowns matched SPY's** out of sample (−18.8%) and were shallower than QQQ's.
- **Realism took 6.6 points** off MA1-LB8's test return: the one-day lag −5.3 points and costs −1.3 points (about 310% turnover a year from the monthly resets). Cash yield added nothing, because the winner held no cash in the test period.

## Run cost

The example run took **282 s, $1.28 and 413,349 tokens**. By agent:

| Agent | Cost |
|---|---|
| Presentation | $0.46 |
| Portfolio Manager | $0.30 |
| Research | $0.24 |
| Analytics | $0.16 |
| Team | $0.08 |
| Data | $0.03 |

The cost per tool is in [tools-and-tokens.md](tools-and-tokens.md).
