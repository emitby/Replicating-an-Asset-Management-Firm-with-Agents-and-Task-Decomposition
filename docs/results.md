# Results

All results are **hypothetical, in-sample backtests** with no trading costs. They cover the common window **2017-07-03 to 2026-11-30** (the last completed month end). They come from the example run `20261203-091227`, whose deck is [example/presentation.pdf](example/presentation.pdf). The scorers `research_reproducible` and `notebook_crosscheck` reproduce every number from the saved prices; the second uses an independent copy of the notebook's code.

The strategy is described in [strategy-methodology.md](strategy-methodology.md). In one line: each month, hold whichever of SPY, QQQ, USO, GLD, TLT, IEF or cash has the fastest-rising MA-month moving average over the last LB months.

Round 1 is deterministic, so every run sees the same 225 results and the same top 5. Round 2 depends on what the Portfolio Manager Agent proposes. In all four live runs (the example and three eval trials), every proposal went beyond the 15 × 15 grid, none beat the weakest finalist, and the final line-up was the round-1 top 5.

## Round 1: the 225-cell grid

| | |
|---|---|
| Settings tested | 225 (MA 1–15 × LB 1–15), giving 186 distinct return streams |
| Beat SPY (249.6%) | **166 of 225** (73.8%) |
| Beat QQQ (407.7%) | 71 of 225 (31.6%) |
| Grid median | 337.5% |
| Strongest region | MA 7–10 and LB 6–10. Median by MA term peaks at 451.1% (MA 9); by lookback at 435.0% (LB 10) |
| Weakest region | Fast settings: MA1-LB5 returned 56.4% and MA5-LB1 77.5%, each with a −50.2% drawdown |

## The top 5, twins counted once

| Strategy | Total return | vs SPY | Annual | Max DD | Vol. | Sharpe | Corr. SPY | Switches |
|---|---|---|---|---|---|---|---|---|
| MA7-LB9 (twin: MA9-LB7) | 586.3% | +336.7% | 22.8% | −42.2% | 27.4% | 0.79 | 0.15 | 11 |
| MA1-LB8 (twin: MA8-LB1) | 563.4% | +313.8% | 22.3% | −43.3% | 28.6% | 0.76 | 0.12 | 29 |
| MA8-LB8 | 555.5% | +305.9% | 22.2% | −42.2% | 27.5% | 0.77 | 0.16 | 11 |
| MA9-LB13 | 548.9% | +299.3% | 22.0% | −42.2% | 26.3% | 0.79 | 0.21 | 9 |
| MA6-LB6 | 548.1% | +298.5% | 22.0% | −43.3% | 28.0% | 0.76 | 0.34 | 15 |
| **SPY** buy & hold | 249.6% | — | 14.3% | −33.7% | 18.6% | 0.67 | 1.00 | |
| **QQQ** buy & hold | 407.7% | +158.1% | 18.9% | −35.1% | 23.5% | 0.74 | 0.93 | |

## Does the clustering offset the luck of a goal-seeked parameter?

Picking the best of 225 settings on one history is a goal seek, so the top cell's 586.3% is an upper-biased estimate. The question is how much of it is real. Three pieces of evidence point to a real but smaller effect.

**1. The winners sit in a region, not on spikes.** Four of the five finalists (MA7-LB9, MA8-LB8, MA6-LB6, MA9-LB13) sit inside or next to the same MA 6–10 × LB 6–13 area. Their neighbours share the result:

| Strategy | Cells within ±1 | Mean | Min | Beat SPY | Cells within ±2 | Mean | Min | Beat SPY | Rank, 1st half | Rank, 2nd half |
|---|---|---|---|---|---|---|---|---|---|---|
| MA7-LB9 | 8 | 468.1% | 362.1% | 100% | 24 | 446.9% | 317.9% | 100% | 3 | 56 |
| MA8-LB8 | 8 | 497.8% | 402.2% | 100% | 24 | 463.5% | 362.1% | 100% | 10 | 56 |
| MA9-LB13 | 8 | 379.7% | 246.5% | 88% | 24 | 371.6% | 173.4% | 88% | 23 | 14 |
| MA6-LB6 | 8 | 408.8% | 276.6% | 100% | 24 | 373.5% | 146.0% | 88% | 22 | 22 |
| MA1-LB8 | 5 | 345.8% | 200.2% | 80% | 14 | 340.1% | 110.7% | 79% | 24 | 6 |

Every one of the 24 settings within two steps of MA7-LB9 beat SPY. The *worst* of them returned 317.9%. A lucky spike would sit among ordinary neighbours; this one sits on a plateau.

**2. The neighbourhood mean is the better estimate.** If the plateau is the effect and the peak adds noise, the expected result of "a setting around MA 7–9 and LB 8–9" is near the neighbourhood mean of **447–464%**, not the peak's 586%. Read that way, about 120–140 percentage points of the winner's return is luck of the exact cell. What remains still beats SPY (249.6%) and QQQ (407.7%). This is the sense in which the clustering *offsets* the goal seek: you don't need the exact winning cell to be right, only the region.

