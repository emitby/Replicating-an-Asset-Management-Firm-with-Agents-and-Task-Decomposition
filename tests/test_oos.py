"""Tests for the out-of-sample study (strategy.oos): split, realistic execution, train-only selection."""

import numpy as np
import pandas as pd
import pytest

from strategy.config import CASH, RankingConfig
from strategy.oos import (FRICTIONLESS, TOP5, Realism, run_oos, run_realistic, select_on_train, sleeve_returns,
                          split_date)
from strategy.ranking import RankingError, StrategySpec, drift_returns, month_ends, run_strategy

CFG = RankingConfig()
SPEC = StrategySpec(7, 9)


def test_frictionless_engine_reproduces_the_ranking_engine(prices):
    """With no lag, no costs and cash at 0%, the realistic engine is the notebook engine, day for day."""
    ours = run_realistic(prices, SPEC, CFG.universe, FRICTIONLESS)[0]
    ref = run_strategy(prices[list(CFG.etfs)], SPEC, CFG.universe)[0]
    pd.testing.assert_series_equal(ours, ref, check_names=False, atol=1e-14, rtol=0)


def test_costs_are_bps_of_turnover_on_each_rebalance_close(prices):
    no_cost = Realism(lag_days=1, cost_bps=0.0, cash_yield=True)
    with_cost = Realism(lag_days=1, cost_bps=10.0, cash_yield=True)
    r0, held, c0, t0 = run_realistic(prices, SPEC, CFG.universe, no_cost)
    r1, _, c1, t1 = run_realistic(prices, SPEC, CFG.universe, with_cost)
    assert (c0 == 0).all() and np.allclose(t0, t1)
    assert np.allclose(c1, t1 * 10 / 1e4)
    assert t1.max() <= 2.0 + 1e-12                       # at most selling everything and buying everything
    # Charges sit only on trade closes: the first trading day after a month end (one-day lag).
    ends = month_ends(prices)
    first_days = {prices.index[prices.index.get_loc(e) + 1] for e in ends[:-1]}
    assert len(c1[c1 > 0]) > 0 and set(c1[c1 > 0].index) <= first_days
    # Turnover is positive on every rebalance after the first, even when the holdings stay the same,
    # because drifted weights are reset to 50/30/20.
    assert (t1[t1.index.isin(first_days)].iloc[1:] > 0).mean() > 0.9
    assert np.allclose((1 + r1), (1 + r0) * (1 - c1))


def test_switching_every_holding_turns_over_the_whole_portfolio():
    """Going from three ETFs to three other ETFs sells 100% and buys 100%: turnover 2 (no drift to undo)."""
    days = pd.bdate_range("2020-01-01", periods=4)
    rets = pd.DataFrame(0.0, index=days, columns=["A", "B", "C", "D", "E", "F"])
    targets = pd.DataFrame([[0.5, 0.3, 0.2, 0, 0, 0], [0, 0, 0, 0.5, 0.3, 0.2]], index=days[[0, 2]],
                           columns=rets.columns)
    _, drifted = drift_returns(rets, targets, days[-1])
    assert np.isclose((targets - drifted).abs().sum(axis=1).iloc[1], 2.0)


def test_one_day_lag_holds_the_old_holdings_on_the_first_trading_day(prices):
    lagged = run_realistic(prices, SPEC, CFG.universe, Realism(1, 0.0, False))[1]
    prompt = run_realistic(prices, SPEC, CFG.universe, FRICTIONLESS)[1]
    ends = month_ends(prices)
    changes = [d for d in prompt.index if d in lagged.index and prompt[d] != lagged[d]]
    assert changes, "a lag must change some days' holdings"
    # Every difference is on the first trading day after a month end (the day the lagged trade waits for).
    first_days = {prices.index[prices.index.get_loc(e) + 1] for e in ends[:-1]}
    assert set(changes) <= first_days


