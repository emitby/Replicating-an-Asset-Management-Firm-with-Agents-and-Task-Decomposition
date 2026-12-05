"""Strategy and pipeline parameters.

Every number the agents may cite that isn't a computed result comes from here
(see `RankingConfig.constants` and `RankingConfig.params`), so the numeric
guardrail can tell a configured parameter ("a 7-month SMA") from an invented
statistic.

The strategy is the "Winning Strategy" of `download_prices_momentum.ipynb`: at
each month end, rank SPY, QQQ, CASH, USO, GLD, TLT and IEF by the % change of
their MA_TERM-month simple moving average over the last LOOKBACK months, and hold
the single leader to the next month end. CASH is a constant price (0% return), so
the strategy holds cash only when every ETF's moving average is falling.
"""

from dataclasses import asdict, dataclass, field

CASH = "CASH"                       # synthetic constant-price asset; never fetched, added by the engine
# The ranked universe in the notebook's order. Order matters: on an exact tie the first ticker wins
# (pandas `idxmax`), so this order is part of the rule and keeps the engine identical to the notebook.
UNIVERSE = ("SPY", "QQQ", CASH, "USO", "GLD", "TLT", "IEF")
ETFS = tuple(t for t in UNIVERSE if t != CASH)   # the tickers that are actually downloaded
BENCHMARKS = ("SPY", "QQQ")         # buy & hold comparisons; SPY is the reference for "vs SPY"
RATE_TICKER = "^IRX"                # 13-week T-bill yield, % annualized: the risk-free rate for Sharpe
ALLOWED_TICKERS = (*ETFS, RATE_TICKER)

TRADING_DAYS = 252

# Analysis windows: label -> calendar months back from the last date (None = the whole scored period)
WINDOWS = {"1Y": 12, "3Y": 36, "5Y": 60, "SI": None}
ANNUALIZE_FROM_MONTHS = 12          # windows shorter than this report total return only


@dataclass(frozen=True)
class RankingConfig:
    """Parameters of the monthly top-3 rotation and of the two research rounds.

    Attributes:
        universe: assets ranked each month end (ETFs plus CASH), in tie-break order.
        weights: weight of each rank, best first, reset at every month end (the notebook's "Use 3 Assets"
            TOP3_WEIGHTS: 50% on the top-ranked asset, 30% on the second, 20% on the third). ``(1.0,)`` gives
            the notebook's single-ETF "Winning Strategy".
        start: first date of price history (the notebook's START). It fixes when the longest
            setting can first trade, and so the common scoring window.
        ma_terms: round-1 SMA terms, in months (the notebook's MA_TERM grid, 1-15).
        lookbacks: round-1 lookbacks, in months, over which the SMA's % change is ranked (1-15).
        top_n: how many distinct strategies the Portfolio Manager keeps.
        n_proposals: how many new parameter sets the Portfolio Manager proposes for round 2.
        ma_range, lookback_range: inclusive bounds on round-2 proposals, in months. Proposals must
            also have enough history to trade over the whole common window (checked when run).
        blend_weight: strategy share in the SPY + strategy blend used for the portfolio-fit analysis.
        cost_bps: modeled trading cost (0: the notebook has none, and the deck discloses it).
    """
    universe: tuple = UNIVERSE
    weights: tuple = (0.5, 0.3, 0.2)
    start: str = "2015-01-01"
    ma_terms: tuple = tuple(range(1, 16))
    lookbacks: tuple = tuple(range(1, 16))
    top_n: int = 5
    n_proposals: int = 5
    ma_range: tuple = (1, 24)
    lookback_range: tuple = (1, 24)
    blend_weight: float = 0.2
    cost_bps: float = 0.0

    @property
    def grid_size(self):
        """Number of round-1 strategies (MA term x lookback)."""
        return len(self.ma_terms) * len(self.lookbacks)

    @property
    def etfs(self):
        """The downloaded tickers of the universe (everything but CASH)."""
        return tuple(t for t in self.universe if t != CASH)

    def constants(self):
        """Parameter values agents may mention in prose, matched in any unit (like computed results).

        Returns:
            A set of numbers: universe and grid sizes, the round sizes, the blend split, the rank weights
            (50/30/20) and how many assets are held, the start year and the $10,000 of the growth-of-$10,000
            figures.
            Strategy parameters (MA terms and lookbacks) are deliberately *not* here; see `params`.
        """
        blend = {round(self.blend_weight * 100), round((1 - self.blend_weight) * 100)}
        held = {round(w * 100) for w in self.weights} | {len(self.weights)}
        return {*blend, *held, len(self.universe), len(self.etfs), self.grid_size, self.grid_size + self.n_proposals,
                self.top_n, self.n_proposals, int(self.start[:4]), 2, 100, 10_000}

    def params(self):
        """Strategy parameters (months) agents may write as bare whole numbers ("a 7-month SMA").

        These are the integers 1 to the largest allowed MA term or lookback. The numeric guardrail
        accepts them only without a decimal point or unit, so "7-month" passes but an invented "7%"
        or "7.0%" does not: allowing every small integer as a constant would otherwise let any
        made-up single-digit percentage through.
        """
        return set(range(1, max(self.ma_range[1], self.lookback_range[1]) + 1))

    def to_dict(self):
        """Plain-dict copy for manifests and JSON artifacts."""
        return asdict(self)


@dataclass
class PipelineConfig:
    """Run-level settings: the strategy, the model and the run's hard limits."""
    ranking: RankingConfig = field(default_factory=RankingConfig)
    model: str = "claude-opus-5-5"
    max_turns_per_agent: int = 20
    token_budget: int = 4_000_000          # hard cap on input + output tokens per run
    offline: bool = False                  # use cached prices instead of Yahoo Finance