**3. The halves show regression to the mean, but not collapse.** MA7-LB9 ranked 3 of 225 in the first half and 56 in the second. Its second half still returned 117.7%, against 87.3% for SPY. The grid median beat SPY in both halves (124.3% vs 86.7%, then 99.6% vs 87.3%). The cells with the most even halves are MA6-LB6 (22, then 22) and MA9-LB13 (23, then 14).

**The contrast case is MA1-LB8.** It sits on the grid's edge, its neighbours drop as low as 110.7%, and it switches 29 times. It's closer to an isolated peak. Its strong second half (rank 6) shows it isn't pure noise. But on the neighbourhood test it is the least trustworthy of the five.

**Round 2 found the region's edge.** All five proposals went past 15 months, and all did worse: the best, MA16-LB8, returned 338.8%. Two trailed SPY (MA1-LB16 208.9%, MA7-LB18 215.7%), and MA18-LB6 only matched it. So the plateau has a boundary. Trends of roughly 6–13 months paid; much slower signals did not.

**What clustering cannot fix.** Neighbouring cells use the same history and often make the same picks, so they're not independent tests. Clustering protects against cell-level luck (a parameter that happened to line up with a few lucky trades). It does not protect against **period-level luck**: if 2022's oil rally and 2025's gold rally were one-offs, the whole plateau shrinks together. All five finalists held oil through most of 2022 and gained 29.0–29.2% that year. The honest summary: the region is robust within this history; whether the history repeats is a separate bet.

## Why the strategy works

It is **cross-asset trend following** with a single holding. Three things make it work in this sample.

- **Medium-term trends persist.** Asset-class returns over the previous 6–12 months have historically tended to continue for a while. This is the well-documented momentum or trend effect, and the grid's best region (MA 6–10, LB 6–13) sits right in that horizon. The SMA smooths monthly noise, so the score measures the trend and not the last month's move. That is why the fastest settings (MA 1–5 with LB 1–2) were the worst: they chase noise and switch too often.
- **The basket is diverse.** Stocks, long and intermediate Treasuries, gold and oil have low correlation with each other. In most years at least one of them is trending, and the rule moves to it. The strategy held QQQ in 35% of months, USO in 30%, GLD in 19% and TLT in 12% (MA7-LB9).
- **It sidesteps equity bear markets.** When equities stop trending up, their moving average rolls over and another asset takes the lead. In 2022, as both stocks and bonds fell, the finalists held USO for most of the year and gained 29.0–29.2% while SPY fell 18.2% and QQQ 32.6%.

## Why it beat SPY and QQQ

The outperformance has two sources.

1. **It owned QQQ when QQQ trended.** QQQ was the biggest single driver: for MA7-LB9, 139.0% compounded over 40 months held. For MA9-LB13, 167.4% over 51 months.
2. **It avoided QQQ's worst stretches and owned something else that was rising.** Avoiding losses matters more than chasing gains: QQQ's −32.6% in 2022 needs +48% just to recover, while the strategy compounded +29.0% from the same starting point. The rotation also caught gold in 2025 (+63.7% for MA7-LB9 vs 17.7% for SPY and 20.8% for QQQ) and Treasuries in the Covid crash (TLT +6.4% in 2020-03 while SPY fell 12.5%).

| Year | MA7-LB9 | SPY | QQQ | What it held |
|---|---|---|---|---|
| 2018 | −22.0% | −4.6% | −0.1% | Oil into the Q4 collapse |
| 2019 | 42.9% | 31.2% | 39.0% | QQQ early, then TLT as bonds rallied |
| 2020 | 50.5% | 18.3% | 48.4% | TLT through the crash, QQQ from August |
| 2021 | 23.4% | 28.7% | 27.4% | |
| 2022 | 29.0% | −18.2% | −32.6% | USO all year |
| 2023 | 1.6% | 26.2% | 54.9% | Oil, cash and gold; back in QQQ only from August |
| 2024 | 13.3% | 24.9% | 25.6% | |
| 2025 | 63.7% | 17.7% | 20.8% | GLD all year |
| 2026 YTD | 20.1% | 8.3% | 7.5% | |

The record is **lumpy**. It lost to SPY in 2018, 2021, 2023 and 2024, and most of the edge comes from 2020, 2022 and 2025. With so few decisive years, a lot rides on a handful of good rotations.

## Is it better at minimizing drawdowns?

**No, not by the usual measure.** Every finalist's max drawdown (−42.2% to −43.3%) was deeper than SPY's (−33.7%) and QQQ's (−35.1%), and volatility was higher (26.3–28.6% vs 18.6% for SPY). The Analytics Agent says so directly on the risk slide.

