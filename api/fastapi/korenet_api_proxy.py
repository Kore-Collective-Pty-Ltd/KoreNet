"""Forward legacy FastAPI routes to the live KoreNet.API gateway."""

from __future__ import annotations

import os
from typing import Any

from fastapi import HTTPException, Request, Response, status

try:
    import httpx
except ImportError:  # pragma: no cover - optional in some dev shells
    httpx = None


def korenet_api_upstream() -> str:
    explicit = os.getenv("KORENET_API_UPSTREAM")
    if explicit:
        return explicit.rstrip("/")
    legacy = os.getenv("KORENET_API_URL", "").rstrip("/")
    if legacy:
        # Strip trailing /api/v1 when operators set public API base URL.
        for suffix in ("/api/v1", "/api"):
            if legacy.endswith(suffix):
                legacy = legacy[: -len(suffix)]
                break
        return legacy
    return "http://korenet-korenet-api.default.svc.cluster.local:8080"


def proxy_disabled_detail(endpoint: str) -> dict[str, Any]:
    from datetime import datetime, timezone
    from uuid import uuid4

    return {
        "error": "STUB_ENDPOINT_DISABLED",
        "message": f"Endpoint {endpoint} is disabled until backed by production implementation",
        "endpoint": endpoint,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": str(uuid4()),
    }


def raise_proxy_disabled(endpoint: str) -> None:
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=proxy_disabled_detail(endpoint),
    )


async def proxy_to_korenet_api(
    method: str,
    path: str,
    request: Request,
    *,
    json_body: Any | None = None,
    raw_body: bytes | None = None,
    preserve_response: bool = False,
) -> Any:
    """Proxy a request to KoreNet.API, preserving auth headers and query params."""
    if httpx is None:
        raise_proxy_disabled(path)

    upstream = korenet_api_upstream()
    url = f"{upstream}{path if path.startswith('/') else '/' + path}"
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"}
    }

    request_kwargs: dict[str, Any] = {
        "headers": headers,
        "params": dict(request.query_params),
    }
    if raw_body is not None:
        request_kwargs["content"] = raw_body
    elif json_body is not None:
        request_kwargs["json"] = json_body

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(method, url, **request_kwargs)

    if preserve_response:
        response_headers = {
            key: value
            for key, value in response.headers.items()
            if key.lower() in {"content-type", "retry-after", "x-correlation-id"}
        }
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=response_headers,
        )

    if response.status_code >= 400:
        detail: Any
        try:
            detail = response.json()
        except Exception:
            detail = {"message": response.text}
        raise HTTPException(status_code=response.status_code, detail=detail)

    if not response.content:
        return {}
    try:
        return response.json()
    except Exception:
        return {"result": response.text}
