from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
from flask import Flask, jsonify, make_response, session


def _jwt_secret() -> str:
    return (
        os.environ.get("KORENET_JWT_SECRET")
        or os.environ.get("JWT_SECRET_KEY")
        or os.environ.get("JWT_SECRET")
        or ""
    )


def _roles(user: dict) -> list[str]:
    value = user.get("roles") or []
    if isinstance(value, str):
        return [value]
    return [str(role) for role in value]


def _primary_role(roles: list[str]) -> str:
    normalized = {role.lower() for role in roles}
    if "superadmin" in normalized:
        return "superadmin"
    if "admin" in normalized:
        return "admin"
    return "user"


def _mint_admin_jwt(user: dict, secret: str) -> str:
    email = str(user.get("email") or "").strip()
    roles = _roles(user)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.get("sub") or email,
        "email": email,
        "name": user.get("name") or email,
        "iss": os.environ.get("JWT_ISSUER", "korenet-admin-portal"),
        "aud": os.environ.get("JWT_AUDIENCE", "korenet-admin"),
        "iat": now,
        "exp": now + timedelta(hours=12),
        "jti": str(uuid.uuid4()),
        "role": _primary_role(roles),
        "roles": roles,
        "auth_method": user.get("auth_method", "session"),
    }
    token = pyjwt.encode(payload, secret, algorithm="HS256")
    return token.decode("utf-8") if isinstance(token, bytes) else token


def register_admin_session(app: Flask) -> None:
    @app.get("/auth/session", endpoint="admin_auth_session")
    def auth_session():
        user = session.get("user")
        if not isinstance(user, dict):
            response = make_response(jsonify({"authenticated": False}), 401)
            response.headers["Cache-Control"] = "no-store"
            return response

        secret = _jwt_secret()
        if not secret:
            response = make_response(
                jsonify({"authenticated": False, "error": "JWT not configured"}),
                503,
            )
            response.headers["Cache-Control"] = "no-store"
            return response

        roles = _roles(user)
        email = str(user.get("email") or "").strip()
        token = _mint_admin_jwt(user, secret)
        response = jsonify(
            {
                "authenticated": True,
                "token": token,
                "accessToken": token,
                "userId": user.get("sub") or email,
                "username": email.split("@")[0] or user.get("name"),
                "email": email,
                "role": _primary_role(roles),
                "permissions": roles,
                "auth_method": user.get("auth_method"),
            }
        )
        response.headers["Cache-Control"] = "no-store"
        return response