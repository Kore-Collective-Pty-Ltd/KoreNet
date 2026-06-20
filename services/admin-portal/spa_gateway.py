"""
Admin Portal SPA gateway - serves the React build and M365 OAuth via korenet_auth.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt as pyjwt
from flask import Flask, jsonify, send_from_directory, session

from korenet_auth import register_auth

STATIC_ROOT = Path(os.environ.get("ADMIN_STATIC_ROOT", "/app/static")).resolve()
JWT_SECRET = (
    os.environ.get("KORENET_JWT_SECRET")
    or os.environ.get("JWT_SECRET_KEY")
    or os.environ.get("JWT_SECRET")
    or ""
)
JWT_ISSUER = os.environ.get("JWT_ISSUER", "korenet-admin-portal")
JWT_AUDIENCE = os.environ.get("JWT_AUDIENCE", "korenet-admin")

app = Flask(__name__)
register_auth(app, service_name="Admin Portal - adminportal.korenet.cloud")


def _mint_admin_jwt(user: dict) -> str:
    email = (user.get("email") or "").strip()
    roles = list(user.get("roles") or [])
    primary_role = "superadmin" if "superadmin" in roles else "admin" if "admin" in roles else "user"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.get("sub") or email,
        "email": email,
        "name": user.get("name") or email,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(hours=12),
        "jti": str(uuid.uuid4()),
        "role": primary_role,
        "roles": roles,
        "auth_method": user.get("auth_method", "session"),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")


def _static_file(name: str) -> bool:
    target = (STATIC_ROOT / name).resolve()
    try:
        target.relative_to(STATIC_ROOT)
    except ValueError:
        return False
    return target.is_file()


@app.route("/health")
@app.route("/healthz")
@app.route("/ready")
def health():
    return jsonify({"status": "healthy", "service": "admin-portal"})


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (Admin mesh)."""
    import sys

    from flask import request as _req

    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if _shared not in sys.path:
        sys.path.insert(0, _shared)
    from portal_integration_mesh import build_integration_status  # noqa: E402

    no_recurse = _req.args.get("no_recurse") == "1"
    return jsonify(
        build_integration_status(
            "admin",
            service_name="Admin Portal · admin.korenet.cloud",
            public_url=os.environ.get("ADMIN_PORTAL_PUBLIC_URL", "https://admin.korenet.cloud"),
            no_recurse=no_recurse,
        )
    )


@app.route("/config.json")
def runtime_config():
    return send_from_directory(STATIC_ROOT, "config.json")


@app.route("/auth/session")
def auth_session():
    user = session.get("user")
    if not user:
        return jsonify({"authenticated": False}), 401
    if not JWT_SECRET:
        return jsonify({"error": "JWT not configured"}), 503
    token = _mint_admin_jwt(user)
    if isinstance(token, bytes):
        token = token.decode("utf-8")
    roles = list(user.get("roles") or [])
    primary_role = "superadmin" if "superadmin" in roles else "admin" if "admin" in roles else "user"
    return jsonify(
        {
            "authenticated": True,
            "token": token,
            "accessToken": token,
            "userId": user.get("sub"),
            "username": (user.get("email") or "").split("@")[0] or user.get("name"),
            "email": user.get("email"),
            "role": primary_role,
            "permissions": roles,
            "auth_method": user.get("auth_method"),
        }
    )


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def spa(path: str):
    if path and _static_file(path):
        return send_from_directory(STATIC_ROOT, path)
    return send_from_directory(STATIC_ROOT, "index.html")
