"""Authenticated KoreVaults entry point for the KYC evidence workspace."""

import os
import uuid
from urllib.parse import urlsplit

from flask import Blueprint, g, jsonify, redirect, request, session


def configured_workspace():
    value = os.environ.get("KOREVAULTS_KYC_ORIGIN", "")
    if not value or value != value.strip() or any(ord(char) < 33 for char in value):
        return None
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
            or "\\" in value
            or "%" in parsed.netloc
        ):
            return None
        port = parsed.port
    except ValueError:
        return None
    if port is not None and port != 443:
        return None
    return f"https://{parsed.netloc}/"


def register_kyc_workspace(app):
    blueprint = Blueprint("korevaults_kyc", __name__)

    def request_correlation():
        if getattr(g, "kyc_correlation_id", None):
            return g.kyc_correlation_id
        supplied = request.headers.get("X-Correlation-ID", "")
        try:
            parsed = uuid.UUID(supplied)
            valid = str(parsed) == supplied.lower()
        except ValueError:
            valid = False
        g.kyc_correlation_id = supplied if valid else str(uuid.uuid4())
        return g.kyc_correlation_id

    @blueprint.before_request
    def require_user_session():
        request_correlation()
        if not session.get("user"):
            return jsonify({"code": "sign_in_required", "correlationId": g.kyc_correlation_id}), 401
        return None

    @blueprint.after_request
    def private_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Correlation-ID"] = request_correlation()
        return response

    @blueprint.get("/kyc")
    def workspace():
        origin = configured_workspace()
        if origin is None:
            return jsonify({"code": "kyc_workspace_not_configured", "basePlatform": "KoreVaults",
                            "correlationId": g.kyc_correlation_id}), 503
        return redirect(origin, code=303)

    @blueprint.get("/api/kyc-workspace")
    def workspace_status():
        configured = configured_workspace() is not None
        return jsonify({
            "basePlatform": "KoreVaults",
            "correlationId": g.kyc_correlation_id,
            "workspace": "KoreKYC",
            "entrypoint": "/kyc",
            "mode": "OMEGA_FULL",
            "state": "CONFIGURED_NOT_VERIFIED" if configured else "MISSING_CONFIGURATION",
            "authentication": "independent-delegated-oidc",
            "evidenceStorage": "korekyc-encrypted-store",
            "financialVaultMutation": False,
            "tokensForwarded": False,
            "providerAcceptance": "UNKNOWN",
        })

    app.register_blueprint(blueprint)