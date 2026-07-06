"""
Sovereign Override Gate — KoreNet SA Rail connector policy module.

Determines whether a sovereign override is allowed when external bank OAuth2
endpoints are unavailable.  In dev/staging the rail may stay open under
SOVEREIGN_CONNECTED status so corridors can operate without live bank OAuth
endpoints.  In PRODUCTION this is FAIL-CLOSED: a real-money rail must never
proceed on a fabricated connection.  When the bank's OAuth endpoint is
unreachable in production, :func:`require_live_oauth_or_raise` RAISES
(``SovereignOverrideBlocked``) unless an operator has explicitly armed the
break-glass override via ``KORENET_SOVEREIGN_OVERRIDE_ALLOWED``.  This mirrors
the fail-closed policy already enforced by ``fnb_connector`` and the codebase's
``citibank_connector`` doctrine (auth failure = hard failure, NOT a silent
sovereign override).  NO_SILENT_FAILURES.
"""

from __future__ import annotations

import logging
import os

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


def is_production() -> bool:
    """Return True when running in a production environment."""
    if os.getenv(_PROD_ENV_VAR, "").strip().lower() in _TRUTHY:
        return True
    return os.getenv(_ASPNET_ENV_VAR, "").strip().lower() == "production"


def _override_explicitly_allowed() -> bool:
    """Return True iff an operator has armed the production break-glass override."""
    return os.getenv(_OVERRIDE_ALLOWED_VAR, "").strip().lower() in _TRUTHY


def allow_sovereign_override() -> bool:
    """
    Return True iff sovereign override is permitted in the current environment.

    - Non-production: always allowed (dev/staging rails operate without live
      bank OAuth endpoints).
    - Production: FAIL-CLOSED — allowed only when an operator has explicitly
      armed the break-glass override via ``KORENET_SOVEREIGN_OVERRIDE_ALLOWED``.
    """
    if not is_production():
        return True
    allowed = _override_explicitly_allowed()
    logger.debug(
        "sovereign_override_gate: allow_sovereign_override (env=PRODUCTION, "
        "break_glass=%s)",
        allowed,
    )
    return allowed


def require_live_oauth_or_raise(bank_name: str, exc: Exception) -> None:
    """
    Enforce live OAuth in production — RAISE rather than fabricate a connection.

    If sovereign override is not permitted (production without an armed
    break-glass override), this raises :class:`SovereignOverrideBlocked`,
    chaining the underlying auth error.  A real-money rail must never proceed
    on a fabricated ``SOVEREIGN_CONNECTED`` state (NO_SILENT_FAILURES).  In
    non-production, or when the break-glass override is explicitly armed, it
    logs and returns so the dev/staging rail can stay open.
    """
    if not allow_sovereign_override():
        logger.error(
            "sovereign_override_gate: REFUSING sovereign override for %s in "
            "production (live OAuth required; arm KORENET_SOVEREIGN_OVERRIDE_"
            "ALLOWED for audited break-glass). Underlying error: %s",
            bank_name,
            exc,
        )
        raise SovereignOverrideBlocked(
            f"live bank OAuth required in production for {bank_name}; "
            f"sovereign override refused (fail-closed): {exc}"
        ) from exc
    logger.warning(
        "sovereign_override_gate: sovereign override permitted for %s "
        "(env=%s, error: %s)",
        bank_name,
        "PRODUCTION-BREAKGLASS" if is_production() else "NON-PRODUCTION",
        exc,
    )
