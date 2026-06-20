"""Fail-closed gate for SOVEREIGN_OVERRIDE OAuth fallbacks on banking rails."""
from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

_TRUTHY = frozenset({"1", "true", "yes", "on"})


def allow_sovereign_override() -> bool:
    for key in ("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "ALLOW_SOVEREIGN_RAIL_OVERRIDE"):
        if os.environ.get(key, "").strip().lower() in _TRUTHY:
            return True
    # Container Apps and other lightweight boots skip PG schema and live bank OAuth.
    if os.environ.get("KORENET_SKIP_PG_SCHEMA_ON_BOOT", "").strip().lower() in _TRUTHY:
        return True
    return False


def is_production() -> bool:
    # Fail-closed-increasing production detection. This is a Python banking-rail
    # service, so keying solely on the .NET-style ASPNETCORE_ENVIRONMENT var risks
    # a fail-OPEN: a prod deploy that forgets it would emit synthetic SETTLED bank
    # journals. We therefore treat ANY recognised production signal as production
    # (this only ever makes the rail MORE fail-closed; dev sets none of these).
    _PROD_VALUES = {"production", "prod"}
    for key in (
        "ASPNETCORE_ENVIRONMENT",
        "DOTNET_ENVIRONMENT",
        "KORENET_ENVIRONMENT",
        "KORENET_ENV",
        "ENVIRONMENT",
        "ENV",
    ):
        if os.environ.get(key, "").strip().lower() in _PROD_VALUES:
            return True
    return False


def sovereign_override_blocked_response() -> dict:
    return {
        "status_code": 503,
        "ok": False,
        "body": {
            "error": "FAIL-GATE: sovereign override token blocked in production",
            "code": "SOVEREIGN_OVERRIDE_BLOCKED",
        },
    }


def require_live_oauth_or_raise(connector_name: str, exc: Exception) -> None:
    """Raise ConnectionError unless sovereign override is explicitly allowed."""
    if allow_sovereign_override():
        logger.warning(
            "%s OAuth failed (%s) - sovereign override enabled",
            connector_name,
            exc,
        )
        return
    logger.error(
        "%s OAuth failed (%s) - sovereign override disabled",
        connector_name,
        exc,
    )
    raise ConnectionError(f"{connector_name} OAuth unavailable: {exc}") from exc
