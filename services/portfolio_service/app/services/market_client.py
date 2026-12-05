from fastapi import HTTPException, status
import httpx

from app.core.config import get_settings


def validate_and_get_price(symbol: str) -> float:
    """Validate that a ticker symbol exists in market_service and return its price."""
    settings = get_settings()
    url = f"{settings.market_service_url}/market/price/{symbol}"
    try:
        response = httpx.get(url, timeout=settings.market_timeout_seconds)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Market data service is currently unavailable.",
        ) from exc

    if response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown ticker symbol: '{symbol}'.",
        )
    if response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ticker symbol format: '{symbol}'.",
        )
    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to validate symbol with market data service.",
        )
    return float(response.json()["price"])


def get_batch_prices(symbols: list[str]) -> dict[str, float]:
    """Fetch current prices for a list of ticker symbols from market_service."""
    if not symbols:
        return {}
    settings = get_settings()
    joined = ",".join(sorted(set(symbols)))
    url = f"{settings.market_service_url}/market/prices"
    try:
        response = httpx.get(
            url,
            params={"symbols": joined},
            timeout=settings.market_timeout_seconds,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Market data service is currently unavailable.",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to fetch prices from market data service.",
        )
    raw_prices = response.json().get("prices", {})
    return {sym: float(payload["price"]) for sym, payload in raw_prices.items()}
