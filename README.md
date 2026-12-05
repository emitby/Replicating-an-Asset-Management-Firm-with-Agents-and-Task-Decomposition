# Replicating an Asset Management Firm with Agents and Task Decomposition

**Six Claude agents run "Agentic Capital Management": they download market data, backtest 225 settings of a monthly top-3 ETF rotation strategy (50/30/20 on the three strongest trends), have a Portfolio Manager agent pick, challenge and refine them with a Research agent over two rounds, and publish a 28-page investor PDF in which code verifies every number.**

[![CI](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/ci.yml/badge.svg)](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/ci.yml)
[![Evals](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/evals.yml/badge.svg)](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/evals.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Tests](https://img.shields.io/badge/unit%20tests-189%20passing-success)
![Evals](https://img.shields.io/badge/evals-15%2F15%20live-success)
![Red-team](https://img.shields.io/badge/red--team-79%2F79-success)
![Claude](https://img.shields.io/badge/agents-claude--opus--5--5-8a5a2b)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<p align="center">
  <img src="docs/example/pages/page-01.png" width="49%" alt="Page 1: how the agents produced the deck">
  <img src="docs/example/pages/page-02.png" width="49%" alt="The agentic workflow flowchart">
  <img src="docs/example/pages/page-21.png" width="49%" alt="Why it beat SPY and QQQ, and its correlation with every ETF">
  <img src="docs/example/pages/page-22.png" width="49%" alt="Allocation over time (50/30/20 on the top 3) and the notebook's return, volatility, drawdown and correlation table">
</p>

**→ [Example PDF: Agentic Capital Management Strategy Presentation](docs/example/presentation.pdf)** (28 pages) · **[Pitchbook](docs/example/pitchbook.pdf)** (13 pages + appendix) · **[Out of Sample Testing](<docs/example/Out of Sample Testing.pdf>)** (8 pages) · **[Results](docs/results.md)** · **[How the agents work together](docs/agentic-workflows.md)** · **[Evals](docs/evals.md)** · **[Hooks and guardrails](docs/guardrails.md)**

## Results

| Eval | Result |
|---|---|
| Live trial of the full pipeline (non-deterministic agents), final code | **15 / 15 scorers**, $1.28 and 282 s |
| Red-team: invented numbers, promises, rigged PM decisions, delete commands, out-of-project paths | **79 / 79**, with benign look-alikes allowed |
| Independent cross-check: the notebook's "Use 3 Assets" code re-runs all 230 strategies | **Match** on every monthly return of all 230 (largest difference 2e-15, floating-point rounding) |
| Unit tests (engine, agents, hooks, sandbox, cost accounting, PDF, out-of-sample) | **189 / 189 passing** |
| Numbers in agent prose | Every one must match a computed value at the precision written, or the text is rejected |

## What it does

```mermaid
flowchart LR
    D[Data Agent<br/>6 ETFs + T-bill] --> R1[Research Agent<br/>round 1: 225 settings]
    R1 -- findings, pros and cons --> P1[Portfolio Manager Agent<br/>top 5 + 5 proposals]
    P1 -- proposals --> R2[Research Agent<br/>round 2: runs them]
    R2 -- results --> P2[Portfolio Manager Agent<br/>replacement rule, decisions, meeting]
    P2 --> A[Analytics Agent<br/>risk, drivers, portfolio fit]
    T[Team Agent<br/>in parallel] --> PR
    A --> PR[Presentation Agent<br/>slides]
    PR --> J[(deck.json + artifacts)]
    J --> PDF[(presentation.pdf<br/>rendered by code)]
    classDef pm fill:#fde7d9,stroke:#c55a11
    class P1,P2 pm
```

1. **Data Agent.** Downloads adjusted daily prices for SPY, QQQ, USO, GLD, TLT and IEF, plus the T-bill rate, from 2015. It checks quality and keeps completed sessions only.
2. **Research Agent, round 1.** Backtests the "Use 3 Assets" strategy of [`top_n_strategy.ipynb`](top_n_strategy.ipynb). At each month end it ranks the six ETFs and cash by the % change of their **MA**-month moving average over the last **LB** months, and holds the **top 3 at 50%, 30% and 20%** for a month, resetting the weights at every month end. The full grid is MA 1–15 × LB 1–15 = **225 settings**. All are scored on the same dates and compared with SPY and QQQ buy & hold. The agent also checks whether the best cells sit in a **broad region or on isolated peaks** (neighbours within ±1 and ±2 steps, and rank in each half of the window). It sends the PM its findings, which must include pros and cons.
3. **Portfolio Manager Agent, round 1.** Selects the **top 5 distinct strategies by total return**, counting twins (settings with identical holdings) once. Code computes the ranking, and the PM's pick is accepted only if it matches. The PM then proposes **5 settings beyond the grid** (MA or LB of 16–24 months), each with a hypothesis, a pro and a con.
4. **Research Agent, round 2.** Runs the 5 proposals on the same dates and reports back.
5. **Portfolio Manager Agent, round 2.** Applies the rule: a new strategy that beats the weakest of the top 5 on total return replaces it. The PM explains every keep, add and remove, and writes three simulated one-page scripts with the analyst agents:
   - a **strategy meeting**;
   - **Constructive Feedback**, praising the correlation profiles and the macro-basket returns;
   - **Harsh Feedback**, tearing into the process using the strategies' real cons and implying the analysts should be replaced.
6. **Analytics Agent.** Measures risk and return by period, calendar years, correlations with SPY, QQQ, TLT and GLD, and an 80% SPY + 20% strategy blend for the final 5. It also attributes returns to the assets held, and checks behaviour in SPY's 10 worst months and through the max drawdown.
7. **Presentation Agent.** Writes the slides. **Code renders the PDF from saved artifacts**, so the deck can be edited and rebuilt without re-running any agent (`build-pdf`).

## The strategies the agents picked

Example run [`20261205-131812-eval1`](docs/results.md), scored 2017-07-03 to 2026-11-30. This is hypothetical and in-sample, with no trading costs.

| Final line-up | Total return | vs SPY | Annual | Max drawdown | Volatility | Sharpe | Corr. SPY |
|---|---|---|---|---|---|---|---|
| MA1-LB8: 1-month SMA, 8-month lookback | 442.2% | +192.6% | 19.7% | −29.9% | 17.1% | 0.99 | 0.38 |
| MA8-LB1: 8-month SMA, 1-month lookback | 432.5% | +182.8% | 19.5% | −29.9% | 17.1% | 0.98 | 0.38 |
| MA9-LB1: 9-month SMA, 1-month lookback | 379.6% | +130.0% | 18.2% | −30.1% | 16.8% | 0.93 | 0.37 |
| MA6-LB6: 6-month SMA, 6-month lookback | 376.6% | +127.0% | 18.1% | −32.3% | 16.9% | 0.92 | 0.55 |
| MA2-LB8: 2-month SMA, 8-month lookback | 376.0% | +126.3% | 18.1% | −29.9% | 17.0% | 0.91 | 0.50 |
| **SPY** buy & hold | 249.6% | — | 14.3% | −33.7% | 18.6% | 0.67 | 1.00 |
| **QQQ** buy & hold | 407.7% | +158.1% | 18.9% | −35.1% | 23.5% | 0.74 | 0.93 |

- **These are the notebook's numbers.** `top_n_strategy.ipynb` reports the same best setting (MA 1 / LB 8, 442.2%) over the same 113 months; an independent copy of its code re-checks every strategy.
- **Region, not luck alone.** 152 of the 225 settings beat SPY. The 5 cells next to the winner average 317.0% (worst 242.3%), so roughly 125 points of the winner's return is luck of the exact cell, but the region still beats SPY. The PM's five settings beyond the grid all did worse (best 278.6%).
- **Why it works:** it follows medium-term trends across stocks, bonds, gold and oil, holding the three strongest. Oil, QQQ and gold contributed most; in 2022 it gained 4.2% while QQQ fell 32.6%.
- **Smoother than the single-ETF version.** Holding the leader alone (MA7-LB9) returned more (586.3%) but with a −42.2% drawdown and 27.4% volatility. The top 3 at 50/30/20 has drawdowns of −29.9% to −32.3%, **shallower than SPY's and QQQ's**, and lower volatility than SPY.
- **As a diversifier:** correlation with SPY is 0.37–0.55. An 80% SPY + 20% MA1-LB8 blend returned 15.7% a year against 14.3% for SPY alone, with lower volatility (16.5% vs 18.6%) and a shallower drawdown (−29.2% vs −33.7%).
- **Out of sample** (80/20 split, one-day trading lag, 10 bps on turnover, T-bill cash): MA1-LB8 was also the best setting on train data alone and returned 74.7% in the 29-month test period, against 38.2% for SPY and 39.0% for QQQ.

Full analysis, including the notebook's return / volatility / drawdown / correlation table, the neighbourhood table, the year-by-year record and the round-2 proposals: [docs/results.md](docs/results.md).

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt
.\run.ps1 run          # live pipeline: about 5 minutes, about $1.05-1.35 -> runs\<timestamp>\presentation.pdf
```

Needs an [Anthropic API key](https://console.anthropic.com/) in `ANTHROPIC_API_KEY`. `.\run.ps1 test` runs the offline tests for free, including a full scripted six-agent run.

## Commands

| Command | What it does |
|---|---|
| `run.ps1 run [--offline]` | Full pipeline (offline uses cached prices) |
| `run.ps1 build-pdf runs\<id>` | **Rebuild the PDF from a finished run's saved files: no agents, no API cost.** Edit `deck.json` (or the layout code) and rebuild. |
| `run.ps1 build-pitchbook runs\<id>` | Build the short **Pitchbook** (with appendix) from saved files: no agents, no API cost |
| `run.ps1 oos runs\<id>` | Build **Out of Sample Testing.pdf**: an 80/20 train/test split with realistic execution (1-day lag, 10 bps on turnover, cash earns T-bills), with test-period allocation charts. No agents, no API cost |
| `run.ps1 stage <name> --from runs\<id>` | Re-run one stage (`data`, `research1`, `pm1`, `research2`, `pm2`, `analytics`, `team`, `presentation`) on an earlier run's artifacts |
| `run.ps1 eval [--run runs\<id>] [--live --trials N]` | Score a run with the 15 scorers plus the 79-case red-team suite |
| `run.ps1 render-pages runs\<id> [--pdf pitchbook.pdf]` | Render PDF pages to PNG for visual review |
| `run.ps1 test` | Unit tests |
| `python -m evals.token_profile runs\<id> --markdown out.md` | Exact token counts per tool definition and result, with cost per tool |

`run.sh` has the same commands. Every command first installs the process sandbox (see below).

## What's in the PDF

| Pages | Content | Written by |
|---|---|---|
| 1 | Title; how the agents produced the deck; the Research ↔ PM back-and-forth | Code |
| 2 | Flowchart of the agentic workflow | Code |
| 3–4 | Harness, hooks, this run's **tokens and cost per agent and per tool**, guardrails, evals | Code (from `strategy/governance.py`) |
| 5, 9–11, 13, 16, 19–20, 23–25 | Executive summary, strategy, round 1 (including **region vs isolated peaks**), PM selection and proposals, round 2, **what drove returns** (with the allocation chart), risk, **diversification marketing**; every correlation figure highlighted | Presentation Agent, number-checked |
| 6 | **Simulated strategy meeting** between the PM, Research and Analytics agents | PM Agent, number-checked, labelled simulated |
| 7 | **Constructive Feedback**: the PM praises the correlation profiles and macro-basket returns | PM Agent, number-checked, labelled simulated |
| 8 | **Harsh Feedback**: the PM attacks the analysts' process using the strategies' real cons | PM Agent, number-checked, labelled simulated |
| 12, 18 | **The only two analysis-table pages** (enforced by code and an eval): the 15 × 15 return, drawdown and correlation grids, then the PM rounds and final line-up | Code |
| 14, 15, 17 | Decision log: every finding, pick, proposal and final decision with its pro and con | Research and PM Agents |
| 21 | **Why it beat SPY and QQQ**: three positives (the biggest contributor, the bear-market year, other rallies), and a **correlation grid of every strategy and ETF against the whole universe** | Code, from saved analytics and prices |
| 22 | **Allocation**: the top strategy's weights over time (50/30/20 on the top 3, stacked by asset), and the notebook's **total return, annualized volatility, biggest drawdown and correlation with SPY** for the final line-up and every asset, with each asset's average weight | Code, from saved analytics and prices |
| 26–27 | Fictional digital investment team, every card labelled | Team Agent |
| 28 | Important disclosures | Code |

Exact page numbers vary slightly by run, because the Presentation Agent chooses 1–3 slides per section.

## The Pitchbook

Every run also produces `pitchbook.pdf`: a 13-page pitch followed by an appendix holding every other page of the presentation. Code builds it from the run's saved files, so `build-pitchbook` can rebuild it at any time.

| Page | Content |
|---|---|
| 1 | **How the firm works**: the whole firm is AI agents (each agent's job, from data to pitchbook); how the strategy came out of the Portfolio Manager "discussing" it with the analyst over two rounds; the scaffolding (harness, hooks, guardrails, evals) |
| 2 | **The top strategy and why it makes sense**: returns, correlation profile (highlighted), macro basket, diversification as a 20% SPY sleeve, systematic and agentic, and the trade-off |
| 3 | **Performance**: growth of $10,000 (top strategy, 80/20 SPY blend, SPY, QQQ) and summary statistics overall and by period |
| 4 | **Allocation**: the top strategy's weights over time and the notebook's return, volatility, drawdown and correlation table |
| 5 | **The team**: org chart of the fictional analysts, and the callout "combined real-world investing experience: 0 years" |
| 6 | **Investment Process**: the agentic workflow flowchart |
| 7 | **Investment Process**: the Portfolio Manager ↔ analyst dialogue from the run |
| 8–9 | **Constructive Feedback** and **Harsh Feedback** |
| 10 | **Token Counts and Costs per Tool**: cost-per-tool chart, each tool's calls, input and output tokens and cost, and cost per agent, all adding up to the run's total |
| 11 | **Evals, Hooks, Harness and Guardrails**: one page, four panels, plus this run's activity (tool calls, hook denials, rejected and corrected calls, stages validated) |
| 12 | **Compliance**: "FAKEGIPS compliant" and "FAKECFA Code of Ethics" bullets, with a footnote that both are invented and that the firm claims no real GIPS compliance or CFA Institute affiliation |
| 13 | **Disclosures**: this is all fake, all of it is agentic, zero risk management is applied, past results are no guarantee of future performance |
| 14 | Appendix contents |
| 15+ | Appendix A: strategy and research. B: risk and portfolio fit. C: process and governance. D: investment team. E: full disclosures. |

<p align="center">
  <img src="docs/example/pitchbook-pages/page-01.png" width="49%" alt="Pitchbook page 1: a firm made entirely of AI agents">
  <img src="docs/example/pitchbook-pages/page-02.png" width="49%" alt="Pitchbook: the top strategy and why it makes sense">
  <img src="docs/example/pitchbook-pages/page-03.png" width="49%" alt="Pitchbook: performance chart and summary statistics">
  <img src="docs/example/pitchbook-pages/page-04.png" width="49%" alt="Pitchbook: allocation over time and the notebook's statistics table">
</p>

## Hooks, guardrails and harness

- **Runtime hooks** (`strategy/hooks.py`). Every tool call passes through pre-tool hooks:
  - `forbid_delete` denies delete tools and delete commands;
  - `confine_paths` denies paths outside the project.

  A post-tool hook counts calls. A denial reaches the agent as an error it can fix, and it is traced.
- **Process sandbox** (`strategy/sandbox.py`). A Python audit hook blocks file deletion and any read or write outside the project, whatever code asks for it. Reads of the Python installation are allowed, and so are deletes of library scratch files in `.cache/`.
- **Claude Code hook** (`.claude/settings.json` → `.claude/hooks/guard.py`). Developer sessions in this repo can't delete files, or read, write or search outside the project.
- **Guardrails:**
  - numeric faithfulness and compliance language on all agent text;
  - PM decisions correct by construction;
  - comparable tests on identical dates;
  - fictional personas;
  - ticker allowlist and stage validators.
- **Cost tracking:** every model call's tokens and dollars are attributed to the agent and the tool (or context) that caused them. The per-tool costs add up exactly to the run total, and an eval checks it.

Details: [docs/guardrails.md](docs/guardrails.md) · [docs/harness.md](docs/harness.md) · [docs/tools-and-tokens.md](docs/tools-and-tokens.md).

## Project layout

```
strategy/                 the pipeline
  ranking.py              the strategy engine (ported from top_n_strategy.ipynb, "Use 3 Assets")
  agents/                 data, research, pm, analytics, team and presentation agents; runtime loop; views
  harness.py              stages, validators, manifest, final re-render
  hooks.py, sandbox.py    tool hooks and the process audit hook
  guardrails.py           numeric faithfulness, compliance language
  governance.py           code-owned descriptions shown in the PDF (tested against the code)
  pdf.py, charts.py       PDF and charts, rendered from saved artifacts only
evals/                    15 scorers, red-team suite, notebook cross-check, token profile and chart
tests/                    168 unit tests incl. a full scripted pipeline run
.claude/                  Claude Code hook (guard.py) and its settings
docs/                     documentation, example PDF and pages
top_n_strategy.ipynb             the research notebook the strategy comes from (its "Use 3 Assets" cell)
download_prices_momentum.ipynb   the earlier notebook (its single-ETF "Winning Strategy", still available as weights=(1.0,))
download_prices.ipynb     the earlier notebook (SMA-ranking portfolios the previous version used)
```

## Important

All performance is hypothetical and backtested. The final strategies were chosen because they did best among 230 tested on one historical period, so their results benefit from hindsight. No trading costs, fees or taxes are modeled. The team personas are fictional. This is a research prototype, not investment advice.

## License

MIT