def test_cash_earns_the_previous_days_t_bill_rate(prices):
    # The first grid setting that holds only cash at some point in this synthetic market (the leader-only
    # version, so a cash month earns exactly the T-bill rate).
    for spec in (StrategySpec(m, lb) for m in CFG.ma_terms for lb in CFG.lookbacks):
        r, held, _, _ = run_realistic(prices, spec, CFG.universe, Realism(0, 0.0, True), weights=(1.0,))
        cash_days = held[held == CASH].index
        if len(cash_days):
            break
    assert len(cash_days), "no setting ever held cash; the test market needs a falling period"
    expected = (prices["^IRX"] / 100 / 252).shift(1).loc[cash_days]
    assert np.allclose(r.loc[cash_days], expected)


def test_split_is_a_month_end_near_80_percent(prices):
    cut = split_date(prices)
    assert cut in set(month_ends(prices))
    days = prices.loc[:month_ends(prices)[-1]].index
    share = (days <= cut).mean()
    assert 0.77 < share <= 0.8
    with pytest.raises(RankingError):
        split_date(prices, 1.0)


def test_selection_never_sees_test_data(prices):
    """Scrambling every price after the split must not change what is selected on the train period."""
    cut = split_date(prices)
    s1, _ = run_oos(prices)
    noisy = prices.copy()
    after = noisy.index > cut
    rng = np.random.default_rng(0)
    etfs = list(CFG.etfs)
    noisy.loc[after, etfs] = noisy.loc[after, etfs] * np.exp(rng.normal(0, 0.05, (after.sum(), len(etfs)))).cumprod(0)
    s2, _ = run_oos(noisy)
    assert s1["selection"] == s2["selection"]
    assert s1["metrics"]["train"] == s2["metrics"]["train"]
    assert s1["metrics"]["test"][s1["selection"]["winner"]] != s2["metrics"]["test"][s2["selection"]["winner"]]


def test_select_on_train_counts_twins_once_and_finds_the_best_region():
    idx = pd.bdate_range("2020-01-01", periods=3)
    train = pd.DataFrame({f"MA{m}-LB{lb}": [0.0, 0.0, 0.0] for m in CFG.ma_terms for lb in CFG.lookbacks}, index=idx)
    train["MA7-LB9"] = [0.05, 0.05, 0.05]
    train["MA9-LB7"] = train["MA7-LB9"]                   # a twin: identical stream
    # A strong 3 x 3 block centred on MA11-LB11. Each cell trails the winner (15.8%), but the block's mean
    # (6%) beats the neighbourhood of MA8-LB8 (the winner and its twin among 9 cells: 3.5%).
    for m in (10, 11, 12):
        for lb in (10, 11, 12):
            train[f"MA{m}-LB{lb}"] = [0.06, 0.0, 0.0]
    pick = select_on_train(train, CFG)
    assert pick["winner"] == "MA7-LB9"
    assert "MA9-LB7" not in pick["top"] and pick["top"][1] in {f"MA{m}-LB{lb}" for m in (10, 11, 12)
                                                                for lb in (10, 11, 12)}
    assert pick["region"] == "MA11-LB11"


def test_sleeves_compound_separately_without_rebalancing():
    df = pd.DataFrame({"a": [0.10, 0.10], "b": [0.0, 0.0]}, index=pd.bdate_range("2020-01-01", periods=2))
    r = sleeve_returns(df)
    assert np.isclose((1 + r).prod(), (1.21 + 1.0) / 2)


def test_run_oos_reports_both_windows_for_every_strategy_shown(prices):
    s, daily = run_oos(prices)
    shown = s["selection"]["shown"]
    for w in ("train", "test"):
        assert set(shown) | {TOP5, "SPY", "QQQ"} <= set(s["metrics"][w])
    assert s["split"]["train_end"] < s["split"]["test_start"]
    assert len(s["bridge"]) == 4 and s["bridge"][0]["step"].startswith("Notebook")
    winner = s["selection"]["winner"]
    assert np.isclose(s["bridge"][-1][winner], s["metrics"]["test"][winner]["total_return"])   # last step = realistic
    assert -1 <= s["stability"]["rank_correlation"] <= 1
    assert s["metrics"]["test"][winner]["turnover"] > 0 and s["weights"] == list(CFG.weights)
    alloc = s["allocation_test"][winner]
    assert min(alloc) >= s["split"]["train_end"] and all(len(v) == len(CFG.weights) for v in alloc.values())
    assert set(shown) <= set(daily.columns) and {"SPY", "QQQ", "rf"} <= set(daily.columns)
