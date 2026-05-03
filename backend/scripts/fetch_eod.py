"""TWSE / TPEx EOD fetch — real implementation.

Pulls all-stock daily quotes for a trade date, parses, upserts into
daily_prices (creating new stocks on first sight), then optionally
recomputes technical_indicators.

Sources:
  TWSE: https://www.twse.com.tw/exchangeReport/MI_INDEX  (上市)
  TPEx: https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes  (上櫃)

Symbols are filtered to 4-digit pure digit (common stocks + TDRs + 4-碼 ETFs
like 0050). 5/6-digit warrants, bond ETFs, preferred shares, etc. are dropped.

Usage (from backend/):
  python -m scripts.fetch_eod                          # 今天
  python -m scripts.fetch_eod --date 2026-04-30
  python -m scripts.fetch_eod --start-date 2025-08-01 --end-date 2026-04-30
  python -m scripts.fetch_eod --twse-only --no-recompute
"""
from __future__ import annotations

import argparse
import functools
import re
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Iterable

import requests
from requests.adapters import HTTPAdapter
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import DailyPrice, Stock
from scripts.compute_indicators import compute_for_stock

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Always flush — useful when stdout is piped (tee, &> log).
print = functools.partial(print, flush=True)  # noqa: A001

TWSE_URL = "https://www.twse.com.tw/exchangeReport/MI_INDEX"
TPEX_URL = "https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes"
USER_AGENT = "Mozilla/5.0 (compatible; stock-analysis/0.1)"
REQUEST_TIMEOUT = 30
DEFAULT_DELAY_SEC = 1.0

# Retry tuning. Per-call attempts = 1 + RETRY_COUNT.
# Backoff: 5s, 15s. Catches transient JSON-decode errors (TWSE sometimes
# returns empty / HTML on rate-limit) and connection blips.
RETRY_COUNT = 2
RETRY_BACKOFF_BASE_SEC = 5.0

_COMMON_STOCK = re.compile(r"^\d{4}$")  # 4-digit pure digit: 共同股 / TDR / 4-碼 ETF


class _RelaxedStrictAdapter(HTTPAdapter):
    """Disable VERIFY_X509_STRICT (default since Py 3.13).

    TWSE / TPEx intermediate certificates omit Subject Key Identifier,
    which the strict flag rejects. We still verify cert chain + hostname
    against the system trust store — only the strict-extension audit is
    relaxed. MITM is still detected.
    """

    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context()
        ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
        kwargs["ssl_context"] = ctx
        return super().init_poolmanager(*args, **kwargs)


def _make_session() -> requests.Session:
    s = requests.Session()
    s.mount("https://", _RelaxedStrictAdapter())
    return s


@dataclass
class Quote:
    symbol: str
    name: str
    market: str  # "TWSE" or "TPEx"
    open_px: Decimal | None
    high_px: Decimal | None
    low_px: Decimal | None
    close_px: Decimal | None
    volume: int | None
    turnover_twd: Decimal | None


# ---------- value parsing ----------


def _decimal(s) -> Decimal | None:
    if s is None:
        return None
    s = str(s).replace(",", "").strip()
    if s in ("", "--", "---", "----", "—"):
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _int(s) -> int | None:
    if s is None:
        return None
    s = str(s).replace(",", "").strip()
    if s in ("", "--", "---", "----", "—"):
        return None
    try:
        return int(s)
    except ValueError:
        return None


# ---------- TWSE ----------


