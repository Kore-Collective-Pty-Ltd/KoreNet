"""Portal operator accounts (email login) and deals visibility scopes."""

from __future__ import annotations

import hmac
import os
from dataclasses import dataclass
from typing import Any, Optional

UGANDA_TENANT_IDS = frozenset({"stanbic-uganda", "absa-uganda", "ncba-uganda"})

FLEET_OPERATOR_DOMAINS = frozenset(
    {
        "korenet.cloud",
        "korecollective.co.za",
        "korenet.vip",
        "korechain.cloud",
    }
)

UGANDA_BANK_NEEDLES = (
    "uganda",
    "stanbic uganda",
    "absa uganda",
    "ncba uganda",
    "bank of uganda",
    "bou",
    "sbicugkx",
    "barbugkx",
)

BANK_SCOPE_NEEDLES: dict[str, tuple[str, ...]] = {
    "fnb": ("fnb", "first national bank", "firnzajj"),
    "standardbank": ("standard bank", "standardbank", "sbzazajj"),
    "abn-amro": ("abn amro", "abnamro", "abn-amro", "abnanl2a"),
}


@dataclass(frozen=True)
class PortalOperator:
    email: str
    display: str
    deals_scope: str
    password_env: str


OPERATORS: dict[str, PortalOperator] = {
    "bryan@korenet.cloud": PortalOperator(
        email="bryan@korenet.cloud",
        display="Bryan Maiden",
        deals_scope="fnb,standardbank,abn-amro",
        password_env="",
    ),
    "shaun@korenet.cloud": PortalOperator(
        email="shaun@korenet.cloud",
        display="Shaun",
        deals_scope="fnb",
        password_env="",
    ),
    "philip@korenet.cloud": PortalOperator(
        email="philip@korenet.cloud",
        display="Philip",
        deals_scope="uganda",
        password_env="KORENET_PORTAL_OPERATOR_PHILIP_PASSWORD",
    ),
}


def normalize_email(email: str) -> str:
    return email.strip().lower()


def authenticate_operator(email: str, password: str) -> Optional[PortalOperator]:
    normalized = normalize_email(email)
    if not password:
        return None

    op = OPERATORS.get(normalized)
    if op:
        expected = os.environ.get(op.password_env, "").strip() if op.password_env else ""
        if not expected:
            expected = _shared_password()
        if expected and hmac.compare_digest(expected, password):
            return op

    # Any fleet operator domain with the shared password gets full deals scope.
    domain = normalized.rsplit("@", 1)[-1] if "@" in normalized else ""
    if domain in FLEET_OPERATOR_DOMAINS:
        shared = _shared_password()
        if shared and hmac.compare_digest(shared, password):
            local = normalized.split("@", 1)[0].replace(".", " ").title()
            return PortalOperator(
                email=normalized,
                display=local or normalized,
                deals_scope="",
                password_env="",
            )
    return None


def _shared_password() -> str:
    return (
        os.environ.get("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "").strip()
        or os.environ.get("KORENET_ADMIN_PASSWORD", "").strip()
    )


def operator_session_payload(op: PortalOperator) -> dict[str, str]:
    return {
        "operator_email": op.email,
        "operator_display": op.display,
        "deals_scope": op.deals_scope,
    }


def deals_scope_from_session(session: dict[str, Any]) -> Optional[str]:
    scope = session.get("deals_scope")
    if scope is None:
        return None
    text = str(scope).strip().lower()
    return text if text else None


def is_operator_session(session: dict[str, Any]) -> bool:
    return bool(session.get("operator_email"))


def matches_deals_scope(settlement: dict[str, Any], scope: Optional[str]) -> bool:
    if not scope:
        return True
    return any(_matches_scope(settlement, item) for item in _scope_tokens(scope))


def _scope_tokens(scope: str) -> tuple[str, ...]:
    return tuple(item.strip().lower() for item in scope.split(",") if item.strip())


def _matches_scope(settlement: dict[str, Any], scope: str) -> bool:
    if scope == "uganda":
        return _matches_uganda(settlement)
    needles = BANK_SCOPE_NEEDLES.get(scope)
    if not needles:
        return False
    tenant = str(settlement.get("tenant") or settlement.get("tenantId") or "").lower()
    if tenant == scope:
        return True
    haystack = " ".join(
        str(settlement.get(key) or "")
        for key in (
            "bank", "bankName", "beneficiary", "institution", "institutionName",
            "owner", "reference", "koreId", "vaultName",
        )
    ).lower()
    return any(needle in haystack for needle in needles)


def _matches_uganda(settlement: dict[str, Any]) -> bool:
    currency = str(settlement.get("currency") or "").upper()
    if currency == "UGX":
        return True

    jurisdiction = str(settlement.get("jurisdiction") or "").upper()
    if jurisdiction in {"BOU", "UGANDA", "UG"}:
        return True

    tenant = str(settlement.get("tenant") or settlement.get("tenantId") or "").lower()
    if tenant in UGANDA_TENANT_IDS:
        return True

    corridor = str(settlement.get("corridor") or "").lower()
    if "uganda" in corridor:
        return True

    haystack = " ".join(
        str(settlement.get(key) or "")
        for key in ("bank", "beneficiary", "reference", "koreId")
    ).lower()

    return any(needle in haystack for needle in UGANDA_BANK_NEEDLES)
