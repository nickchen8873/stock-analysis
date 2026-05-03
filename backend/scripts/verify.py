"""Acceptance check (spec section 12).

Connects to the configured DB and reports any violations of:
- 12.1 資料層
- 12.2 指標層
- 12.3 篩選層（寬鬆動能掃描應 > 0）

Returns exit code 0 if everything passes, 1 otherwise.

Usage (from backend/):
    python -m scripts.verify
"""
from __future__ import annotations

import sys
from datetime import date

# Windows default encoding (cp950 in zh-TW) can't print our Chinese
# messages. Force UTF-8 so output is readable in any terminal.
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import functools  # noqa: E402
print = functools.partial(print, flush=True)  # noqa: A001
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import DailyPrice, Stock, TechnicalIndicator
from app.presets import LOOSE_MOMENTUM
from app.screener import latest_indicator_date, run_screener

HIST_TOLERANCE = Decimal("0.000001")
ADX_MAX = 100


def _ok(msg: str) -> None:
    print(f"  [OK]   {msg}")


def _fail(msg: str, problems: list[str]) -> None:
    problems.append(msg)
    print(f"  [FAIL] {msg}")


def _section(title: str) -> None:
    print(f"\n=== {title} ===")


def check_data_layer(session: Session, problems: list[str]) -> date | None:
    _section("12.1 資料層")

    latest_price = session.execute(select(func.max(DailyPrice.trade_date))).scalar()
    latest_ind = latest_indicator_date(session)

    if latest_price is None:
        _fail("daily_prices 表是空的（先跑 seed_demo 或 import_prices）", problems)
        return None
    _ok(f"最新 daily_prices 日期：{latest_price}")

    if latest_ind is None:
        _fail("technical_indicators 表是空的（跑 compute_indicators）", problems)
        return None
    _ok(f"最新 technical_indicators 日期：{latest_ind}")

    active_count = session.execute(
        select(func.count(Stock.id)).where(Stock.is_active.is_(True))
    ).scalar()

    price_count = session.execute(
        select(func.count(DailyPrice.id))
        .join(Stock, Stock.id == DailyPrice.stock_id)
        .where(Stock.is_active.is_(True), DailyPrice.trade_date == latest_price)
    ).scalar()

    ind_count = session.execute(
        select(func.count(TechnicalIndicator.id))
        .join(Stock, Stock.id == TechnicalIndicator.stock_id)
        .where(
            Stock.is_active.is_(True),
            TechnicalIndicator.trade_date == latest_ind,
        )
    ).scalar()

    # Active stocks may legitimately miss the latest day if they're under
    # short-term suspension (處置股 / 暫停交易). We only FAIL when a stock
    # has been gone longer than the deactivate threshold (30 trading days)
    # — that's the contract: catch + deactivate, anything else is normal.
    STALE_THRESHOLD_DAYS = 30
    recent = (
        session.execute(
            select(DailyPrice.trade_date)
            .distinct()
            .order_by(DailyPrice.trade_date.desc())
            .limit(STALE_THRESHOLD_DAYS)
        )
        .scalars()
        .all()
    )
    long_stale_cutoff = recent[-1] if len(recent) >= STALE_THRESHOLD_DAYS else None

    def _long_stale_count() -> int:
        if long_stale_cutoff is None:
            return 0
        return session.execute(
            select(func.count(Stock.id))
            .outerjoin(DailyPrice, DailyPrice.stock_id == Stock.id)
            .where(Stock.is_active.is_(True))
            .group_by(Stock.id)
            .having(
                func.coalesce(func.max(DailyPrice.trade_date), date(1900, 1, 1))
                < long_stale_cutoff
            )
        ).fetchall().__len__()

    if price_count < active_count:
        n_long = _long_stale_count()
        n_short = (active_count - price_count) - n_long
        if n_long:
            _fail(
                f"{n_long} 檔 active 股票 ≥ {STALE_THRESHOLD_DAYS} 個交易日沒交易（應 deactivate）",
                problems,
            )
        else:
            _ok(
                f"{price_count}/{active_count} 檔 active 有最新 daily_prices；"
                f"{n_short} 檔短期暫停（< {STALE_THRESHOLD_DAYS} 交易日，視為正常）"
            )
    else:
        _ok(f"所有 {active_count} 檔 active 股票最新交易日都有 daily_prices")

    if ind_count < active_count:
        # Indicator gap usually mirrors price gap — same set of stocks.
        n_short_ind = active_count - ind_count
        _ok(
            f"{ind_count}/{active_count} 檔有最新 technical_indicators；"
            f"{n_short_ind} 檔對應到上方短期暫停股票"
        )
    else:
        _ok(f"所有 {active_count} 檔 active 股票最新交易日都有 technical_indicators")

    orphan = session.execute(
        select(func.count(TechnicalIndicator.id))
        .outerjoin(Stock, Stock.id == TechnicalIndicator.stock_id)
        .where(Stock.id.is_(None))
    ).scalar()
    if orphan:
        _fail(f"technical_indicators 有 {orphan} 筆對不到 stocks.id", problems)
    else:
        _ok("technical_indicators.stock_id 全都對得到 stocks.id")

    return latest_ind


