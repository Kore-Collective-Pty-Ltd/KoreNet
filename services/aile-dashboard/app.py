import logging
import uuid

from flask import Flask, jsonify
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
import truth_panel  # noqa: E402
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="Aile Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="AILE Dashboard · aile.korenet.cloud")
register_ai_chat_popout(app, brand="Aile", service="aile-dashboard")

# --- Platform Architecture feature layer ---
from platform_arch import register_platform  # noqa: E402

register_platform(app)

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="aile-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402

    _apex_cp = register_apex_elite(app, "aile")
except Exception:  # pragma: no cover
    pass

from aile_engine import register_engine  # noqa: E402
from aile_ui import render_shell  # noqa: E402

register_engine(app)

AILE_ROUTES = [
    "/",
    "/allocations",
    "/pools",
    "/flows",
    "/intraday",
    "/recommendations",
    "/models",
    "/inference",
    "/optimization",
    "/rebalancing",
    "/portfolio",
    "/risk-score",
    "/alerts",
    "/reporting",
    "/audit",
]

for _r in AILE_ROUTES:
    app.add_url_rule(
        _r, "aile_" + (_r.strip("/") or "hub").replace("-", "_"), lambda: render_shell()
    )


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health("aile-dashboard"))


@app.route("/health/ready")
def ready():
    return jsonify(
        {
            "status": "ready",
            "service": "aile-dashboard",
            "scope": "process_only",
            "checks": {},
            "blocked": None,
        }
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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
