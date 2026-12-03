# Agent tools, tokens and cost per tool

Every action an agent can take is a **tool**: a Python function behind a JSON schema, defined in `strategy/agents/*_agent.py`. Every call passes through the tool hooks (see [guardrails.md](guardrails.md)).

Two measurements are available:

| | `manifest.json` → `cost_by_tool` | `evals/token_profile.py` |
|---|---|---|
| **When** | Every run, automatically | On demand, after a run |
| **How** | Attribution: each model call's tokens and dollars are split across the content it read and wrote, by owner (a tool owns its requests and results) | Exact counts from the token-counting endpoint, for every tool definition and every tool result in the trace |
| **Adds up to the total** | Yes, exactly (`cost_accounting` eval) | Not a cost split; it measures sizes |

```
python -m evals.token_profile runs/<id> --markdown out.md     # writes runs/<id>/token_profile.json
python -m evals.token_chart runs/<id> docs/images/tool-tokens.png
```

![Tokens per tool](images/tool-tokens.png)

## Example run `20261203-091227`

Total **627,717 tokens, $1.33**. Definition tokens are paid on every model call (cached after the first). Result tokens are what a tool returned. "Cost (run)" is the attributed dollar cost across the whole run. `strategy_detail` is shared by two agents, so its cost appears under both.

| Agent | Tool | Definition tokens | Calls | Result tokens (mean) | Result tokens (total) | Cost (run) |
|---|---|---|---|---|---|---|
| Data | `fetch_prices` | 241 | 1 | 261 | 261 | $0.004 |
| Data | `check_data_quality` | 92 | 1 | 545 | 545 | $0.002 |
| Data | `save_dataset` | 81 | 1 | 58 | 58 | $0.006 |
| Research | `run_grid` | 137 | 1 | 5,402 | 5,402 | $0.030 |
| Research | `strategy_detail` | 115 | 5 | 276 | 1,380 | $0.026 |
| Research | `save_research` | 174 | 2 | 29 | 58 | $0.043 |
| Research | `get_proposals` | 85 | 1 | 1,547 | 1,547 | $0.010 |
| Research | `run_strategy` | 133 | 5 | 268 | 1,342 | $0.012 |
| PM | `get_results` | 103 | 2 | 3,730 | 7,461 | $0.040 |
| PM | `strategy_detail` | 100 | 5 | 205 | 1,024 | $0.026 |
| PM | `select_top5` | 221 | 1 | 54 | 54 | $0.016 |
| PM | `propose_strategies` | 270 | 1 | 54 | 54 | $0.020 |
| PM | `finalize` | 213 | 1 | 58 | 58 | $0.036 |
| PM | `write_meeting` | 191 | 2 | 8 | 16 | $0.052 |
| PM | `write_feedback` | 322 | 2 (1 rejected) | 26 | 53 | $0.055 |
| Analytics | `compute_metrics` | 172 | 4 | 1,405 | 5,619 | $0.036 |
| Analytics | `calendar_and_growth` | 96 | 1 | 1,320 | 1,320 | $0.006 |
| Analytics | `portfolio_fit` | 102 | 1 | 947 | 947 | $0.005 |
| Analytics | `drawdowns_and_attribution` | 118 | 1 | 4,790 | 4,790 | $0.029 |
| Analytics | `save_analytics` | 131 | 2 (1 rejected) | 46 | 91 | $0.049 |
| Team | `submit_team` | 836 | 1 | 199 | 199 | $0.066 |
| Presentation | `list_metrics` | 122 | 1 | 18,495 | 18,495 | $0.151 |
| Presentation | `get_dialogue` | 88 | 1 | 5,986 | 5,986 | $0.059 |
| Presentation | `get_team` | 74 | 0 | 0 | 0 | $0.000 |
| Presentation | `render_chart` | 138 | 7 | 32 | 225 | $0.008 |
| Presentation | `add_slide` | 264 | 11 | 34 | 370 | $0.212 |
| Presentation | `revise_slide` | 287 | 5 | 32 | 159 | $0.065 |
| Presentation | `build_deck` | 76 | 3 (1 rejected) | 21 | 62 | $0.003 |

Context owners that are not tools:

| Owner | Cost | What it is |
|---|---|---|
| (system & tool definitions) | $0.187 | System prompts and tool schemas |
| (agent text) | $0.080 | The agents' own prose outside tool calls |

**By agent:**

| Agent | Model turns | Cost |
|---|---|---|
| Presentation | 11 | $0.572 |
| Portfolio Manager | 11 | $0.324 |
| Analytics | 4 | $0.168 |
| Research | 9 | $0.148 |
| Team | 2 | $0.081 |
| Data | 4 | $0.039 |

**Where the money goes:**
- `add_slide`: its cost is mostly output, because the slide text is written inside the tool call.
- `list_metrics`: at 18,495 tokens it is the largest result, because it carries the robustness, attribution and drivers figures the deck may cite. It is re-read on every later Presentation turn.
- `run_grid` and `drawdowns_and_attribution`: the 225-cell grid is summarized (top 10 distinct, bottom 5, families, robustness) rather than returned whole, to keep these results to about 5,000 tokens each.
- `get_results`: the PM sees the top 20 distinct strategies, not all 225.
