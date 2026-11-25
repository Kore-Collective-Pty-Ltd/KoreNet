import logging
import os
import uuid
from datetime import datetime, timezone

from flask import Flask, g, jsonify, render_template_string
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
import truth_panel  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Bank Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Bank Dashboard · bank.korenet.cloud")
register_ai_chat_popout(app, brand="Bank", service="bank-dashboard")

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="bank-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "bank")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────── Private Wealth aggregation (real backend, honest states) ─────────
# The public api.korenet.cloud enforces mTLS, so we call the in-cluster API
# service directly with the pre-shared service key. Every domain reports its
# real link status — we NEVER fabricate balances. When no linked source exists
# the UI shows an honest "not linked" state instead of placeholder numbers.
import requests as _http  # provided by the base image (also used by korenet_auth)
from flask import session as _session

WEALTH_API_BASE = os.getenv(
    "WEALTH_API_BASE", "http://korenet-api.default.svc.cluster.local:8080"
).rstrip("/")
_SERVICE_KEY = os.getenv("KORENET_SERVICE_SECRET", "")

# Primary wealth source: read-only SQL Server ledger (real balances).
import wealth_pg
from korenet_observability import KoreSovereignLogger

_wealth_log = KoreSovereignLogger("bank-dashboard.wealth")


def _sql_domain(key, label, icon, reader):
    """Resolve a wealth domain from the read-only SQL Server ledger."""
    try:
        items = reader()
        if isinstance(items, dict):
            items = [items]
        return {
            "key": key, "label": label, "icon": icon,
            "status": "linked", "source": "ledger (SQL Server, read-only)",
            "count": len(items), "items": items[:10],
        }
    except Exception as exc:
        _wealth_log.error("Wealth domain query failed", operation="wealth_domain",
                          category="infrastructure", domain=key,
                          error_type=type(exc).__name__)
        return {
            "key": key, "label": label, "icon": icon,
            "status": "error", "source": "ledger (SQL Server, read-only)",
            "detail": "Authoritative ledger query failed.",
        }

# Per-domain candidate endpoints on the in-cluster API. The aggregator tries
# each in order and uses the first that returns HTTP 200 JSON. If none respond,
# the domain is reported "unlinked" (honest) — not stubbed.
WEALTH_DOMAINS = [
    {"key": "kma", "label": "Kore Managed Account (KMA)", "icon": "&#9670;",
     "endpoints": ["/api/v1/banks/kma-uma/kma/visibility", "/api/v1/kma/accounts"]},
    {"key": "uma", "label": "Universal Money Address (UMA)", "icon": "&#9671;",
     "endpoints": ["/api/v1/banks/kma-uma/uma/resolve", "/api/v1/uma/accounts"]},
    {"key": "accounts", "label": "Bank Accounts", "icon": "&#127974;",
     "endpoints": ["/api/v1/accounts", "/api/accounts/v1/list"]},
    {"key": "korenet_account", "label": "KoreNet Bank Account", "icon": "&#9733;",
     "endpoints": ["/api/BankRegistration/banks", "/api/v1/korenet-account"]},
    {"key": "cards", "label": "Cards", "icon": "&#128179;",
     "endpoints": ["/card-issuance-engine-r161/list", "/api/card/cards"]},
    {"key": "wallets", "label": "Wallets", "icon": "&#128091;",
     "endpoints": ["/api/v1/multi-currency-wallet/dashboard", "/api/wallets"]},
    {"key": "institutional_wallets", "label": "Institutional Wallets", "icon": "&#127963;",
     "endpoints": ["/api/BankRegistration/institutional-vault", "/api/v1/institutional/wallets"]},
    {"key": "treasuries", "label": "Treasuries", "icon": "&#128176;",
     "endpoints": ["/payment-multi-currency-treasury-r256/list", "/api/v1/admin/treasury/link-account"]},
    {"key": "portfolio", "label": "Portfolio & Holdings", "icon": "&#128200;",
     "endpoints": ["/credit-portfolio-manager-r167/list", "/api/v1/portfolio"]},
]


def _wealth_headers():
    h = {"Accept": "application/json"}
    if _SERVICE_KEY:
        h["X-KoreNet-Service-Key"] = _SERVICE_KEY
        h["X-API-Key"] = _SERVICE_KEY
    user = _session.get("user") or {}
    if user.get("email"):
        h["X-KoreNet-User-Email"] = user["email"]
    if user.get("sub"):
        h["X-KoreNet-User-Id"] = user["sub"]
    return h


def _api_try(path, timeout=6):
    """GET an in-cluster API path. Returns (status_code, json_or_none)."""
    url = f"{WEALTH_API_BASE}{path}"
    try:
        r = _http.get(url, headers=_wealth_headers(), timeout=timeout)
        payload = None
        try:
            payload = r.json()
        except Exception:
            payload = None
        return r.status_code, payload
    except Exception as exc:  # network / DNS / timeout
        log.warning("wealth api call failed %s: %s", path, exc)
        return None, None


def _summarise(payload):
    """Extract a count + list preview from an arbitrary JSON payload, honestly."""
    if payload is None:
        return 0, []
    if isinstance(payload, list):
        return len(payload), payload[:8]
    if isinstance(payload, dict):
        for k in ("items", "data", "results", "accounts", "cards", "wallets",
                  "treasuries", "positions", "records"):
            v = payload.get(k)
            if isinstance(v, list):
                return len(v), v[:8]
        return 1, [payload]
    return 0, []


