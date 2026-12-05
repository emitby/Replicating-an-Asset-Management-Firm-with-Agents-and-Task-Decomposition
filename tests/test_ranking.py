"""Tests for the monthly top-3 rotation engine (strategy.ranking)."""

import numpy as np
import pandas as pd
import pytest

from evals.crosscheck_ranking import crosscheck, notebook_monthly_returns
from strategy.config import CASH, RankingConfig
from strategy.ranking import (RankingError, StrategySpec, allocation, apply_replacement, common_start, daily_rf,
                              drift_returns, grid, leaders, month_ends, monthly_prices, ranked, rule_text, run_strategy,
                              score, stream_key, top_n, top_n_with_twins, validate_proposal)

CFG = RankingConfig()


@pytest.fixture(scope="module")
def px(prices):
    return prices[list(CFG.etfs)]


def test_grid_is_225_settings_in_table_order():
    g = grid(CFG)
    assert len(g) == 225 == CFG.grid_size
    assert g[0].id == "MA1-LB1" and g[-1].id == "MA15-LB15"
    assert len({s.id for s in g}) == 225


def test_spec_id_round_trip():
    for s in grid(CFG):
        assert StrategySpec.from_id(s.id) == s
    for bad in ("T1-SMA20-15d", "MA7", "MA7-LB", "ma7-lb9"):
        with pytest.raises(RankingError):
            StrategySpec.from_id(bad)


def test_month_ends_drop_an_unfinished_final_month():
    days = pd.bdate_range("2020-01-01", "2020-03-17")
    px = pd.DataFrame({"SPY": np.arange(len(days), dtype=float) + 1}, index=days)
    assert list(month_ends(px)) == [pd.Timestamp("2020-01-31"), pd.Timestamp("2020-02-28")]
    # ...but keep it once its last business day is in the data (the month is over)
    full = pd.DataFrame({"SPY": 1.0}, index=pd.bdate_range("2020-01-01", "2020-03-31"))
    assert month_ends(full)[-1] == pd.Timestamp("2020-03-31")


def test_every_month_end_is_the_last_trading_day_of_its_month(px):
    ends = month_ends(px)
    assert all(px.index[px.index.to_period("M") == e.to_period("M")].max() == e for e in ends)


def test_monthly_prices_add_cash_in_universe_order(px):
    m = monthly_prices(px, CFG.universe)
    assert list(m.columns) == list(CFG.universe)
    assert (m[CASH] == 1.0).all()


def _monthly(**cols):
    """A tiny month-end price table, in universe order."""
    idx = pd.date_range("2020-01-31", periods=len(next(iter(cols.values()))), freq="ME")
    return pd.DataFrame(cols, index=idx)


def test_cash_is_held_when_every_etf_average_falls():
    m = _monthly(SPY=[10, 9, 8, 7.0], CASH=[1.0] * 4, GLD=[5, 4.9, 4.8, 4.7])
    assert list(leaders(m, StrategySpec(1, 1))) == ["CASH"] * 3
    # one rising ETF beats CASH's 0%
    m.loc[m.index[-1], "GLD"] = 5.0
    assert leaders(m, StrategySpec(1, 1)).iloc[-1] == "GLD"


def test_exact_tie_goes_to_the_first_asset_in_universe_order():
    m = _monthly(SPY=[1, 2.0], QQQ=[2, 4.0])          # both +100%
    assert leaders(m, StrategySpec(1, 1)).iloc[-1] == "SPY"


def test_sma_and_lookback_are_in_months():
    m = _monthly(SPY=[1, 2, 3, 4, 5, 6.0], QQQ=[6, 5, 4, 3, 2, 9.0])
    # MA 2 / LB 3 at the last row: SPY (5.5/2.5 - 1) = 120%; QQQ (5.5/5.5 - 1) = 0%
    assert leaders(m, StrategySpec(2, 3)).iloc[-1] == "SPY"
    # MA 1 / LB 1: QQQ jumped 2 -> 9
    assert leaders(m, StrategySpec(1, 1)).iloc[-1] == "QQQ"


def _asset_return(px, asset, start, nxt):
    """Close-to-close return of one asset over a holding month (CASH earns 0%)."""
    return 0.0 if asset == CASH else px.at[nxt, asset] / px.at[start, asset] - 1


def test_holds_the_top_3_at_50_30_20_from_close_to_close(px):
    """A month's return is exactly sum(weight x asset return): the notebook's cell 17 figure."""
    rets, picks = run_strategy(px, StrategySpec(7, 9), CFG.universe)
    assert list(picks.columns) == [0, 1, 2]
    for i in (3, 10, 40):
        start, nxt = picks.index[i], picks.index[i + 1]
        month = rets[(rets.index > start) & (rets.index <= nxt)]
        expected = sum(w * _asset_return(px, picks.loc[start, k], start, nxt) for k, w in enumerate(CFG.weights))
        assert (1 + month).prod() - 1 == pytest.approx(expected)


