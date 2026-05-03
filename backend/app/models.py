from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Stock(Base):
    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)
    name_zh: Mapped[str] = mapped_column(String(64), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_listed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DailyPrice(Base):
    __tablename__ = "daily_prices"
    __table_args__ = (
        UniqueConstraint("stock_id", "trade_date", name="uq_daily_prices_stock_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(
        ForeignKey("stocks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    open_px: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    high_px: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    low_px: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    close_px: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    adj_close_px: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    turnover_twd: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    is_limit_up: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_limit_down: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class TechnicalIndicator(Base):
    __tablename__ = "technical_indicators"
    __table_args__ = (
        UniqueConstraint("stock_id", "trade_date", name="uq_tech_ind_stock_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_id: Mapped[int] = mapped_column(
        ForeignKey("stocks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    trade_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)

    sma20: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    sma60: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    sma200: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    sma20_slope: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)
    sma60_slope: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)
    sma200_slope: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)

    avg_volume20: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    avg_volume50: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    avg_turnover50: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)

    rvol20: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    adx14: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    adx14_slope: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)

    macd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)
    macd_signal: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)
    macd_hist: Mapped[Decimal | None] = mapped_column(Numeric(14, 6), nullable=True)

    high_52w: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    is_n_day_high_63: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ma20_above_60: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ma60_above_200: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    ma20_cross_60_recent_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    macd_cross_signal_recent_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
