"""Entra ID delegated-user token validation for chat.korenet.cloud.

The SPA obtains a user token through MSAL; until now the gateway served the
MSAL config but never verified the resulting ``Authorization: Bearer`` token,
so ``/api/*`` accepted unauthenticated calls whenever the ingress let them
through. This module closes that gap.

Validation (all server-side, per token):
    - RS256 signature against the tenant's JWKS (cached 6h, refetch on unknown kid)
    - issuer (``iss``) pinned to the configured tenant (v1 and v2 forms)
    - audience (``aud``) == configured audience or clientId
    - tenant (``tid``) == configured tenant
    - expiry (``exp``) + not-before (``nbf``) with 60s leeway

When ``entra_auth_enabled`` is off the validator is inert — /api/* stays open
exactly as before, so dev/Electron flows without Entra config are unaffected.
When enabled, every /api/* route except ``/api/auth/config`` requires a valid
token; validated claims land on ``request.state.entra`` for KoreID mapping.

Disabled-user revocation is bounded by token lifetime (~1h); a future
increment can add a Graph ``/me`` liveness check for high-risk routes.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import httpx
import jwt
from jwt import PyJWKClient

from .config import Settings
from .logging_utils import get_logger

_LOG = get_logger("entra_auth")

_JWKS_TTL_SECONDS = 6 * 60 * 60
_CLOCK_LEEWAY = 60


@dataclass(frozen=True)
class EntraPrincipal:
    """Validated Entra identity for one request — input to KoreID mapping."""

    object_id: str  # oid — stable Entra object id
    tenant_id: str  # tid
    subject: str  # sub
    preferred_username: str | None
    name: str | None
    roles: tuple[str, ...] = field(default_factory=tuple)
    scopes: tuple[str, ...] = field(default_factory=tuple)
    app_id: str | None = None


class EntraTokenValidator:
    """JWKS-backed bearer validator. One instance per process."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._jwks: PyJWKClient | None = None

    @property
    def enabled(self) -> bool:
        return self._settings.entra_auth_enabled

    def _client(self) -> PyJWKClient:
        if self._jwks is None:
            tenant = self._settings.entra_tenant_id
            self._jwks = PyJWKClient(
                f"https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys",
                cache_jwk_set=True,
                lifespan=_JWKS_TTL_SECONDS,
            )
        return self._jwks

    def _expected_issuers(self) -> set[str]:
        tid = self._settings.entra_tenant_id
        return {
            f"https://login.microsoftonline.com/{tid}/v2.0",
            f"https://sts.windows.net/{tid}/",  # v1 token form
        }

    def validate(self, token: str) -> EntraPrincipal:
        """Verify signature + claims; raises jwt.PyJWTError subclasses on failure."""
        key = self._client().get_signing_key_from_jwt(token).key
        audiences = {self._settings.entra_audience, self._settings.entra_client_id}
        payload = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=list(audiences - {""}),
            issuer=list(self._expected_issuers()),
            leeway=_CLOCK_LEEWAY,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
        if payload.get("tid") != self._settings.entra_tenant_id:
            raise jwt.InvalidIssuerError("tid claim does not match configured tenant")
        scp = payload.get("scp") or ""
        return EntraPrincipal(
            object_id=payload.get("oid") or payload["sub"],
            tenant_id=payload.get("tid") or "",
            subject=payload["sub"],
            preferred_username=payload.get("preferred_username"),
            name=payload.get("name"),
            roles=tuple(payload.get("roles") or ()),
            scopes=tuple(s for s in scp.split(" ") if s),
            app_id=payload.get("azp") or payload.get("appid"),
        )


async def fetch_openid_config(settings: Settings, http: httpx.AsyncClient) -> dict:
    """Diagnostic helper — returns the tenant OIDC metadata (public document)."""
    resp = await http.get(
        f"https://login.microsoftonline.com/{settings.entra_tenant_id}/v2.0/"
        ".well-known/openid-configuration",
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()