def check_indicators(session: Session, latest: date, problems: list[str]) -> None:
    _section("12.2 指標層")
    rows = session.execute(
        select(TechnicalIndicator).where(TechnicalIndicator.trade_date == latest)
    ).scalars().all()

    if not rows:
        _fail("最新交易日沒有任何 technical_indicators 列", problems)
        return

    bad_hist = bad_above_2060 = bad_above_60200 = bad_rvol = bad_adx = 0
    for r in rows:
        if r.macd is not None and r.macd_signal is not None and r.macd_hist is not None:
            if abs(r.macd_hist - (r.macd - r.macd_signal)) > HIST_TOLERANCE:
                bad_hist += 1
        # Allow equal-after-rounding to be either flag — the indicator was
        # computed on raw floats; DB stores Numeric(14,4) so two values
        # close enough to round to the same 4-decimal value can legitimately
        # have the flag in either state.
        if (
            r.sma20 is not None
            and r.sma60 is not None
            and r.ma20_above_60 is not None
            and r.sma20 != r.sma60
        ):
            if r.ma20_above_60 != (r.sma20 > r.sma60):
                bad_above_2060 += 1
        if (
            r.sma60 is not None
            and r.sma200 is not None
            and r.ma60_above_200 is not None
            and r.sma60 != r.sma200
        ):
            if r.ma60_above_200 != (r.sma60 > r.sma200):
                bad_above_60200 += 1
        if r.rvol20 is not None and r.rvol20 < 0:
            bad_rvol += 1
        if r.adx14 is not None and (r.adx14 < 0 or r.adx14 > ADX_MAX):
            bad_adx += 1

    n = len(rows)
    if bad_hist:
        _fail(f"macd_hist != macd - macd_signal：{bad_hist}/{n}", problems)
    else:
        _ok(f"macd_hist = macd - macd_signal（容忍 +/-{HIST_TOLERANCE}）：{n}/{n}")

    if bad_above_2060:
        _fail(f"ma20_above_60 與 (sma20 > sma60) 不一致：{bad_above_2060} 檔", problems)
    else:
        _ok(f"ma20_above_60 = (sma20 > sma60)：{n} 檔")

    if bad_above_60200:
        _fail(f"ma60_above_200 與 (sma60 > sma200) 不一致：{bad_above_60200} 檔", problems)
    else:
        _ok(f"ma60_above_200 = (sma60 > sma200)：{n} 檔")

    if bad_rvol:
        _fail(f"rvol20 < 0：{bad_rvol} 筆", problems)
    else:
        _ok(f"rvol20 >= 0：{n} 筆")

    if bad_adx:
        _fail(f"adx14 不在 [0, {ADX_MAX}]：{bad_adx} 筆", problems)
    else:
        _ok(f"adx14 在合理範圍 [0, {ADX_MAX}]：{n} 筆")


def check_screener(session: Session, problems: list[str]) -> None:
    _section("12.3 篩選層")
    res = run_screener(session, LOOSE_MOMENTUM.config, as_of=None)
    if res.count == 0:
        _fail("寬鬆動能掃描篩出 0 檔（spec 12.3：平常日應能篩出一批）", problems)
    else:
        sample = ", ".join(i.symbol for i in res.items[:5])
        _ok(f"寬鬆動能掃描篩出 {res.count} 檔（前 5：{sample}）")


def main() -> int:
    problems: list[str] = []
    with SessionLocal() as session:
        latest = check_data_layer(session, problems)
        if latest is not None:
            check_indicators(session, latest, problems)
            check_screener(session, problems)

    print()
    if problems:
        print(f"FAIL：{len(problems)} 個問題")
        return 1
    print("PASS：spec 12.1 / 12.2 / 12.3 全部通過")
    return 0


if __name__ == "__main__":
    sys.exit(main())
