from typing import Any

from fastapi import HTTPException, Request, Response, status
import httpx

from app.core.config import get_settings


async def forward_request(
    request: Request,
    upstream_base_url: str,
    upstream_path: str,
    extra_headers: dict[str, str] | None = None,
) -> Response:
    """Forward an incoming HTTP request to an upstream microservice."""
    settings = get_settings()
    target_url = f"{upstream_base_url.rstrip('/')}{upstream_path}"

    headers: dict[str, str] = {}
    auth_header = request.headers.get("authorization")
    if auth_header:
        headers["Authorization"] = auth_header
    content_type = request.headers.get("content-type")
    if content_type:
        headers["Content-Type"] = content_type
    if extra_headers:
        headers.update(extra_headers)

    body = await request.body()

    try:
        async with httpx.AsyncClient(timeout=settings.proxy_timeout_seconds) as client:
            upstream_resp = await client.request(
                method=request.method,
                url=target_url,
                params=dict(request.query_params),
                content=body if body else None,
                headers=headers,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Upstream service unavailable: {upstream_base_url}",
        ) from exc

    excluded_headers = {"content-encoding", "transfer-encoding", "connection", "content-length"}
    resp_headers: dict[str, Any] = {
        k: v for k, v in upstream_resp.headers.items() if k.lower() not in excluded_headers
    }
    return Response(
        content=upstream_resp.content,
        status_code=upstream_resp.status_code,
        headers=resp_headers,
        media_type=upstream_resp.headers.get("content-type"),
    )
