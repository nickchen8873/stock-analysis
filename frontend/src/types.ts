// Mirror of backend/app/schemas.py — keep in sync.

export type MomentumMode = 'and' | 'or'
export type MissingMethod = 'ffill' | 'drop'

export interface UniverseConfig {
  markets: string[]
  min_close: number | null
  max_close: number | null
  min_avg_volume20: number | null
  min_avg_turnover50: number | null
  exclude_disposition: boolean
  exclude_full_delivery: boolean
}

export interface TrendConfig {
  close_above_sma60: boolean
  sma60_slope_positive: boolean
  bull_alignment_required: boolean
}

export interface MomentumConfig {
  mode: MomentumMode
  rvol_min: number
  macd_cross_recent_days: number
}

export interface StrictStartConditions {
  golden_cross: boolean
  high_breakout: boolean
  adx_rising: boolean
  rvol: boolean
  macd_cross: boolean
}

export interface StrictStartConfig {
  enabled: boolean
  min_hit_count: number
  conditions: StrictStartConditions
}

export interface MarketRegimeConfig {
  use_200dma_filter: boolean
  use_10month_ma_filter: boolean
}

export interface DataPolicyConfig {
  use_adjusted_close: boolean
  missing_method: MissingMethod
}

export interface ScreenerConfig {
  universe: UniverseConfig
  trend: TrendConfig
  momentum: MomentumConfig
  strict_start: StrictStartConfig
  market_regime: MarketRegimeConfig
  data_policy: DataPolicyConfig
}

export interface ScreenerRequest {
  config: ScreenerConfig
  as_of: string | null
}

export interface StrictStartFlags {
  strict_start_hit_count: number
  is_n_day_high_63: boolean | null
  near_52w_high: boolean | null
}

export interface ScreenerItem {
  symbol: string
  name: string
  market: string
  close: number | null
  sma20: number | null
  sma60: number | null
  sma200: number | null
  rvol20: number | null
  adx14: number | null
  macd_cross_signal_recent_days: number | null
  ma20_cross_60_recent_days: number | null
  flags: StrictStartFlags
}

export interface ScreenerResult {
  as_of: string | null
  count: number
  items: ScreenerItem[]
}

export interface PresetSummary {
  key: string
  name: string
  description: string
  config: ScreenerConfig
}

export function defaultConfig(): ScreenerConfig {
  return {
    universe: {
      markets: ['TWSE', 'TPEx'],
      min_close: null,
      max_close: null,
      min_avg_volume20: null,
      min_avg_turnover50: null,
      exclude_disposition: true,
      exclude_full_delivery: true,
    },
    trend: {
      close_above_sma60: true,
      sma60_slope_positive: true,
      bull_alignment_required: false,
    },
    momentum: {
      mode: 'or',
      rvol_min: 1.2,
      macd_cross_recent_days: 10,
    },
    strict_start: {
      enabled: false,
      min_hit_count: 2,
      conditions: {
        golden_cross: true,
        high_breakout: true,
        adx_rising: true,
        rvol: true,
        macd_cross: true,
      },
    },
    market_regime: {
      use_200dma_filter: false,
      use_10month_ma_filter: false,
    },
    data_policy: {
      use_adjusted_close: true,
      missing_method: 'ffill',
    },
  }
}
