"""
Sovereign Override Gate — KoreNet SA Rail connector policy module.

Determines whether a sovereign override is allowed when external bank OAuth2
endpoints are unavailable.  KoreNet operates as sovereign rail authority for
domestic SA corridors: if the bank's OAuth endpoint is unreachable (network
partition, scheduled maintenance, dev/staging environment) the rail remains
open under DEGRADED status with the real auth error recorded — never
SOVEREIGN_CONNECTED, which is reserved for verified auth+health.  In production, live OAuth is required
for any real-money movement; the gate raises if the override would bypass live
authentication in a production context.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Environment variables that signal a production deployment. Either being
# truthy (or ASPNETCORE_ENVIRONMENT == "production") marks production so the
# gate is fail-closed there.
_PROD_ENV_VAR = "KORENET_PRODUCTION"
_ASPNET_ENV_VAR = "ASPNETCORE_ENVIRONMENT"
# Break-glass: when truthy, an operator has explicitly authorised sovereign
# override in production (audited, deliberate — never a silent default).
_OVERRIDE_ALLOWED_VAR = "KORENET_SOVEREIGN_OVERRIDE_ALLOWED"

_TRUTHY = {"1", "true", "yes", "on"}


class SovereignOverrideBlocked(RuntimeError):
    """Raised when a sovereign override is refused in a production context."""


class SovereignOverrideBlocked(RuntimeError):
    """Live bank authentication is required for a production connection."""


def is_production() -> bool:
    """Return True when running in a production environment."""
    return (
        os.getenv(_PROD_ENV_VAR, "").strip().lower() in {"1", "true", "yes", "on"}
        or os.getenv("ASPNETCORE_ENVIRONMENT", "").strip().lower() == "production"
        or os.getenv("KORE_ENVIRONMENT", "").strip().lower() == "production"
    )


def allow_sovereign_override() -> bool:
    """Allow the development fallback only outside production."""
    return not is_production()


def require_live_oauth_or_raise(bank_name: str, exc: Exception) -> None:
    """Reject production OAuth failure; environment flags cannot authorize bypass."""
    if allow_sovereign_override():
        return
    correlation_id = os.getenv("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    payload = {
        "eventType": "SovereignOverrideBlocked",
        "source": "sovereign-override-gate",
        "severity": "HIGH",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestamp": timestamp,
        "timestampUtc": timestamp,
        "exceptionType": type(exc).__name__,
    }
    logger.error(json.dumps(payload))
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import \
            _publish

        _publish("korenet-vault-errors", payload)
    except Exception as routing_error:
        logger.error(
            json.dumps(
                {
                    **payload,
                    "eventType": "OAuthErrorRoutingFailed",
                    "exceptionType": type(routing_error).__name__,
                }
            )
        )
    raise SovereignOverrideBlocked(
        "Production bank connection requires live OAuth authentication"
    ) from exc
