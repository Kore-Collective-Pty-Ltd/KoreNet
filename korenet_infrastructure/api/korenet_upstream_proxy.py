"""Forward infrastructure FastAPI routes to the live KoreNet.API gateway."""
from __future__ import annotations

import os
from typing import Any

from fastapi import HTTPException, Request, status

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None


def korenet_api_upstream() -> str:
    explicit = os.getenv("KORENET_API_UPSTREAM")
    if explicit:
        return explicit.rstrip("/")
    legacy = os.getenv("KORENET_API_URL", "").rstrip("/")
    if legacy:
        for suffix in ("/api/v1", "/api"):
            if legacy.endswith(suffix):
                legacy = legacy[: -len(suffix)]
                break
        return legacy
    return "http://korenet-korenet-api.default.svc.cluster.local:8080"


async def proxy_to_korenet_api(
    method: str,
    path: str,
    request: Request,
    *,
    json_body: Any | None = None,
) -> Any:
    if httpx is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "UPSTREAM_PROXY_UNAVAILABLE",
                "message": "httpx is required to proxy to KoreNet.API",
                "path": path,
            },
        )

    upstream = korenet_api_upstream()
    url = f"{upstream}{path if path.startswith('/') else '/' + path}"
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"}
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.request(
            method,
            url,
            headers=headers,
            json=json_body,
            params=dict(request.query_params),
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
