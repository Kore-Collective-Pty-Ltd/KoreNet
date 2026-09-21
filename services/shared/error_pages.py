"""Content-negotiated error responses for KoreNet portals.

Portals previously registered ``jsonify``-only 400/404/405/500 handlers, so a
browser navigating to a missing or failing page rendered raw JSON instead of a
page. These handlers keep the JSON contract for API/XHR callers and return an
in-brand HTML page for browser navigations.
"""

from __future__ import annotations

from flask import Flask, jsonify, render_template_string, request

_ERROR_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ status }} — KoreNet</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
     background:radial-gradient(ellipse at top,#0d1117 0%,#050810 60%);
     min-height:100vh;display:flex;align-items:center;justify-content:center;
     color:#c8d6e5;padding:24px}
.card{background:linear-gradient(135deg,#0d1117,#161b22);border:1px solid #30363d;
      border-radius:16px;padding:48px 40px;max-width:520px;text-align:center}
.code{font-size:56px;font-weight:700;color:#ff6b35;letter-spacing:2px;line-height:1}
h1{font-size:20px;margin:12px 0 8px;color:#e6edf3}
p{font-size:14px;color:#8b949e;line-height:1.6}
a{display:inline-block;margin-top:24px;padding:10px 24px;border-radius:8px;
  background:linear-gradient(135deg,#ff6b35,#ff2d20);color:#fff;text-decoration:none;
  font-size:13px;font-weight:600}
.meta{margin-top:20px;font-size:11px;color:#484f58}
</style>
</head>
<body>
<div class="card">
  <div class="code">{{ status }}</div>
  <h1>{{ title }}</h1>
  <p>{{ message }}</p>
  <a href="/">Return to dashboard</a>
  <div class="meta">KoreNet Sovereign Platform</div>
</div>
</body>
</html>"""

_BROWSER_SAFE_MESSAGES = {
    400: "The request could not be understood.",
    404: "The page you requested does not exist.",
    405: "That action is not allowed on this page.",
    500: "An unexpected error occurred. The incident has been logged.",
}


def _wants_json() -> bool:
    """True for API/XHR callers, False for browser navigations."""
    if request.path.startswith("/api/"):
        return True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = request.headers.get("Accept", "")
    if "application/json" in accept:
        return True
    # Browsers advertise text/html on navigation; tools send */* and keep JSON.
    return "text/html" not in accept


def _respond(status: int, title: str, detail: str):
    if _wants_json():
        return jsonify({"error": title, "message": detail}), status
    body = render_template_string(
        _ERROR_PAGE,
        status=status,
        title=title,
        message=_BROWSER_SAFE_MESSAGES.get(status, detail),
    )
    return body, status


def register_error_pages(app: Flask) -> None:
    """Register content-negotiated 400/404/405/500 handlers on ``app``."""

    @app.errorhandler(400)
    def bad_request(e):  # noqa: ANN001
        return _respond(400, "Bad Request", str(e))

    @app.errorhandler(404)
    def not_found(e):  # noqa: ANN001
        return _respond(404, "Not Found", str(e))

    @app.errorhandler(405)
    def method_not_allowed(e):  # noqa: ANN001
        return _respond(405, "Method Not Allowed", str(e))

    @app.errorhandler(500)
    def internal_error(e):  # noqa: ANN001
        return _respond(500, "Internal Server Error", "An unexpected error occurred")
