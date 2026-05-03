"""Import daily_prices from a CSV.

Required columns: symbol, trade_date, open, high, low, close, volume
Optional columns: adj_close, turnover_twd, name_zh, market

Stocks are auto-upserted (created on first sight). Daily prices are
upserted on (stock_id, trade_date).

Usage (from backend/):
    python -m scripts.import_prices path/to/data.csv
    python -m scripts.import_prices path/to/data.csv --default-market TPEx

After import, run:
    python -m scripts.compute_indicators
"""
from __future__ import annotations

import argparse
import csv
import functools
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
print = functools.partial(print, flush=True)  # noqa: A001

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import SessionLocal
from app.models import DailyPrice, Stock

_NULLISH = ("", "nan", "null", "none", "n/a")


def _decimal(s: str | None) -> Decimal | None:
    if s is None or s.strip().lower() in _NULLISH:
        return None
    return Decimal(s.strip())


def _int(s: str | None) -> int | None:
    if s is None or s.strip().lower() in _NULLISH:
        return None
    return int(float(s.strip()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", type=Path)
    ap.add_argument("--default-market", default="TWSE")
    args = ap.parse_args()

    if not args.csv_path.exists():
        raise SystemExit(f"CSV not found: {args.csv_path}")

    with SessionLocal() as session, args.csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        symbol_to_id: dict[str, int] = {}
        rows: list[dict] = []

        for r in reader:
            symbol = r["symbol"].strip()
            if symbol not in symbol_to_id:
                stock = session.execute(
                    select(Stock).where(Stock.symbol == symbol)
                ).scalar_one_or_none()
                if stock is None:
                    stock = Stock(
                        symbol=symbol,
                        name_zh=(r.get("name_zh") or "").strip() or symbol,
                        market=(r.get("market") or args.default_market).strip(),
                        is_active=True,
                    )
                    session.add(stock)
                    session.flush()
                symbol_to_id[symbol] = stock.id

            close = _decimal(r.get("close"))
            rows.append({
                "stock_id": symbol_to_id[symbol],
                "trade_date": date.fromisoformat(r["trade_date"].strip()),
                "open_px": _decimal(r.get("open")),
                "high_px": _decimal(r.get("high")),
                "low_px": _decimal(r.get("low")),
                "close_px": close,
                "adj_close_px": _decimal(r.get("adj_close")) or close,
                "volume": _int(r.get("volume")),
                "turnover_twd": _decimal(r.get("turnover_twd")),
                "is_limit_up": False,
                "is_limit_down": False,
            })

        if not rows:
            print("No rows in CSV.")
            return

        stmt = pg_insert(DailyPrice).values(rows)
        update_cols = {
            c.name: stmt.excluded[c.name]
            for c in DailyPrice.__table__.columns
            if c.name not in ("id", "stock_id", "trade_date")
        }
        stmt = stmt.on_conflict_do_update(
            index_elements=["stock_id", "trade_date"], set_=update_cols
        )
        session.execute(stmt)
        session.commit()

        print(f"Upserted {len(rows)} daily_prices rows for {len(symbol_to_id)} symbols")
        print("Run `python -m scripts.compute_indicators` to refresh indicators.")


if __name__ == "__main__":
    main()
