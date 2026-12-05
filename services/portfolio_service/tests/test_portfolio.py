from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx

USER_HEADERS = {"X-User-Id": "1"}
OTHER_USER_HEADERS = {"X-User-Id": "2"}


def _mock_httpx_response(status_code: int, payload: dict) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    return resp


def test_health_check(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "portfolio_service"}


def test_missing_user_header_returns_401(client: TestClient) -> None:
    resp = client.get("/portfolios")
    assert resp.status_code == 401


def test_portfolio_crud_and_user_isolation(client: TestClient) -> None:
    create = client.post(
        "/portfolios",
        headers=USER_HEADERS,
        json={"name": "Core Wealth", "description": "Long-term equities"},
    )
    assert create.status_code == 201
    portfolio_id = create.json()["id"]

    listed = client.get("/portfolios", headers=USER_HEADERS)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Another user cannot access or delete this portfolio
    other_get = client.get(f"/portfolios/{portfolio_id}", headers=OTHER_USER_HEADERS)
    assert other_get.status_code == 404

    delete_resp = client.delete(f"/portfolios/{portfolio_id}", headers=USER_HEADERS)
    assert delete_resp.status_code == 204
    assert client.get("/portfolios", headers=USER_HEADERS).json() == []


def test_average_cost_basis_valuation_and_allocation(client: TestClient) -> None:
    portfolio_id = client.post(
        "/portfolios",
        headers=USER_HEADERS,
        json={"name": "Growth"},
    ).json()["id"]

    with patch(
        "app.services.market_client.httpx.get",
        return_value=_mock_httpx_response(200, {"symbol": "AAPL", "price": 240.0}),
    ):
        assert (
            client.post(
                f"/portfolios/{portfolio_id}/transactions",
                headers=USER_HEADERS,
                json={"symbol": "aapl", "side": "BUY", "quantity": 10, "price": 100.0},
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/portfolios/{portfolio_id}/transactions",
                headers=USER_HEADERS,
                json={"symbol": "AAPL", "side": "BUY", "quantity": 10, "price": 200.0},
            ).status_code
            == 201
        )
        # Sell 5 at 220 -> avg_cost=150, realized_pnl = (220-150)*5 = 350, remaining=15
        assert (
            client.post(
                f"/portfolios/{portfolio_id}/transactions",
                headers=USER_HEADERS,
                json={"symbol": "AAPL", "side": "SELL", "quantity": 5, "price": 220.0},
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/portfolios/{portfolio_id}/transactions",
                headers=USER_HEADERS,
                json={"symbol": "MSFT", "side": "BUY", "quantity": 5, "price": 400.0},
            ).status_code
            == 201
        )

    batch_payload = {
        "prices": {
            "AAPL": {"symbol": "AAPL", "price": 240.0},
            "MSFT": {"symbol": "MSFT", "price": 440.0},
        }
    }
    with patch(
        "app.services.market_client.httpx.get",
        return_value=_mock_httpx_response(200, batch_payload),
    ):
        val_resp = client.get(f"/portfolios/{portfolio_id}", headers=USER_HEADERS)

    assert val_resp.status_code == 200
    data = val_resp.json()
    # AAPL: 15 * 240 = 3600 (cost 2250, unrealized 1350, realized 350)
    # MSFT: 5 * 440 = 2200 (cost 2000, unrealized 200, realized 0)
    assert data["total_value"] == 5800.0
    assert data["total_cost_basis"] == 4250.0
    assert data["total_unrealized_pnl"] == 1550.0
    assert data["total_realized_pnl"] == 350.0
    assert data["total_pnl"] == 1900.0
    assert round(sum(h["allocation_pct"] for h in data["holdings"]), 2) == 100.0

    tx_list = client.get(f"/portfolios/{portfolio_id}/transactions", headers=USER_HEADERS)
    assert tx_list.status_code == 200
    assert len(tx_list.json()) == 4


def test_oversell_zero_quantity_and_unknown_symbol(client: TestClient) -> None:
    portfolio_id = client.post(
        "/portfolios",
        headers=USER_HEADERS,
        json={"name": "Edge Cases"},
    ).json()["id"]

    # Zero quantity -> 422
    zero_qty = client.post(
        f"/portfolios/{portfolio_id}/transactions",
        headers=USER_HEADERS,
        json={"symbol": "AAPL", "side": "BUY", "quantity": 0, "price": 100.0},
    )
    assert zero_qty.status_code == 422

    # Negative price -> 422
    neg_price = client.post(
        f"/portfolios/{portfolio_id}/transactions",
        headers=USER_HEADERS,
        json={"symbol": "AAPL", "side": "BUY", "quantity": 1, "price": -10.0},
    )
    assert neg_price.status_code == 422

    # Unknown symbol from market_service -> 422
    with patch(
        "app.services.market_client.httpx.get",
        return_value=_mock_httpx_response(404, {"error": {"code": 404, "message": "Not found"}}),
    ):
        unknown_sym = client.post(
            f"/portfolios/{portfolio_id}/transactions",
            headers=USER_HEADERS,
            json={"symbol": "ZZZZZZ", "side": "BUY", "quantity": 2, "price": 10.0},
        )
        assert unknown_sym.status_code == 422

    # Buy 5, then attempt to sell 8 -> 400
    with patch(
        "app.services.market_client.httpx.get",
        return_value=_mock_httpx_response(200, {"symbol": "AAPL", "price": 200.0}),
    ):
        client.post(
            f"/portfolios/{portfolio_id}/transactions",
            headers=USER_HEADERS,
            json={"symbol": "AAPL", "side": "BUY", "quantity": 5, "price": 150.0},
        )
        oversell = client.post(
            f"/portfolios/{portfolio_id}/transactions",
            headers=USER_HEADERS,
            json={"symbol": "AAPL", "side": "SELL", "quantity": 8, "price": 160.0},
        )
        assert oversell.status_code == 400
        assert "Insufficient AAPL shares" in oversell.json()["error"]["message"]


def test_market_service_unavailable_returns_503(client: TestClient) -> None:
    portfolio_id = client.post(
        "/portfolios",
        headers=USER_HEADERS,
        json={"name": "Outage Test"},
    ).json()["id"]

    with patch(
        "app.services.market_client.httpx.get",
        side_effect=httpx.ConnectError("connection refused"),
    ):
        resp = client.post(
            f"/portfolios/{portfolio_id}/transactions",
            headers=USER_HEADERS,
            json={"symbol": "AAPL", "side": "BUY", "quantity": 1, "price": 200.0},
        )
        assert resp.status_code == 503
