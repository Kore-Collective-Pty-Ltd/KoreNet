"""Verified human-operator authorization for KoreTradeX commands."""

from __future__ import annotations

import os
from typing import Any

import jwt
from fastapi import Request


class AuthorizationError(RuntimeError):
    def __init__(self, code: str, message: str, status_code: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _operator_roles() -> set[str]:
    configured = os.getenv(
        "KORETRADEX_OPERATOR_ROLES",
        "admin,superadmin,trading_operator,treasury_operator",
    )
    return {role.strip().lower() for role in configured.split(",") if role.strip()}


def _claim_roles(claims: dict[str, Any]) -> set[str]:
    roles = claims.get("roles") or []
    if isinstance(roles, str):
        roles = [roles]
    normalized = {str(role).strip().lower() for role in roles if str(role).strip()}
    primary = str(claims.get("role") or "").strip().lower()
    if primary:
        normalized.add(primary)
    return normalized


def verify_operator(request: Request) -> dict[str, Any]:
    secret = os.getenv("KORENET_JWT_SECRET", "").strip()
    if not secret:
        raise AuthorizationError(
            "AUTH_KEY_NOT_PROVISIONED",
            "KoreTradeX operator authentication is not configured.",
            503,
        )

    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not token.strip():
        raise AuthorizationError(
            "AUTH_REQUIRED", "Authenticated operator session required.", 401
        )

    try:
        claims = jwt.decode(
            token.strip(),
            secret,
            algorithms=["HS256"],
            issuer=os.getenv("JWT_ISSUER", "korenet-admin-portal"),
            audience=os.getenv("JWT_AUDIENCE", "korenet-admin"),
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
    except jwt.PyJWTError as error:
        raise AuthorizationError(
            "AUTH_INVALID", "Operator session is invalid or expired.", 401
        ) from error

    roles = _claim_roles(claims)
    if not roles.intersection(_operator_roles()):
        raise AuthorizationError(
            "AUTH_FORBIDDEN", "Trading operator role required.", 403
        )
    return claims