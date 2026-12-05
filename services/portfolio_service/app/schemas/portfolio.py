from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PortfolioCreate(BaseModel):
    """Payload for creating a new portfolio."""

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    base_currency: str = Field(default="USD", min_length=3, max_length=3)

    @field_validator("base_currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        return value.strip().upper()


class PortfolioResponse(BaseModel):
    """Portfolio metadata response."""

    id: int
    user_id: int
    name: str
    description: str | None
    base_currency: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TransactionCreate(BaseModel):
    """Payload for recording a buy or sell transaction."""

    symbol: str = Field(min_length=1, max_length=16)
    side: Literal["BUY", "SELL"]
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    executed_at: datetime | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Ticker symbol cannot be blank.")
        return cleaned


class TransactionResponse(BaseModel):
    """Recorded transaction response."""

    id: int
    portfolio_id: int
    symbol: str
    side: str
    quantity: float
    price: float
    executed_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HoldingSummary(BaseModel):
    """Current position, valuation, and P&L for a single symbol."""

    symbol: str
    quantity: float
    avg_cost: float
    current_price: float
    market_value: float
    cost_basis: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    realized_pnl: float
    allocation_pct: float


class PerformancePoint(BaseModel):
    """Time-series point for portfolio value vs invested capital."""

    date: str
    invested_capital: float
    portfolio_value: float


class PortfolioValuationResponse(BaseModel):
    """Full portfolio valuation, holdings breakdown, and performance series."""

    portfolio: PortfolioResponse
    total_value: float
    total_cost_basis: float
    total_unrealized_pnl: float
    total_realized_pnl: float
    total_pnl: float
    total_pnl_pct: float
    holdings: list[HoldingSummary]
    performance: list[PerformancePoint]
