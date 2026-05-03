"""Recompute technical_indicators for active stocks.

Reads daily_prices from PostgreSQL, runs `app.indicators.compute_all` per
stock, and upserts into technical_indicators (idempotent — re-running
overwrites the same rows).

Usage (from backend/):
    python -m scripts.compute_indicators
    python -m scripts.compute_indicators --symbol 2330
    python -m scripts.compute_indicators --no-adj-close
"""
from __future__ import annotations

import argparse
import functools
import sys

import pandas as pd

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
print = functools.partial(print, flush=True)  # noqa: A001 — visible progress under tee
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import SessionLocal
from app.indicators import compute_all
from app.models import DailyPrice, Stock, TechnicalIndicator

NUMERIC_COLS = (
    "sma20", "sma60", "sma200",
    "sma20_slope", "sma60_slope", "sma200_slope",
    "avg_volume20", "avg_volume50", "avg_turnover50",
    "rvol20", "adx14", "adx14_slope",
    "macd", "macd_signal", "macd_hist",
    "high_52w",
)
BOOL_COLS = ("is_n_day_high_63", "ma20_above_60", "ma60_above_200")
INT_COLS = ("ma20_cross_60_recent_days", "macd_cross_signal_recent_days")


def _to_f(v):
    return None if v is None else float(v)


def _pick_close(row: DailyPrice, use_adj: bool) -> float | None:
    if use_adj and row.adj_close_px is not None:
        return float(row.adj_close_px)
    return None if row.close_px is None else float(row.close_px)


def _row_payload(row: pd.Series, stock_id: int) -> dict:
    payload: dict = {"stock_id": stock_id, "trade_date": row["trade_date"]}
    for c in NUMERIC_COLS:
        v = row[c]
        payload[c] = None if pd.isna(v) else float(v)
    for c in BOOL_COLS:
        v = row[c]
        payload[c] = None if v is None else bool(v)
    for c in INT_COLS:
        v = row[c]
        payload[c] = None if pd.isna(v) else int(v)
    return payload


def compute_for_stock(session, stock: Stock, use_adj_close: bool = True) -> int:
    rows = (
        session.execute(
            select(DailyPrice)
            .where(DailyPrice.stock_id == stock.id)
            .order_by(DailyPrice.trade_date.asc())
        )
        .scalars()
        .all()
    )
    if not rows:
        return 0

    df = pd.DataFrame(
        [
            {
                "trade_date": r.trade_date,
                "close": _pick_close(r, use_adj_close),
                "high": _to_f(r.high_px),
                "low": _to_f(r.low_px),
                "volume": _to_f(r.volume),
                "turnover_twd": _to_f(r.turnover_twd),
            }
            for r in rows
        ]
    )
    indicators = compute_all(df)
    payloads = [_row_payload(indicators.iloc[i], stock.id) for i in range(len(indicators))]
    if not payloads:
        return 0

    stmt = pg_insert(TechnicalIndicator).values(payloads)
    update_cols = {
        c.name: stmt.excluded[c.name]
        for c in TechnicalIndicator.__table__.columns
        if c.name not in ("id", "stock_id", "trade_date")
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=["stock_id", "trade_date"],
        set_=update_cols,
    )
    session.execute(stmt)
    return len(payloads)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default=None, help="只算單一 symbol（不指定就算全部 active）")
    ap.add_argument("--no-adj-close", action="store_true", help="使用 close 而非 adj_close")
    args = ap.parse_args()

    use_adj = not args.no_adj_close
    with SessionLocal() as session:
        q = select(Stock).where(Stock.is_active.is_(True))
        if args.symbol:
            q = q.where(Stock.symbol == args.symbol)
        stocks = session.execute(q.order_by(Stock.symbol)).scalars().all()

        total = 0
        for s in stocks:
            n = compute_for_stock(session, s, use_adj_close=use_adj)
            total += n
            print(f"{s.symbol:>6}  {n:>5} rows")
        session.commit()
        print(f"\nUpserted {total} rows across {len(stocks)} stocks (use_adj_close={use_adj})")


if __name__ == "__main__":
    main()
