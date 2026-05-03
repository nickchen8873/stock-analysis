"""Built-in presets (spec section 7).

User-saved presets are kept in memory for now (spec 10.3). Persistence
to a `presets` table is future work.
"""
from __future__ import annotations

from app.schemas import (
    DataPolicyConfig,
    MarketRegimeConfig,
    MomentumConfig,
    PresetSummary,
    ScreenerConfig,
    StrictStartConditions,
    StrictStartConfig,
    TrendConfig,
    UniverseConfig,
)


# 7.1 寬鬆動能掃描
LOOSE_MOMENTUM = PresetSummary(
    key="loose_momentum",
    name="寬鬆動能掃描",
    description="每天至少能找到一些可觀察標的；條件較寬鬆，動能用 OR。",
    config=ScreenerConfig(
        universe=UniverseConfig(
            markets=["TWSE", "TPEx"],
            min_close=5,
            max_close=None,
            min_avg_volume20=500_000,
            min_avg_turnover50=10_000_000,
            exclude_disposition=True,
            exclude_full_delivery=True,
        ),
        trend=TrendConfig(
            close_above_sma60=True,
            sma60_slope_positive=True,
            bull_alignment_required=False,
        ),
        momentum=MomentumConfig(
            mode="or",
            rvol_min=1.2,
            macd_cross_recent_days=10,
        ),
        strict_start=StrictStartConfig(
            enabled=False,
            min_hit_count=2,
            conditions=StrictStartConditions(),
        ),
        market_regime=MarketRegimeConfig(),
        data_policy=DataPolicyConfig(),
    ),
)


# 7.2 嚴謹啟動
STRICT_START = PresetSummary(
    key="strict_start",
    name="嚴謹啟動",
    description="條件較嚴；五個啟動條件至少命中 N 個（預設 N=2），偏少但偶爾有結果。",
    config=ScreenerConfig(
        universe=UniverseConfig(
            markets=["TWSE", "TPEx"],
            min_close=10,
            max_close=None,
            min_avg_volume20=1_000_000,
            min_avg_turnover50=50_000_000,
            exclude_disposition=True,
            exclude_full_delivery=True,
        ),
        trend=TrendConfig(
            close_above_sma60=True,
            sma60_slope_positive=True,
            bull_alignment_required=True,
        ),
        momentum=MomentumConfig(
            mode="or",
            rvol_min=1.2,
            macd_cross_recent_days=10,
        ),
        strict_start=StrictStartConfig(
            enabled=True,
            min_hit_count=2,
            conditions=StrictStartConditions(
                golden_cross=True,
                high_breakout=True,
                adx_rising=True,
                rvol=True,
                macd_cross=True,
            ),
        ),
        market_regime=MarketRegimeConfig(),
        data_policy=DataPolicyConfig(),
    ),
)


BUILTIN_PRESETS: list[PresetSummary] = [LOOSE_MOMENTUM, STRICT_START]


def list_presets() -> list[PresetSummary]:
    return list(BUILTIN_PRESETS)


def find_preset(key: str) -> PresetSummary | None:
    for p in BUILTIN_PRESETS:
        if p.key == key:
            return p
    return None