def parse_twse(data: dict) -> list[Quote]:
    """Pure parser: TWSE MI_INDEX JSON → Quote list.

    Field order (verified 2026-04-30):
      0:代號 1:名稱 2:成交股數 3:成交筆數 4:成交金額
      5:開盤 6:最高 7:最低 8:收盤 9-15: 漲跌/委買賣/PER
    """
    if data.get("stat") != "OK":
        return []
    quote_table = next(
        (t for t in data.get("tables", []) if "每日收盤行情" in t.get("title", "")),
        None,
    )
    if quote_table is None:
        return []

    quotes: list[Quote] = []
    for row in quote_table.get("data", []):
        symbol = row[0].strip()
        if not _COMMON_STOCK.match(symbol):
            continue
        close = _decimal(row[8])
        if close is None:
            continue  # didn't trade
        quotes.append(
            Quote(
                symbol=symbol,
                name=row[1].strip(),
                market="TWSE",
                open_px=_decimal(row[5]),
                high_px=_decimal(row[6]),
                low_px=_decimal(row[7]),
                close_px=close,
                volume=_int(row[2]),
                turnover_twd=_decimal(row[4]),
            )
        )
    return quotes


def _get_json_with_retry(
    session: requests.Session,
    url: str,
    params: dict,
    label: str,
) -> dict:
    """GET + JSON parse with retry. Re-raises after final attempt.

    Retries on:
    - JSONDecodeError (TWSE/TPEx sometimes return empty body or HTML on
      rate-limit / brief outage)
    - ConnectionError / Timeout / 5xx via raise_for_status
    """
    last_err: Exception | None = None
    for attempt in range(RETRY_COUNT + 1):
        try:
            r = session.get(
                url,
                params=params,
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
            )
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            last_err = e
            if attempt < RETRY_COUNT:
                wait = RETRY_BACKOFF_BASE_SEC * (3 ** attempt)  # 5s, 15s
                print(f"    [retry] {label} attempt {attempt + 1} failed ({e!s:.80}); "
                      f"sleeping {wait:.0f}s")
                time.sleep(wait)
    assert last_err is not None
    raise last_err


def fetch_twse(trade_date: date, session: requests.Session) -> list[Quote]:
    """Fetch TWSE 上市. Returns [] on non-trading days."""
    params = {
        "response": "json",
        "date": trade_date.strftime("%Y%m%d"),
        "type": "ALLBUT0999",
    }
    data = _get_json_with_retry(session, TWSE_URL, params, label=f"TWSE {trade_date}")
    return parse_twse(data)


# ---------- TPEx ----------


def parse_tpex(data: dict) -> list[Quote]:
    """Pure parser: TPEx dailyQuotes JSON → Quote list.

    Field order (verified 2026-04-30):
      0:代號 1:名稱 2:收盤 3:漲跌 4:開盤 5:最高 6:最低 7:均價
      8:成交股數 9:成交金額 10:成交筆數 ...
    """
    if data.get("stat") != "ok":
        return []
    tables = data.get("tables", [])
    if not tables:
        return []
    quote_table = tables[0]  # 上櫃股票行情

    quotes: list[Quote] = []
    for row in quote_table.get("data", []):
        symbol = row[0].strip()
        if not _COMMON_STOCK.match(symbol):
            continue
        close = _decimal(row[2])
        if close is None:
            continue
        quotes.append(
            Quote(
                symbol=symbol,
                name=row[1].strip(),
                market="TPEx",
                open_px=_decimal(row[4]),
                high_px=_decimal(row[5]),
                low_px=_decimal(row[6]),
                close_px=close,
                volume=_int(row[8]),
                turnover_twd=_decimal(row[9]),
            )
        )
    return quotes


def fetch_tpex(trade_date: date, session: requests.Session) -> list[Quote]:
    """Fetch TPEx 上櫃. Returns [] on non-trading days."""
    params = {
        "type": "AL",
        "date": trade_date.strftime("%Y/%m/%d"),
        "response": "json",
    }
    data = _get_json_with_retry(session, TPEX_URL, params, label=f"TPEx {trade_date}")
    return parse_tpex(data)


# ---------- persistence ----------


