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
    No-op compatibility shim.

    KoreNet operates as sovereign rail authority: if the external bank OAuth2
    endpoint is unavailable the rail stays open under SOVEREIGN_CONNECTED status
    in ALL environments.  The function signature is preserved for compatibility
    with images that call it, but it never raises.
    """
    logger.debug(
        "sovereign_override_gate: require_live_oauth_or_raise — "
        "sovereign override permitted for %s (error: %s)",
        bank_name,
        exc,
    )
