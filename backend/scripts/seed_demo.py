"""Seed demo stocks + synthetic prices for end-to-end testing.

Generates ~10 fake stocks (symbols D001–D010) with 400 business days of
synthetic OHLCV data, then computes technical_indicators. Idempotent —
re-running with --clear nukes prior demo rows first.

Usage (from backend/):
    python -m scripts.seed_demo
    python -m scripts.seed_demo --clear
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date
from decimal import Decimal

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import functools
print = functools.partial(print, flush=True)  # noqa: A001

import pandas as pd
from sqlalchemy import delete, insert, select

from app.db import SessionLocal
from app.models import DailyPrice, Stock
from scripts.compute_indicators import compute_for_stock


# (symbol, name, market, pattern, base_price, low_volume?)
DEMO_STOCKS: list[tuple[str, str, str, str, float, bool]] = [
    ("D001", "示範-多頭",   "TWSE", "uptrend",      100.0, False),
    ("D002", "示範-弱勢",   "TWSE", "downtrend",    100.0, False),
    ("D003", "示範-盤整",   "TWSE", "sideways",      50.0, False),
    ("D004", "示範-突破",   "TWSE", "breakout",      80.0, False),
    ("D005", "示範-急漲",   "TWSE", "spike",         30.0, False),
    ("D006", "示範-黃叉",   "TPEx", "golden_cross",  60.0, False),
    ("D007", "示範-高震盪", "TPEx", "volatile",      40.0, False),
    ("D008", "示範-低波",   "TPEx", "low_vol",       70.0, False),
    ("D009", "示範-低價",   "TPEx", "uptrend",        4.0, False),
    ("D010", "示範-量小",   "TPEx", "uptrend",      100.0, True),
]
DAYS = 400


def _drift_sigma(pattern: str, i: int, n: int) -> tuple[float, float]:
    if pattern == "uptrend":
        return 0.003, 0.010
    if pattern == "downtrend":
        return -0.003, 0.010
    if pattern == "sideways":
        return 0.0, 0.008
    if pattern == "breakout":
        return (0.0005, 0.010) if i < n - 60 else (0.008, 0.010)
    if pattern == "spike":
        return 0.001, 0.010
    if pattern == "golden_cross":
        return (-0.005, 0.010) if i / n < 0.6 else (0.006, 0.010)
    if pattern == "volatile":
        return 0.0, 0.030
    if pattern == "low_vol":
        return 0.001, 0.003
    return 0.0, 0.010


def _generate_closes(pattern: str, base: float, n: int, seed: int) -> list[float]:
    rng = random.Random(seed)
    out: list[float] = []
    p = base
    for i in range(n):
        drift, sigma = _drift_sigma(pattern, i, n)
        p = max(0.5, p * (1 + drift + rng.gauss(0, sigma)))
        if pattern == "spike" and i >= n - 5:
            p *= 1 + rng.uniform(0.02, 0.05)
        out.append(p)
    return out


def _make_rows(closes: list[float], dates: list[date], low_volume: bool, seed: int) -> list[dict]:
    rng = random.Random(seed + 1)
    base_v = 200_000 if low_volume else 3_000_000
    rows: list[dict] = []
    for d, c in zip(dates, closes):
        h = c * (1 + abs(rng.gauss(0, 0.005)))
        l = c * (1 - abs(rng.gauss(0, 0.005)))
        o = (h + l) / 2
        v = max(1000, int(base_v * max(0.1, 1 + rng.gauss(0, 0.3))))
        rows.append({
            "trade_date": d,
            "open_px": Decimal(f"{o:.4f}"),
            "high_px": Decimal(f"{h:.4f}"),
            "low_px": Decimal(f"{l:.4f}"),
            "close_px": Decimal(f"{c:.4f}"),
            "adj_close_px": Decimal(f"{c:.4f}"),
            "volume": v,
            "turnover_twd": Decimal(f"{v * c:.2f}"),
            "is_limit_up": False,
            "is_limit_down": False,
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clear", action="store_true",
                    help="先刪除 D* 開頭的 demo 股票再重建")
    args = ap.parse_args()

    dates = [d.date() for d in pd.bdate_range(end=date.today(), periods=DAYS)]

    with SessionLocal() as session:
        if args.clear:
            existing = session.execute(
                select(Stock).where(Stock.symbol.like("D%"))
            ).scalars().all()
            for s in existing:
                session.delete(s)  # cascade → daily_prices + technical_indicators
            session.commit()
            print(f"Cleared {len(existing)} demo stocks")

        for symbol, name, market, pattern, base, low_v in DEMO_STOCKS:
            stock = session.execute(
                select(Stock).where(Stock.symbol == symbol)
            ).scalar_one_or_none()
            if stock is None:
                stock = Stock(symbol=symbol, name_zh=name, market=market, is_active=True)
                session.add(stock)
                session.flush()

            seed = hash(symbol) & 0xFFFF
            closes = _generate_closes(pattern, base, DAYS, seed)
            rows = _make_rows(closes, dates, low_v, seed)

            session.execute(delete(DailyPrice).where(DailyPrice.stock_id == stock.id))
            session.execute(
                insert(DailyPrice),
                [{"stock_id": stock.id, **r} for r in rows],
            )
            print(f"  {symbol} {name:12s} {pattern:13s} {len(rows)} days")

        session.commit()
        print(f"\nDaily prices ready ({len(DEMO_STOCKS)} stocks × {DAYS} days)")
        print("Computing indicators...")

        for s in (
            session.execute(
                select(Stock).where(Stock.symbol.like("D%")).order_by(Stock.symbol)
            )
            .scalars()
            .all()
        ):
            n = compute_for_stock(session, s, use_adj_close=True)
            print(f"  {s.symbol} → {n} indicator rows")
        session.commit()
        print("\nDone. Try the screener now (UI: http://localhost:5300).")


if __name__ == "__main__":
    main()