def upsert_quotes(db: Session, trade_date: date, quotes: list[Quote]) -> tuple[int, int]:
    """Upsert stocks (by symbol) + daily_prices. Returns (n_quotes, n_new_stocks)."""
    symbols = [q.symbol for q in quotes]
    existing = {
        s.symbol: s
        for s in db.execute(select(Stock).where(Stock.symbol.in_(symbols))).scalars().all()
    }

    new_count = 0
    for q in quotes:
        s = existing.get(q.symbol)
        if s is None:
            s = Stock(symbol=q.symbol, name_zh=q.name, market=q.market, is_active=True)
            db.add(s)
            db.flush()
            existing[q.symbol] = s
            new_count += 1
        else:
            if q.name and s.name_zh != q.name:
                s.name_zh = q.name
            if s.market != q.market:
                s.market = q.market

    rows = [
        {
            "stock_id": existing[q.symbol].id,
            "trade_date": trade_date,
            "open_px": q.open_px,
            "high_px": q.high_px,
            "low_px": q.low_px,
            "close_px": q.close_px,
            # No corp-action adjustment yet — adj_close mirrors close until a
            # split/dividend feed is wired up.
            "adj_close_px": q.close_px,
            "volume": q.volume,
            "turnover_twd": q.turnover_twd,
            "is_limit_up": False,
            "is_limit_down": False,
        }
        for q in quotes
    ]
    # PostgreSQL wire protocol caps parameters at 65535 per statement.
    # 11 cols × 5000 rows = 55k — leaves headroom.
    CHUNK_SIZE = 5000
    for i in range(0, len(rows), CHUNK_SIZE):
        chunk = rows[i : i + CHUNK_SIZE]
        stmt = pg_insert(DailyPrice).values(chunk)
        update_cols = {
            c.name: stmt.excluded[c.name]
            for c in DailyPrice.__table__.columns
            if c.name not in ("id", "stock_id", "trade_date")
        }
        stmt = stmt.on_conflict_do_update(
            index_elements=["stock_id", "trade_date"], set_=update_cols
        )
        db.execute(stmt)
    return len(rows), new_count


# ---------- orchestration ----------


def fetch_one_day(
    trade_date: date,
    http_pool: list[requests.Session],
    do_twse: bool,
    do_tpex: bool,
) -> dict:
    """Fetch TWSE + TPEx in parallel (each on its own session) — different
    hosts, so no per-host rate-limit risk from concurrency."""
    twse_q: list[Quote] = []
    tpex_q: list[Quote] = []

    with ThreadPoolExecutor(max_workers=2) as ex:
        futures = []
        if do_twse:
            futures.append(("twse", ex.submit(fetch_twse, trade_date, http_pool[0])))
        if do_tpex:
            futures.append(("tpex", ex.submit(fetch_tpex, trade_date, http_pool[1])))
        for kind, fut in futures:
            if kind == "twse":
                twse_q = fut.result()
            else:
                tpex_q = fut.result()

    all_q = twse_q + tpex_q
    if not all_q:
        return {"trade_date": trade_date, "twse": 0, "tpex": 0, "new_stocks": 0, "skipped": True}

    with SessionLocal() as db:
        n_total, n_new = upsert_quotes(db, trade_date, all_q)
        db.commit()

    return {
        "trade_date": trade_date,
        "twse": len(twse_q),
        "tpex": len(tpex_q),
        "new_stocks": n_new,
        "skipped": False,
    }


def deactivate_stale(db: Session, threshold_trading_days: int = 30) -> int:
    """Mark stocks `is_active=False` if not seen for >= threshold trading days.

    Catches delistings, mergers, and long suspensions. Active short-term
    suspensions (<30 trading days) are left alone; they may resume.
    """
    recent_dates = (
        db.execute(
            select(DailyPrice.trade_date)
            .distinct()
            .order_by(DailyPrice.trade_date.desc())
            .limit(threshold_trading_days)
        )
        .scalars()
        .all()
    )
    if len(recent_dates) < threshold_trading_days:
        return 0  # not enough history to judge stale-ness
    cutoff = recent_dates[-1]  # threshold-th most recent trading day

    stale_ids = (
        db.execute(
            select(Stock.id)
            .outerjoin(DailyPrice, DailyPrice.stock_id == Stock.id)
            .where(Stock.is_active.is_(True))
            .group_by(Stock.id)
            .having(
                func.coalesce(func.max(DailyPrice.trade_date), date(1900, 1, 1)) < cutoff
            )
        )
        .scalars()
        .all()
    )
    if not stale_ids:
        return 0
    db.query(Stock).filter(Stock.id.in_(stale_ids)).update(
        {Stock.is_active: False}, synchronize_session=False
    )
    db.commit()
    return len(stale_ids)


