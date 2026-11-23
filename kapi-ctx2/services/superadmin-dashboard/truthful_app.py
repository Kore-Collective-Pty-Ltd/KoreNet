"""Production application for provenance-bound Superadmin pages."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template_string, request
from flask_cors import CORS

_SHARED = os.path.join(os.path.dirname(__file__), "..", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from ai_chat_popout import INJECT_SNIPPET
from ai_chat_popout import register as register_ai_chat  # noqa: E402
from korenet_auth import register_auth  # noqa: E402
from truthful_pages import PAGE_SOURCES, register_truthful_pages  # noqa: E402

app = Flask(__name__)
CORS(app)

register_auth(app, service_name="SuperAdmin Dashboard · superadmin.korenet.cloud")
register_ai_chat(app, brand="SuperAdmin", service="superadmin-dashboard")

from ux_platform import register_ux_platform  # noqa: E402

register_ux_platform(app)

try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="SuperAdmin Dashboard")
except Exception:
    pass

_obs = None
try:
    from korenet_observability import KoreObservability  # noqa: E402

    _obs = KoreObservability(
        service_name="superadmin-dashboard", service_version="77.7.42"
    )
    _obs.init_app(app)
except Exception:
    pass

from apex_elite_control_plane import register_apex_elite  # noqa: E402

register_apex_elite(app, "superadmin")

_BASE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{{ page_title }} · KoreNet Superadmin</title>
<style>
:root{--bg:#050810;--panel:#0d1117;--line:#21262d;--text:#e6edf3;--muted:#8b949e;--accent:#ff6b35;--ok:#3fb950;--bad:#f85149}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font-family:"Segoe UI",sans-serif;letter-spacing:0}
.topbar{height:56px;position:fixed;inset:0 0 auto 0;z-index:10;background:#0d1117;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 24px}
.brand{font-family:Georgia,serif;font-size:19px;color:var(--accent)}.mode{font-size:11px;color:var(--muted)}
.sidebar{position:fixed;left:0;top:56px;bottom:0;width:220px;overflow:auto;background:#080c13;border-right:1px solid var(--line);padding:12px 0}
.sidebar a{display:block;padding:9px 18px;color:var(--muted);text-decoration:none;font-size:13px}.sidebar a:hover,.sidebar a.active{color:var(--accent);background:#161b22}
.main{margin-left:220px;padding:82px 28px 28px;max-width:1500px}.page-header{margin-bottom:22px}.page-header h2{margin:0 0 6px;font-size:24px}.subtitle{color:var(--muted);font-size:13px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:20px}.card h3{margin:0 0 14px;font-size:15px}.badge{font-size:10px;padding:3px 9px;border-radius:10px}.badge-active{background:#1b4332;color:var(--ok)}.badge-error{background:#3d1414;color:var(--bad)}
@media(max-width:850px){.sidebar{position:static;width:auto;margin-top:56px;display:flex;overflow:auto}.sidebar a{white-space:nowrap}.main{margin-left:0;padding-top:24px}}
</style>
</head>
<body>
<header class="topbar"><div class="brand">KORENET SUPERADMIN</div><div class="mode">READ-ONLY · PROVENANCE REQUIRED · {{ timestamp }}</div></header>
<nav class="sidebar" aria-label="Superadmin pages">
{% for path, label in navigation %}<a href="{{ path }}"{% if path == active_path %} class="active"{% endif %}>{{ label }}</a>{% endfor %}
</nav>
<main class="main">{{ page_content|safe }}</main>
{{ chat_assets|safe }}
</body>
</html>"""


def render_page(page_title: str, _active_page: str, content_html: str) -> str:
    navigation = [(path, definition[0]) for path, definition in PAGE_SOURCES.items()]
    return render_template_string(
        _BASE_TEMPLATE,
        page_title=page_title,
        active_path=request.path,
        navigation=navigation,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        page_content=content_html,
        chat_assets=INJECT_SNIPPET,
    )


register_truthful_pages(
    app,
    render_page,
    error_reporter=getattr(getattr(_obs, "logger", None), "error", None),
)


def _error_response(status: int, error: str, detail: str):
    correlation_id = (
        request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Correlation-Id")
        or "unavailable"
    )
    return (
        jsonify(
            {
                "error": error,
                "detail": detail,
                "status": status,
                "correlationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
            }
        ),
        status,
    )


@app.errorhandler(400)
def bad_request(_error):
    return _error_response(400, "BAD_REQUEST", "The request was not accepted")


@app.errorhandler(404)
def not_found(_error):
    return _error_response(404, "NOT_FOUND", "The requested resource does not exist")


@app.errorhandler(405)
def method_not_allowed(_error):
    return _error_response(405, "METHOD_NOT_ALLOWED", "The HTTP method is not allowed")


@app.errorhandler(500)
def internal_error(_error):
    return _error_response(500, "INTERNAL_ERROR", "The request failed")


__all__ = ["app"]

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
