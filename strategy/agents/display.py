"""Rounded, display-ready views of computed metrics for agents to quote.

Agents see percentages to 1 decimal and ratios to 2. The guardrails accept
exactly these roundings, or coarser ones, of the stored full-precision values.
"""

PCT_KEYS = {"total_return", "excess_vs_spy", "median_total_return", "cagr", "volatility", "max_drawdown",
            "hit_rate", "best_day", "worst_day", "up_capture", "down_capture", "added_total_return",
            "removed_total_return", "blend_weight", "worst_year", "best_year", "compounded_return", "contribution",
            "average_weight", "return_while_held",
            "spy_avg_return", "strategy_avg_return", "spy", "strategy", "return", "depth"}
RATIO_KEYS = {"sharpe", "sortino", "calmar", "beta", "correlation", "corr_spy"}


def _is_pct(key):
    """Percent-formatted keys: the listed ones, any ``*total_return`` and any ``share_*`` (a fraction)."""
    return key in PCT_KEYS or (isinstance(key, str) and (key.endswith("total_return") or key.startswith("share_")))


def show(value, key):
    if value is None or value != value:
        return None
    if _is_pct(key):
        s = f"{value * 100:.1f}"
        return (s[1:] if s == "-0.0" else s) + "%"           # never "-0.0%", matching pdf.pct
    if key in RATIO_KEYS:
        # A string with exactly 2 decimals: as a float, 1.10 became "1.1" on a slide (reviewer catch).
        s = f"{value:.2f}"
        return s[1:] if s == "-0.00" else s
    if isinstance(value, float):
        return round(value, 2)
    return value


def display(obj, key=None):
    if isinstance(obj, dict):
        return {k: display(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [display(v, key) for v in obj]
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        return show(obj, key)
    return obj