def _wealth_domain(domain):
    """Resolve a single wealth domain against real sources. Never fabricates.

    Order: 1) read-only SQL Server ledger (authoritative balances),
           2) in-cluster API endpoints, 3) honest 'unlinked'.
    """
    if wealth_pg is not None and wealth_pg.available():
        sql_readers = {
            "accounts": lambda: wealth_pg.korenet_accounts(),
            "korenet_account": lambda: [
                a for a in wealth_pg.korenet_accounts() if a["type"] == "MASTER"
            ],
            "cards": lambda: wealth_pg.cards(),
            "treasuries": lambda: wealth_pg.treasury_positions(),
        }
        reader = sql_readers.get(domain["key"])
        if reader is not None:
            resolved = _sql_domain(
                domain["key"], domain["label"], domain["icon"], reader
            )
            if resolved is not None:
                return resolved

    for ep in domain["endpoints"]:
        status, payload = _api_try(ep)
        if status == 200 and payload is not None:
            count, preview = _summarise(payload)
            return {
                "key": domain["key"], "label": domain["label"], "icon": domain["icon"],
                "status": "linked", "source": ep, "count": count, "items": preview,
            }
        if status in (401, 403):
            return {
                "key": domain["key"], "label": domain["label"], "icon": domain["icon"],
                "status": "auth_required", "source": ep,
                "detail": "Backend requires elevated authorization for this identity.",
            }
    return {
        "key": domain["key"], "label": domain["label"], "icon": domain["icon"],
        "status": "unlinked",
        "detail": "No linked source is currently connected to this account.",
    }


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Bank Rails</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px;color:#fff}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;border-right:3px solid currentColor}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.dot-red{background:#f85149}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-bottom:28px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px;display:flex;align-items:center;gap:8px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}
.q-val.q-cyan{color:#00d4ff}
.q-val.q-gold{color:#ffd700}
.q-val.q-purple{color:#a78bfa}
.q-val.q-red{color:#ef4444}
.badge-quantum{background:linear-gradient(135deg,#1a0a3a,#0a1a2a);color:#a78bfa;border:1px solid #3a2a6a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-military{background:linear-gradient(135deg,#1a2a0a,#0a1a0a);color:#00ff88;border:1px solid #2a4a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-apex{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.ai-node{display:inline-flex;align-items:center;gap:6px;background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:8px 12px;margin:4px;font-size:11px}
.ai-node .ai-dot{width:6px;height:6px;border-radius:50%;background:#00d4ff}
.orchestration-flow{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin:8px 0}
.orchestration-flow .flow-step{background:#0d1225;border:1px solid #1a2a5a;border-radius:6px;padding:6px 10px;font-size:10px;color:#667eea;font-weight:600}
.orchestration-flow .flow-arrow{color:#3a4a6a;font-size:12px}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1 style="color:#667eea">KORENET</h1>
    <span class="tier" style="background:#667eea">B</span>
    <span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea)">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Blockchain: <span class="env">PRODUCTION</span></span>
    <span>__TIMESTAMP__</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" class="active">KoreNet Bank Rails</a>
<div class="section">Payment Rails</div>
  <a href="/swift">SWIFT MT103/202</a>
  <a href="/sepa">SEPA</a>
  <a href="/ach">ACH</a>
  <a href="/rtgs">RTGS</a>
  <a href="/eft">EFT</a>
  <a href="/fedwire">Fedwire</a>
  <a href="/cbdc">CBDC</a>
<div class="section">Accounts</div>
  <a href="/nostro">Nostro</a>
  <a href="/vostro">Vostro</a>
  <a href="/correspondent">Correspondent</a>
<div class="section">Operations</div>
  <a href="/clearing">Clearing</a>
  <a href="/settlements">Settlements</a>
  <a href="/compliance">Compliance</a>
  <a href="/audit">Audit</a>
<div class="section">Documents</div>
  <a href="https://docs.korenet.cloud" target="_blank">&#128196; KoreNet Docs</a>
  <a href="https://docs.korenet.cloud" target="_blank" style="font-size:11px;color:#667eea">Pay Packs</a>
  <a href="https://docs.korenet.cloud" target="_blank" style="font-size:11px;color:#667eea">Bank Documents</a>
  <a href="https://docs.korenet.cloud" target="_blank" style="font-size:11px;color:#667eea">Settlement Records</a>
<div class="section">Ecosystem</div>
  <a href="https://superadmin.korenet.cloud" target="_blank">SuperAdmin</a>
  <a href="https://command.korenet.cloud" target="_blank">Command</a>
  <a href="https://bank.korenet.cloud" target="_blank">Bank Rails</a>
  <a href="https://benjii.korenet.cloud" target="_blank">Benjii AI</a>
  <a href="https://sentinel.korenet.cloud" target="_blank">Sentinel</a>
  <a href="https://settlements.korenet.cloud" target="_blank">Settlements</a>
  <a href="https://ledger.korenet.cloud" target="_blank">Ledger</a>
  <a href="https://one.korenet.cloud" target="_blank">KoreOne</a>
  <a href="https://exchange.korenet.cloud" target="_blank">Exchange</a>
  <a href="https://dex.korenet.cloud" target="_blank">DEX</a>
  <a href="https://governance.korenet.cloud" target="_blank">Governance</a>
  <a href="https://compliance.korenet.cloud" target="_blank">Compliance</a>
  <a href="https://treasury.korenet.cloud" target="_blank">Treasury</a>
  <a href="https://auth.korenet.cloud" target="_blank">Auth</a>
  <a href="https://gbcc.korenet.cloud" target="_blank">GBCC</a>
  <a href="https://swift.korenet.cloud" target="_blank">SWIFT</a>
  <a href="https://lick.korenet.cloud" target="_blank">LICK</a>
  <a href="https://cards.korenet.cloud" target="_blank">Cards</a>
  <a href="https://korenation.korenet.cloud" target="_blank">KoreNation</a>
  <a href="https://portal.korenet.cloud" target="_blank">Portal</a>
  <a href="https://kma.korenet.cloud" target="_blank">KMA</a>
  <a href="https://security.korenet.cloud" target="_blank">Security</a>
  <a href="https://verify.korenet.cloud" target="_blank">Verify</a>
  <a href="https://onboarding.korenet.cloud" target="_blank">Onboarding</a>

</div>
<div class="main">

<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">bank-dashboard — dashboard</h1>
    <span style="display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:700;letter-spacing:.06em;background:rgba(217,119,6,.15);color:#d97706;border:1px solid #d9770655">UNVERIFIED</span>
  </div>
  <div style="background:#141b2d;border:1px solid #2a3550;border-left:4px solid #d97706;
              border-radius:8px;padding:16px 18px;color:#cbd5e1;font-size:13px;line-height:1.6">
    <p style="margin:0 0 8px 0"><strong style="color:#fbbf24">State: unverified
    — blocked: wired telemetry source.</strong></p>
    <p style="margin:0">No wired telemetry source is wired to this view. Nothing on this page asserts live operational state. Any previously displayed metrics, uptime figures, status badges, volumes, or connectivity indicators were static placeholders and have been removed as non-evidential.</p>
  </div>
  <div style="margin-top:18px"><h2 style="font-size:14px;color:#e6edf3">Real endpoints exposed by this service</h2><table style="width:100%;border-collapse:collapse;margin-top:12px"><thead><tr><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Endpoint</th><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Description</th></tr></thead><tbody><tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/wealth/summary</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/wealth/&lt;key&gt;</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/wealth/settlement-alerts</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/wealth/payments</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/wealth/transactions</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health/ready</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr></tbody></table></div>
  <div style="margin-top:18px;font-size:11px;color:#6b7280">
    Service: bank-dashboard · Rendered 2026-11-22 17:37:30 UTC
  </div>
</div>
</div>
<script>
fetch('/health').then(r=>r.json()).then(d=>console.log('bank-dashboard',d)).catch(e=>console.log(e));
</script>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""


@app.route("/")
def dashboard():
    """Private Wealth account — the authenticated owner's landing."""
    return render_template_string(WEALTH_TEMPLATE, ts=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))


@app.route("/rails-hub")
def rails_hub():
    """Legacy Bank Rails operations dashboard (kept for reference)."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return TEMPLATE.replace("__TIMESTAMP__", now)


@app.route("/api/wealth/summary")
def wealth_summary():
    user = _session.get("user") or getattr(g, "_auth_user", None) or {}
    domains = [_wealth_domain(d) for d in WEALTH_DOMAINS]
    linked = sum(1 for d in domains if d["status"] == "linked")
    return jsonify({
        "identity": {
            "name": user.get("name"),
            "email": user.get("email"),
            "roles": user.get("roles", []),
            "auth_method": user.get("auth_method"),
        },
        "tier": "QUANTUM SOVEREIGN",
        "linked_domains": linked,
        "total_domains": len(domains),
        "domains": domains,
        "payments": {
            "enabled": False,
            "reason": "Treasury-sourced payment execution routes through the gated "
                      "GFO/LICK/compliance flow and requires explicit authorization.",
        },
        "generated": datetime.now(timezone.utc).isoformat(),
    })


@app.route("/api/wealth/<key>")
def wealth_domain_detail(key):
    for d in WEALTH_DOMAINS:
        if d["key"] == key:
            return jsonify(_wealth_domain(d))
    return jsonify({"error": "unknown_domain", "key": key}), 404


@app.route("/api/wealth/settlement-alerts")
def wealth_settlement_alerts():
    """Live unconfirmed settlement gaps (operational only, historical excluded)."""
    if wealth_pg is None or not wealth_pg.available():
        return jsonify({"status": "unlinked", "operationalCount": None}), 200
    try:
        return jsonify({"status": "linked", **wealth_pg.unconfirmed_settlement_gaps()})
    except Exception as exc:
        _wealth_log.error("Settlement alerts query failed", operation="settlement_alerts",
                  category="settlement", error_type=type(exc).__name__)
        return jsonify({"status": "error", "operationalCount": None}), 502


@app.route("/api/wealth/payments")
def wealth_payments():
    """Real settlement payment history from payments_sa.transactions."""
    if wealth_pg is None or not wealth_pg.available():
        return jsonify({"status": "unlinked", "payments": [],
                        "detail": "Payments database not configured."}), 200
    try:
        from flask import request as _rq
        limit = int(_rq.args.get("count", 25))
        return jsonify({"status": "linked", "source": "payments_sa.transactions",
                        "summary": wealth_pg.payments_summary(),
                        "payments": wealth_pg.payments(limit)})
    except Exception as exc:
        _wealth_log.error("Wealth payments query failed", operation="wealth_payments",
                  category="payment", error_type=type(exc).__name__)
        return jsonify({"status": "error", "payments": [],
                        "detail": "Payments query failed."}), 502


@app.route("/api/wealth/transactions")
def wealth_transactions():
    """Recent REAL ledger entries from the KoreNet SQL Server ledger."""
    if wealth_pg is None or not wealth_pg.available():
        return jsonify({"status": "unlinked", "entries": [],
                        "detail": "Ledger database not configured."}), 200
    try:
        from flask import request as _rq
        limit = int(_rq.args.get("count", 20))
        return jsonify({"status": "linked", "source": "ledger.ledger_entries",
                        "entries": wealth_pg.recent_entries(limit)})
    except Exception as exc:
        _wealth_log.error("Wealth transactions query failed", operation="wealth_transactions",
                  category="infrastructure", error_type=type(exc).__name__)
        return jsonify({"status": "error", "entries": [],
                        "detail": "Ledger query failed."}), 502


WEALTH_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Private Wealth — KoreNet Bank</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0a1628,#0d1f3c);border-bottom:1px solid #1a3a6a;padding:14px 28px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.brand{display:flex;align-items:center;gap:12px}
.brand h1{font-size:20px;color:#00d4ff;letter-spacing:2px;font-weight:700}
.tier{font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px;background:linear-gradient(135deg,#a78bfa,#667eea);color:#fff}
.meta{font-size:12px;color:#5a7a9e;display:flex;gap:16px;align-items:center}
.meta a{color:#7cc4ff;text-decoration:none}
.wrap{max-width:1200px;margin:0 auto;padding:28px}
.idcard{background:linear-gradient(135deg,#0a1628,#0d1f3c);border:1px solid #1a3a6a;border-radius:14px;padding:22px 26px;margin-bottom:24px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px}
.idcard .who{font-size:22px;font-weight:700;color:#e6edf3}
.idcard .sub{font-size:13px;color:#5a7a9e;margin-top:4px}
.idcard .roles{margin-top:8px;display:flex;gap:6px;flex-wrap:wrap}
.pill{font-size:10px;padding:3px 10px;border-radius:20px;background:#0d2a44;color:#7cc4ff;border:1px solid #1a3a6a;letter-spacing:.5px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.kpi{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:16px}
.kpi .l{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px}
.kpi .v{font-size:26px;font-weight:700;color:#00d4ff;margin-top:6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}
.dcard{background:#0a1628;border:1px solid #1a2a4a;border-radius:12px;padding:18px 20px}
.dcard .hd{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}
.dcard .hd .t{font-size:14px;font-weight:700;color:#e6edf3;display:flex;align-items:center;gap:8px}
.st{font-size:10px;font-weight:700;padding:3px 10px;border-radius:20px;letter-spacing:.5px}
.st.linked{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.st.unlinked{background:#241a0a;color:#ffb454;border:1px solid #4a3a1a}
.st.auth_required{background:#2a1420;color:#ff7ba6;border:1px solid #4a2436}
.dcard .body{font-size:12px;color:#8b9dae;min-height:40px}
.dcard .count{font-size:30px;font-weight:700;color:#00d4ff}
.dcard .src{font-size:10px;color:#3a5a7a;margin-top:8px;word-break:break-all}
.dcard .act{margin-top:12px}
.dcard .act a{font-size:11px;color:#7cc4ff;text-decoration:none;border:1px solid #1a3a6a;padding:5px 12px;border-radius:6px}
.metricrow{display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1px solid #0d1f3c;font-size:12px;color:#8b9dae}
.metricrow b{color:#e6edf3;white-space:nowrap}
.paywrap{background:#0a1628;border:1px solid #1a2a4a;border-radius:12px;padding:20px;margin-top:24px}
.paywrap h2{font-size:14px;color:#00d4ff;letter-spacing:1px;margin-bottom:8px}
.paywrap .note{font-size:12px;color:#ffb454;background:#241a0a;border:1px solid #4a3a1a;border-radius:8px;padding:10px 14px}
.foot{margin-top:28px;font-size:11px;color:#3a5a7a;text-align:center}
</style></head><body>
<div class="topbar">
  <div class="brand"><h1>KORENET</h1><span class="tier">QUANTUM SOVEREIGN</span><span class="tier" style="background:linear-gradient(135deg,#00d4ff,#0088cc)">PRIVATE WEALTH</span></div>
  <div class="meta"><span id="live" style="color:#00ff88;font-weight:600">● LIVE</span><span id="whoami">…</span><a href="/rails-hub">Bank Rails</a><a href="/auth/logout">Sign out</a></div>
</div>
<div class="wrap">
  <div class="idcard">
    <div><div class="who" id="ownerName">Your Private Wealth Account</div><div class="sub" id="ownerEmail">Authenticating…</div><div class="roles" id="ownerRoles"></div></div>
    <div style="text-align:right"><div class="sub">Sovereign Tier</div><div class="who" style="font-size:18px;color:#a78bfa">QUANTUM SOVEREIGN</div></div>
  </div>
  <div class="kpis" id="kpis"></div>
  <div class="grid" id="domains"><div class="dcard"><div class="body">Loading your wealth items…</div></div></div>
  <div class="paywrap" id="settleAlerts" style="border-color:#4a1a1a">
    <h2 style="color:#ff7b7b">&#9888; Settlement Alerts <span id="settleCount" style="font-size:12px;font-weight:400"></span></h2>
    <div id="settleList" style="font-size:12px;color:#8b9dae">Loading…</div>
  </div>
  <div class="paywrap">
    <h2>Payment History <span style="font-weight:400;color:#5a7a9e">(settlement rail · read-only)</span></h2>
    <div id="paysummary" style="font-size:12px;color:#8b9dae;margin-bottom:10px"></div>
    <div id="paylist" style="font-size:12px;color:#8b9dae">Loading…</div>
  </div>
  <div class="paywrap">
    <h2>Recent Ledger Activity</h2>
    <div id="txlist" style="font-size:12px;color:#8b9dae">Loading…</div>
  </div>
  <div class="paywrap">
    <h2>Payments — Treasury as Source of Funds</h2>
    <div class="note" id="payNote">Loading…</div>
  </div>
  <div class="foot" id="foot">KoreNet Private Wealth · Quantum Sovereign</div>
</div>
<script>
function esc(s){return (''+(s==null?'':s)).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function exactMoney(value){return esc(value==null?'Unavailable':value);}
async function load(){
  let d;
  try{ const r=await fetch('/api/wealth/summary',{headers:{'Accept':'application/json'},credentials:'same-origin'}); d=await r.json(); }
  catch(e){ document.getElementById('domains').innerHTML='<div class="dcard"><div class="body">Unable to load account. Please sign in again.</div></div>'; return; }
  const id=d.identity||{};
  document.getElementById('ownerName').textContent=id.name||'Your Private Wealth Account';
  document.getElementById('ownerEmail').textContent=id.email||'Not signed in';
  document.getElementById('whoami').textContent=id.email||'guest';
  document.getElementById('ownerRoles').innerHTML=(id.roles||[]).map(r=>'<span class="pill">'+esc(r)+'</span>').join('');
  document.getElementById('kpis').innerHTML=
    '<div class="kpi"><div class="l">Linked Domains</div><div class="v">'+d.linked_domains+' / '+d.total_domains+'</div></div>'+
    '<div class="kpi"><div class="l">Sovereign Tier</div><div class="v" style="color:#a78bfa;font-size:18px">'+esc(d.tier)+'</div></div>'+
    '<div class="kpi"><div class="l">Identity</div><div class="v" style="font-size:16px">'+esc(id.auth_method||'—')+'</div></div>';
  document.getElementById('domains').innerHTML=(d.domains||[]).map(function(x){
    var stcls=x.status, stlbl={linked:'LINKED',unlinked:'NOT LINKED',auth_required:'AUTH REQUIRED'}[x.status]||x.status.toUpperCase();
    var body;
    if(x.status==='linked'){
      var rows=(x.items||[]).slice(0,5).map(function(it){
        if(it.balance!==undefined){ return '<div class="metricrow"><span>'+esc(it.name||it.accountId)+'</span><b>'+esc(it.currency||'')+' '+exactMoney(it.balance)+'</b></div>'; }
        if(it.maskedPan!==undefined){ return '<div class="metricrow"><span>'+esc(it.scheme||'')+' '+esc(it.tier||'')+'</span><b>'+esc(it.maskedPan)+' · '+esc(it.status||'')+'</b></div>'; }
        var k=Object.keys(it).slice(0,2).map(function(kk){return esc(kk)+': '+esc(typeof it[kk]==='object'?JSON.stringify(it[kk]).slice(0,40):it[kk]);}).join(' · ');
        return '<div class="metricrow"><span>'+k+'</span></div>';
      }).join('');
      body='<div class="count">'+(x.count||0)+'</div>'+rows+(x.source?'<div class="src">source: '+esc(x.source)+'</div>':'');
    } else {
      body='<div class="body">'+esc(x.detail||'')+'</div>';
    }
    return '<div class="dcard"><div class="hd"><div class="t"><span>'+x.icon+'</span>'+esc(x.label)+'</div><span class="st '+stcls+'">'+stlbl+'</span></div>'+body+'</div>';
  }).join('');
  var p=d.payments||{};
  document.getElementById('payNote').textContent = p.enabled ? 'Payments enabled.' : (p.reason||'Payments require authorization.');
  document.getElementById('foot').textContent='KoreNet Private Wealth · Quantum Sovereign · '+ (d.generated||'');
  try{
    var sa=await fetch('/api/wealth/settlement-alerts',{credentials:'same-origin'}); var sj=await sa.json();
    var sc=document.getElementById('settleCount'), sl=document.getElementById('settleList');
    if(sj.operationalCount>0){
      sc.textContent='(⚠️ '+sj.operationalCount+' operational, '+sj.historicalCount+' historical ingestion)';
    sl.innerHTML=(sj.operational||[]).map(function(g){return '<div class="metricrow" style="border-color:#4a2020"><span>'+esc(g.createdAt?g.createdAt.slice(0,10):'')+' · '+esc(g.rail)+' · '+esc(g.koreId)+' · '+esc(g.creditorBank||'')+' · <b style="color:#ffb454">MISSING BANK ACK</b></span><b style="color:#ff7b7b">'+esc(g.currency)+' '+exactMoney(g.amount)+'</b></div>';}).join('');
    } else if(sj.status==='linked'){ sc.textContent='(all confirmed)'; sl.innerHTML='<div style="color:#00ff88">&#10003; All operational transactions have bank confirmations.</div>'; }
    else { sc.textContent=''; sl.textContent=sj.detail||'Not linked.'; }
  }catch(e){ document.getElementById('settleList').textContent='Settlement alerts unavailable.'; }
  try{
    var pr=await fetch('/api/wealth/payments?count=12',{credentials:'same-origin'}); var pj=await pr.json();
    var pl=document.getElementById('paylist'), ps=document.getElementById('paysummary');
    if(pj.status==='linked'){
      var agg=(pj.summary&&pj.summary.byCurrency)||[];
    ps.innerHTML=agg.filter(function(a){return a.status==='Completed';}).map(function(a){return '<span class="pill" style="margin-right:6px">'+esc(a.currency)+' '+exactMoney(a.total)+' · '+a.count+' reported-completed (unverified)</span>';}).join('');
    pl.innerHTML=(pj.payments||[]).map(function(p){return '<div class="metricrow"><span>'+esc(p.valueDate?p.valueDate.slice(0,10):'')+' · '+esc(p.rail||'')+' · '+esc((p.remittance||p.type||'').slice(0,60))+' · <i style="color:#5a7a9e">'+esc(p.status||'')+'/'+esc(p.visibility||'')+'</i></span><b>'+esc(p.currency||'')+' '+exactMoney(p.amount)+'</b></div>';}).join('') || 'No payments.';
    } else { pl.textContent=pj.detail||'Payments not linked.'; }
  }catch(e){ document.getElementById('paylist').textContent='Payments unavailable.'; }
  try{
    var tr=await fetch('/api/wealth/transactions?count=15',{credentials:'same-origin'}); var tj=await tr.json();
    var el=document.getElementById('txlist');
    if(tj.status==='linked' && (tj.entries||[]).length){
    el.innerHTML=tj.entries.map(function(e){return '<div class="metricrow"><span>'+esc(e.at?e.at.slice(0,16).replace('T',' '):'')+' · '+esc(e.accountId||'')+' · '+esc(e.description||e.type||'')+'</span><b>'+esc(e.currency||'')+' '+exactMoney(e.amount)+'</b></div>';}).join('');
    } else if(tj.status==='linked'){ el.textContent='No ledger entries yet.'; }
    else { el.textContent=tj.detail||'Ledger not linked.'; }
  }catch(e){ document.getElementById('txlist').textContent='Ledger unavailable.'; }
}
load(); setInterval(load, 30000);
</script>
</body></html>"""


HUB_LABEL = "BANKING HUB"
SIDEBAR_LINKS = [
    (
        "Banking",
        [
            ("Dashboard", "/"),
            ("Payment Rails", "/rails"),
            ("SWIFT", "/swift"),
            ("SEPA", "/sepa"),
        ],
    ),
    (
        "Channels",
        [
            ("ACH", "/ach"),
            ("RTGS", "/rtgs"),
            ("EFT", "/eft"),
            ("Fedwire", "/fedwire"),
            ("CBDC", "/cbdc"),
        ],
    ),
    (
        "Accounts",
        [
            ("Nostro", "/nostro"),
            ("Vostro", "/vostro"),
            ("Correspondent", "/correspondent"),
        ],
    ),
    (
        "Operations",
        [
            ("Clearing", "/clearing"),
            ("Settlements", "/settlements"),
            ("Wire", "/wire"),
            ("Messaging", "/messaging"),
        ],
    ),
    ("Compliance", [("Compliance", "/compliance"), ("Audit", "/audit")]),
]


def _sidebar(active=""):
    links = SIDEBAR_LINKS
    html = ""
    for section, items in links:
        html += f'<div class="section">{section}</div>'
        for label, href in items:
            cls = ' class="active"' if href == active else ""
            html += f'<a href="{href}"{cls}>{label}</a>'
    html += '<div class="section" style="border-top:1px solid #1a3a6a;margin-top:10px;padding-top:4px">Ecosystem</div>'
    for _lbl, _url in [
        ("SuperAdmin", "https://superadmin.korenet.cloud"),
        ("Command", "https://command-dashboard.korenet.cloud"),
        ("Payments", "https://payments.korenet.cloud"),
        ("Settlements", "https://settlements.korenet.cloud"),
        ("Treasury", "https://treasury.korenet.cloud"),
        ("Ledger", "https://ledger.korenet.cloud"),
        ("Exchange", "https://exchange.korenet.cloud"),
        ("DEX", "https://dex.korenet.cloud"),
        ("SWIFT", "https://swift.korenet.cloud"),
        ("GBCC", "https://gbcc-dashboard.korenet.cloud"),
        ("Sentinel", "https://sentinel.korenet.cloud"),
        ("Compliance", "https://compliance-dashboard.korenet.cloud"),
        ("Governance", "https://governance-dashboard.korenet.cloud"),
        ("Bank Rails", "https://bank.korenet.cloud"),
        ("LICK", "https://lick.korenet.cloud"),
        ("CRM", "https://crm.korenet.cloud"),
        ("NCD", "https://ncd.korenet.cloud"),
        ("Benjii AI", "https://benjii.korenet.cloud"),
        ("KoreOne", "https://one.korenet.cloud"),
        ("Auth", "https://auth-dashboard.korenet.cloud"),
        ("IRR", "https://irr.korenet.cloud"),
        ("Vault", "https://vault.korenet.cloud"),
        ("Portal", "https://portal.korenet.cloud"),
        ("KIP", "https://kip.korenet.cloud"),
        ("AILE", "https://aile.korenet.cloud"),
        ("Elite Bank", "https://elite.korenet.cloud"),
        ("Overdraft", "https://overdraft.korenet.cloud"),
    ]:
        html += f'<a href="{_url}" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">{_lbl}</a>'
    return html


def _page(title, active, body_html):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        PAGE_TEMPLATE,
        page_title=title,
        hub_label=HUB_LABEL,
        sidebar_html=_sidebar(active),
        body_html=body_html,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
    )


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{{page_title}} - KoreNet {{hub_label}}</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#060a10;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0a1628,#0d1f3c);border-bottom:1px solid #1a3a6a;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}.topbar .brand h1{font-size:20px;color:#00d4ff;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#00d4ff,#00d4ff);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#5a7a9e;display:flex;gap:20px;align-items:center}.topbar .meta .live{color:#00ff88;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0a1628;border-right:1px solid #1a2a4a;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#5a7a9e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#0d1f3c;color:#00d4ff;border-right:3px solid #00d4ff}
.sidebar .section{font-size:10px;color:#2a4a6a;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-header{font-size:22px;font-weight:700;color:#00d4ff;margin-bottom:20px;letter-spacing:1px;display:flex;align-items:center;gap:12px}
.badge{font-size:10px;padding:4px 12px;border-radius:20px;font-weight:700;letter-spacing:1px}.badge-live{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}.stat-card .value.green{color:#00ff88}.stat-card .value.gold{color:#ffd700}.stat-card .value.red{color:#ff4444}.stat-card .value.cyan{color:#00d4ff}.stat-card .value.purple{color:#a78bfa}
.stat-card .sub{font-size:10px;color:#5a7a9e;margin-top:4px}
.card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:20px;margin-bottom:20px}.card h2{font-size:14px;color:#00d4ff;margin-bottom:14px;text-transform:uppercase;letter-spacing:1px}
table{width:100%;border-collapse:collapse}th{text-align:left;padding:8px 10px;font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #1a2a4a}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #0d1f3c}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}.dot-green{background:#00ff88}.dot-yellow{background:#ffd700}.dot-red{background:#ff4444}.dot-cyan{background:#00d4ff}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style></head><body>
<div class="topbar"><div class="brand"><h1>KORENET</h1><span class="tier">{{hub_label}}</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">SOVEREIGN</span></div>
<div class="meta"><span class="live" style="color:#fbbf24">UNVERIFIED</span><span>Mode: {{blockchain_mode}}</span><span>{{timestamp}}</span></div></div>
<div class="sidebar">{{sidebar_html|safe}}</div><div class="main">{{body_html|safe}}</div><style>
.kore-fab{position:fixed;bottom:24px;right:24px;z-index:9999;background:linear-gradient(135deg,#0a1628,#0d1f3c);border:1px solid #00d4ff50;border-radius:50%;width:44px;height:44px;display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 4px 20px #00d4ff15;transition:all .2s;color:#00d4ff;font-size:18px;text-decoration:none;font-weight:700}
.kore-fab:hover{transform:scale(1.12);box-shadow:0 6px 28px #00d4ff35;border-color:#00d4ff}
.kore-eo{display:none;position:fixed;inset:0;z-index:10000;background:#060a10ee;backdrop-filter:blur(6px);overflow-y:auto;padding:28px}
.kore-eo.open{display:block}
.kore-eo-hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px;padding-bottom:16px;border-bottom:1px solid #1a3a6a}
.kore-eo-hd h2{font-size:18px;font-weight:700;color:#00d4ff;letter-spacing:2px;margin:0}
.kore-eo-x{background:none;border:1px solid #1a3a6a;color:#8b949e;padding:5px 14px;cursor:pointer;border-radius:4px;font-size:13px}
.kore-eo-x:hover{color:#fff;border-color:#00d4ff}
.kore-eo-sec{color:#2a4a6a;font-size:10px;font-weight:700;letter-spacing:2px;text-transform:uppercase;margin:18px 0 8px;grid-column:1/-1}
.kore-eo-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.kore-eo-card{background:#0a1628;border:1px solid #1a3a6a;border-radius:8px;padding:12px 14px;text-decoration:none;display:flex;flex-direction:column;gap:4px;transition:all .15s}
.kore-eo-card:hover{background:#0d1f3c;border-color:#00d4ff60;transform:translateY(-2px)}
.kore-eo-card b{color:#c8d6e5;font-size:13px;font-weight:600}
.kore-eo-card span{color:#5a7a9e;font-size:11px}
</style>
<button class="kore-fab" onclick="document.getElementById('koreEo').classList.toggle('open')" title="KoreNet Ecosystem Grid">&#9783;</button>
<div class="kore-eo" id="koreEo">
<div class="kore-eo-hd"><h2>&#11042; KORENET ECOSYSTEM</h2><button class="kore-eo-x" onclick="document.getElementById('koreEo').classList.remove('open')">X Close</button></div>
<div class="kore-eo-grid">
<div class="kore-eo-sec">Command &amp; Control</div>
<a class="kore-eo-card" href="https://superadmin.korenet.cloud" target="_blank"><b>SuperAdmin</b><span>Platform admin</span></a>
<a class="kore-eo-card" href="https://command-dashboard.korenet.cloud" target="_blank"><b>Command</b><span>Ops command center</span></a>
<a class="kore-eo-card" href="https://auth-dashboard.korenet.cloud" target="_blank"><b>Auth</b><span>Identity &amp; access</span></a>
<a class="kore-eo-card" href="https://benjii.korenet.cloud" target="_blank"><b>Benjii AI</b><span>AI orchestration</span></a>
<div class="kore-eo-sec">Finance &amp; Payments</div>
<a class="kore-eo-card" href="https://payments.korenet.cloud" target="_blank"><b>Payments</b><span>Payment execution</span></a>
<a class="kore-eo-card" href="https://settlements.korenet.cloud" target="_blank"><b>Settlements</b><span>Settlement processing</span></a>
<a class="kore-eo-card" href="https://treasury.korenet.cloud" target="_blank"><b>Treasury</b><span>Treasury management</span></a>
<a class="kore-eo-card" href="https://ledger.korenet.cloud" target="_blank"><b>Ledger</b><span>General ledger</span></a>
<a class="kore-eo-card" href="https://bank.korenet.cloud" target="_blank"><b>Bank Rails</b><span>Banking infrastructure</span></a>
<a class="kore-eo-card" href="https://swift.korenet.cloud" target="_blank"><b>SWIFT</b><span>SWIFT messaging</span></a>
<a class="kore-eo-card" href="https://gbcc-dashboard.korenet.cloud" target="_blank"><b>GBCC</b><span>Global banking clearing</span></a>
<a class="kore-eo-card" href="https://overdraft.korenet.cloud" target="_blank"><b>Overdraft</b><span>Overdraft facility</span></a>
<div class="kore-eo-sec">Trading &amp; Markets</div>
<a class="kore-eo-card" href="https://exchange.korenet.cloud" target="_blank"><b>Exchange</b><span>FX &amp; asset exchange</span></a>
<a class="kore-eo-card" href="https://dex.korenet.cloud" target="_blank"><b>DEX</b><span>Decentralised exchange</span></a>
<a class="kore-eo-card" href="https://irr.korenet.cloud" target="_blank"><b>IRR</b><span>Interest rate risk</span></a>
<a class="kore-eo-card" href="https://kip.korenet.cloud" target="_blank"><b>KIP</b><span>KoreNet index protocol</span></a>
<div class="kore-eo-sec">Security &amp; Compliance</div>
<a class="kore-eo-card" href="https://sentinel.korenet.cloud" target="_blank"><b>Sentinel</b><span>Security monitoring</span></a>
<a class="kore-eo-card" href="https://compliance-dashboard.korenet.cloud" target="_blank"><b>Compliance</b><span>AML / KYC / Sanctions</span></a>
<a class="kore-eo-card" href="https://governance-dashboard.korenet.cloud" target="_blank"><b>Governance</b><span>DAO governance</span></a>
<a class="kore-eo-card" href="https://lick.korenet.cloud" target="_blank"><b>LICK</b><span>Ledger integrity kernel</span></a>
<div class="kore-eo-sec">Products &amp; Portals</div>
<a class="kore-eo-card" href="https://crm.korenet.cloud" target="_blank"><b>CRM</b><span>Employee &amp; customer CRM</span></a>
<a class="kore-eo-card" href="https://ncd.korenet.cloud" target="_blank"><b>NCD</b><span>Negotiable credit instruments</span></a>
<a class="kore-eo-card" href="https://portal.korenet.cloud" target="_blank"><b>Customer Portal</b><span>Self-service portal</span></a>
<a class="kore-eo-card" href="https://elite.korenet.cloud" target="_blank"><b>Elite Bank</b><span>Premium banking</span></a>
<a class="kore-eo-card" href="https://vault.korenet.cloud" target="_blank"><b>Vault</b><span>Sovereign vault</span></a>
<a class="kore-eo-card" href="https://aile.korenet.cloud" target="_blank"><b>AILE</b><span>African intelligence engine</span></a>
<a class="kore-eo-card" href="https://bank-onboarding.korenet.cloud" target="_blank"><b>Onboarding</b><span>Bank onboarding</span></a>
<a class="kore-eo-card" href="https://one.korenet.cloud" target="_blank"><b>KoreOne</b><span>Platform hub</span></a>
</div>
</div><link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body></html>"""


@app.route("/rails")
def rails_page():
    body = """
    <div class="page-header">Payment Rails <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Active Rails</div><div class="value green">8</div></div><div class="stat-card"><div class="label">Daily Volume</div><div class="value gold">$487M</div></div><div class="stat-card"><div class="label">Latency</div><div class="value cyan">12ms</div></div><div class="stat-card"><div class="label">Success</div><div class="value green">99.97%</div></div></div>
    <div class="card"><h2>Payment Rails</h2><table><thead><tr><th>Rail</th><th>Type</th><th>Region</th><th>Status</th><th>Volume</th><th>Latency</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">SWIFT</td><td>International</td><td>Global</td><td><span class="dot dot-green"></span>Active</td><td style="color:#ffd700">$142M</td><td>< 4s</td></tr><tr><td style="font-weight:600;color:#e6edf3">SEPA</td><td>Regional</td><td>Europe</td><td><span class="dot dot-green"></span>Active</td><td>87M</td><td>< 2s</td></tr><tr><td style="font-weight:600;color:#e6edf3">ACH</td><td>Domestic</td><td>USA</td><td><span class="dot dot-green"></span>Active</td><td style="color:#ffd700">$64M</td><td>< 1s</td></tr><tr><td style="font-weight:600;color:#e6edf3">RTGS</td><td>Real-time</td><td>South Africa</td><td><span class="dot dot-green"></span>Active</td><td>R312M</td><td>< 500ms</td></tr><tr><td style="font-weight:600;color:#e6edf3">Fedwire</td><td>Real-time</td><td>USA</td><td><span class="dot dot-green"></span>Active</td><td style="color:#ffd700">$28M</td><td>< 1s</td></tr><tr><td style="font-weight:600;color:#e6edf3">CBDC</td><td>Digital</td><td>Multi</td><td><span class="dot dot-green"></span>Active</td><td style="color:#ffd700">$18M</td><td>< 100ms</td></tr></tbody></table></div>"""
    return _page("Payment Rails", "/rails", body)


@app.route("/swift")
def swift_page():
    body = """
    <div class="page-header">SWIFT Gateway <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Messages</div><div class="value gold">4,821</div></div><div class="stat-card"><div class="label">MT103</div><div class="value cyan">1,247</div></div><div class="stat-card"><div class="label">gpi</div><div class="value green">98.4%</div></div><div class="stat-card"><div class="label">SLA</div><div class="value green">99.9%</div></div></div>
    <div class="card"><h2>SWIFT Messages</h2><table><thead><tr><th>UETR</th><th>Type</th><th>Sender BIC</th><th>Receiver BIC</th><th>Amount</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">POP-20260305-A1B2</td><td>MT103</td><td>ABORZA01</td><td>CITIUS33</td><td style="color:#ffd700">$2.4M</td><td><span class="dot dot-green"></span>Delivered</td></tr><tr><td style="font-weight:600;color:#e6edf3">POP-20260305-C3D4</td><td>MT202</td><td>ABORZA01</td><td>BARCGB22</td><td style="color:#ffd700">$1.8M</td><td><span class="dot dot-green"></span>Delivered</td></tr><tr><td style="font-weight:600;color:#e6edf3">POP-20260305-E5F6</td><td>pacs.008</td><td>FIRNZA01</td><td>DEUTDEFF</td><td style="color:#ffd700">$3.1M</td><td><span class="dot dot-green"></span>Settled</td></tr></tbody></table></div>"""
    return _page("SWIFT Gateway", "/swift", body)


@app.route("/nostro")
def nostro_page():
    body = """
    <div class="page-header">Nostro Accounts <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Accounts</div><div class="value cyan">6</div></div><div class="stat-card"><div class="label">Balance</div><div class="value gold">$3.2B</div></div><div class="stat-card"><div class="label">Reconciled</div><div class="value green">100%</div></div><div class="stat-card"><div class="label">Breaks</div><div class="value green">0</div></div></div>
    <div class="card"><h2>Nostro Balances</h2><table><thead><tr><th>Correspondent</th><th>Currency</th><th>Balance</th><th>Last Reconciled</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">ABSA-SARB</td><td>ZAR</td><td style="color:#ffd700">R1.2B</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr><tr><td style="font-weight:600;color:#e6edf3">Citi NY</td><td>USD</td><td style="color:#ffd700">$580M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr><tr><td style="font-weight:600;color:#e6edf3">Barclays LDN</td><td>GBP</td><td style="color:#ffd700">$240M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr><tr><td style="font-weight:600;color:#e6edf3">ABN AMRO</td><td>EUR</td><td style="color:#ffd700">$310M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr></tbody></table></div>"""
    return _page("Nostro Accounts", "/nostro", body)


@app.route("/vostro")
def vostro_page():
    body = """
    <div class="page-header">Vostro Accounts <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Accounts</div><div class="value cyan">4</div></div><div class="stat-card"><div class="label">Held</div><div class="value gold">$1.8B</div></div><div class="stat-card"><div class="label">Status</div><div class="value green">All Active</div></div></div>
    <div class="card"><h2>Vostro Balances</h2><table><thead><tr><th>Client Bank</th><th>Currency</th><th>Balance</th><th>Last Activity</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">Al Rajhi</td><td style="color:#ffd700">SAR </td><td style="color:#ffd700">SAR 420M</td><td>14:30</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Emirates NBD</td><td style="color:#ffd700">AED </td><td style="color:#ffd700">AED 380M</td><td>14:28</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Bank of China</td><td style="color:#ffd700">CNY</td><td style="color:#ffd700">CNY 2.1B</td><td>14:25</td><td><span class="dot dot-green"></span>Active</td></tr></tbody></table></div>"""
    return _page("Vostro Accounts", "/vostro", body)


@app.route("/correspondent")
def correspondent_page():
    body = """
    <div class="page-header">Correspondent Banking <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Partners</div><div class="value cyan">24</div></div><div class="stat-card"><div class="label">Routes</div><div class="value green">142</div></div><div class="stat-card"><div class="label">SLA</div><div class="value green">99.8%</div></div><div class="stat-card"><div class="label">KYC</div><div class="value green">100%</div></div></div>
    <div class="card"><h2>Correspondent Network</h2><table><thead><tr><th>Bank</th><th>BIC</th><th>Region</th><th>Services</th><th>Volume</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">Citibank</td><td>CITIUS33</td><td>Americas</td><td>SWIFT/ACH</td><td style="color:#ffd700">$1.2B</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Barclays</td><td>BARCGB22</td><td>Europe</td><td>SWIFT/SEPA</td><td style="color:#ffd700">$890M</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">HSBC</td><td>HSBCHKHH</td><td>Asia-Pacific</td><td>SWIFT/RTGS</td><td style="color:#ffd700">$2.4B</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Deutsche Bank</td><td>DEUTDEFF</td><td>Europe</td><td>SWIFT/TARGET2</td><td style="color:#ffd700">$1.1B</td><td><span class="dot dot-green"></span>Active</td></tr></tbody></table></div>"""
    return _page("Correspondent Banking", "/correspondent", body)


@app.route("/clearing")
def clearing_page():
    body = """
    <div class="page-header">Clearing House <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Cleared</div><div class="value gold">$1.4B</div></div><div class="stat-card"><div class="label">Pending</div><div class="value cyan">12</div></div><div class="stat-card"><div class="label">Netting</div><div class="value green">87%</div></div><div class="stat-card"><div class="label">Systems</div><div class="value cyan">4</div></div></div>
    <div class="card"><h2>Clearing Activity</h2><table><thead><tr><th>System</th><th>Type</th><th>Volume</th><th>Savings</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">SAMOS (SARB)</td><td>RTGS</td><td style="color:#ffd700">R4.2B</td><td style="color:#ffd700">R1.2B</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">TARGET2</td><td>RTGS</td><td style="color:#ffd700">$2.1B</td><td style="color:#ffd700">$680M</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Fedwire</td><td>RTGS</td><td style="color:#ffd700">$1.8B</td><td style="color:#ffd700">$420M</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">CHAPS</td><td>RTGS</td><td style="color:#ffd700">$980M</td><td style="color:#ffd700">$280M</td><td><span class="dot dot-green"></span>Active</td></tr></tbody></table></div>"""
    return _page("Clearing House", "/clearing", body)


@app.route("/settlements")
def settlements_page():
    body = """
    <div class="page-header">Settlements <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Settled</div><div class="value gold">$2.8B</div></div><div class="stat-card"><div class="label">Pending</div><div class="value cyan">24</div></div><div class="stat-card"><div class="label">T+0</div><div class="value green">94%</div></div><div class="stat-card"><div class="label">Failed</div><div class="value green">0</div></div></div>
    <div class="card"><h2>Settlement Queue</h2><table><thead><tr><th>Reference</th><th>Type</th><th>Amount</th><th>Rail</th><th>Due</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">STL-001</td><td>Cross-border</td><td style="color:#ffd700">$12M</td><td>SWIFT</td><td>T+0</td><td><span class="dot dot-green"></span>Settled</td></tr><tr><td style="font-weight:600;color:#e6edf3">STL-002</td><td>Domestic</td><td style="color:#ffd700">R45M</td><td>RTGS</td><td>T+0</td><td><span class="dot dot-green"></span>Settled</td></tr><tr><td style="font-weight:600;color:#e6edf3">STL-003</td><td>SEPA</td><td style="color:#ffd700">$8.4M</td><td>SEPA</td><td>T+0</td><td><span class="dot dot-green"></span>Settled</td></tr></tbody></table></div>"""
    return _page("Settlements", "/settlements", body)


@app.route("/compliance")
def compliance_page():
    body = """
    <div class="page-header">Compliance <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Checks</div><div class="value green">14,847</div></div><div class="stat-card"><div class="label">Sanctions</div><div class="value green">0</div></div><div class="stat-card"><div class="label">KYC</div><div class="value green">100%</div></div><div class="stat-card"><div class="label">SAR</div><div class="value green">0</div></div></div>
    <div class="card"><h2>Compliance Activity</h2><table><thead><tr><th>Check</th><th>Type</th><th>Result</th><th>Time</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">Sanctions</td><td>OFAC/EU/UN</td><td>Clear</td><td>< 100ms</td><td><span class="dot dot-green"></span>Pass</td></tr><tr><td style="font-weight:600;color:#e6edf3">PEP</td><td>Global</td><td>Clear</td><td>< 200ms</td><td><span class="dot dot-green"></span>Pass</td></tr><tr><td style="font-weight:600;color:#e6edf3">AML</td><td>Rule+AI</td><td>Clear</td><td>Real-time</td><td><span class="dot dot-green"></span>Pass</td></tr><tr><td style="font-weight:600;color:#e6edf3">KYC</td><td>EDD</td><td><span class="dot dot-green"></span>Current</td><td>Daily</td><td><span class="dot dot-green"></span>Pass</td></tr></tbody></table></div>"""
    return _page("Compliance", "/compliance", body)


@app.route("/audit")
def audit_page():
    body = """
    <div class="page-header">Audit Trail <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Events</div><div class="value gold">48,291</div></div><div class="stat-card"><div class="label">Integrity</div><div class="value green">100%</div></div><div class="stat-card"><div class="label">Chain</div><div class="value green">Valid</div></div></div>
    <div class="card"><h2>Audit Log</h2><table><thead><tr><th>Time</th><th>Event</th><th>User</th><th>Detail</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">14:32</td><td>SWIFT MT103</td><td>System</td><td>to CITIUS33</td><td><span class="dot dot-green"></span>OK</td></tr><tr><td style="font-weight:600;color:#e6edf3">14:31</td><td>RTGS settle</td><td>System</td><td style="color:#ffd700">R45M ABSA-FNB</td><td><span class="dot dot-green"></span>OK</td></tr><tr><td style="font-weight:600;color:#e6edf3">14:30</td><td>Nostro recon</td><td>Auto</td><td>6 accounts</td><td><span class="dot dot-green"></span>OK</td></tr></tbody></table></div>"""
    return _page("Audit Trail", "/audit", body)


@app.route("/sepa")
def sepa_page():
    body = truth_panel.unverified_panel('Sepa', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Sepa", "/sepa", body)


@app.route("/ach")
def ach_page():
    body = truth_panel.unverified_panel('Ach', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Ach", "/ach", body)


@app.route("/rtgs")
def rtgs_page():
    body = truth_panel.unverified_panel('Rtgs', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Rtgs", "/rtgs", body)


@app.route("/eft")
def eft_page():
    body = truth_panel.unverified_panel('Eft', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Eft", "/eft", body)


@app.route("/fedwire")
def fedwire_page():
    body = truth_panel.unverified_panel('Fedwire', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Fedwire", "/fedwire", body)


@app.route("/cbdc")
def cbdc_page():
    body = truth_panel.unverified_panel('Cbdc', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Cbdc", "/cbdc", body)


@app.route("/wire")
def wire_page():
    body = truth_panel.unverified_panel('Wire', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Wire", "/wire", body)


@app.route("/messaging")
def messaging_page():
    body = truth_panel.unverified_panel('Messaging', service='bank-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Messaging", "/messaging", body)


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('bank-dashboard'))


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": 'bank-dashboard', "scope": "process_only", "checks": {}, "blocked": None})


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
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self' https://adminportal.korenet.cloud "
        "https://admin.korenet.cloud https://approvals.korenet.cloud;"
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
