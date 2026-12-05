from fastapi import APIRouter, Depends, Request, Response

from app.core.config import get_settings
from app.core.security import get_current_user_id
from app.services.proxy import forward_request

router = APIRouter(prefix="/api")


@router.api_route("/auth/{path:path}", methods=["GET", "POST"])
async def proxy_auth(path: str, request: Request) -> Response:
    """Proxy authentication requests to auth_service."""
    settings = get_settings()
    return await forward_request(request, settings.auth_service_url, f"/auth/{path}")


@router.api_route("/portfolios", methods=["GET", "POST"])
async def proxy_portfolios_root(
    request: Request,
    user_id: int = Depends(get_current_user_id),
) -> Response:
    """Validate JWT and proxy portfolio root requests to portfolio_service."""
    settings = get_settings()
    return await forward_request(
        request,
        settings.portfolio_service_url,
        "/portfolios",
        extra_headers={"X-User-Id": str(user_id)},
    )


@router.api_route("/portfolios/{path:path}", methods=["GET", "POST", "DELETE"])
async def proxy_portfolios_subpath(
    path: str,
    request: Request,
    user_id: int = Depends(get_current_user_id),
) -> Response:
    """Validate JWT and proxy portfolio subresource requests to portfolio_service."""
    settings = get_settings()
    return await forward_request(
        request,
        settings.portfolio_service_url,
        f"/portfolios/{path}",
        extra_headers={"X-User-Id": str(user_id)},
    )


@router.api_route("/market/{path:path}", methods=["GET"])
async def proxy_market(
    path: str,
    request: Request,
    _: int = Depends(get_current_user_id),
) -> Response:
    """Validate JWT and proxy market data requests to market_service."""
    settings = get_settings()
    return await forward_request(request, settings.market_service_url, f"/market/{path}")
