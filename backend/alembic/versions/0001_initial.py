"""initial schema: stocks, daily_prices, technical_indicators

Revision ID: 0001
Revises:
Create Date: 2026-05-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "stocks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("name_zh", sa.String(length=64), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("industry", sa.String(length=64), nullable=True),
        sa.Column("first_listed_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_stocks_symbol", "stocks", ["symbol"], unique=True)

    op.create_table(
        "daily_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "stock_id",
            sa.Integer(),
            sa.ForeignKey("stocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("open_px", sa.Numeric(14, 4), nullable=True),
        sa.Column("high_px", sa.Numeric(14, 4), nullable=True),
        sa.Column("low_px", sa.Numeric(14, 4), nullable=True),
        sa.Column("close_px", sa.Numeric(14, 4), nullable=True),
        sa.Column("adj_close_px", sa.Numeric(14, 4), nullable=True),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("turnover_twd", sa.Numeric(20, 2), nullable=True),
        sa.Column("is_limit_up", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_limit_down", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("stock_id", "trade_date", name="uq_daily_prices_stock_date"),
    )
    op.create_index("ix_daily_prices_stock_id", "daily_prices", ["stock_id"])
    op.create_index("ix_daily_prices_trade_date", "daily_prices", ["trade_date"])

    op.create_table(
        "technical_indicators",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "stock_id",
            sa.Integer(),
            sa.ForeignKey("stocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("sma20", sa.Numeric(14, 4), nullable=True),
        sa.Column("sma60", sa.Numeric(14, 4), nullable=True),
        sa.Column("sma200", sa.Numeric(14, 4), nullable=True),
        sa.Column("sma20_slope", sa.Numeric(14, 6), nullable=True),
        sa.Column("sma60_slope", sa.Numeric(14, 6), nullable=True),
        sa.Column("sma200_slope", sa.Numeric(14, 6), nullable=True),
        sa.Column("avg_volume20", sa.Numeric(20, 2), nullable=True),
        sa.Column("avg_volume50", sa.Numeric(20, 2), nullable=True),
        sa.Column("avg_turnover50", sa.Numeric(20, 2), nullable=True),
        sa.Column("rvol20", sa.Numeric(14, 4), nullable=True),
        sa.Column("adx14", sa.Numeric(14, 4), nullable=True),
        sa.Column("adx14_slope", sa.Numeric(14, 6), nullable=True),
        sa.Column("macd", sa.Numeric(14, 6), nullable=True),
        sa.Column("macd_signal", sa.Numeric(14, 6), nullable=True),
        sa.Column("macd_hist", sa.Numeric(14, 6), nullable=True),
        sa.Column("high_52w", sa.Numeric(14, 4), nullable=True),
        sa.Column("is_n_day_high_63", sa.Boolean(), nullable=True),
        sa.Column("ma20_above_60", sa.Boolean(), nullable=True),
        sa.Column("ma60_above_200", sa.Boolean(), nullable=True),
        sa.Column("ma20_cross_60_recent_days", sa.Integer(), nullable=True),
        sa.Column("macd_cross_signal_recent_days", sa.Integer(), nullable=True),
        sa.UniqueConstraint("stock_id", "trade_date", name="uq_tech_ind_stock_date"),
    )
    op.create_index(
        "ix_technical_indicators_stock_id", "technical_indicators", ["stock_id"]
    )
    op.create_index(
        "ix_technical_indicators_trade_date", "technical_indicators", ["trade_date"]
    )


def downgrade() -> None:
    op.drop_index("ix_technical_indicators_trade_date", table_name="technical_indicators")
    op.drop_index("ix_technical_indicators_stock_id", table_name="technical_indicators")
    op.drop_table("technical_indicators")
    op.drop_index("ix_daily_prices_trade_date", table_name="daily_prices")
    op.drop_index("ix_daily_prices_stock_id", table_name="daily_prices")
    op.drop_table("daily_prices")
    op.drop_index("ix_stocks_symbol", table_name="stocks")
    op.drop_table("stocks")
