from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from app.main import app
from app.services.market_service import clear_cache

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    clear_cache()


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "market_service"}


def test_get_price_yfinance_success_and_cache() -> None:
    mock_df = pd.DataFrame({"Close": [225.0, 231.45]})
    mock_ticker = MagicMock()
    mock_ticker.history.return_value = mock_df

    with patch("app.services.market_service.yf.Ticker", return_value=mock_ticker) as patched:
        first = client.get("/market/price/aapl")
        assert first.status_code == 200
        data1 = first.json()
        assert data1["symbol"] == "AAPL"
        assert data1["price"] == 231.45
        assert data1["source"] == "yfinance"
        assert data1["cached"] is False

        second = client.get("/market/price/AAPL")
        assert second.status_code == 200
        data2 = second.json()
        assert data2["cached"] is True
        assert data2["price"] == 231.45
        # yfinance should only be called once due to cache hit
        patched.assert_called_once_with("AAPL")


def test_get_price_mock_fallback_when_yfinance_fails() -> None:
    with patch("app.services.market_service.yf.Ticker", side_effect=RuntimeError("network down")):
        response = client.get("/market/price/NTRS")
        assert response.status_code == 200
        data = response.json()
        assert data["symbol"] == "NTRS"
        assert data["source"] == "mock"
        assert data["price"] > 0


def test_get_price_unknown_symbol_returns_404() -> None:
    mock_ticker = MagicMock()
    mock_ticker.history.return_value = pd.DataFrame()

    with patch("app.services.market_service.yf.Ticker", return_value=mock_ticker):
        response = client.get("/market/price/ZZZZZZ")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == 404


def test_get_price_invalid_symbol_format_returns_422() -> None:
    response = client.get("/market/price/INVALID$SYM")
    assert response.status_code == 422


def test_get_batch_prices_and_empty_error() -> None:
    with patch("app.services.market_service.yf.Ticker", side_effect=RuntimeError("offline")):
        resp = client.get("/market/prices?symbols=AAPL,MSFT")
        assert resp.status_code == 200
        prices = resp.json()["prices"]
        assert "AAPL" in prices
        assert "MSFT" in prices

        empty_resp = client.get("/market/prices?symbols=,,,")
        assert empty_resp.status_code == 422


def test_get_history_yfinance_and_fallback() -> None:
    dates = pd.to_datetime(["2026-12-01", "2026-12-02"])
    mock_df = pd.DataFrame({"Close": [100.0, 102.5]}, index=dates)
    mock_ticker = MagicMock()
    mock_ticker.history.return_value = mock_df

    with patch("app.services.market_service.yf.Ticker", return_value=mock_ticker):
        resp = client.get("/market/history/AAPL?days=10")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source"] == "yfinance"
        assert len(body["points"]) == 2

    with patch("app.services.market_service.yf.Ticker", side_effect=RuntimeError("offline")):
        fallback = client.get("/market/history/MSFT?days=7")
        assert fallback.status_code == 200
        fb_body = fallback.json()
        assert fb_body["source"] == "mock"
        assert len(fb_body["points"]) == 7

        unknown = client.get("/market/history/UNKNOWN9?days=7")
        assert unknown.status_code == 404
