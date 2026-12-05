# Agentic workflows: how the firm is replicated

An asset manager's research process becomes a sequence of agents, each with one job, a narrow toolset, and a checked hand-off. The core of this version is a **two-round loop between a Research Agent and a Portfolio Manager Agent**, like an analyst and a PM iterating on ideas.

## Task decomposition

| Firm function | Agent | Hand-off artifact | Checked by |
|---|---|---|---|
| Market data | Data Agent | `prices.csv`, `data_report.json` | `validate_data` |
| Quant research (round 1) | Research Agent | `research.json` (225 scored strategies, robustness, findings) | `validate_research(1)` |
| Portfolio management (round 1) | Portfolio Manager Agent | `pm.json` (top 5, 5 proposals) | `validate_pm(1)` |
| Quant research (round 2) | Research Agent | `research.json` (+5 strategies, findings) | `validate_research(2)` |
| Portfolio management (round 2) | Portfolio Manager Agent | `pm.json` (final 5, decisions, meeting) | `validate_pm(2)` |
| Risk and performance analytics | Analytics Agent | `analytics.json` | `validate_analytics` |
| Investor relations | Presentation Agent | `deck.json` → `presentation.pdf` | `validate_presentation` |
| (Branding) | Team Agent | `team.json` | `validate_team` |

## The back-and-forth, in one real run

From run `20261205-131812-eval1` (the 50/30/20 top-3 strategy):

1. **Research → PM.** After running all 225 settings (219 distinct return streams), the Research Agent reported:
   - the top cell, MA1-LB8, returned 442.2% against 249.6% for SPY and 407.7% for QQQ, with a shallower max drawdown than SPY (−29.9% vs −33.7%), and ranked 1 of 225 in the first half and 2 in the second;
   - strength is broad: 67.6% of the grid beat SPY, and all of MA6-LB6's neighbours within one step beat SPY too;
   - only 2 of 225 settings beat QQQ, so the edge over QQQ belongs to the very top cells;
   - the edge over SPY faded: 81.3% of the grid beat SPY in the first half, 35.1% in the second;
   - holdings lean on QQQ, SPY and GLD, and CASH averages only a 3% weight.
2. **PM → Research.** The PM selected the top 5 distinct strategies by total return; code confirmed the set. For each pick it wrote a rationale, a pro and a con. It then proposed 5 settings **beyond the 15 × 15 grid**, each stretching a strong row or column: MA1-LB16, MA16-LB1, MA2-LB16, MA16-LB2 and MA6-LB18.
3. **Research → PM.** None held up. The best, MA2-LB16, returned 278.6%, and three proposals trailed SPY. Stretching the strong edges to longer settings lowered returns every time.
4. **PM's final call.**
   - Code applied the rule: no proposal beat the weakest finalist (MA2-LB8, 376.0%), so the round-1 top 5 stood.
   - The PM explained each keep with its pro and con, including that MA8-LB1 has almost the same asset mix as MA1-LB8.

## Why the hand-offs are reliable

- **Hand-offs are files, checked by validators.** No agent reads another agent's memory, only its saved artifacts and messages.
- **Decisions with right answers are made in code.** The ranking and the replacement rule can't be argued with; the PM explains them.
- **Agents can't invent numbers.** Every sentence is checked against the computed results when it is saved, and again before the PDF is built.
- **Errors are recoverable.** A rejected call returns the reason, and the agent fixes it and resubmits. In the example run:
  - `save_research` was rejected twice and `finalize` once;
  - every rejection was corrected on the next turn.

  In earlier runs, `propose_strategies` was rejected for settings that couldn't trade from the window start, and `save_research` for numbers the agent had computed itself.
- **Hooks and the sandbox bound what any tool can do,** whatever the agent asks for.

## Rebuildable output

The PDF is the last, deterministic step. Everything it needs is saved, so `build-pdf runs/<id>` re-renders it after a run without re-running the agents. For example, you can fix a slide's wording in `deck.json` or change the layout.

## Cost profile

A run takes about 5 minutes and $1.05–1.33. The Presentation and PM agents cost the most:

- the PM re-reads its top-20 results table across turns;
- the Presentation Agent reads all metrics and the dialogue.

Per-tool costs are in [tools-and-tokens.md](tools-and-tokens.md).
