"""Block tenant scaffold routes only when persistence is unavailable in production."""

from __future__ import annotations

import os
import re
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_SCAFFOLD_PATH = re.compile(
    r"^/api/v1/tenant-[a-z0-9-]+-(?:dashboard|list|create|get)(?:/|$)",
    re.IGNORECASE,
)


def _production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _persistence_ready() -> bool:
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            resolve_sql_connection_string,
        )

        if resolve_sql_connection_string():
            return True
    except Exception:  # noqa: BLE001 - fall through to dev-volatile check
        pass
    if os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes"):
        return True
    return False


class ScaffoldProductionGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if _production() and not _persistence_ready() and _SCAFFOLD_PATH.match(request.url.path):
            return JSONResponse(
                status_code=503,
                content={
                    "success": False,
                    "error": "SCAFFOLD_PERSISTENCE_REQUIRED",
                    "detail": (
                        "Tenant scaffold services require KORENET_SQL_CONNECTION_STRING in production."
                    ),
                    "path": request.url.path,
                },
            )
        return await call_next(request)