def test_holds_the_leader_with_one_weight(px):
    """weights=(1,) is the notebook's single-ETF strategy."""
    rets, picks = run_strategy(px, StrategySpec(7, 9), CFG.universe, weights=(1.0,))
    for i in (3, 10):
        start, nxt = picks.index[i], picks.index[i + 1]
        month = rets[(rets.index > start) & (rets.index <= nxt)]
        assert (1 + month).prod() - 1 == pytest.approx(_asset_return(px, picks.loc[start, 0], start, nxt))


def test_weights_drift_within_the_month():
    """Positions are held as shares: a sleeve that doubles carries twice the weight the next day."""
    days = pd.date_range("2024-01-01", periods=3, freq="D")
    rets = pd.DataFrame({"A": [0.0, 1.0, 0.0], "B": [0.0, 0.0, 0.5]}, index=days)
    targets = pd.DataFrame({"A": [0.5], "B": [0.5]}, index=days[:1])
    daily, _ = drift_returns(rets, targets, days[-1])
    assert daily.iloc[0] == pytest.approx(0.5)               # 0.5 x 100%
    assert daily.iloc[1] == pytest.approx(0.5 / 1.5 * 0.5)   # B is now a third of the portfolio


def test_ranked_and_allocation():
    m = _monthly(SPY=[1, 1.3], QQQ=[1, 1.1], USO=[1, 1.2], GLD=[1, 0.9])
    order = ranked(m, StrategySpec(1, 1), 3).iloc[-1].tolist()
    assert order == ["SPY", "USO", "QQQ"]
    alloc = allocation(ranked(m, StrategySpec(1, 1), 3), (0.5, 0.3, 0.2), CFG.universe).iloc[-1]
    assert alloc["SPY"] == 0.5 and alloc["USO"] == 0.3 and alloc["QQQ"] == 0.2 and alloc.sum() == pytest.approx(1)


def test_rule_text_describes_the_weights():
    assert "50/30/20%" in rule_text(CFG)
    assert "single top-scored asset" in rule_text(RankingConfig(weights=(1.0,)))


def test_cash_months_earn_zero(px):
    for spec in grid(CFG):
        rets, picks = run_strategy(px, spec, CFG.universe, weights=(1.0,))
        cash = picks.index[:-1][picks[0].iloc[:-1] == CASH]
        if len(cash):
            start = cash[0]
            nxt = picks.index[picks.index.get_loc(start) + 1]
            assert (rets[(rets.index > start) & (rets.index <= nxt)] == 0).all()
            return
    pytest.skip("no CASH month in the synthetic market")


def test_the_latest_pick_is_a_signal_not_a_holding(px):
    rets, picks = run_strategy(px, StrategySpec(3, 3), CFG.universe)
    assert rets.index[-1] == picks.index[-1] == month_ends(px)[-1]


