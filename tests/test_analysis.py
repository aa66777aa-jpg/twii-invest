"""Unit tests for twii.analysis."""
import pandas as pd
import pytest

from twii import analysis, indicators


def _build_weekly_df(n=120, base=20000.0):
    dates = pd.date_range("2022-01-07", periods=n, freq="W-FRI")
    closes = [base + (i % 15) * 100 - (1500 if 30 <= i <= 40 else 0) for i in range(n)]
    df = pd.DataFrame(
        {
            "open": closes,
            "high": [c + 200 for c in closes],
            "low": [c - 200 for c in closes],
            "close": closes,
            "volume": 1000.0,
        },
        index=dates,
    )
    return indicators.add_all(df)


@pytest.mark.parametrize(
    ("macd_val", "hist_prev", "hist_curr", "expected_bull", "keyword"),
    [
        (500.0, 50.0, 80.0, True, "動能增強"),
        (500.0, 80.0, 50.0, True, "動能放緩"),
        (500.0, -20.0, -40.0, True, "動能轉弱"),
        (-100.0, -20.0, -40.0, False, "長期轉空"),
    ],
)
def test_monthly_trend_all_regimes(macd_val, hist_prev, hist_curr, expected_bull, keyword):
    mdf = pd.DataFrame(
        [
            {"k": 60.0, "d": 55.0, "macd": macd_val, "macd_hist": hist_prev},
            {"k": 65.0, "d": 58.0, "macd": macd_val, "macd_hist": hist_curr},
        ]
    )
    text, bull = analysis.monthly_trend(mdf)

    assert bull is expected_bull
    assert keyword in text


@pytest.mark.parametrize(
    ("dd", "expected"),
    [
        (0.0, (0.0, 0.10)),
        (0.09, (0.0, 0.10)),
        (0.10, (0.10, 0.20)),
        (0.25, (0.20, 0.30)),
        (0.30, (0.30, 1.0)),
        (1.0, (0.30, 1.0)),
    ],
)
def test_drawdown_bucket_boundaries(dd, expected):
    assert analysis._drawdown_bucket(dd) == expected


def test_similar_history_and_triggers_and_multiplier_history():
    df = _build_weekly_df(n=120)

    cond, stats_df, episodes = analysis.similar_history(df)
    assert "回檔" in cond
    assert isinstance(stats_df, pd.DataFrame)
    assert episodes >= 0

    trigger_notes = analysis.triggers(df)
    assert any("52 週高點出現在" in note for note in trigger_notes)
    assert any("過熱降為 0.5x" in note for note in trigger_notes)

    history = analysis.multiplier_history(df, months=6)
    assert len(history) == 6
    assert all(m in {0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5} for _, m in history)


def test_daily_signal_values_and_buy_signals():
    dates = pd.bdate_range("2026-01-02", periods=30)
    closes = [20000.0] * 25 + [19900.0, 19800.0, 19600.0, 19200.0, 18900.0]
    ddf = pd.DataFrame(
        {
            "open": closes,
            "high": [c + 50 for c in closes],
            "low": [c - 50 for c in closes],
            "close": closes,
            "volume": 1000.0,
        },
        index=dates,
    )
    ddf = indicators.add_all(ddf)

    # First trading day of February should compare against January's last close
    feb_days = ddf.index[ddf.index.month == 2]
    first_feb = feb_days[0]
    _, _, _, _, label_first = analysis.signal_values(ddf, first_feb)
    assert label_first == "上月最後收盤"

    # Last day (big drop) should trigger multiple buy signals
    last_day = ddf.index[-1]
    k, vs_base, new_low, base, label = analysis.signal_values(ddf, last_day)
    assert label == "本月第一個交易日收盤"
    assert base == pytest.approx(20000.0)
    assert new_low
    assert analysis.is_signal(k, vs_base, new_low)

    signals, _, _ = analysis.buy_signals(ddf, last_day)
    assert len(signals) >= 2
