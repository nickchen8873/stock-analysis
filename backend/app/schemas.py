"""v2 config schema (spec section 6) and screener response (spec 10.1)."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- v2 config ---


class UniverseConfig(_Strict):
    markets: list[str] = Field(default_factory=lambda: ["TWSE", "TPEx"])
    min_close: float | None = None
    max_close: float | None = None
    min_avg_volume20: float | None = None
    min_avg_turnover50: float | None = None
    exclude_disposition: bool = True
    exclude_full_delivery: bool = True


class TrendConfig(_Strict):
    close_above_sma60: bool = True
    sma60_slope_positive: bool = True
    bull_alignment_required: bool = False


class MomentumConfig(_Strict):
    mode: Literal["and", "or"] = "or"
    rvol_min: float = 1.2
    macd_cross_recent_days: int = 10


class StrictStartConditions(_Strict):
    golden_cross: bool = True
    high_breakout: bool = True
    adx_rising: bool = True
    rvol: bool = True
    macd_cross: bool = True


class StrictStartConfig(_Strict):
    enabled: bool = False
    min_hit_count: int = 2
    conditions: StrictStartConditions = Field(default_factory=StrictStartConditions)


class MarketRegimeConfig(_Strict):
    use_200dma_filter: bool = False
    use_10month_ma_filter: bool = False


class DataPolicyConfig(_Strict):
    use_adjusted_close: bool = True
    missing_method: Literal["ffill", "drop"] = "ffill"


class ScreenerConfig(_Strict):
    universe: UniverseConfig = Field(default_factory=UniverseConfig)
    trend: TrendConfig = Field(default_factory=TrendConfig)
    momentum: MomentumConfig = Field(default_factory=MomentumConfig)
    strict_start: StrictStartConfig = Field(default_factory=StrictStartConfig)
    market_regime: MarketRegimeConfig = Field(default_factory=MarketRegimeConfig)
    data_policy: DataPolicyConfig = Field(default_factory=DataPolicyConfig)


# --- screener I/O ---


class ScreenerRequest(_Strict):
    config: ScreenerConfig
    as_of: date | None = None


class StrictStartFlags(_Strict):
    strict_start_hit_count: int
    is_n_day_high_63: bool | None
    near_52w_high: bool | None


class ScreenerItem(_Strict):
    symbol: str
    name: str
    market: str
    close: float | None
    sma20: float | None
    sma60: float | None
    sma200: float | None
    rvol20: float | None
    adx14: float | None
    macd_cross_signal_recent_days: int | None
    ma20_cross_60_recent_days: int | None
    flags: StrictStartFlags


class ScreenerResult(_Strict):
    as_of: date | None
    count: int
    items: list[ScreenerItem]


# --- presets ---


class PresetSummary(_Strict):
    key: str
    name: str
    description: str
    config: ScreenerConfig


class PresetSaveRequest(_Strict):
    key: str
    name: str
    description: str = ""
    config: ScreenerConfig
