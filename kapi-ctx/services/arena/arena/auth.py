"""Arena identity + RBAC + entitlement (§14, §17, §23).

Operators authenticate with Microsoft Entra ID (access token, app roles in the
``roles`` claim). Service callers may present the fleet RS256 JWT
(``https://auth.korenet.cloud`` / ``korenet-fleet``). Nothing is trusted
unverified: with neither verifier configured every protected route returns
503 (fail closed).

Personas map to Entra app roles named ``Arena.<Persona>``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List, Optional, Set

from fastapi import HTTPException, Request

from .security import FleetAuthError, FleetSecurity

PERSONAS = (
    "Executive",
    "Treasury",
    "TreasuryOperations",
    "PaymentsOperations",
    "SettlementOperations",
    "BankOperations",
    "UniversalBanker",
    "Compliance",
    "Risk",
    "Audit",
    "Reconciliation",
    "TechnicalOperations",
    "PlatformOperations",
    "SuperAdmin",
)


@dataclass
class Principal:
    subject: str
    name: str
    personas: FrozenSet[str]
    entitlements: FrozenSet[str] = frozenset()
    tenant_id: Optional[str] = None
    auth_method: str = ""
    claims: Dict[str, Any] = field(default_factory=dict)

    def has(self, *personas: str) -> bool:
        return "SuperAdmin" in self.personas or bool(self.personas & set(personas))

    def entitled(self, scope: Optional[str]) -> bool:
        """Entitlement is explicit. ``*`` grants all scopes; no scope = no check."""
        if not scope:
            return True
        return "*" in self.entitlements or scope in self.entitlements or any(
            scope.startswith(e[:-1]) for e in self.entitlements if e.endswith("*")
        )


def _personas_from_roles(roles: List[str]) -> Set[str]:
    out = set()
    for r in roles or []:
        name = r.split(".", 1)[1] if r.startswith("Arena.") else r
        if name in PERSONAS:
            out.add(name)
    return out


class ArenaAuthenticator:
    def __init__(self) -> None:
        self.tenant_id = os.getenv("ARENA_ENTRA_TENANT_ID", "").strip() or None
        self.audience = os.getenv("ARENA_ENTRA_AUDIENCE", "").strip() or None
        self._jwks = None
        if self.tenant_id and self.audience:
            import jwt

            self._jwks = jwt.PyJWKClient(f"https://login.microsoftonline.com/{self.tenant_id}/discovery/v2.0/keys", cache_keys=True)
        self.fleet = FleetSecurity("arena", "ARENA", enforce_default=True)

    @property
    def configured(self) -> bool:
        return bool(self._jwks) or bool(self.fleet.jwt_public_key)

    def _entra(self, token: str) -> Dict[str, Any]:
        import jwt

        key = self._jwks.get_signing_key_from_jwt(token).key
        return jwt.decode(
            token, key, algorithms=["RS256"], audience=self.audience,
            issuer=f"https://login.microsoftonline.com/{self.tenant_id}/v2.0",
            options={"require": ["exp", "iat", "iss", "aud"]},
        )

    def authenticate(self, request: Request) -> Principal:
        if not self.configured:
            raise HTTPException(503, {"error": "AUTH_NOT_CONFIGURED", "message": "Arena fails closed without an identity verifier"})
        authz = request.headers.get("authorization", "")
        token = authz[7:].strip() if authz.lower().startswith("bearer ") else ""
        if not token:
            raise HTTPException(401, {"error": "TOKEN_MISSING"})
        claims: Optional[Dict[str, Any]] = None
        method = ""
        if self._jwks:
            try:
                claims, method = self._entra(token), "entra"
            except Exception:
                claims = None
        if claims is None and self.fleet.jwt_public_key:
            try:
                claims, method = self.fleet.jwt.verify(token), "fleet-jwt"
            except FleetAuthError:
                claims = None
        if claims is None:
            raise HTTPException(401, {"error": "TOKEN_INVALID"})
        ents = claims.get("entitlements") or claims.get("koreid_entitlements") or []
        if isinstance(ents, str):
            ents = ents.split()
        return Principal(
            subject=str(claims.get("oid") or claims.get("sub")),
            name=str(claims.get("preferred_username") or claims.get("name") or claims.get("sub")),
            personas=frozenset(_personas_from_roles(claims.get("roles") or [])),
            entitlements=frozenset(ents),
            tenant_id=claims.get("tid") or claims.get("tenant_id"),
            auth_method=method,
            claims={k: claims.get(k) for k in ("iss", "aud", "exp", "tid")},
        )


AUTH = ArenaAuthenticator()


def current_principal(request: Request) -> Principal:
    return AUTH.authenticate(request)


# ---------------------------------------------------------------------------
# Persona → workspace tiles (§14/§15)
# ---------------------------------------------------------------------------

ALL_TILES = (
    "payments", "settlements", "universal-settlement", "ledger-live", "nostro", "liquidity", "vaults", "banks",
    "countries", "central-banks", "bridges", "connectors", "nodes", "agents", "supernodes", "service-bus",
    "iso-pipelines", "runbooks", "exceptions", "reconciliation", "approvals", "compliance", "risk", "alerts",
    "incidents", "sla-breaches", "audit",
)

PERSONA_TILES: Dict[str, tuple] = {
    "Executive": ("payments", "settlements", "liquidity", "nostro", "banks", "countries", "bridges", "sla-breaches", "incidents", "risk"),
    "Treasury": ("liquidity", "nostro", "vaults", "settlements", "banks", "approvals", "risk"),
    "TreasuryOperations": ("liquidity", "nostro", "vaults", "settlements", "exceptions", "approvals", "runbooks", "sla-breaches"),
    "PaymentsOperations": ("payments", "ledger-live", "exceptions", "approvals", "connectors", "iso-pipelines", "sla-breaches", "alerts"),
    "SettlementOperations": ("settlements", "universal-settlement", "ledger-live", "reconciliation", "nostro", "exceptions", "approvals", "sla-breaches"),
    "BankOperations": ("banks", "central-banks", "connectors", "nodes", "agents", "bridges", "exceptions", "incidents"),
    "UniversalBanker": ("payments", "settlements", "banks", "countries", "ledger-live", "approvals"),
    "Compliance": ("compliance", "payments", "exceptions", "approvals", "audit", "alerts"),
    "Risk": ("risk", "liquidity", "nostro", "exceptions", "sla-breaches", "incidents"),
    "Audit": ("audit", "approvals", "reconciliation", "ledger-live", "exceptions"),
    "Reconciliation": ("reconciliation", "nostro", "ledger-live", "exceptions", "payments"),
    "TechnicalOperations": ("connectors", "nodes", "agents", "supernodes", "service-bus", "iso-pipelines", "alerts", "incidents", "runbooks"),
    "PlatformOperations": ("nodes", "agents", "supernodes", "service-bus", "bridges", "alerts", "incidents", "runbooks", "audit"),
    "SuperAdmin": ALL_TILES,
}


def tiles_for(principal: Principal) -> List[str]:
    out: List[str] = []
    for p in sorted(principal.personas):
        for t in PERSONA_TILES.get(p, ()):
            if t not in out:
                out.append(t)
    return out
