"""Screener — apply v2 config to the latest indicator snapshot.

Spec sections: 6 (config), 7 (presets), 8 (validation), 10.1 (response).

`evaluate(df, config)` is the pure core; `run_screener(session, ...)`
loads a snapshot from PostgreSQL and orchestrates everything.
"""
from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import DailyPrice, Stock, TechnicalIndicator
from app.schemas import (
    MomentumConfig,
    ScreenerConfig,
    ScreenerItem,
    ScreenerResult,
    StrictStartConfig,
    StrictStartFlags,
    TrendConfig,
    UniverseConfig,
)

# Spec 7.2 — fixed thresholds inside 嚴謹啟動 5 個啟動條件
GOLDEN_CROSS_MAX_DAYS = 10
NEAR_52W_HIGH_RATIO = 0.9
ADX_MIN = 20.0
RVOL_MIN_STRICT = 1.3
MACD_CROSS_MAX_DAYS = 10


# ---------- snapshot loading ----------


def latest_indicator_date(session: Session) -> date | None:
    row = session.execute(
        select(TechnicalIndicator.trade_date)
        .order_by(TechnicalIndicator.trade_date.desc())
        .limit(1)
    ).first()
    return row[0] if row else None


def load_snapshot(session: Session, as_of: date) -> pd.DataFrame:
    stmt = (
        select(
            Stock.id.label("stock_id"),
            Stock.symbol,
            Stock.name_zh,
            Stock.market,
            DailyPrice.close_px.label("close"),
            TechnicalIndicator.sma20,
            TechnicalIndicator.sma60,
            TechnicalIndicator.sma200,
            TechnicalIndicator.sma60_slope,
            TechnicalIndicator.avg_volume20,
            TechnicalIndicator.avg_turnover50,
            TechnicalIndicator.rvol20,
            TechnicalIndicator.adx14,
            TechnicalIndicator.adx14_slope,
            TechnicalIndicator.macd_cross_signal_recent_days,
            TechnicalIndicator.ma20_cross_60_recent_days,
            TechnicalIndicator.high_52w,
            TechnicalIndicator.is_n_day_high_63,
            TechnicalIndicator.ma20_above_60,
            TechnicalIndicator.ma60_above_200,
        )
        .join(
            DailyPrice,
            and_(DailyPrice.stock_id == Stock.id, DailyPrice.trade_date == as_of),
        )
        .join(
            TechnicalIndicator,
            and_(
                TechnicalIndicator.stock_id == Stock.id,
                TechnicalIndicator.trade_date == as_of,
            ),
        )
        .where(Stock.is_active.is_(True))
    )
    rows = session.execute(stmt).mappings().all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([dict(r) for r in rows])
    # Use pd.isna everywhere — pandas auto-coerces None to NaN inside
    # numeric columns (spec 8.4: NaN/NULL must not crash).
    for col in (
        "close", "sma20", "sma60", "sma200", "sma60_slope",
        "avg_volume20", "avg_turnover50", "rvol20",
        "adx14", "adx14_slope", "high_52w",
    ):
        df[col] = df[col].map(lambda v: None if pd.isna(v) else float(v))
    for col in ("macd_cross_signal_recent_days", "ma20_cross_60_recent_days"):
        df[col] = df[col].map(lambda v: None if pd.isna(v) else int(v))
    return df


# ---------- pure filter functions ----------


def _eval_universe(df: pd.DataFrame, cfg: UniverseConfig) -> pd.Series:
    mask = pd.Series(True, index=df.index)
    if cfg.markets:
        mask &= df["market"].isin(cfg.markets)
    if cfg.min_close is not None:
        mask &= df["close"].fillna(-1.0).ge(cfg.min_close)
    if cfg.max_close is not None:
        mask &= df["close"].fillna(float("inf")).le(cfg.max_close)
    if cfg.min_avg_volume20 is not None:
        mask &= df["avg_volume20"].fillna(-1.0).ge(cfg.min_avg_volume20)
    if cfg.min_avg_turnover50 is not None:
        mask &= df["avg_turnover50"].fillna(-1.0).ge(cfg.min_avg_turnover50)
    # exclude_disposition / exclude_full_delivery 尚未接資料來源 → no-op
    return mask


def _eval_trend(df: pd.DataFrame, cfg: TrendConfig) -> pd.Series:
    mask = pd.Series(True, index=df.index)
    if cfg.close_above_sma60:
        mask &= (df["close"] > df["sma60"]).fillna(False)
    if cfg.sma60_slope_positive:
        mask &= (df["sma60_slope"] > 0).fillna(False)
    if cfg.bull_alignment_required:
        mask &= ((df["sma20"] > df["sma60"]) & (df["sma60"] > df["sma200"])).fillna(False)
    return mask


def _eval_momentum(df: pd.DataFrame, cfg: MomentumConfig) -> pd.Series:
    rvol_ok = (df["rvol20"] >= cfg.rvol_min).fillna(False)
    macd_ok = df["macd_cross_signal_recent_days"].map(
        lambda v: False if pd.isna(v) else v <= cfg.macd_cross_recent_days
    )
    if cfg.mode == "and":
        return rvol_ok & macd_ok
    return rvol_ok | macd_ok


