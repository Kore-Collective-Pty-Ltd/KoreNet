"""Block in-memory tenant scaffold API routes in production unless explicitly allowed."""

from __future__ import annotations

import os
import re
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

# Tenant scaffold dashboards registered from generated *_rNNN.py services
_SCAFFOLD_PATH = re.compile(
    r"^/api/v1/tenant-[a-z0-9-]+-(?:dashboard|list|create|get)(?:/|$)",
    re.IGNORECASE,
)


def _production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _scaffold_allowed() -> bool:
    return os.environ.get("KORENET_ALLOW_SCAFFOLD", "").lower() in ("1", "true", "yes")


class ScaffoldProductionGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if _production() and not _scaffold_allowed():
            path = request.url.path
            if _SCAFFOLD_PATH.match(path):
                return JSONResponse(
                    status_code=503,
                    content={
                        "success": False,
                        "error": "SCAFFOLD_SERVICE_NOT_DEPLOYED",
                        "detail": (
                            "In-memory tenant scaffold endpoints are disabled in production. "
                            "Implement the domain service or set KORENET_ALLOW_SCAFFOLD=1 for dev parity."
                        ),
                        "path": path,
                    },
                )
        return await call_next(request)
