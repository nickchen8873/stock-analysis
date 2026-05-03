"""Unit tests for app.screener (spec 6, 7, 8.1, 8.2, 8.4, 12.3)."""
from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.presets import LOOSE_MOMENTUM, STRICT_START, find_preset, list_presets
from app.schemas import ScreenerConfig
from app.screener import evaluate

COLS = [
    "stock_id", "symbol", "name_zh", "market",
    "close",
    "sma20", "sma60", "sma200", "sma60_slope",
    "avg_volume20", "avg_turnover50",
    "rvol20",
    "adx14", "adx14_slope",
    "macd_cross_signal_recent_days", "ma20_cross_60_recent_days",
    "high_52w",
    "is_n_day_high_63", "ma20_above_60", "ma60_above_200",
]


def _row(**overrides):
    base = {
        "stock_id": 1, "symbol": "0001", "name_zh": "Test", "market": "TWSE",
        "close": 100.0,
        "sma20": 95.0, "sma60": 90.0, "sma200": 80.0, "sma60_slope": 0.5,
        "avg_volume20": 5_000_000.0, "avg_turnover50": 100_000_000.0,
        "rvol20": 1.5,
        "adx14": 25.0, "adx14_slope": 0.3,
        "macd_cross_signal_recent_days": 5,
        "ma20_cross_60_recent_days": 8,
        "high_52w": 110.0,
        "is_n_day_high_63": True,
        "ma20_above_60": True,
        "ma60_above_200": True,
    }
    base.update(overrides)
    return base


def _df(rows):
    return pd.DataFrame(rows, columns=COLS)


# --- universe ---


def test_universe_min_close_blocks_low_price():
    # sma60 must be below close so trend filter doesn't also reject B
    df = _df([
        _row(symbol="A", close=4.0, sma60=2.0),
        _row(symbol="B", close=20.0, sma60=15.0),
    ])
    out = evaluate(df, LOOSE_MOMENTUM.config)  # min_close = 5
    passed = set(out[out["pass"]]["symbol"])
    assert "A" not in passed and "B" in passed


def test_universe_market_filter():
    df = _df([_row(symbol="A", market="TWSE"), _row(symbol="B", market="OTHER")])
    out = evaluate(df, LOOSE_MOMENTUM.config)
    passed = set(out[out["pass"]]["symbol"])
    assert "A" in passed and "B" not in passed


# --- trend ---


def test_trend_close_above_sma60_required():
    df = _df([
        _row(symbol="A", close=80.0, sma60=90.0),
        _row(symbol="B", close=100.0, sma60=90.0),
    ])
    out = evaluate(df, LOOSE_MOMENTUM.config)
    passed = set(out[out["pass"]]["symbol"])
    assert "A" not in passed and "B" in passed


def test_trend_bull_alignment():
    cfg = LOOSE_MOMENTUM.config.model_copy(deep=True)
    cfg.trend.bull_alignment_required = True
    df = _df([
        _row(symbol="A", sma20=100, sma60=90, sma200=80),  # aligned
        _row(symbol="B", sma20=80, sma60=90, sma200=100),  # inverted
    ])
    out = evaluate(df, cfg)
    passed = set(out[out["pass"]]["symbol"])
    assert "A" in passed and "B" not in passed


# --- momentum (spec 12.3 AND/OR) ---


def test_momentum_or_mode():
    cfg = LOOSE_MOMENTUM.config.model_copy(deep=True)
    cfg.momentum.mode = "or"
    cfg.momentum.rvol_min = 1.5
    cfg.momentum.macd_cross_recent_days = 5
    df = _df([
        _row(symbol="A", rvol20=2.0, macd_cross_signal_recent_days=20),  # rvol only
        _row(symbol="B", rvol20=0.8, macd_cross_signal_recent_days=3),   # macd only
        _row(symbol="C", rvol20=0.8, macd_cross_signal_recent_days=20),  # neither
    ])
    out = evaluate(df, cfg)
    passed = set(out[out["pass"]]["symbol"])
    assert {"A", "B"} <= passed and "C" not in passed


def test_momentum_and_mode():
    cfg = LOOSE_MOMENTUM.config.model_copy(deep=True)
    cfg.momentum.mode = "and"
    cfg.momentum.rvol_min = 1.5
    cfg.momentum.macd_cross_recent_days = 5
    df = _df([
        _row(symbol="A", rvol20=2.0, macd_cross_signal_recent_days=20),  # rvol only
        _row(symbol="B", rvol20=2.0, macd_cross_signal_recent_days=3),   # both
        _row(symbol="C", rvol20=0.8, macd_cross_signal_recent_days=3),   # macd only
    ])
    out = evaluate(df, cfg)
    passed = set(out[out["pass"]]["symbol"])
    assert passed == {"B"}


# --- strict_start (spec 8.1, 8.2) ---


def test_strict_start_disabled_does_not_filter():
    df = _df([_row(symbol="A")])
    out = evaluate(df, LOOSE_MOMENTUM.config)  # strict_start.enabled = False
    assert out["pass"].iloc[0]


