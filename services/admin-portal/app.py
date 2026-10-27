import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
from flask_cors import CORS

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)

import os as _os
import sys as _sys

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Admin Portal · admin.korenet.cloud")
register_ai_chat_popout(app, brand="Admin", service="admin-portal")
# ─────────── Documents feature layer ─────────────────────────────────────
from documents import register_documents  # noqa: E402

register_documents(app)

# ─────────── UX enhancement layer (fail-safe) ────────────────────────────
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Admin Portal")
except Exception:
    pass

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="admin-portal", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
from apex_elite_control_plane import register_apex_elite  # noqa: E402

_apex_cp = register_apex_elite(app, "admin")

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────────── Live admin data proxy ────────────────────────────────────
# Admin API endpoints proxy to the live KoreNet.API admin surface. When the
# upstream is not configured/unreachable the endpoint fails closed (503 via
# the shared no-stubs contract) — never fabricated users/tenants/queues.
KORENET_API_URL = os.getenv("KORENET_API_URL", "").rstrip("/")

try:
    from korenet_no_stubs import reject_synthetic  # noqa: E402
except Exception:  # pragma: no cover - sparse trees

    def reject_synthetic(endpoint: str):  # type: ignore
        return (
            jsonify(
                {
                    "success": False,
                    "error": "SYNTHETIC_ENDPOINT_DISABLED",
                    "detail": (
                        f"{endpoint} requires live KoreNet.API integration; "
                        "synthetic responses are disabled (NO_STUBS=true)."
                    ),
                }
            ),
            503,
        )


def _admin_api_proxy():
    """Proxy the current request to the live KoreNet.API admin surface.

    Returns a Flask response: the upstream JSON when reachable, or an honest
    fail-closed 5xx when the live backend is not configured/unreachable.
    """
    if not KORENET_API_URL:
        blocked = reject_synthetic(request.path)
        if blocked is not None:
            return blocked
        return (
            jsonify({"success": False, "error": "KORENET_API_NOT_CONFIGURED"}),
            503,
        )
    import requests as _requests

    upstream = f"{KORENET_API_URL}{request.path}"
    fwd_headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() in ("authorization", "x-correlation-id", "x-request-id")
    }
    try:
        resp = _requests.get(upstream, headers=fwd_headers, timeout=8)
    except Exception as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "KORENET_API_UNREACHABLE",
                    "detail": f"Live admin backend unreachable: {exc}",
                }
            ),
            503,
        )
    if resp.status_code >= 400:
        try:
            return jsonify(resp.json()), resp.status_code
        except Exception:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "KORENET_API_ERROR",
                        "detail": f"Live admin backend returned HTTP {resp.status_code}",
                    }
                ),
                resp.status_code,
            )
    try:
        return jsonify(resp.json()), 200
    except Exception:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "KORENET_API_BAD_RESPONSE",
                    "detail": "Live admin backend returned a non-JSON response",
                }
            ),
            502,
        )

# ─────────────── React SPA serving ─────────────────────────────────────────
# The portal UI is the AdminPortal React build shipped in the image under
# ADMIN_STATIC_ROOT. Non-API paths serve the SPA; /api/* keeps proxying to
# live KoreNet.API and never returns fabricated data.

STATIC_ROOT = Path(os.environ.get("ADMIN_STATIC_ROOT", "/app/static")).resolve()


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def spa(path: str):
    """Serve the built SPA; fall back to index.html for client-side routes."""
    if path.startswith(("api/", "auth/")):
        abort(404)
    if path and (STATIC_ROOT / path).is_file():
        return send_from_directory(STATIC_ROOT, path)
    return send_from_directory(STATIC_ROOT, "index.html")

# ── API endpoints ──────────────────────────────────────────────────────────


@app.route("/api/admin/users", methods=["GET"])
def api_users():
    """Live KoreNet.API admin users - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/tenants", methods=["GET"])
def api_tenants():
    """Live KoreNet.API tenants - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/payments/queue", methods=["GET"])
def api_payment_queue():
    """Live payment queue - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/compliance/alerts", methods=["GET"])
def api_compliance_alerts():
    """Live compliance alerts - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (Admin mesh)."""
    import sys as _sys

    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if _shared not in _sys.path:
        _sys.path.insert(0, _shared)
    from portal_integration_mesh import build_integration_status  # noqa: E402

    no_recurse = request.args.get("no_recurse") == "1"
    return jsonify(
        build_integration_status(
            "admin",
            service_name="Admin Portal · admin.korenet.cloud",
            public_url=os.environ.get("ADMIN_PORTAL_PUBLIC_URL", "https://admin.korenet.cloud"),
            no_recurse=no_recurse,
        )
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "admin-portal"})


@app.route("/ready")
def ready():
    return jsonify({"status": "ready"})


@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "Bad Request", "message": str(e)}), 400


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not Found", "message": str(e)}), 404


@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method Not Allowed", "message": str(e)}), 405


@app.errorhandler(500)
def internal_error(e):
    return (
        jsonify(
            {
                "error": "Internal Server Error",
                "message": "An unexpected error occurred",
            }
        ),
        500,
    )


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
