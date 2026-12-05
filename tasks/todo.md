# Task 8: Rerun the project on the notebook's "Use 3 Assets" strategy (top 3 at 50/30/20)

Request (2026-12-05): base the whole project on `top_n_strategy.ipynb`, block "Use 3 Assets" (cell 17). Put allocation
charts in the PDFs, plus each asset's and strategy's total return, annualized volatility, drawdown and correlation.

Rule (cell 17): monthly; rank SPY, QQQ, CASH, USO, GLD, TLT, IEF by the SMA(MA)/SMA shifted LB - 1 (stable sort, so
ties go to the universe order); hold the top 3 at 50% / 30% / 20%, reset every month end. Grid MA 1-15 x LB 1-15 on
the common periods. Notebook result: best MA1-LB8 442.2%; SPY 249.6%, QQQ 407.7% (113 months to 2026-10-30).

Decisions:
- Within a month the three positions drift (buy at the month-end close, hold the shares): the month's return is
  exactly sum(weight x return), as in the notebook. Daily returns come from the drifting sleeves.
- Engine generalized: `RankingConfig.weights` (default (0.5, 0.3, 0.2)); weights=(1,) is the previous strategy.
- The new table uses the notebook's definitions (month-end returns: total, std x sqrt(12), drawdown from month-end
  closes, correlation with SPY), labelled as such. The deck's other risk figures stay daily.
- Out-of-sample costs: 10 bps x turnover (sum of |target - drifted weight| over ETF legs) at each monthly rebalance.

Plan:
- [x] 1. Engine (`ranking.py`): weighted top-N, drifting sleeves, allocation helper; notebook parity for cell 17
       (and cell 15 with weights=(1,)); cross-check eval rewritten
- [x] 2. Downstream: research/PM detail (average weights, top-3 changes, current top 3), analytics attribution
       (average weight, return contribution), OOS engine (turnover costs), rule text, prompts, section rules,
       governance, disclosures, pitchbook text
- [x] 3. Allocation charts + the stats table: presentation (code pages), pitchbook (main section), OOS PDF
- [x] 4. Tests and evals updated; full suite green; offline scripted run
- [x] 5. Live run scored by the evals, OOS PDF, visual review of every new page, fixes
- [x] 6. Docs, example PDFs and images, README

## Review (Task 8)

- **Parity.** On the real data the engine reproduces cell 17 exactly: 113 periods 2017-06-30 to 2026-10-30, best
  MA1-LB8 at 442.2%, SPY 249.6%, QQQ 407.7%; every monthly return matches to 1e-15 (top 3) and so does cell 15
  with weights=(1,). `monthly_stats` reproduces the notebook's table to the digit (MA1-LB8: 14.6% vol, -25.5% DD,
  0.41 corr; USO 80.9%, 43.8%, -84.6%). The cross-check eval now ports cell 17.
