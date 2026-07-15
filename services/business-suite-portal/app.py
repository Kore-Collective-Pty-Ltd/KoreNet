#!/usr/bin/env python3
"""KoreNet Business Suite portal.

A unified hub plus a homepage for every business module (BPM, Workspace,
Intranet, Neobank, PMO, Ticketing, HR, Accounting, Finance, Fleet, Driver).
The portal is a thin presentation layer over the single KoreNet unified API:
it fetches each module's live dashboard / health and renders sovereign-themed
KPIs. No business state lives here.

Config:
  KORENET_API_BASE   Base URL of the unified KoreNet API (default
                     http://localhost:8000). All data + Swagger come from here.
  PORT               Port to bind (default 8080).
"""

from __future__ import annotations

import os
import sys

import requests
from flask import Flask, jsonify, render_template_string, request
from werkzeug.middleware.proxy_fix import ProxyFix

from ui import BRAND, FOOT, HEAD, HUB_BODY, MODULE_BODY, TOPBAR

_shared = os.path.join(os.path.dirname(__file__), "..", "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)
from korenet_auth import register_auth  # noqa: E402
from portal_integration_mesh import build_integration_status, merge_portal_health  # noqa: E402

API_BASE = os.environ.get("KORENET_API_BASE", "http://localhost:8000").rstrip("/")
VERSION = "7.7.7"
HTTP_TIMEOUT = float(os.environ.get("KORENET_API_TIMEOUT", "4"))

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Business Suite Portal")
except Exception:
    pass
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
register_auth(app, service_name="Business Suite · suite.korenet.cloud")


# Canonical module catalogue. Mirrors /api/v1/suite. ``kpis`` maps a display
# label -> (dot.path into dashboard JSON, css class). ``rows`` are extra
# fields surfaced verbatim.
MODULES = [
    {"key": "bpm", "abbr": "BPM", "name": "Business Process Management",
     "domain": "bpm.korenet.cloud", "home": "/bpm",
     "dashboard": "/api/v1/bpm/dashboard", "health": "/api/v1/bpm/health",
     "tagline": "Model workflows as state machines; run instances, tasks and approvals with validated transitions.",
     "kpis": [("Definitions", "definitions", "gold"), ("Instances", "instances_total", "blue"),
              ("Open Tasks", "open_tasks", "amber"), ("Pending Approvals", "pending_approvals", "danger")]},
    {"key": "workspace", "abbr": "WS", "name": "Workspace",
     "domain": "workspace.korenet.cloud", "home": "/workspace",
     "dashboard": "/api/v1/workspace/dashboard", "health": "/api/v1/workspace/health",
     "tagline": "Collaborative workspaces with members, channels, shared documents and tasks.",
     "kpis": [("Workspaces", "workspaces_total", "gold"), ("Documents", "documents_total", "blue"),
              ("Tasks", "tasks_total", "amber"), ("Members", "members_total", "green")]},
    {"key": "intranet", "abbr": "IN", "name": "Intranet",
     "domain": "intranet.korenet.cloud", "home": "/intranet",
     "dashboard": "/api/v1/intranet/dashboard", "health": "/api/v1/intranet/health",
     "tagline": "Company announcements, pinned notices and a searchable knowledge base by space.",
     "kpis": [("Announcements", "announcements_total", "gold"), ("Pinned", "pinned", "amber"),
              ("Documents", "documents_total", "blue"), ("Total Views", "total_views", "green")]},
    {"key": "neobank", "abbr": "NB", "name": "Neobank",
     "domain": "morrisonbank.korenet.cloud", "home": "/neobank",
     "dashboard": "/api/v1/neobank/dashboard", "health": "/api/v1/neobank/health",
     "tagline": "Accounts, balances, ledgered transfers and cards on a sovereign neobank operations facade.",
     "kpis": [("Accounts", "accounts_total", "gold"), ("On-Book Balance", "total_balance_on_book", "green"),
              ("Cards", "cards_total", "blue"), ("Ledger Entries", "ledger_entries", "amber")]},
    {"key": "pmo", "abbr": "PMO", "name": "Project Management Office",
     "domain": "pmo.korenet.cloud", "home": "/pmo",
     "dashboard": "/api/v1/pmo/dashboard", "health": "/api/v1/projects/health",
     "tagline": "Portfolio governance: initiatives, projects, tasks and access control.",
     "kpis": [("Projects", "projects_total", "gold"), ("Initiatives", "initiatives_total", "blue"),
              ("Access Users", "access_users_total", "green")]},
    {"key": "ticketing", "abbr": "TKT", "name": "Ticketing",
     "domain": "support.korenet.cloud", "home": "/ticketing",
     "dashboard": "/api/v1/ticketing/dashboard", "health": "/api/v1/ticketing/health",
     "tagline": "Service-desk tickets with SLA timers, priorities, assignment and comments.",
     "kpis": [("Total", "tickets_total", "gold"), ("Open", "open_total", "blue"),
              ("SLA Breached", "sla_breached", "danger")]},
    {"key": "hr", "abbr": "HR", "name": "Human Resources",
     "domain": "hr.korenet.cloud", "home": "/hr",
     "dashboard": "/api/v1/hr/dashboard", "health": "/api/v1/hr/health",
     "tagline": "Employees, departments, leave, attendance, payroll runs and performance reviews.",
     "kpis": [("Headcount", "headcount", "gold"), ("Departments", "departments", "blue"),
              ("Pending Leave", "pending_leave", "amber"), ("Payroll Runs", "payroll_runs", "green")]},
    {"key": "accounting", "abbr": "ACC", "name": "Accounting",
     "domain": "accounting.korenet.cloud", "home": "/accounting",
     "dashboard": "/api/v1/accounting/dashboard", "health": "/api/v1/accounting/health",
     "tagline": "Chart of accounts and balanced double-entry journals with a live trial balance.",
     "kpis": [("Accounts", "accounts_total", "gold"), ("Journals", "journals_total", "blue"),
              ("Posted Value", "posted_value", "green")]},
    {"key": "finance", "abbr": "FIN", "name": "Finance",
     "domain": "finance.korenet.cloud", "home": "/finance",
     "dashboard": "/api/v1/finance/dashboard", "health": "/api/v1/finance/health",
     "tagline": "Budgets, invoices, expenses and cashflow KPIs (AR/AP, net working position).",
     "kpis": [("AR Open", "accounts_receivable_open", "green"), ("AP Open", "accounts_payable_open", "danger"),
              ("Net Cashflow", "net_cashflow", "gold"), ("Budgets", "budgets_total", "blue")]},
    {"key": "fleet", "abbr": "FLT", "name": "Fleet Management",
     "domain": "fleet.korenet.cloud", "home": "/fleet",
     "dashboard": "/api/v1/fleet/dashboard", "health": "/api/v1/fleet/health",
     "tagline": "Vehicles, telemetry, maintenance scheduling and driver assignments.",
     "kpis": [("Vehicles", "vehicles_total", "gold"), ("Maint. Due", "maintenance_due", "danger"),
              ("Active Assignments", "active_assignments", "blue"), ("Maint. Spend", "maintenance_spend", "amber")]},
    {"key": "driver", "abbr": "DRV", "name": "Driver Management",
     "domain": "drivers.korenet.cloud", "home": "/drivers",
     "dashboard": "/api/v1/drivers/dashboard/summary", "health": "/api/v1/drivers/health",
     "tagline": "Drivers, licence compliance, trip logs and computed safety scores.",
     "kpis": [("Drivers", "drivers_total", "gold"), ("Licences Expired", "licences_expired", "danger"),
              ("Total Trips", "total_trips", "blue"), ("Distance (km)", "total_distance_km", "green")]},
]

MODULES_BY_KEY = {m["key"]: m for m in MODULES}
ROUTE_TO_KEY = {m["home"].lstrip("/"): m["key"] for m in MODULES}


def _fetch(path: str) -> dict | None:
    try:
        r = requests.get(f"{API_BASE}{path}", timeout=HTTP_TIMEOUT)
        if r.status_code < 400:
            return r.json()
    except Exception:
        return None
    return None


def _fmt(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:,.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, dict):
        return ", ".join(f"{k}:{v}" for k, v in list(value.items())[:6]) or "-"
    if isinstance(value, list):
        return str(len(value))
    return str(value) if value not in (None, "") else "-"


def _api_status_html() -> str:
    health = _fetch("/api/v1/suite/health")
    if health is None:
        return '<span class="pill offline">API OFFLINE</span>'
    status = health.get("status", "ok")
    cls = "ok" if status == "ok" else "degraded"
    return f'<span class="pill {cls}">API {status.upper()}</span>'


@app.route("/")
def hub():
    suite = _fetch("/api/v1/suite") or {}
    health = _fetch("/api/v1/suite/health") or {}
    spec = _fetch("/openapi.json") or {}
    cache = _fetch("/api/v1/suite/cache") or {}
    endpoint_count = len([p for p in spec.get("paths", {}) if "/api/v1/" in p]) or "-"
    status = health.get("status")
    if not cache.get("configured"):
        cache_label, cache_class = "UNSET", "amber"
    elif cache.get("reachable"):
        cache_label, cache_class = "LIVE", "green"
    else:
        cache_label, cache_class = "DOWN", "danger"
    page = HEAD + TOPBAR + HUB_BODY + FOOT
    return render_template_string(
        page, title="Home", api_base=API_BASE, version=VERSION,
        api_status_html=_api_status_html(), modules=MODULES,
        module_count=len(MODULES),
        endpoint_count=endpoint_count,
        health_label=(status.upper() if status else "OFFLINE"),
        health_class=("green" if status == "ok" else "danger"),
        cache_label=cache_label, cache_class=cache_class,
    )


def _render_module(key: str):
    module = MODULES_BY_KEY[key]
    data = _fetch(module["dashboard"])
    offline = data is None
    data = data or {}
    kpis = []
    for label, path, cls in module["kpis"]:
        kpis.append({"label": label, "cls": cls, "value": _fmt(data.get(path))})
    skip = {p for _, p, _ in module["kpis"]}
    rows = []
    for k, v in data.items():
        if k in skip or k == "timestamp":
            continue
        rows.append({"k": k.replace("_", " ").title(), "v": _fmt(v)})
    page = HEAD + TOPBAR + MODULE_BODY + FOOT
    return render_template_string(
        page, title=module["name"], api_base=API_BASE, version=VERSION,
        api_status_html=_api_status_html(), module=module, kpis=kpis,
        rows=rows[:14], offline=offline,
    )


def _make_route(key: str):
    def _view():
        return _render_module(key)
    _view.__name__ = f"module_{key}"
    return _view


for _m in MODULES:
    app.add_url_rule(_m["home"], f"module_{_m['key']}", _make_route(_m["key"]))


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (Business Suite mesh)."""
    no_recurse = request.args.get("no_recurse") == "1"
    suite_health = _fetch("/api/v1/suite/health") or {}
    extra = {
        "suite_api": {
            "url": API_BASE,
            "reachable": suite_health is not None,
            "healthy": suite_health.get("status") == "ok",
            "payload": suite_health,
        }
    }
    return jsonify(
        build_integration_status(
            "suite",
            service_name="Business Suite · suite.korenet.cloud",
            public_url=os.environ.get("SUITE_PORTAL_PUBLIC_URL", "https://suite.korenet.cloud"),
            no_recurse=no_recurse,
            extra_peers=extra,
        )
    )


@app.route("/health")
@app.route("/health/live")
def health_live():
    base = {"status": "ok", "service": "business-suite-portal", "version": VERSION}
    return merge_portal_health(
        base,
        "suite",
        public_url=os.environ.get("SUITE_PORTAL_PUBLIC_URL", "https://suite.korenet.cloud"),
        korenet_api_url=API_BASE,
    )


@app.route("/health/ready")
def health_ready():
    upstream = _fetch("/api/v1/suite/health")
    return {
        "status": "ok",
        "service": "business-suite-portal",
        "upstream_api": API_BASE,
        "upstream_reachable": upstream is not None,
    }


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