def _strict_hits(df: pd.DataFrame, cfg: StrictStartConfig) -> tuple[pd.DataFrame, list[str]]:
    enabled: list[str] = []
    cols: dict[str, pd.Series] = {}
    if cfg.conditions.golden_cross:
        enabled.append("golden_cross")
        cols["golden_cross"] = df["ma20_cross_60_recent_days"].map(
            lambda v: False if pd.isna(v) else v <= GOLDEN_CROSS_MAX_DAYS
        )
    if cfg.conditions.high_breakout:
        enabled.append("high_breakout")
        is_high_63 = df["is_n_day_high_63"].map(lambda v: False if pd.isna(v) else bool(v))
        near_52w = (df["close"] >= NEAR_52W_HIGH_RATIO * df["high_52w"]).fillna(False)
        cols["high_breakout"] = is_high_63 | near_52w
    if cfg.conditions.adx_rising:
        enabled.append("adx_rising")
        cols["adx_rising"] = (
            (df["adx14"] >= ADX_MIN) & (df["adx14_slope"] > 0)
        ).fillna(False)
    if cfg.conditions.rvol:
        enabled.append("rvol")
        cols["rvol"] = (df["rvol20"] >= RVOL_MIN_STRICT).fillna(False)
    if cfg.conditions.macd_cross:
        enabled.append("macd_cross")
        cols["macd_cross"] = df["macd_cross_signal_recent_days"].map(
            lambda v: False if pd.isna(v) else v <= MACD_CROSS_MAX_DAYS
        )
    hits = pd.DataFrame(cols, index=df.index) if cols else pd.DataFrame(index=df.index)
    return hits, enabled


def evaluate(df: pd.DataFrame, config: ScreenerConfig) -> pd.DataFrame:
    """Apply every filter. Adds 'pass' (bool) and 'strict_hit_count' (int) columns."""
    if df.empty:
        return df.assign(
            **{
                "pass": pd.Series(dtype=bool),
                "strict_hit_count": pd.Series(dtype="int64"),
            }
        )

    mask = pd.Series(True, index=df.index)
    mask &= _eval_universe(df, config.universe)
    mask &= _eval_trend(df, config.trend)
    mask &= _eval_momentum(df, config.momentum)

    hits, enabled = _strict_hits(df, config.strict_start)
    hit_count = (
        hits.sum(axis=1).astype(int)
        if not hits.empty
        else pd.Series(0, index=df.index, dtype="int64")
    )

    if config.strict_start.enabled:
        if not enabled:
            # spec 8.1: 啟動條件全沒勾 → 後端不可把這當作嚴謹啟動 → 0 檔
            mask = pd.Series(False, index=df.index)
        else:
            # spec 8.2: clamp min_hit_count 到實際啟用數
            n = min(config.strict_start.min_hit_count, len(enabled))
            if n > 0:
                mask &= hit_count >= n

    return df.assign(**{"pass": mask, "strict_hit_count": hit_count})


# ---------- entrypoint ----------


def _opt_float(v) -> float | None:
    return None if v is None or pd.isna(v) else float(v)


def _opt_int(v) -> int | None:
    return None if v is None or pd.isna(v) else int(v)


def _opt_bool(v) -> bool | None:
    return None if v is None or pd.isna(v) else bool(v)


def _near_52w(close: float | None, high_52w: float | None) -> bool | None:
    if close is None or high_52w is None or high_52w == 0:
        return None
    return close >= NEAR_52W_HIGH_RATIO * high_52w


def run_screener(
    session: Session, config: ScreenerConfig, as_of: date | None
) -> ScreenerResult:
    resolved = as_of or latest_indicator_date(session)
    if resolved is None:
        return ScreenerResult(as_of=as_of, count=0, items=[])

    df = load_snapshot(session, resolved)
    if df.empty:
        return ScreenerResult(as_of=resolved, count=0, items=[])

    out = evaluate(df, config)
    selected = out[out["pass"]].copy()
    selected = selected.sort_values(
        by=["strict_hit_count", "symbol"], ascending=[False, True]
    )

    # iterrows() unifies dtype per row, which can re-promote our None back
    # to float NaN. Use itertuples + opt_* helpers to keep types clean.
    items: list[ScreenerItem] = []
    for row in selected.itertuples(index=False):
        d = row._asdict()
        close = _opt_float(d["close"])
        items.append(
            ScreenerItem(
                symbol=d["symbol"],
                name=d["name_zh"],
                market=d["market"],
                close=close,
                sma20=_opt_float(d["sma20"]),
                sma60=_opt_float(d["sma60"]),
                sma200=_opt_float(d["sma200"]),
                rvol20=_opt_float(d["rvol20"]),
                adx14=_opt_float(d["adx14"]),
                macd_cross_signal_recent_days=_opt_int(d["macd_cross_signal_recent_days"]),
                ma20_cross_60_recent_days=_opt_int(d["ma20_cross_60_recent_days"]),
                flags=StrictStartFlags(
                    strict_start_hit_count=int(d["strict_hit_count"]),
                    is_n_day_high_63=_opt_bool(d["is_n_day_high_63"]),
                    near_52w_high=_near_52w(close, _opt_float(d["high_52w"])),
                ),
            )
        )

    return ScreenerResult(as_of=resolved, count=len(items), items=items)
