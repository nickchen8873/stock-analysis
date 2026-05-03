"""Unit tests for app.indicators (spec section 5 + 12.2)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from app.indicators import (
    adx,
    compute_all,
    cross_recent_days,
    macd,
    rolling_high_close,
    rvol,
    sma,
    slope,
)


def _linear_df(n: int = 300, start: float = 100.0, step: float = 1.0) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=n, freq="B").date
    close = pd.Series([start + i * step for i in range(n)])
    high = close + 0.5
    low = close - 0.5
    volume = pd.Series([1000.0 + (i % 10) * 100 for i in range(n)])
    turnover = volume * close
    return pd.DataFrame(
        {
            "trade_date": dates,
            "close": close,
            "high": high,
            "low": low,
            "volume": volume,
            "turnover_twd": turnover,
        }
    )


# --- 5.1 SMA ---


def test_sma_simple():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    out = sma(s, 3)
    assert math.isnan(out.iloc[0])
    assert math.isnan(out.iloc[1])
    assert out.iloc[2] == 2.0
    assert out.iloc[3] == 3.0
    assert out.iloc[4] == 4.0


# --- 5.2 slope ---


def test_slope_positive_in_uptrend():
    s = pd.Series(range(20), dtype=float)
    out = slope(s, n=5)
    assert math.isnan(out.iloc[4])
    # (10 - 5) / 5 = 1.0
    assert out.iloc[10] == 1.0


# --- 5.3 RVOL ---


def test_rvol_basic():
    v = pd.Series([100.0] * 19 + [200.0])
    out = rvol(v, window=20)
    expected_avg = (100.0 * 19 + 200.0) / 20
    assert pytest.approx(out.iloc[19]) == 200.0 / expected_avg


# --- 5.5 MACD ---


def test_macd_hist_equals_macd_minus_signal():
    s = pd.Series(np.linspace(100, 200, 100))
    line, sig, hist = macd(s)
    diff = (hist - (line - sig)).dropna()
    assert (diff.abs() < 1e-9).all()


# --- 5.4 ADX ---


def test_adx_finite_in_uptrend():
    df = _linear_df(80)
    out = adx(df["high"], df["low"], df["close"], 14)
    last = out.iloc[-1]
    assert math.isfinite(last)
    assert last > 0


# --- 5.6 52w high (close) ---


def test_rolling_high_close_uses_close_only():
    close = pd.Series([10.0, 12.0, 11.0, 13.0, 9.0])
    out = rolling_high_close(close, window=3)
    assert out.iloc[0] == 10.0
    assert out.iloc[1] == 12.0
    assert out.iloc[2] == 12.0
    assert out.iloc[3] == 13.0
    assert out.iloc[4] == 13.0


# --- 5.7 cross recent days ---


def test_cross_recent_days_zero_on_cross_day():
    a = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    b = pd.Series([3.0, 3.0, 3.0, 3.0, 3.0])
    # cross occurs at i=3 (a=3 not > b=3, then a=4 > b=3)
    out = cross_recent_days(a, b, lookback=10)
    assert math.isnan(out.iloc[0])
    assert math.isnan(out.iloc[2])
    assert out.iloc[3] == 0
    assert out.iloc[4] == 1


def test_cross_recent_days_lookback_window():
    # cross at index 1, then no further crosses
    a = pd.Series([1.0] + [4.0] * 51)
    b = pd.Series([2.0] * 52)
    out = cross_recent_days(a, b, lookback=10)
    assert out.iloc[1] == 0
    assert out.iloc[11] == 10
    assert math.isnan(out.iloc[12])  # 11 days ago, beyond lookback


def test_cross_recent_days_takes_most_recent():
    # two crosses, 6 days apart; most recent should win
    a = pd.Series([1.0, 4.0, 1.0, 4.0])
    b = pd.Series([2.0, 2.0, 2.0, 2.0])
    out = cross_recent_days(a, b, lookback=10)
    assert out.iloc[1] == 0
    assert out.iloc[2] == 1
    assert out.iloc[3] == 0  # new cross today


# --- compute_all (spec 12.2) ---


def test_compute_all_columns_present():
    df = _linear_df(300)
    out = compute_all(df)
    required = {
        "trade_date",
        "sma20", "sma60", "sma200",
        "sma20_slope", "sma60_slope", "sma200_slope",
        "avg_volume20", "avg_volume50", "avg_turnover50",
        "rvol20",
        "adx14", "adx14_slope",
        "macd", "macd_signal", "macd_hist",
        "high_52w",
        "is_n_day_high_63",
        "ma20_above_60", "ma60_above_200",
        "ma20_cross_60_recent_days", "macd_cross_signal_recent_days",
    }
    assert required.issubset(set(out.columns))


def test_compute_all_macd_hist_consistency():
    df = _linear_df(300)
    out = compute_all(df)
    diff = (out["macd_hist"] - (out["macd"] - out["macd_signal"])).abs().max()
    assert diff < 1e-9


def test_compute_all_ma_above_consistency_in_uptrend():
    df = _linear_df(300)
    out = compute_all(df)
    last = out.iloc[-1]
    assert last["ma20_above_60"] is True
    assert last["ma60_above_200"] is True
    assert last["sma20"] > last["sma60"] > last["sma200"]


def test_compute_all_rvol_nonnegative():
    df = _linear_df(300)
    out = compute_all(df)
    rvol_clean = out["rvol20"].dropna()
    assert (rvol_clean >= 0).all()


def test_compute_all_slope_positive_in_uptrend():
    df = _linear_df(300)
    out = compute_all(df)
    last = out.iloc[-1]
    assert last["sma20_slope"] > 0
    assert last["sma60_slope"] > 0
    assert last["sma200_slope"] > 0


def test_compute_all_handles_short_series():
    # 30 rows: sma60/sma200 should all be NaN, no crash
    df = _linear_df(30)
    out = compute_all(df)
    assert out["sma60"].isna().all()
    assert out["sma200"].isna().all()
    # sma20 has values from index 19 onwards
    assert not pd.isna(out["sma20"].iloc[19])


def test_compute_all_is_n_day_high_63():
    # Construct a series where last bar is the 63-day high
    n = 100
    close = pd.Series([100.0] * (n - 1) + [200.0])
    df = pd.DataFrame(
        {
            "trade_date": pd.date_range("2024-01-01", periods=n, freq="B").date,
            "close": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "volume": pd.Series([1000.0] * n),
            "turnover_twd": close * 1000.0,
        }
    )
    out = compute_all(df)
    assert out["is_n_day_high_63"].iloc[-1] is True
    # Earlier rows where high_63 is defined: close == 100 == max → True
    assert out["is_n_day_high_63"].iloc[80] is True
