"""Technical indicator computation (spec section 5).

Pure functions over pandas Series / DataFrames. Caller decides whether
"close" is raw or adjusted close (spec 4.3 + data_policy.use_adjusted_close).

NaN propagates: when a window doesn't have enough data, the indicator is
NaN at that row. Downstream filters treat NULL/NaN as "condition not met"
without crashing (spec 8.4).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Spec 5.7: tracking window for "recent cross" indicators.
# Most aggressive preset asks for cross within 10 days; 60 trading days
# (~3 months) gives plenty of margin for any future filter setting.
CROSS_LOOKBACK = 60

# Spec 5.2 doesn't specify N for slope. 5 trading days is a stable default
# (1 trading week) and matches common technical analysis practice.
SLOPE_N = 5


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window, min_periods=window).mean()


def slope(series: pd.Series, n: int = SLOPE_N) -> pd.Series:
    return (series - series.shift(n)) / n


def rvol(volume: pd.Series, window: int = 20) -> pd.Series:
    avg = volume.rolling(window=window, min_periods=window).mean()
    return volume / avg


def macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    line = ema_fast - ema_slow
    sig = line.ewm(span=signal, adjust=False).mean()
    hist = line - sig
    return line, sig, hist


def adx(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """Wilder ADX (period 14 by default)."""
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)

    up = high - high.shift(1)
    dn = low.shift(1) - low
    plus_dm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=close.index)
    minus_dm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=close.index)

    alpha = 1.0 / period
    atr = tr.ewm(alpha=alpha, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=alpha, adjust=False).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=alpha, adjust=False).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=alpha, adjust=False).mean()


def rolling_high_close(close: pd.Series, window: int = 252) -> pd.Series:
    """Spec 5.6: 52-week high is close-based, not intraday."""
    return close.rolling(window=window, min_periods=1).max()


def cross_recent_days(a: pd.Series, b: pd.Series, lookback: int = CROSS_LOOKBACK) -> pd.Series:
    """Days since `a` most recently crossed above `b`.

    0  = crossed today
    n  = crossed n days ago
    NaN = no cross within `lookback` window
    """
    crossed = (a > b) & (a.shift(1) <= b.shift(1))
    arr = crossed.fillna(False).to_numpy()
    last = -1
    out = np.full(len(arr), np.nan)
    for i in range(len(arr)):
        if arr[i]:
            last = i
        if last >= 0 and (i - last) <= lookback:
            out[i] = i - last
    return pd.Series(out, index=a.index)


def _bool_or_none(cond: pd.Series, mask: pd.Series) -> pd.Series:
    """Return object Series of True/False/None — None where mask is False."""
    return pd.Series(
        [bool(c) if m else None for c, m in zip(cond, mask)],
        index=cond.index,
        dtype=object,
    )


def compute_all(df: pd.DataFrame) -> pd.DataFrame:
    """Compute every technical_indicators column (except stock_id) for one stock.

    df must have columns: trade_date, close, high, low, volume, turnover_twd.
    Rows must be sorted by trade_date ascending.
    """
    close = df["close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    volume = df["volume"].astype(float)
    turnover = df["turnover_twd"].astype(float)

    sma20 = sma(close, 20)
    sma60 = sma(close, 60)
    sma200 = sma(close, 200)
    sma20_slope = slope(sma20)
    sma60_slope = slope(sma60)
    sma200_slope = slope(sma200)

    avg_vol20 = volume.rolling(20, min_periods=20).mean()
    avg_vol50 = volume.rolling(50, min_periods=50).mean()
    avg_turnover50 = turnover.rolling(50, min_periods=50).mean()

    rvol20 = volume / avg_vol20

    adx14 = adx(high, low, close, 14)
    adx14_slope = slope(adx14)

    macd_line, signal_line, hist = macd(close)

    high_52w = rolling_high_close(close, 252)

    high_63 = close.rolling(63, min_periods=63).max()
    is_n_day_high_63 = _bool_or_none(close >= high_63, high_63.notna() & close.notna())
    ma20_above_60 = _bool_or_none(sma20 > sma60, sma20.notna() & sma60.notna())
    ma60_above_200 = _bool_or_none(sma60 > sma200, sma60.notna() & sma200.notna())

    ma20_cross_60_days = cross_recent_days(sma20, sma60)
    macd_cross_signal_days = cross_recent_days(macd_line, signal_line)

    return pd.DataFrame(
        {
            "trade_date": df["trade_date"].values,
            "sma20": sma20.values,
            "sma60": sma60.values,
            "sma200": sma200.values,
            "sma20_slope": sma20_slope.values,
            "sma60_slope": sma60_slope.values,
            "sma200_slope": sma200_slope.values,
            "avg_volume20": avg_vol20.values,
            "avg_volume50": avg_vol50.values,
            "avg_turnover50": avg_turnover50.values,
            "rvol20": rvol20.values,
            "adx14": adx14.values,
            "adx14_slope": adx14_slope.values,
            "macd": macd_line.values,
            "macd_signal": signal_line.values,
            "macd_hist": hist.values,
            "high_52w": high_52w.values,
            "is_n_day_high_63": is_n_day_high_63.values,
            "ma20_above_60": ma20_above_60.values,
            "ma60_above_200": ma60_above_200.values,
            "ma20_cross_60_recent_days": ma20_cross_60_days.values,
            "macd_cross_signal_recent_days": macd_cross_signal_days.values,
        }
    )
