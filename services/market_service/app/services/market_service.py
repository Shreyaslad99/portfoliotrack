from datetime import datetime, timedelta, timezone
import re
import time

from fastapi import HTTPException, status
import yfinance as yf

from app.core.config import get_settings
from app.schemas.market import (
    BatchPricesResponse,
    HistoryPoint,
    HistoryResponse,
    PriceResponse,
)

SYMBOL_PATTERN = re.compile(r"^[A-Z0-9.-]{1,10}$")

# Deterministic reference prices used when yfinance is unreachable in offline/dev environments.
MOCK_PRICES: dict[str, float] = {
    "AAPL": 228.50,
    "MSFT": 422.10,
    "GOOGL": 176.40,
    "AMZN": 205.80,
    "NVDA": 138.25,
    "TSLA": 342.00,
    "META": 592.30,
    "NTRS": 104.75,
    "JPM": 244.60,
    "BLK": 1025.40,
    "SPY": 598.20,
    "QQQ": 512.75,
    "VTI": 294.15,
    "BND": 72.80,
}

_price_cache: dict[str, tuple[float, PriceResponse]] = {}


def clear_cache() -> None:
    """Clear the in-memory price cache."""
    _price_cache.clear()


def normalize_symbol(symbol: str) -> str:
    """Normalize and validate a ticker symbol."""
    cleaned = symbol.strip().upper()
    if not SYMBOL_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ticker symbol format: '{symbol}'.",
        )
    return cleaned


def _fetch_from_yfinance(symbol: str) -> float | None:
    """Fetch the latest closing price from yfinance, returning None on failure."""
    try:
        ticker = yf.Ticker(symbol)
        history = ticker.history(period="5d")
        if history is None or history.empty:
            return None
        latest_close = float(history["Close"].dropna().iloc[-1])
        if latest_close <= 0:
            return None
        return round(latest_close, 4)
    except Exception:
        return None


def get_quote(symbol: str) -> PriceResponse:
    """Return the current price for a symbol using cache, yfinance, or mock fallback."""
    normalized = normalize_symbol(symbol)
    now_mono = time.monotonic()

    cached_entry = _price_cache.get(normalized)
    if cached_entry is not None:
        expires_at, cached_quote = cached_entry
        if now_mono < expires_at:
            return cached_quote.model_copy(update={"cached": True})

    live_price = _fetch_from_yfinance(normalized)
    if live_price is not None:
        quote = PriceResponse(
            symbol=normalized,
            price=live_price,
            source="yfinance",
            cached=False,
            as_of=datetime.now(timezone.utc),
        )
    elif normalized in MOCK_PRICES:
        quote = PriceResponse(
            symbol=normalized,
            price=MOCK_PRICES[normalized],
            source="mock",
            cached=False,
            as_of=datetime.now(timezone.utc),
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown or unavailable ticker symbol: '{normalized}'.",
        )

    ttl = max(0, get_settings().market_cache_ttl_seconds)
    if ttl > 0:
        _price_cache[normalized] = (now_mono + ttl, quote)
    return quote


def get_batch_quotes(symbols: list[str]) -> BatchPricesResponse:
    """Fetch quotes for multiple ticker symbols."""
    if not symbols:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one symbol must be provided.",
        )
    quotes: dict[str, PriceResponse] = {}
    for raw_symbol in symbols:
        if not raw_symbol.strip():
            continue
        quote = get_quote(raw_symbol)
        quotes[quote.symbol] = quote
    if not quotes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one valid symbol must be provided.",
        )
    return BatchPricesResponse(prices=quotes)


def get_price_history(symbol: str, days: int = 30) -> HistoryResponse:
    """Return historical daily closing prices for a symbol, with mock fallback."""
    normalized = normalize_symbol(symbol)
    try:
        ticker = yf.Ticker(normalized)
        hist = ticker.history(period=f"{days}d")
        if hist is not None and not hist.empty:
            points = [
                HistoryPoint(
                    date=idx.strftime("%Y-%m-%d"),
                    close=round(float(val), 2),
                )
                for idx, val in hist["Close"].dropna().items()
            ]
            if points:
                return HistoryResponse(symbol=normalized, source="yfinance", points=points)
    except Exception:
        pass

    if normalized not in MOCK_PRICES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown or unavailable ticker symbol: '{normalized}'.",
        )

    base_price = MOCK_PRICES[normalized]
    today = datetime.now(timezone.utc).date()
    points = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        # Mild deterministic wave ending at base_price
        wave = ((offset % 7) - 3) * 0.004
        price = round(base_price * (1.0 - offset * 0.001 + wave), 2)
        if offset == 0:
            price = round(base_price, 2)
        points.append(HistoryPoint(date=day.isoformat(), close=price))
    return HistoryResponse(symbol=normalized, source="mock", points=points)
