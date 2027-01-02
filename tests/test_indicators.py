"""Unit tests for twii.indicators."""
import numpy as np
import pandas as pd
import pytest

from twii import config, indicators


def _make_ohlc(closes, spread=50.0, start="2024-01-05"):
    dates = pd.date_range(start=start, periods=len(closes), freq="W-FRI")
    c = pd.Series(closes, index=dates, dtype=float)
    return pd.DataFrame(
        {
            "open": c,
            "high": c + spread,
            "low": c - spread,
            "close": c,
            "volume": 1000.0,
        },
        index=dates,
    )


def test_stoch_monotonic_uptrend_reaches_high_value():
    df = _make_ohlc([100 + i * 10 for i in range(20)], spread=0.0)
    k, d = indicators.stoch(df)

    # First k-1 rows are NaN because rolling window is 14
    assert k.iloc[: config.STOCH_K - 1].isna().all()
    assert k.iloc[-1] == pytest.approx(100.0)
    assert d.iloc[-1] == pytest.approx(100.0)


def test_stoch_monotonic_downtrend_reaches_zero():
    df = _make_ohlc([300 - i * 10 for i in range(20)], spread=0.0)
    k, d = indicators.stoch(df)

    assert k.iloc[-1] == pytest.approx(0.0)
    assert d.iloc[-1] == pytest.approx(0.0)


def test_stoch_midpoint_is_fifty():
    # Constant range [90, 110] with close at 100 -> Stoch K and D should be 50
    df = _make_ohlc([100.0] * 20, spread=10.0)
    k, d = indicators.stoch(df)

    assert k.iloc[-1] == pytest.approx(50.0)
    assert d.iloc[-1] == pytest.approx(50.0)


def test_macd_histogram_equals_dif_minus_signal():
    closes = pd.Series([10000 + i * 50 for i in range(40)], dtype=float)
    dif, sig, hist = indicators.macd(closes)

    assert np.allclose(hist, dif - sig)
    assert dif.iloc[-1] > 0


def test_add_all_columns_immutability_and_drawdown():
    closes = [1000.0] * 55 + [800.0]
    df = _make_ohlc(closes, spread=0.0)
    original_cols = list(df.columns)

    result = indicators.add_all(df)

    # Does not mutate original DataFrame
    assert list(df.columns) == original_cols
    expected_cols = {"k", "d", "macd", "macd_signal", "macd_hist", "ma13", "ma26", "ma52", "high_52w", "drawdown"}
    assert expected_cols.issubset(result.columns)

    # At peak: drawdown == 0; at 800 vs high_52w 1000: drawdown == 0.20
    assert result["drawdown"].iloc[54] == pytest.approx(0.0)
    assert result["high_52w"].iloc[-1] == pytest.approx(1000.0)
    assert result["drawdown"].iloc[-1] == pytest.approx(0.20)
    assert result["ma52"].iloc[51] == pytest.approx(1000.0)
