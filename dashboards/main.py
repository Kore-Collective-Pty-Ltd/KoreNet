"""KoreNet dashboards service — sovereign control-plane dashboard host.

Serves the React control-plane component (``ui.jsx``) inside a minimal HTML
shell and exposes the standard KoreNet sovereign observability surface via
``korenet_observability.KoreObservability``:

  - ``GET /``                 dashboard shell (React renders ``ui.jsx``)
  - ``GET /ui.jsx``           dashboard component source (browser-ready)
  - ``GET /api/status``       service status JSON
  - ``GET /api/config``       dashboard props (cards/controls/mode/correlation)
  - ``GET /healthz`` ``/health`` ``/readyz`` ``/metrics``   (KoreObservability)

Azure Monitor / OpenTelemetry: when ``APPLICATIONINSIGHTS_CONNECTION_STRING``
is set and ``azure-monitor-opentelemetry`` is installed, autoinstrumentation
exports traces/metrics/logs to Application Insights (fail-safe if absent).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from flask import Flask, Response, jsonify

SERVICE_NAME = "dashboards"
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "77.7.41")
BASE_DIR = Path(__file__).resolve().parent

# ─── Azure Monitor / OpenTelemetry (env-gated, fail-safe) ────────────────────
_AI_CONN = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
if _AI_CONN:
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=_AI_CONN)
    except Exception:  # pragma: no cover - telemetry must never break the app
        pass

app = Flask(__name__)

# ─── Sovereign Observability (/healthz /health /readyz /metrics) ─────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name=SERVICE_NAME,
        service_version=SERVICE_VERSION,
        health_checks={"ui_component": lambda: (BASE_DIR / "ui.jsx").is_file()},
    )
    _obs.init_app(app)
except Exception:  # pragma: no cover - observability layer is fail-safe
    pass


def _dashboard_props() -> dict:
    """Dashboard props, overridable via DASHBOARD_CONFIG_JSON env."""
    raw = os.getenv("DASHBOARD_CONFIG_JSON")
    if raw:
        try:
            cfg = json.loads(raw)
            if isinstance(cfg, dict):
                return cfg
        except (ValueError, TypeError):
            pass
    return {
        "title": os.getenv("DASHBOARD_TITLE", "KoreNet Control Plane"),
        "mode": os.getenv("DASHBOARD_MODE", "SHADOW_ONLY"),
        "correlationId": os.getenv("DASHBOARD_CORRELATION_ID", ""),
        "cards": [],
        "controls": [],
    }


def _browser_ready_component() -> str:
    """Adapt ui.jsx for in-browser Babel (strip ESM import/export syntax)."""
    src = (BASE_DIR / "ui.jsx").read_text(encoding="utf-8-sig")
    src = re.sub(
        r'^\s*import\s+React\s*,\s*\{\s*useMemo\s*\}\s*from\s*["\']react["\']\s*;',
        "const { useMemo } = React;",
        src,
        count=1,
        flags=re.MULTILINE,
    )
    src = re.sub(r"^\s*export\s+default\s+", "", src, count=1, flags=re.MULTILINE)
    return src


_INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>KoreNet Dashboards</title>
  <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
  <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
</head>
<body>
  <div id="root"></div>
  <script>window.__DASHBOARD_PROPS__ = __PROPS__;</script>
  <script type="text/babel" src="/ui.jsx"></script>
  <script type="text/babel">
    ReactDOM.createRoot(document.getElementById("root")).render(
      React.createElement(SovereignControlPlaneDashboard, window.__DASHBOARD_PROPS__)
    );
  </script>
</body>
</html>
"""


@app.route("/")
def index() -> Response:
    html = _INDEX_HTML.replace("__PROPS__", json.dumps(_dashboard_props()))
    return Response(html, mimetype="text/html")


@app.route("/ui.jsx")
def ui_component() -> Response:
    return Response(_browser_ready_component(), mimetype="text/babel")


@app.route("/api/config")
def api_config() -> Response:
    return jsonify(_dashboard_props())


@app.route("/api/status")
def api_status() -> Response:
    return jsonify(
        {
            "service": SERVICE_NAME,
            "version": SERVICE_VERSION,
            "status": "healthy",
            "uiComponent": "ui.jsx",
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
