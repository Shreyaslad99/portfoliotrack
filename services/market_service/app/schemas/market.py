from datetime import datetime

from pydantic import BaseModel


class PriceResponse(BaseModel):
    """Current market quote for a single ticker symbol."""

    symbol: str
    price: float
    currency: str = "USD"
    source: str
    cached: bool = False
    as_of: datetime


class BatchPricesResponse(BaseModel):
    """Map of ticker symbol to price quote."""

    prices: dict[str, PriceResponse]


class HistoryPoint(BaseModel):
    """Single historical close data point."""

    date: str
    close: float


class HistoryResponse(BaseModel):
    """Historical price series for a ticker symbol."""

    symbol: str
    source: str
    points: list[HistoryPoint]
