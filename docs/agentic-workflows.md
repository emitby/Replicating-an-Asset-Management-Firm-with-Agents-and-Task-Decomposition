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

From run `20261203-091227`:

1. **Research → PM.** After running all 225 settings (186 distinct return streams), the Research Agent reported:
   - the top cell, MA7-LB9 (twin of MA9-LB7), returned 586.3% against 249.6% for SPY and 407.7% for QQQ;
   - strength is regional: all 24 cells within 2 steps of MA7-LB9 beat SPY (mean 446.9%, min 317.9%);
   - drawdowns were deeper than buy & hold (−42.2% to −43.3% vs −33.7% for SPY);
   - the top cell is partly luck: it ranked 3 of 225 in the first half but 56 in the second;
   - short-MA cells are fragile (MA1-LB8's neighbours fall to 110.7%).
2. **PM → Research.** The PM selected the top 5 distinct strategies by total return, with twins counted once; code confirmed the set. For each pick it wrote a rationale, a pro and a con. It then proposed 5 settings **beyond the 15 × 15 grid** to test whether the strong region continues: MA9-LB16, MA7-LB18, MA16-LB8, MA18-LB6 and MA1-LB16.
3. **Research → PM.** None held up. The best, MA16-LB8, returned 338.8%, and two proposals trailed SPY. Returns fell as soon as either parameter passed 15 months, which marks the edge of the plateau.
4. **PM's final call.**
   - Code applied the rule: no proposal beat the weakest finalist (MA6-LB6, 548.1%), so the round-1 top 5 stood.
   - The PM explained each keep with its pro and con, including that MA8-LB8 holds almost the same assets as MA7-LB9 and adds little diversification.

All four live runs (the example and three eval trials) ended with the same final line-up. The PMs' proposals differed, but all went beyond 15 months and none beat the bar.

## Why the hand-offs are reliable

- **Hand-offs are files, checked by validators.** No agent reads another agent's memory, only its saved artifacts and messages.
- **Decisions with right answers are made in code.** The ranking and the replacement rule can't be argued with; the PM explains them.
- **Agents can't invent numbers.** Every sentence is checked against the computed results when it is saved, and again before the PDF is built.
- **Errors are recoverable.** A rejected call returns the reason, and the agent fixes it and resubmits. In the example run:
  - `write_feedback` was rejected once, and so were `save_analytics` and `build_deck`;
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
