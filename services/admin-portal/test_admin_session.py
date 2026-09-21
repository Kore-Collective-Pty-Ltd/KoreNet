from __future__ import annotations

import jwt
from flask import Flask, session

from admin_session import register_admin_session


def _app(monkeypatch, jwt_secret: str | None = "test-signing-secret") -> Flask:
    app = Flask(__name__)
    app.secret_key = "test-session-secret"
    if jwt_secret is None:
        monkeypatch.delenv("KORENET_JWT_SECRET", raising=False)
        monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
        monkeypatch.delenv("JWT_SECRET", raising=False)
    else:
        monkeypatch.setenv("KORENET_JWT_SECRET", jwt_secret)
    register_admin_session(app)
    return app


def test_session_bridge_requires_authenticated_session(monkeypatch):
    response = _app(monkeypatch).test_client().get("/auth/session")
    assert response.status_code == 401
    assert response.get_json() == {"authenticated": False}
    assert response.headers["Cache-Control"] == "no-store"


def test_session_bridge_fails_closed_without_jwt_key(monkeypatch):
    app = _app(monkeypatch, None)
    with app.test_client() as client:
        with client.session_transaction() as flask_session:
            flask_session["user"] = {"sub": "user-1", "email": "operator@korenet.cloud"}
        response = client.get("/auth/session")

    assert response.status_code == 503
    assert response.get_json()["error"] == "JWT not configured"


def test_session_bridge_mints_expected_admin_contract(monkeypatch):
    secret = "test-signing-secret"
    app = _app(monkeypatch, secret)
    with app.test_client() as client:
        with client.session_transaction() as flask_session:
            flask_session["user"] = {
                "sub": "user-1",
                "name": "Kore Operator",
                "email": "operator@korenet.cloud",
                "roles": ["admin", "approver"],
                "auth_method": "m365",
            }
        response = client.get("/auth/session")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["authenticated"] is True
    assert payload["username"] == "operator"
    assert payload["role"] == "admin"
    assert payload["permissions"] == ["admin", "approver"]
    claims = jwt.decode(
        payload["token"],
        secret,
        algorithms=["HS256"],
        audience="korenet-admin",
        issuer="korenet-admin-portal",
    )
    assert claims["sub"] == "user-1"
    assert claims["auth_method"] == "m365"