def daterange(start: date, end: date) -> Iterable[date]:
    cur = start
    while cur <= end:
        if cur.weekday() < 5:  # skip Sat/Sun (holiday handling left to API)
            yield cur
        cur += timedelta(days=1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", type=date.fromisoformat, default=None,
                    help="抓單一日期 YYYY-MM-DD（預設為今天）")
    ap.add_argument("--start-date", type=date.fromisoformat, default=None,
                    help="backfill 起日（含）")
    ap.add_argument("--end-date", type=date.fromisoformat, default=None,
                    help="backfill 訖日（含）")
    ap.add_argument("--twse-only", action="store_true")
    ap.add_argument("--tpex-only", action="store_true")
    ap.add_argument("--no-recompute", action="store_true",
                    help="抓完不自動重算技術指標")
    ap.add_argument("--no-deactivate", action="store_true",
                    help="抓完不自動把長期沒交易的股票標 is_active=False")
    ap.add_argument("--stale-threshold", type=int, default=30,
                    help="多少交易日沒出現就視為 stale（預設 30）")
    ap.add_argument("--delay", type=float, default=DEFAULT_DELAY_SEC,
                    help=f"請求間延遲秒數（預設 {DEFAULT_DELAY_SEC}）")
    args = ap.parse_args()

    if args.start_date or args.end_date:
        if not (args.start_date and args.end_date):
            ap.error("--start-date 與 --end-date 必須一起給")
        if args.date:
            ap.error("--date 不能與 --start-date/--end-date 並用")
        dates = list(daterange(args.start_date, args.end_date))
    else:
        dates = [args.date or date.today()]

    if args.twse_only and args.tpex_only:
        ap.error("--twse-only 與 --tpex-only 不能同時給")
    do_twse = not args.tpex_only
    do_tpex = not args.twse_only

    http_pool = [_make_session(), _make_session()]
    successful = 0
    for i, d in enumerate(dates):
        if i > 0:
            time.sleep(args.delay)
        try:
            summary = fetch_one_day(d, http_pool, do_twse, do_tpex)
        except requests.RequestException as e:
            print(f"  {d}  [ERR]  {e}")
            continue

        if summary["skipped"]:
            print(f"  {d}  [skip] 休市")
        else:
            print(
                f"  {d}  TWSE={summary['twse']:>4}  TPEx={summary['tpex']:>4}"
                f"  new_stocks={summary['new_stocks']}"
            )
            successful += 1

    print(f"\n完成：{successful}/{len(dates)} 個交易日有資料")

    if successful == 0 or args.no_recompute:
        if args.no_recompute:
            print("--no-recompute：跳過技術指標重算")
        return 0

    if not args.no_deactivate:
        with SessionLocal() as db:
            n_stale = deactivate_stale(db, args.stale_threshold)
        if n_stale:
            print(f"\n標記 {n_stale} 檔 stale 股票 is_active=False"
                  f"（>={args.stale_threshold} 個交易日未出現）")

    # Incremental: only recompute the days we just touched. Loads
    # 260+N days of history per stock so rolling windows stay correct.
    incremental_days = max(1, successful)
    print(f"\n重算技術指標（增量模式 last_n_days={incremental_days}）...")
    with SessionLocal() as db:
        stocks = (
            db.execute(select(Stock).where(Stock.is_active.is_(True)).order_by(Stock.symbol))
            .scalars()
            .all()
        )
        for s in stocks:
            compute_for_stock(db, s, use_adj_close=True, last_n_days=incremental_days)
        db.commit()
        print(f"  done: {len(stocks)} stocks")

    return 0


if __name__ == "__main__":
    sys.exit(main())
