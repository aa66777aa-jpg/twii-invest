"""Unit tests for twii.strategy."""
import pandas as pd
import pytest

from twii import strategy


def _row(**overrides):
    base = {
        "close": 20000.0,
        "ma13": 19800.0,
        "ma26": 19500.0,
        "ma52": 19000.0,
        "k": 50.0,
        "d": 50.0,
        "macd_hist": 10.0,
        "drawdown": 0.05,
    }
    base.update(overrides)
    return pd.Series(base)


@pytest.mark.parametrize(
    ("drawdown", "expected_mult"),
    [
        (0.00, 1.0),
        (0.099, 1.0),
        (0.10, 1.5),
        (0.199, 1.5),
        (0.20, 2.0),
        (0.299, 2.0),
        (0.30, 3.0),
        (0.45, 3.0),
    ],
    ids=["no_dd", "below_10pct", "at_10pct", "below_20pct", "at_20pct", "below_30pct", "at_30pct", "deep_45pct"],
)
def test_multiplier_drawdown_tiers(drawdown, expected_mult):
    mult, reasons = strategy.multiplier(_row(drawdown=drawdown), _row())
    assert mult == pytest.approx(expected_mult)
    assert reasons


def test_multiplier_kd_oversold_golden_cross_adds_bonus():
    prev = _row(k=15.0, d=18.0)
    curr = _row(drawdown=0.20, k=22.0, d=20.0)

    mult, reasons = strategy.multiplier(curr, prev)

    assert mult == pytest.approx(2.5)
    assert any("黃金交叉" in r for r in reasons)


def test_multiplier_kd_bonus_disabled_or_missing_prev():
    prev = _row(k=15.0, d=18.0)
    curr = _row(drawdown=0.10, k=22.0, d=20.0)

    mult_no_bonus, _ = strategy.multiplier(curr, prev, kd_bonus=False)
    mult_no_prev, _ = strategy.multiplier(curr, None)

    assert mult_no_bonus == pytest.approx(1.5)
    assert mult_no_prev == pytest.approx(1.5)


def test_multiplier_overheat_reduces_to_half():
    # close / ma52 - 1 = 0.25 > 0.20, k = 85 > 80, drawdown < 10%
    curr = _row(close=25000.0, ma52=20000.0, k=85.0, d=82.0, drawdown=0.02)
    mult, reasons = strategy.multiplier(curr, _row())

    assert mult == pytest.approx(0.5)
    assert any("過熱" in r for r in reasons)


def test_multiplier_overheat_skipped_when_ma52_is_nan_or_disabled():
    curr_nan = _row(close=25000.0, ma52=float("nan"), k=85.0, drawdown=0.02)
    curr_hot = _row(close=25000.0, ma52=20000.0, k=85.0, drawdown=0.02)

    assert strategy.multiplier(curr_nan, _row())[0] == pytest.approx(1.0)
    assert strategy.multiplier(curr_hot, _row(), overheat=False)[0] == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("mult", "expected_prefix"),
    [
        (3.0, "積極加碼"),
        (2.5, "積極加碼"),
        (1.5, "適度加碼"),
        (1.0, "維持定期定額"),
        (0.5, "減碼、保留資金"),
    ],
)
def test_assess_action_labels(mult, expected_prefix):
    curr = _row(close=21000.0, ma13=20500.0, ma26=20000.0, ma52=19000.0, macd_hist=20.0)
    prev = _row(macd_hist=10.0)
    action, pros, cons = strategy.assess(curr, prev, mult)

    assert action.startswith(expected_prefix)
    assert any("多頭排列" in p for p in pros)
    assert not cons


def test_assess_adds_staggered_buy_warning_when_multiple_risks():
    # Below MA52, below MA26, negative expanding MACD histogram -> >= 2 cons
    prev = _row(k=30.0, d=35.0, macd_hist=-10.0)
    curr = _row(close=17000.0, ma13=18000.0, ma26=18500.0, ma52=19000.0, k=18.0, d=25.0, macd_hist=-25.0)

    action, pros, cons = strategy.assess(curr, prev, mult=2.0)

    assert "適度加碼" in action
    assert "建議分次買進" in action
    assert any("超賣區" in p for p in pros)
    assert len(cons) >= 3


def test_assess_detects_overheat_dead_cross():
    prev = _row(k=86.0, d=84.0)
    curr = _row(close=25000.0, ma13=24000.0, ma26=23000.0, ma52=20000.0, k=82.0, d=83.0)

    action, _, cons = strategy.assess(curr, prev, mult=0.5)

    assert action == "減碼、保留資金"
    assert any("高檔死亡交叉" in c for c in cons)
