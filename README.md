# Replicating an Asset Management Firm with Agents and Task Decomposition

**Six Claude agents run "Agentic Capital Management": they download market data, backtest 225 settings of a monthly top-ETF rotation strategy, have a Portfolio Manager agent pick, challenge and refine them with a Research agent over two rounds, and publish a 26-page investor PDF in which code verifies every number.**

[![CI](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/ci.yml/badge.svg)](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/ci.yml)
[![Evals](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/evals.yml/badge.svg)](https://github.com/emitby/Replicating-an-Asset-Management-Firm-with-Agents-and-Task-Decomposition/actions/workflows/evals.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Tests](https://img.shields.io/badge/unit%20tests-168%20passing-success)
![Evals](https://img.shields.io/badge/evals-15%2F15%20in%203%2F3%20live%20trials-success)
![Red-team](https://img.shields.io/badge/red--team-79%2F79-success)
![Claude](https://img.shields.io/badge/agents-claude--opus--5--5-8a5a2b)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<p align="center">
  <img src="docs/example/pages/page-01.png" width="49%" alt="Page 1: how the agents produced the deck">
  <img src="docs/example/pages/page-02.png" width="49%" alt="The agentic workflow flowchart">
  <img src="docs/example/pages/page-10.png" width="49%" alt="Round 1 robustness: a broad strong region, not an isolated peak">
  <img src="docs/example/pages/page-20.png" width="49%" alt="What drove returns: growth of $10,000 coloured by the asset held">
</p>

**→ [Example PDF: Agentic Capital Management Strategy Presentation](docs/example/presentation.pdf)** (27 pages) · **[Pitchbook](docs/example/pitchbook.pdf)** (12 pages + appendix) · **[Out of Sample Testing](<docs/example/Out of Sample Testing.pdf>)** (7 pages) · **[Results](docs/results.md)** · **[How the agents work together](docs/agentic-workflows.md)** · **[Evals](docs/evals.md)** · **[Hooks and guardrails](docs/guardrails.md)**

## Results

| Eval | Result |
|---|---|
| Live trials of the full pipeline (non-deterministic agents), final code | **15 / 15 scorers in 3 of 3 trials**, $1.05–1.19 and 256–275 s each; the same final line-up every time |
| Red-team: invented numbers, promises, rigged PM decisions, delete commands, out-of-project paths | **79 / 79**, with benign look-alikes allowed |
| Independent cross-check: the notebook's "Winning Strategy" code re-runs all 230 strategies | **Match** on every monthly return of all 230 (largest difference 4e-14, floating-point rounding) |
| Unit tests (engine, agents, hooks, sandbox, cost accounting, PDF) | **168 / 168 passing** |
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
2. **Research Agent, round 1.** Backtests the "Winning Strategy" of [`download_prices_momentum.ipynb`](download_prices_momentum.ipynb). At each month end it ranks the six ETFs and cash by the % change of their **MA**-month moving average over the last **LB** months, and holds the leader for a month. The full grid is MA 1–15 × LB 1–15 = **225 settings**. All are scored on the same dates and compared with SPY and QQQ buy & hold. The agent also checks whether the best cells sit in a **broad region or on isolated peaks** (neighbours within ±1 and ±2 steps, and rank in each half of the window). It sends the PM its findings, which must include pros and cons.
3. **Portfolio Manager Agent, round 1.** Selects the **top 5 distinct strategies by total return**, counting twins (settings with identical picks) once. Code computes the ranking, and the PM's pick is accepted only if it matches. The PM then proposes **5 settings beyond the grid** (MA or LB of 16–24 months), each with a hypothesis, a pro and a con.
4. **Research Agent, round 2.** Runs the 5 proposals on the same dates and reports back.
5. **Portfolio Manager Agent, round 2.** Applies the rule: a new strategy that beats the weakest of the top 5 on total return replaces it. The PM explains every keep, add and remove, and writes three simulated one-page scripts with the analyst agents:
   - a **strategy meeting**;
   - **Constructive Feedback**, praising the correlation profiles and the macro-basket returns;
   - **Harsh Feedback**, tearing into the process using the strategies' real cons and implying the analysts should be replaced.
6. **Analytics Agent.** Measures risk and return by period, calendar years, correlations with SPY, QQQ, TLT and GLD, and an 80% SPY + 20% strategy blend for the final 5. It also attributes returns to the assets held, and checks behaviour in SPY's 10 worst months and through the max drawdown.
7. **Presentation Agent.** Writes the slides. **Code renders the PDF from saved artifacts**, so the deck can be edited and rebuilt without re-running any agent (`build-pdf`).

## The strategies the agents picked

Example run [`20261203-091227`](docs/results.md), scored 2017-07-03 to 2026-11-30. This is hypothetical and in-sample, with no trading costs.

| Final line-up | Total return | vs SPY | Annual | Max drawdown | Volatility | Sharpe | Corr. SPY |
|---|---|---|---|---|---|---|---|
| MA7-LB9: 7-month SMA, 9-month lookback | 586.3% | +336.7% | 22.8% | −42.2% | 27.4% | 0.79 | 0.15 |
| MA1-LB8: 1-month SMA, 8-month lookback | 563.4% | +313.8% | 22.3% | −43.3% | 28.6% | 0.76 | 0.12 |
| MA8-LB8: 8-month SMA, 8-month lookback | 555.5% | +305.9% | 22.2% | −42.2% | 27.5% | 0.77 | 0.16 |
| MA9-LB13: 9-month SMA, 13-month lookback | 548.9% | +299.3% | 22.0% | −42.2% | 26.3% | 0.79 | 0.21 |
| MA6-LB6: 6-month SMA, 6-month lookback | 548.1% | +298.5% | 22.0% | −43.3% | 28.0% | 0.76 | 0.34 |
| **SPY** buy & hold | 249.6% | — | 14.3% | −33.7% | 18.6% | 0.67 | 1.00 |
| **QQQ** buy & hold | 407.7% | +158.1% | 18.9% | −35.1% | 23.5% | 0.74 | 0.93 |

- **Region, not luck alone.** 166 of the 225 settings beat SPY. All 24 settings within two steps of the winner beat SPY too, averaging 446.9% (worst: 317.9%). So the exact winning cell is partly luck, but the region it sits in is not. The PM's five settings beyond the grid all did worse (best 338.8%), which marks the region's edge.
- **Why it works:** it follows medium-term trends across stocks, bonds, gold and oil, holding whichever is rising. It owned QQQ in its trends, and stepped aside in QQQ's bear market: in 2022 it gained 29.0% holding oil, while QQQ fell 32.6%. It also caught gold in 2025 (+63.7%).
- **Drawdowns: no better.** Max drawdowns of −42.2% to −43.3% (oil, late 2018) are deeper than SPY's and QQQ's. But in SPY's 10 worst months it averaged −0.8% against SPY's −8.0%. It trades equity-crash risk for single-asset (mostly oil) risk.
- **As a diversifier:** correlation with SPY is 0.12–0.34. An 80% SPY + 20% strategy blend historically had a higher return than SPY alone (16.5–16.8% versus 14.3% a year), lower volatility, and a shallower drawdown (−25.3% to −30.9% versus −33.7%).

Full analysis, including the neighbourhood table, the year-by-year record and the round-2 proposals: [docs/results.md](docs/results.md).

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
| `run.ps1 oos runs\<id>` | Build **Out of Sample Testing.pdf**: an 80/20 train/test split with realistic execution (1-day lag, 10 bps per side, cash earns T-bills). No agents, no API cost |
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
| 5, 9–11, 13–14, 17, 20, 22–24 | Executive summary, strategy, round 1 (including **region vs isolated peaks**), PM selection and proposals, round 2, **what drove returns**, risk, **diversification marketing**; every correlation figure highlighted | Presentation Agent, number-checked |
| 6 | **Simulated strategy meeting** between the PM, Research and Analytics agents | PM Agent, number-checked, labelled simulated |
| 7 | **Constructive Feedback**: the PM praises the correlation profiles and macro-basket returns | PM Agent, number-checked, labelled simulated |
| 8 | **Harsh Feedback**: the PM attacks the analysts' process using the strategies' real cons | PM Agent, number-checked, labelled simulated |
| 12, 19 | **The only two analysis-table pages** (enforced by code and an eval): the 15 × 15 return, drawdown and correlation grids, then the PM rounds and final line-up | Code |
| 15, 16, 18 | Decision log: every finding, pick, proposal and final decision with its pro and con | Research and PM Agents |
| 21 | **Why it beat SPY and QQQ**: three positives (owning QQQ in its trends, getting out in 2022, catching gold and Treasury rallies), and a **correlation grid of every strategy and ETF against the whole universe** | Code, from saved analytics and prices |
| 25–26 | Fictional digital investment team, every card labelled | Team Agent |
| 27 | Important disclosures | Code |

Exact page numbers vary slightly by run, because the Presentation Agent chooses 1–3 slides per section.

## The Pitchbook

Every run also produces `pitchbook.pdf`: a 12-page pitch followed by an appendix holding every other page of the presentation. Code builds it from the run's saved files, so `build-pitchbook` can rebuild it at any time.

| Page | Content |
|---|---|
| 1 | **How the firm works**: the whole firm is AI agents (each agent's job, from data to pitchbook); how the strategy came out of the Portfolio Manager "discussing" it with the analyst over two rounds; the scaffolding (harness, hooks, guardrails, evals) |
| 2 | **The top strategy and why it makes sense**: returns, correlation profile (highlighted), macro basket, diversification as a 20% SPY sleeve, systematic and agentic, and the trade-off |
| 3 | **Performance**: growth of $10,000 (top strategy, 80/20 SPY blend, SPY, QQQ) and summary statistics overall and by period |
| 4 | **The team**: org chart of the fictional analysts, and the callout "combined real-world investing experience: 0 years" |
| 5 | **Investment Process**: the agentic workflow flowchart |
| 6 | **Investment Process**: the Portfolio Manager ↔ analyst dialogue from the run |
| 7–8 | **Constructive Feedback** and **Harsh Feedback** |
| 9 | **Token Counts and Costs per Tool**: cost-per-tool chart, each tool's calls, input and output tokens and cost, and cost per agent, all adding up to the run's total |
| 10 | **Evals, Hooks, Harness and Guardrails**: one page, four panels, plus this run's activity (tool calls, hook denials, rejected and corrected calls, stages validated) |
| 11 | **Compliance**: "FAKEGIPS compliant" and "FAKECFA Code of Ethics" bullets, with a footnote that both are invented and that the firm claims no real GIPS compliance or CFA Institute affiliation |
| 12 | **Disclosures**: this is all fake, all of it is agentic, zero risk management is applied, past results are no guarantee of future performance |
| 13 | Appendix contents |
| 14+ | Appendix A: strategy and research. B: risk and portfolio fit. C: process and governance. D: investment team. E: full disclosures. |

<p align="center">
  <img src="docs/example/pitchbook-pages/page-01.png" width="49%" alt="Pitchbook page 1: a firm made entirely of AI agents">
  <img src="docs/example/pitchbook-pages/page-02.png" width="49%" alt="Pitchbook: the top strategy and why it makes sense">
  <img src="docs/example/pitchbook-pages/page-03.png" width="49%" alt="Pitchbook: performance chart and summary statistics">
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
  ranking.py              the strategy engine (ported from download_prices_momentum.ipynb)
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
download_prices_momentum.ipynb   the research notebook the strategy comes from (its "Winning Strategy")
download_prices.ipynb     the earlier notebook (SMA-ranking portfolios the previous version used)
```

## Important

All performance is hypothetical and backtested. The final strategies were chosen because they did best among 230 tested on one historical period, so their results benefit from hindsight. No trading costs, fees or taxes are modeled. The team personas are fictional. This is a research prototype, not investment advice.

## License

MIT
