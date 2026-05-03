"""Recompute technical_indicators for active stocks.

Reads daily_prices from PostgreSQL, runs `app.indicators.compute_all` per
stock, and upserts into technical_indicators (idempotent — re-running
overwrites the same rows).

Two modes:
- Full (default): load all daily_prices history, upsert every indicator row.
  Use after backfills, schema changes, or bug fixes to indicator math.
- Incremental (--last-n-days N): only upsert the last N rows. Loads
  HISTORY_BUFFER_DAYS + N rows of price history so rolling windows
  (sma200 / 52w high / cross_recent_days) are computed correctly.
  Use after a normal EOD update where you just added 1-3 days of data.

Usage (from backend/):
    python -m scripts.compute_indicators                 # full recompute
    python -m scripts.compute_indicators --last-n-days 1 # EOD incremental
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

# Enough lookback for the longest rolling window we use:
#   sma200 needs 199 prior + today      = 200
#   52w high needs 251 prior + today    = 252
#   cross_recent_days lookback          = 60 (smaller, dominated)
#   slope on top of any sma             = +5
# 260 = 252 + 5 + a small safety margin.
HISTORY_BUFFER_DAYS = 260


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


def compute_for_stock(
    session,
    stock: Stock,
    use_adj_close: bool = True,
    last_n_days: int | None = None,
) -> int:
    """Compute and upsert technical indicators for one stock.

    last_n_days=None : full recompute (load all history, upsert every row).
    last_n_days=N    : load HISTORY_BUFFER_DAYS+N days of history, upsert
                       only the last N indicator rows.
    """
    q = (
        select(DailyPrice)
        .where(DailyPrice.stock_id == stock.id)
    )
    if last_n_days is None:
        rows = (
            session.execute(q.order_by(DailyPrice.trade_date.asc()))
            .scalars()
            .all()
        )
    else:
        # Take the last (BUFFER + N) rows by trade_date desc, then flip to asc.
        recent = (
            session.execute(
                q.order_by(DailyPrice.trade_date.desc()).limit(
                    HISTORY_BUFFER_DAYS + last_n_days
                )
            )
            .scalars()
            .all()
        )
        rows = list(reversed(recent))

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

    if last_n_days is None:
        slice_start = 0
    else:
        slice_start = max(0, len(indicators) - last_n_days)

    payloads = [
        _row_payload(indicators.iloc[i], stock.id)
        for i in range(slice_start, len(indicators))
    ]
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
    ap.add_argument(
        "--last-n-days",
        type=int,
        default=None,
        help="只 upsert 最近 N 天指標（增量模式），預設全量重算",
    )
    args = ap.parse_args()

    use_adj = not args.no_adj_close
    with SessionLocal() as session:
        q = select(Stock).where(Stock.is_active.is_(True))
        if args.symbol:
            q = q.where(Stock.symbol == args.symbol)
        stocks = session.execute(q.order_by(Stock.symbol)).scalars().all()

        total = 0
        for s in stocks:
            n = compute_for_stock(
                session, s, use_adj_close=use_adj, last_n_days=args.last_n_days
            )
            total += n
            print(f"{s.symbol:>6}  {n:>5} rows")
        session.commit()
        mode = f"last_n_days={args.last_n_days}" if args.last_n_days else "full"
        print(
            f"\nUpserted {total} rows across {len(stocks)} stocks "
            f"(use_adj_close={use_adj}, mode={mode})"
        )


if __name__ == "__main__":
    main()
