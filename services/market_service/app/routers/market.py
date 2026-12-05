from fastapi import APIRouter, Query

from app.schemas.market import BatchPricesResponse, HistoryResponse, PriceResponse
from app.services.market_service import get_batch_quotes, get_price_history, get_quote

router = APIRouter(prefix="/market", tags=["Market Data"])


@router.get("/price/{symbol}", response_model=PriceResponse)
def read_price(symbol: str) -> PriceResponse:
    """Get the current price for a single ticker symbol."""
    return get_quote(symbol)


@router.get("/prices", response_model=BatchPricesResponse)
def read_batch_prices(
    symbols: str = Query(..., description="Comma-separated list of ticker symbols"),
) -> BatchPricesResponse:
    """Get current prices for a comma-separated list of ticker symbols."""
    symbol_list = [item.strip() for item in symbols.split(",") if item.strip()]
    return get_batch_quotes(symbol_list)


@router.get("/history/{symbol}", response_model=HistoryResponse)
def read_history(
    symbol: str,
    days: int = Query(default=30, ge=5, le=365),
) -> HistoryResponse:
    """Get historical daily close prices for a ticker symbol."""
    return get_price_history(symbol, days=days)