def test_strict_start_8_1_no_conditions_returns_zero():
    """spec 8.1: 啟動條件全沒勾 → 後端不可把這當作嚴謹啟動。"""
    cfg = STRICT_START.config.model_copy(deep=True)
    cfg.strict_start.conditions.golden_cross = False
    cfg.strict_start.conditions.high_breakout = False
    cfg.strict_start.conditions.adx_rising = False
    cfg.strict_start.conditions.rvol = False
    cfg.strict_start.conditions.macd_cross = False
    df = _df([_row(symbol="A")])
    out = evaluate(df, cfg)
    assert not out["pass"].any()


def test_strict_start_8_2_min_hit_count_clamped():
    """spec 8.2: min_hit_count > enabled_count → clamp 到 enabled_count。"""
    cfg = STRICT_START.config.model_copy(deep=True)
    cfg.strict_start.conditions.golden_cross = True
    cfg.strict_start.conditions.high_breakout = True
    cfg.strict_start.conditions.adx_rising = False
    cfg.strict_start.conditions.rvol = False
    cfg.strict_start.conditions.macd_cross = False
    cfg.strict_start.min_hit_count = 999  # absurd → clamp to 2
    df = _df([_row(symbol="A")])
    out = evaluate(df, cfg)
    assert out["pass"].iloc[0]
    assert out["strict_hit_count"].iloc[0] == 2


def test_strict_start_hit_count_correct():
    cfg = STRICT_START.config
    df = _df([
        _row(symbol="HIT2",
             close=120, high_52w=300,           # near_52w = 0.4 → fail high_breakout
             ma20_cross_60_recent_days=20,      # > 10 → fail golden_cross
             macd_cross_signal_recent_days=20,  # > 10 → fail macd_cross
             is_n_day_high_63=False,
             rvol20=1.5,                        # >=1.3 → hit rvol
             adx14=25, adx14_slope=0.5),         # >=20 & rising → hit adx
    ])
    out = evaluate(df, cfg)
    assert out["strict_hit_count"].iloc[0] == 2
    assert out["pass"].iloc[0]  # 2 >= min_hit_count=2


# --- spec 8.4 NaN / NULL handling ---


def test_nan_handling_does_not_crash_and_excludes():
    df = _df([
        _row(symbol="OK"),
        _row(
            symbol="NaN",
            sma60=None, sma60_slope=None, rvol20=None,
            macd_cross_signal_recent_days=None, close=None,
        ),
    ])
    out = evaluate(df, LOOSE_MOMENTUM.config)
    passed = set(out[out["pass"]]["symbol"])
    assert "OK" in passed
    assert "NaN" not in passed


def test_empty_dataframe_no_crash():
    out = evaluate(pd.DataFrame(columns=COLS), LOOSE_MOMENTUM.config)
    assert out.empty


# --- presets ---


def test_builtin_presets_present():
    keys = {p.key for p in list_presets()}
    assert keys == {"loose_momentum", "strict_start"}


def test_find_preset_unknown_returns_none():
    assert find_preset("nope") is None


def test_strict_start_preset_matches_spec_7_2():
    p = STRICT_START.config
    assert p.universe.min_close == 10
    assert p.universe.min_avg_volume20 == 1_000_000
    assert p.universe.min_avg_turnover50 == 50_000_000
    assert p.trend.close_above_sma60 is True
    assert p.trend.sma60_slope_positive is True
    assert p.trend.bull_alignment_required is True
    assert p.strict_start.enabled is True
    assert p.strict_start.min_hit_count == 2
    assert all(getattr(p.strict_start.conditions, n) for n in
               ("golden_cross", "high_breakout", "adx_rising", "rvol", "macd_cross"))


def test_loose_momentum_preset_matches_spec_7_1():
    p = LOOSE_MOMENTUM.config
    assert p.universe.min_close == 5
    assert p.universe.min_avg_volume20 == 500_000
    assert p.universe.min_avg_turnover50 == 10_000_000
    assert p.trend.bull_alignment_required is False
    assert p.momentum.mode == "or"
    assert p.momentum.rvol_min == 1.2
    assert p.momentum.macd_cross_recent_days == 10
    assert p.strict_start.enabled is False


# --- HTTP routers ---


@pytest.fixture
def client():
    return TestClient(app)


def test_get_presets_endpoint(client):
    r = client.get("/api/presets")
    assert r.status_code == 200
    keys = [p["key"] for p in r.json()]
    assert "loose_momentum" in keys
    assert "strict_start" in keys


def test_screener_run_with_no_data_for_old_date(client):
    """Use a date that pre-dates any seeded data → 0 results, 200 OK,
    independent of whatever's currently in the DB (e.g. seed_demo)."""
    body = {
        "config": ScreenerConfig().model_dump(mode="json"),
        "as_of": "1970-01-01",
    }
    r = client.post("/api/screener/run", json=body)
    assert r.status_code == 200
    payload = r.json()
    assert payload["count"] == 0
    assert payload["items"] == []


def test_screener_rejects_extra_fields(client):
    """spec 防呆: ScreenerConfig has extra='forbid'."""
    body = {"config": {"unknown_section": {}}, "as_of": None}
    r = client.post("/api/screener/run", json=body)
    assert r.status_code == 422