**But it is better at avoiding equity crashes.** In SPY's 10 worst months (SPY averaged −8.0%), MA7-LB9 averaged −0.8% and was positive in 5 of them. It held TLT in 2020-03 (+6.4% vs −12.5%) and GLD in 2025-03 (+9.4% vs −5.6%).

**The difference is in where its losses come from.** They come from the asset it holds, not from the stock market:

- the max drawdown, 2018-10-03 to 2018-12-24, was spent holding USO as oil collapsed;
- the three worst months were all USO: −22.2% in 2018-11 (SPY +1.9%), −18.6% in 2026-11 and −16.2% in 2021-11;
- decisions are monthly, so a reversal that starts mid-month is held until the month end.

So the strategy swaps equity-crash risk for single-asset risk, mostly oil. It's a diversifier rather than a drawdown reducer. That is also why it works better **as a sleeve**: an 80% SPY + 20% MA7-LB9 blend had a shallower max drawdown than SPY alone (−25.3% vs −33.7%), lower volatility (16.6% vs 18.6%) and a higher annual return (16.8% vs 14.3%). The low correlation with SPY (0.15) is what makes that work.

## Round 2: the PM's proposals

| Proposal | Hypothesis (abridged) | Total return | Max DD | Result |
|---|---|---|---|---|
| MA9-LB16 | Extend MA9-LB13's cross-half consistency to a longer lookback | 299.9% | −36.2% | Below the bar |
| MA7-LB18 | Does the MA7 column still work far beyond the grid? | 215.7% | −36.2% | Below SPY |
| MA16-LB8 | Does the long-MA plateau extend past MA 15? | 338.8% | −38.6% | Best proposal; below the bar |
| MA18-LB6 | Extend the strong MA15-LB6 diagonal | 249.6% | −36.2% | Matched SPY |
| MA1-LB16 | Raw price momentum with a longer lookback | 208.9% | −43.3% | Below SPY |

The bar was MA6-LB6's 548.1%, so no replacement happened. The slower settings had shallower drawdowns (−36.2% for three of them) but gave up much more return.

## Out of sample: an 80/20 split with realistic execution

Everything above is in-sample: MA7-LB9 was chosen using the same years it is scored on. `run.ps1 oos runs/<id>` (`strategy/oos.py`, `strategy/oos_pdf.py`) asks what an investor would have got without that hindsight. The results are in [Out of Sample Testing.pdf](<example/Out of Sample Testing.pdf>).

- **Split:** train 2017-07-05 to 2024-06-28 (80% of the trading days), test 2024-07-01 to 2026-11-30 (607 days, 29 months).
- **Selection on train data only:** all 225 settings, with the PM's rule (best total return, twins once).
- **Realistic execution:**
  - trade at the close one trading day after the month-end signal;
  - 10 bps per ETF leg on every switch;
  - cash earns the T-bill rate;
  - no taxes.

| Test period (out of sample) | Total return | Annual | Max DD | Sharpe |
|---|---|---|---|---|
| MA9-LB15, the best train setting | 20.4% | 8.0% | −31.5% | 0.27 |
| Train top 5 held in equal sleeves (the firm's process) | 55.8% | 20.2% | −25.8% | 0.69 |
| MA7-LB9, the full-sample top (look-ahead reference) | 98.3% | 32.9% | −26.2% | 0.97 |
| SPY buy & hold | 38.2% | 14.4% | −18.8% | 0.64 |
| QQQ buy & hold | 39.0% | 14.6% | −22.8% | 0.53 |

- **The single best train setting failed out of sample.** It ranked 192 of 225 in the test period, and train rank hardly predicted test rank (rank correlation 0.05). This is the goal-seek risk, measured.
- **The family and the line-up held up.** 79% of all 225 settings beat SPY in the test period, and the median setting returned 63.7%. The train top 5 in equal sleeves beat both SPY and QQQ, on return and on Sharpe.
- **MA7-LB9 was in the train top 5 (#4).** Its 98.3% is not a fair out-of-sample number, because it was chosen with the test years in view. But the process that included it would have been found without hindsight.
- **Drawdowns stay deeper than SPY's** out of sample, as they were in-sample.
- **Realism costs little at a monthly pace.** Costs took 0.5–0.8 points. The one-day lag moved results by −1.8 and +9.3 points, which is timing luck in either direction.

## Run cost

The example run took **307 s, $1.33 and 627,717 tokens**. By agent:

| Agent | Cost |
|---|---|
| Presentation | $0.57 |
| Portfolio Manager | $0.32 |
| Analytics | $0.17 |
| Research | $0.15 |
| Team | $0.08 |
| Data | $0.04 |

The three live eval trials cost $1.19, $1.12 and $1.05. The cost per tool is in [tools-and-tokens.md](tools-and-tokens.md).
