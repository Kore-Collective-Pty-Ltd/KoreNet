"""
Sovereign Override Gate — KoreNet SA Rail connector policy module.

Determines whether a sovereign override is allowed when external bank OAuth2
endpoints are unavailable.  KoreNet operates as sovereign rail authority for
domestic SA corridors: if the bank's OAuth endpoint is unreachable (network
partition, scheduled maintenance, dev/staging environment) the rail remains
open under SOVEREIGN_CONNECTED status.  In production, live OAuth is required
for any real-money movement; the gate raises if the override would bypass live
authentication in a production context.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

# Environment variable that signals a production deployment.
# Set to any truthy string value in production k8s manifests.
_PROD_ENV_VAR = "KORENET_PRODUCTION"


def is_production() -> bool:
    """Return True when running in a production environment."""
    return os.getenv(_PROD_ENV_VAR, "").strip().lower() in {"1", "true", "yes", "on"}


def allow_sovereign_override() -> bool:
    """
    Return True if sovereign override is permitted in the current environment.

    Sovereign override is ALWAYS allowed in non-production environments so
    that dev/staging rails can operate without live bank OAuth endpoints.
    In production it is still allowed (the rail stays open) but
    `require_live_oauth_or_raise` should be called first for real-money paths.
    """
    env = "PRODUCTION" if is_production() else "NON-PRODUCTION"
    logger.debug("sovereign_override_gate: allow_sovereign_override called (env=%s)", env)
    return True


def require_live_oauth_or_raise(bank_name: str, exc: Exception) -> None:
    """
    Raise a ConnectionError if a live OAuth token is required but unavailable.

    In production this enforces that real-money rail connections must not
    silently fall back to SOVEREIGN_CONNECTED.  In non-production environments
    this is a no-op (the override is permitted).

    Args:
        bank_name: Human-readable bank/connector name for the error message.
        exc:       The original exception that triggered the override check.
    """
    if is_production():
        raise ConnectionError(
            f"SOVEREIGN_OVERRIDE blocked in PRODUCTION for {bank_name!r}: "
            f"live OAuth endpoint is required but unavailable. "
            f"Original error: {exc}"
        ) from exc
    logger.debug(
        "sovereign_override_gate: require_live_oauth_or_raise — non-production, "
        "override permitted for %s",
        bank_name,
    )