- **Live run** `20261205-131812-eval1`: 15/15 scorers, red-team 79/79, $1.28, 282 s. Final line-up MA1-LB8,
  MA8-LB1, MA9-LB1, MA6-LB6, MA2-LB8 (the round-1 top 5; no proposal beat MA2-LB8's 376.0%).
- **New pages.** Presentation p22 and pitchbook p4: "Allocation: ..." (stacked weights over time + the notebook's
  return / volatility / drawdown / correlation table with each asset's average weight). OOS p5: test-period
  allocations (train winner and a second strategy) + the same table over the 29 test months.
- **Out of sample.** MA1-LB8 was the train winner and also the full-sample top, so the OOS PDF now handles
  winner == reference (shows the train region pick instead of a duplicate). Test: 74.7% vs SPY 38.2% / QQQ 39.0%,
  rank 3 of 225; rank correlation 0.35 (single-ETF version: 0.05). Realism cost 6.6 points (lag 5.3, costs 1.3 at
  ~310% turnover a year).
- **Visual review fixes:** wrapped table headers (the correlation header ran into the next column), the page title
  uses the id rather than the long label, the OOS results table's role text and headers no longer overlap.
- **Tests:** 189 passing (new: weighted month = sum(w x r), drift within the month, ranked/allocation, rule text,
  cell 15 + 17 parity, turnover costs, a full switch = 200% turnover, monthly stats, contributions add up,
  calendar months = holding months).

---

# Task 7: Out-of-sample test of the top strategy (80/20 split), new PDF "Out of Sample Testing"

Request (2026-12-03): use the top strategy, split the data 80/20, run a realistic out-of-sample backtest, and put the
results in a new PDF called "Out of Sample Testing".

Assumptions (stated to the user):
- Split: the trading days from the first price to the last completed month end, cut at the month end nearest 80%.
  Train = before the cut, test = after it. Test-period signals may use earlier prices (that data existed at the time).
- "Top strategy" is chosen **on the train data only** by the same rule as the PM (best total return, twins once).
  The full-sample winner MA7-LB9 is also shown, labelled as a look-ahead reference: it was picked using the test years.
  A region pick (the best mean of the cell and its +-1 neighbours in train) is shown as well.
- Realistic: trade at the close 1 trading day after the month-end signal, 10 bps per side on every switch
  (spread + slippage + commission), and cash earns the T-bill rate. No taxes.

Plan:
- [x] 1. `strategy/oos.py`: realistic engine (lag, costs, cash yield), split, train selection, test metrics,
       realism bridge, rank stability (train vs test across 225 cells); docstrings
- [x] 2. `tests/test_oos.py`: parity with `ranking.run_strategy` when frictionless; costs on switches; lag; no look-ahead
- [x] 3. `strategy/oos_pdf.py`: the "Out of Sample Testing" PDF (summary, method, results, charts, bridge, rank
       stability, limitations); CLI command `oos runs/<id>`
- [x] 4. Build it for run 20261203-091227, look at every page, copy it to docs/example, short doc note

## Review (Task 7)

- `strategy/oos.py` is the engine (split, realistic execution, train-only selection, bridge, rank stability).
  `strategy/oos_pdf.py` builds the 7-page "Out of Sample Testing.pdf". The command is `oos runs/<id>`.
  `tests/test_oos.py` has 9 tests, including:
  - parity with the ranking engine when frictionless;
  - per-leg costs;
  - the lag;
  - T-bill cash;
  - a test that scrambling the test-period prices leaves the train selection unchanged.
- **Result:**
  - The train winner MA9-LB15 returned 20.4% out of sample, against SPY 38.2% and QQQ 39.0%, ranking 192 of 225.
  - The train top 5 in equal sleeves returned 55.8% (Sharpe 0.69, against 0.64 and 0.53).
  - MA7-LB9 returned 98.3%, but with look-ahead; it was #4 in the train top 5.
  - Train-to-test rank correlation was 0.05.
- **Visual review fixes:**
  - overflowing tiles;
  - realism wording that said "took -8.5 points off" when the lag had added return;
  - inconsistent train-rank wording between pages 1 and 3 (a twin);
  - overlapping date ticks;
  - a bridge legend over the bars;
  - colliding SPY/QQQ labels;
  - a right-aligned text column.

---

# Task 6: Replace the strategy family with the notebook's "Winning Strategy" (monthly top-ETF rotation)

Source: `download_prices_momentum.ipynb` cell 15. Each month-end, rank SPY, QQQ, CASH, USO, GLD, TLT, IEF by
SMA(MA_TERM months) / SMA shifted LOOKBACK months - 1 and hold the leader for one month (CASH = constant price, 0%).
Grid MA_TERM 1..15 x LOOKBACK 1..15 (225 cells), all scored on the common 113 months 2017-06-30 to 2026-10-30.
Notebook re-run 2026-12-03 reproduces its saved result: best (7, 9) 586.3%, SPY 249.6%, QQQ 407.7%.

Key findings already established (in-sample, no costs, monthly marks):
- Raw top 5 contain duplicates: (7,9)=(9,7) and (8,1)=(1,8) make identical picks in all 113 months.
  Top 5 distinct: (7,9) 586%, (8,1) 563%, (8,8) 556%, (9,13) 549%, (6,6) 548%.
- Cluster: MA 6-11 x LB 6-11 mean 465% (grid 333%); 100% of cells beat SPY, 81% beat QQQ.
  Split halves: region beats SPY in both (83% / 100% of cells), QQQ only after 2022. Train-vs-test rank corr 0.02.
- Max drawdown -38% (Q4 2018 USO), worse than SPY -24% / QQQ -33%; but SPY down-capture 0.09, corr 0.24.
- Outperformance: 2022 USO (+27% vs QQQ -25%), 2025 GLD (+64%), 2020 TLT in Covid. USO months zeroed -> 376%.

Decisions (user, 2026-12-03): top 5 = distinct return streams (twins noted); round 2 = PM proposes MA and/or LB of 16+ within history limits, same replacement rule; verify offline + 1 live run + 3 trials.

Plan:
- [x] 1. Engine: `ranking.py` monthly top-ETF rotation with CASH (StrategySpec(ma, lookback), ids `MA7-LB9`),
       grid 15x15, common window; emits daily returns from monthly picks so analytics stay daily; tests first,
       parity with the notebook's 225 totals (independent cross-check rewritten in `evals/crosscheck_ranking.py`)
- [x] 2. Config/data: universe without JNK, CASH synthesized in the engine (not fetched), new constants;
       old-manifest compatibility for build-pdf
- [x] 3. Agents: Research (grid by MA/LB, neighbourhood/cluster tool), PM (top 5 distinct, round-2 proposals),
       Analytics/Presentation/Team prompts and section rules (no long/short, CASH, drawdown honesty)
- [x] 4. Guardrails/governance/evals/red-team/tests updated; scorers shown to fail on bad artifacts
- [x] 5. PDF/pitchbook/charts: 15x15 heatmap, new methodology/disclosure text, cluster + drawdown pages
- [x] 6. Docs (README, strategy-methodology, results) incl. the cluster-vs-luck analysis and why it works
- [x] 7. Offline scripted run, live run + trials, visual review; review section here

## Review (Task 6)

- **Final:**
  - 168 unit tests pass.
  - The example run `20261203-091227` passed 15/15 scorers ($1.33, 307 s). The 26-page deck and 35-page pitchbook are copied to `docs/example`.
  - Three live trials passed **15/15 in 3 of 3** ($1.05–1.19, 256–275 s), with 79/79 red-team cases each time.
  - The independent cross-check matches every monthly return of all 230 strategies.
  - All four live runs ended with the same final line-up.
- **Result (2017-07-03 to 2026-11-30, in-sample, no costs):**
  - Top 5 distinct: MA7-LB9 586.3%, MA1-LB8 563.4%, MA8-LB8 555.5%, MA9-LB13 548.9%, MA6-LB6 548.1%. SPY returned 249.6% and QQQ 407.7%.
  - Region vs luck: 166 of 225 cells beat SPY, and all 24 cells within 2 of MA7-LB9 beat SPY (mean 446.9%, min 317.9%). MA7-LB9 ranked 3 of 225 in the first half and 56 in the second. Every proposal beyond 15 months did worse (best 338.8%), so the plateau has an edge.
  - Drawdowns are not better: −42.2% to −43.3% (USO, Q4 2018), against SPY −33.7% and QQQ −35.1%. But in SPY's 10 worst months the strategy averaged −0.8%, against SPY's −8.0%.
  - Outperformance came from owning QQQ in its trends and rotating out of equities when they stopped trending: 2022 USO +29.0% (QQQ −32.6%), 2025 GLD +63.7%, and TLT in the Covid crash.
- **Defects found and fixed:**
  - number-index density after the 225-cell grid (24.8% false-accept rate, now 6.8%);
  - small-integer parameters accepted with units;
  - mislabelled attribution months;
  - twin proposals;
  - an SPY line colour close to the CASH holding colour;
  - "months led" on the pitchbook;
  - $10,000 missing from the constants;
  - two wrong drafted claims in `docs/results.md`, caught by checking against the run.
- **Open:** misattributed real numbers. In trial `092513`, the PM gave MA7-LB9 MA8-LB8's neighbourhood minimum, and the numeric check can't see it. A per-strategy attribution check (number → strategy named in the same sentence) would close it.

---

# Task 5: Agentic Capital Management (SMA-ranking strategy + Portfolio Manager loop)

Plan: `C:\Users\emitb\.claude\plans\virtual-baking-biscuit.md`. Decisions: round 1 = all 84 notebook strategies (56 long-only + 28 long/short); a round-2 strategy replaces the weakest top-5 when it beats it on total return; obsolete files removed with `git rm` (one-time user OK); hooks = runtime pre/post tool hooks + process audit hook + Claude Code PreToolUse hook.

- [x] 1. `ranking.py` engine ported from notebook cells 25/27; tests match the notebook's printed returns
- [x] 2. config/data/context; Research Agent; PM Agent (code-fixed top 5, validated proposals, replacement rule); harness stages
- [x] 3. hooks.py (pre/post tool hooks), sandbox.py (audit hook), per-tool cost and token accounting
- [x] 4a. one-page simulated meeting: PM Agent and analyst agents (Research, Analytics) on what is compared, the objective, and why the strategies were picked (user, mid-task); written by the PM Agent from real results, number-checked, labelled simulated
- [x] 4. analytics (final 5 + SPY/QQQ, correlations, blends), charts, PDF ("Agentic Capital Management Strategy Presentation"), Presentation Agent; <=2 table pages enforced
- [x] 4b. PDF independent of the pipeline (user, mid-task): agents save all deck content to `deck.json`; `build-pdf runs/<id>` re-renders from saved artifacts with no agents or API calls, so the deck can be edited and rebuilt
- [x] 5. evals: scorers, red-team, independent cross-check, token profile/chart for 6 agents
- [x] 6. `git rm` obsolete files; Claude Code hook
- [x] 7. live run + 3 live trials
- [x] 8. visual review and fixes
- [x] 9. README, docs, example PDF, images; lessons; review

## Review (Task 5)

- **Final:**
  - 150 unit tests, including a full scripted six-agent run.
  - 14/14 scorers and 74/74 red-team cases.
  - Three live trials on the final code passed **14/14 in 3 of 3** ($1.16–1.20, 293–314 s each), after one scorer fix.
  - The notebook cross-check matches all 89 strategies (largest difference 8e-16).
  - The example deck has 24 pages, from run `20261029-082045-eval1`.
- **Result (2016-05-02 to 2026-10-28, in-sample, no costs):**
  - The final 5 are all Top 1 strategies: four short-lookback 20-day-SMA or close variants, plus the slow 200-day SMA over 180 days.
  - Total returns run 611.9–836.4%, against 342.8% for SPY and 638.3% for QQQ.
  - Volatility is about 27% and drawdowns run −34% to −42%. Sharpe of 0.75–0.84 is roughly SPY's (0.76) and below QQQ's (0.86).
  - Round 2 added Top 1 / 20d SMA / 20d (836.4%), which replaced Top 3 mix / 20d SMA / 15d, the best Sharpe at 1.01.
  - An 80/20 SPY blend historically beat SPY alone on return, volatility and drawdown.
- **Defects found (visual review after a 14/14 run):**
  - a one-sided diversification section → a balance rule, shown to fail on the old deck;
  - misattributed figures → an attribution prompt rule;
  - a legend covering the drawdowns;
  - an 8-point decision log, now split over 2 pages;
  - a cost-note wording error;
  - inconsistent "Top 3" labels.

  Separately, a live trial failed on a scorer/source text mismatch; the scorer was fixed.
- **Follow-ups (user requests, 2026-10-29):**
  - Correlation with SPY is added to the scores, every agent view, and both analysis tables (Table 1 has a full 84-strategy correlation grid).
  - The PDF highlights correlation phrases in the commentary. The executive summary and diversification sections must cite correlation; the new rule was shown to fail on the previous deck.
  - New PM pages "Constructive Feedback" and "Harsh Feedback" are topic-checked in code, number-checked and labelled simulated.
  - 156 tests pass. The live run `20261029-092959-eval1` passed 14/14 and is the new example deck (26 pages).
- **Open:** the Claude Code guard flags punctuation-only "/" tokens as paths (a false positive). The fix was written, but editing the guard was denied as self-modification, so it awaits the user.

---

# Task 4: Momentum v3, always fully invested (no cash, ever)

Plan: `C:\Users\emitb\.claude\plans\piped-imagining-popcorn.md`. User: "don't send allocations to zero for any reason". Both cash rules are removed. 50/30/20 in the top three every month.

- [x] 1. `cash_rules` switch (default off) in config and momentum.py, with tests first (negative picks still held, all-negative still invested, CASH always 0)
- [x] 2. prompts, PDF text and disclosures without cash language; new check that no slide describes momentum cash (proven to fail on the v2 deck)
- [x] 3. cross-check supports both modes; live run, cross-check, evals, 3 trials
- [x] 4. visual review, docs (v1/v2/v3 table), figures vs PDF, push, CI
- [x] 5. (user, mid-task) detailed docs: harness.md, evals.md, guardrails.md (guardrail engineering: harms, enforcement, limits), tools-and-tokens.md with exact per-tool token counts and a chart (docs/images/tool-tokens.png)

## Review (Task 4)

- **Final:** 101 unit tests. 14/14 scorers and 43/43 red-team cases on the verified run (20261019-224835, $1.02, 258 s). The independent cross-check passes (5 lookbacks × 190 months, CASH always 0). Three live trials on the final code passed **14/14 scorers in 3 of 3** (each $0.82–0.92, 229–255 s), and the independent cross-check passed on all three.
- **Result, since 2011:** removing cash raised CAGR for 4 of 5 lookbacks (1-month: 7.3% → 10.9%) but deepened drawdowns (1-month: −22.8% → −32.9%). The best lookback is now 3-month (11.9% CAGR, 0.77 Sharpe, equal to SPY's). QQQ still beat everything.
- **Defects found:**
  - the deck pitched always-invested momentum as aimed at shallower drawdowns
  - no no-defense Cons
  - a tie inside a Pro
  - "1.1"
  - a duplicated ETF list
  - missing x labels
  - **a false-positive cash check plus no revise tool failed a live run.** Fixed with negation-aware matching and `revise_slide`.

---

# Task 3: Momentum v2, with 50/30/20 top-3 allocation, a 1-month lookback and a QQQ benchmark

Plan: `C:\Users\emitb\.claude\plans\piped-imagining-popcorn.md`. Decisions:
- **replace** the top-1 rule
- **per-slot cash** (a negative top-3 asset's slot goes to cash; all six negative → a 3-month lock)
- full pipeline, then push

- [x] 1. config + momentum.py v2, with tests written first. Caught before running: constant daily weights meant daily rebalancing, so changed to monthly rebalancing with drift.
- [x] 2. analytics: QQQ in the comparison, turnover-based cost sensitivity, activity from the weight columns
- [x] 3. agents (5 lookbacks, QQQ), charts (benchmarks, allocations), PDF tables and disclosures
- [x] 4. scorers, red-team, independent cross-check rewrite
- [x] 5. live run, cross-check (all 5 lookbacks, 190 months, exact), evals, 3 live trials at 100%
- [x] 6. subagent visual review and fixes (table overlap, drawdown legibility, turnover unit, tie consistency)
- [x] 7. docs (all figures checked against the PDF), example PDF, push, CI

## Review (Task 3)

- **Final:** 95 unit tests. 14/14 scorers in 3 of 3 live trials on the final code. 43/43 red-team cases. The independent cross-check passes. The deck is 29 pages.
- **Result, since 2011:** QQQ beat everything (18.7% CAGR, 0.86 Sharpe). Every momentum lookback had a shallower drawdown than SPY and QQQ (−20.8% to −28.8%). The best momentum lookback was 6-month (11.8% CAGR, 0.79 Sharpe, −20.8% max drawdown).
- **Defects found:**
  - daily vs monthly rebalancing semantics
  - MA balance check loophole via momentum slide titles (twice, as wording varied)
  - red-team constants
  - "−0.0%"
  - **table overlap with 8 series, where the first regression test failed to catch the defect and had to be rewritten**
  - illegible 8-line drawdown chart

---

# Task 2: Multi-asset momentum (4 lookbacks), added to the pipeline

Plan: `C:\Users\emitb\.claude\plans\piped-imagining-popcorn.md`. Decisions:
- cash rule decided per sub-strategy (all 6 negative → 3 months in cash)
- no trading costs for momentum (the asymmetry with MA is disclosed)
- comparison over the common period from 2011
- one combined deck

- [x] 1. `config.py`, `data.py`: new tickers, momentum config, quality report ignores missing data before a ticker's inception
- [x] 2. `momentum.py` plus `tests/test_momentum.py`. Found a bug: the initial-purchase cost was never charged.
- [x] 3. `analytics.py`: comparison windows, using a shared `_window_metrics` helper so MA and momentum use identical definitions
- [x] 4. Agents: tools for Data, Backtest, Analytics and Presentation, plus the Team prompt
- [x] 5. PDF/charts: comparison table, momentum detail page, 4 charts, disclosures. Code-enforced pros/cons, verdict and balance checks.
- [x] 6. Evals: 3 new scorers, red-team cases. The new scorers fail on the pre-momentum run, as they should.
- [x] 7. Independent cross-check (190 months, exact match), live runs, 3 live trials at 100%
- [x] 8. Two subagent visual reviews, fixes, docs, lessons

## Review (Task 2)

- **Final:** 90 unit tests. 14/14 scorers in 3 of 3 live trials on the final code. 42/42 red-team cases. The independent cross-check passes. The example deck is 27 pages.
- **Result:** since 2011, SPY (14.1% CAGR, 0.77 Sharpe) beat every active approach. The best momentum variant was the 3-month (11.2%, 0.59, max drawdown −25.9%). The MA strategy had the best Sharpe among active approaches (0.67, lowest volatility). Charging momentum 5 bps per trade lowers its CAGR by only 0.1–0.3% a year.
- **Defects found and fixed:**
  - initial-cost bug
  - silently dropped page title
  - **false cost footer** on momentum pages
  - 60/40 omission
  - a keyword-based balance check that could be satisfied without making the claim
  - heatmap legibility, clipped subtitle, scorer heuristics
- **Known limit:** wrong *claims about* real numbers (e.g. a range with the wrong minimum) can't be caught by numeric checks. Visual review caught one, and a prompt rule now guards it.

---

# Task 1: SPY/IEF MA-rotation multi-agent research and pitch pipeline

Approved plan: `C:\Users\emitb\.claude\plans\piped-imagining-popcorn.md`. Decisions: walk-forward selection, binary switch, all five agents on Claude.

## Plan

- [x] 0. Scaffold: folder, CLAUDE.md copy (verified identical), `.venv` with `--no-cache-dir`
- [x] 1. Core (deterministic): `paths.py`, `config.py`, `data.py`, `backtest.py`, `analytics.py`. Smoke-tested on synthetic data.
- [x] 2. Output: `charts.py`, `pdf.py`, `team.py`, `guardrails.py`
- [x] 3. Agents: `agents/runtime.py` (trace, budget, cost) plus 5 agents
- [x] 4. Harness and CLI, `run.ps1`/`run.sh`. `run.ps1 test` passes.
- [x] 5. Evals: 10 scorers, red-team cases, runner
- [x] 6. Live end-to-end run. The first run passed all evals in 101 s for $0.39.
- [x] 7. Visual check by subagent. **It found issues the evals missed.** Fixed at the source, added scorers, confirmed they fail on the old run, re-ran live: all pass. Numbers recomputed independently and matched to 4 decimal places.
- [x] 8. Docs: README plus 6 docs
- [x] 9. Caches confirmed inside `.cache/`. No `os` imports. Nothing deleted.

## Review

**Final:** 75 unit tests pass. 11/11 scorers pass in 3 of 3 live trials and on the final run `20261019-140022` ($0.31, 101 s). 39/39 red-team cases pass. Two visual reviews and five rounds of live trials drove the fixes listed in docs/evals.md.

Earlier checkpoint:
- **67 unit tests pass.** **10/10 scorers pass** on live run `20261019-132419`. **34/34 red-team cases pass.**
- Two live runs, about $0.40 and about 101 s each.
- **Bugs found and fixed:**
  - intraday partial session used as a close (now completed sessions only, with a regression test)
  - Windows `\\?\` prefix breaking path confinement during concurrent chart rendering
  - deck issues from the visual review (personas named as contacts, urgency title, YTD label, cost disclosure, experience years, layout)
- **Substantive result:** out-of-sample, the strategy trailed SPY (7.6% vs 10.9% CAGR) but cut max drawdown from −55.2% to −26.4%. The deck frames it honestly as risk reduction.
- **Known orphan:** `evals/fixtures_bridge.py` reuses `tests/fixtures.py` via importlib. It works, but a shared fixtures module would be cleaner. I left it in place because the guardrails forbid deleting files.
- Not pushed to GitHub; waiting for the user.
