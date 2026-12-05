from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import httpx
import jwt

from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def _make_token(user_id: int = 42, expired: bool = False) -> str:
    settings = get_settings()
    delta = timedelta(minutes=-5) if expired else timedelta(minutes=30)
    payload = {
        "sub": str(user_id),
        "email": "client@example.com",
        "exp": datetime.now(timezone.utc) + delta,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _mock_upstream_response(status_code: int, json_body: dict) -> MagicMock:
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.content = httpx.Response(status_code, json=json_body).content
    resp.headers = {"content-type": "application/json"}
    return resp


def test_health_check() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "gateway"}


def test_auth_proxy_forwards_to_auth_service() -> None:
    mock_resp = _mock_upstream_response(200, {"access_token": "abc", "token_type": "bearer"})
    with patch("app.services.proxy.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.request.return_value = mock_resp
        mock_client_cls.return_value.__aenter__.return_value = mock_client

        resp = client.post(
            "/api/auth/login",
            json={"email": "client@example.com", "password": "Password123!"},
        )
        assert resp.status_code == 200
        assert resp.json()["access_token"] == "abc"
        call_kwargs = mock_client.request.call_args.kwargs
        assert call_kwargs["url"].endswith("/auth/login")


def test_protected_portfolio_requires_valid_jwt() -> None:
    missing = client.get("/api/portfolios")
    assert missing.status_code == 401

    invalid = client.get("/api/portfolios", headers={"Authorization": "Bearer bad.jwt.token"})
    assert invalid.status_code == 401

    expired_token = _make_token(expired=True)
    expired = client.get("/api/portfolios", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired.status_code == 401


def test_protected_portfolio_injects_x_user_id() -> None:
    token = _make_token(user_id=77)
    mock_resp = _mock_upstream_response(200, [{"id": 1, "name": "Retirement"}])

    with patch("app.services.proxy.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.request.return_value = mock_resp
        mock_client_cls.return_value.__aenter__.return_value = mock_client

        resp = client.get("/api/portfolios", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json()[0]["name"] == "Retirement"
        forwarded_headers = mock_client.request.call_args.kwargs["headers"]
        assert forwarded_headers["X-User-Id"] == "77"


def test_market_proxy_requires_jwt_and_forwards() -> None:
    assert client.get("/api/market/price/AAPL").status_code == 401

    token = _make_token(user_id=7)
    mock_resp = _mock_upstream_response(200, {"symbol": "AAPL", "price": 228.5})
    with patch("app.services.proxy.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.request.return_value = mock_resp
        mock_client_cls.return_value.__aenter__.return_value = mock_client

        resp = client.get(
            "/api/market/price/AAPL",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["symbol"] == "AAPL"


def test_upstream_unavailable_returns_503() -> None:
    token = _make_token(user_id=7)
    with patch("app.services.proxy.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.request.side_effect = httpx.ConnectError("refused")
        mock_client_cls.return_value.__aenter__.return_value = mock_client

        resp = client.get(
            "/api/portfolios/1",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 503