def test_no_look_ahead(px):
    """Changing prices after a date can't change returns on or before it."""
    spec = StrategySpec(2, 3)
    base, _ = run_strategy(px, spec, CFG.universe)
    cut = px.index[len(px) // 2]
    shocked = px.copy()
    shocked.loc[shocked.index > cut, "USO"] *= 3
    after, _ = run_strategy(shocked, spec, CFG.universe)
    assert after.loc[:cut].to_numpy() == pytest.approx(base.loc[:cut].to_numpy())


def test_invalid_specs_raise(px):
    with pytest.raises(RankingError):
        run_strategy(px, StrategySpec(0, 3), CFG.universe)
    with pytest.raises(RankingError, match="not enough history"):
        run_strategy(px.iloc[:400], StrategySpec(15, 15), CFG.universe)


@pytest.mark.parametrize("weights", [(0.5, 0.3, 0.2), (1.0,)])
@pytest.mark.parametrize("sid", ["MA1-LB1", "MA7-LB9", "MA15-LB15", "MA3-LB12"])
def test_matches_the_notebook_implementation(px, sid, weights):
    """Cell 17 (top 3 at 50/30/20) and cell 15 (the leader only), month by month."""
    ours, _ = run_strategy(px, StrategySpec.from_id(sid), CFG.universe, weights)
    spec = StrategySpec.from_id(sid)
    now = px.index[-1] + pd.Timedelta(days=1)
    ref = notebook_monthly_returns(px, CFG.universe, spec.ma, spec.lookback, now, weights)
    ends = month_ends(px)
    opened = ends[np.searchsorted(ends, ours.index, side="left") - 1]
    monthly = (1 + ours).groupby(opened).prod() - 1
    assert (monthly - ref.reindex(monthly.index)).abs().max(skipna=False) < 1e-12


def test_crosscheck_flags_a_tampered_return(px, prices):
    specs = grid(CFG)[:3]
    rets = {s.id: run_strategy(px, s, CFG.universe)[0] for s in specs}
    start = common_start(rets)
    frame = pd.DataFrame(rets).loc[start:]
    assert crosscheck(prices, frame, CFG.universe)["mismatched"] == []
    frame.iloc[40, 0] += 0.01
    assert crosscheck(prices, frame, CFG.universe)["mismatched"] == [specs[0].id]


def test_score_common_window_and_excess(px, prices):
    rets = {s.id: run_strategy(px, s, CFG.universe)[0] for s in grid(CFG)[:8]}
    start = common_start(rets)
    sc = score(rets, prices, start, daily_rf(prices))
    assert sc.at["SPY", "excess_vs_spy"] == 0
    sid = next(iter(rets))
    assert sc.at[sid, "excess_vs_spy"] == pytest.approx(sc.at[sid, "total_return"] - sc.at["SPY", "total_return"])
    assert sc.at[sid, "total_return"] == pytest.approx((1 + rets[sid].loc[start:]).prod() - 1)
    spy = prices["SPY"].pct_change().loc[start:rets[sid].index[-1]]
    assert sc.at["SPY", "total_return"] == pytest.approx((1 + spy).prod() - 1)   # same end date as the strategies
    assert sc.at["SPY", "corr_spy"] == pytest.approx(1.0)


def test_score_rejects_a_strategy_missing_dates(px, prices):
    full = run_strategy(px, StrategySpec(1, 1), CFG.universe)[0]
    late = full.iloc[300:]
    with pytest.raises(RankingError, match="insufficient history"):
        score({"a": full, "b": late}, prices, full.index[0], daily_rf(prices))


def test_stream_key_identifies_identical_streams():
    a = pd.Series([0.01, -0.02, 0.0])
    assert stream_key(a) == stream_key(a + 1e-15)    # float noise ignored
    assert stream_key(a) != stream_key(a * 1.01)


def test_top_n_breaks_ties_numerically_and_skips_twins():
    sc = pd.DataFrame({"total_return": [9.0, 5.0, 5.0, 4.0, 3.0]},
                      index=["SPY", "MA10-LB2", "MA2-LB10", "MA8-LB8", "MA6-LB6"])
    assert top_n(sc, 2) == ["MA2-LB10", "MA10-LB2"]          # MA2 sorts before MA10
    keys = {"MA10-LB2": "x", "MA2-LB10": "x", "MA8-LB8": "y", "MA6-LB6": "z"}
    ids, twins = top_n_with_twins(sc, 2, keys=keys)
    assert ids == ["MA2-LB10", "MA8-LB8"]
    assert twins == {"MA2-LB10": ["MA10-LB2"], "MA8-LB8": []}


def test_replacement_rule():
    sc = pd.DataFrame({"total_return": [5, 4, 3, 2, 1, 4.5, 2.5, 0.1]}, index=list("ABCDE") + ["N1", "N2", "N3"])
    out = apply_replacement(sc, list("ABCDE"), ["N1", "N2", "N3"])
    assert out["final"] == ["A", "N1", "B", "C", "N2"]
    assert [(r["added"], r["removed"]) for r in out["replacements"]] == [("N1", "E"), ("N2", "D")]
    # no new strategy good enough: nothing changes
    assert apply_replacement(sc, list("ABCDE"), ["N3"]) == {"final": list("ABCDE"), "replacements": []}
    # a twin of a current member (same picks) is skipped even though it beats the weakest
    keys = {k: k for k in sc.index} | {"N1": "B"}
    assert "N1" not in apply_replacement(sc, list("ABCDE"), ["N1"], keys)["final"]


@pytest.mark.parametrize("spec, match", [
    (StrategySpec(7, 9), "already run"),
    (StrategySpec(25, 3), "MA term"),
    (StrategySpec(3, 25), "lookback"),
    (StrategySpec(0, 3), "MA term"),
])
def test_invalid_proposals(spec, match):
    with pytest.raises(RankingError, match=match):
        validate_proposal(spec, CFG, {"MA7-LB9"})


def test_valid_proposal_beyond_the_grid():
    validate_proposal(StrategySpec(16, 3), CFG, {s.id for s in grid(CFG)})
