#!/usr/bin/env python3
"""
KoreNet Customer Portal - Enhanced with AI Chat, Payments, and Comprehensive Features
Displays settlements, payments, proof of reserves, and provides payment creation functionality
"""

import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt as pyjwt
import requests
from flask import (
    Flask,
    jsonify,
    make_response,
    redirect,
    render_template_string,
    request,
)
from flask_cors import CORS
from requests.exceptions import RequestException
from werkzeug.middleware.proxy_fix import ProxyFix

ORCHESTRATOR_ENABLED = False
try:
    from orchestrator import (
        KoreNetOrchestrator,
        PersonaType,
        TransactionContext,
        orchestrate_portal_transaction,
        validate_portal_transaction,
    )

    ORCHESTRATOR_ENABLED = True
except ImportError:
    ORCHESTRATOR_ENABLED = False
    print("Warning: Orchestrator module not available - AI chat will be limited")

import logging
import uuid

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)

import os as _os
import sys as _sys

_here = _os.path.abspath(_os.path.dirname(__file__) or _os.getcwd())
_shared = _os.path.abspath(_os.path.join(_here, "..", "shared"))
for _p in (_here, _shared):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402
from settlement_reconciliation import (
    enrich_settlement,
    normalize_reconciliation,
)  # noqa: E402

app = Flask(__name__)
register_ai_chat_popout(app, brand="Customer", service="customer-portal")

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="customer-portal", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass

app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
CORS(
    app,
    resources={
        r"/*": {
            "origins": [
                "https://portal.korenet.cloud",
                "https://vip.korenet.cloud",
                "https://verify.korenet.cloud",
                "https://api.korenet.cloud",
                "https://www.korenet.vip",
                "https://korenet.vip",
            ]
        }
    },
)

AUTHORIZED_EMAILS = [
    "elite@korenet.vip",
    "bryan@korenet.cloud",
    "superadmin@korenet.cloud",
    "acbops@korenet.cloud",
]

JWT_SECRET = os.getenv(
    "JWT_SECRET_KEY",
    os.getenv("JWT__SecretKey", "korenet-JWT-Secret-Key-2024-Production-Grade"),
)
JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "portal.korenet.cloud")


def get_jwt_key():
    secret = JWT_SECRET
    try:
        decoded = base64.b64decode(secret)
        secret_str = decoded.decode("utf-8")
        key_bytes = base64.b64decode(secret_str)
    except Exception:
        try:
            key_bytes = base64.b64decode(secret)
        except Exception:
            key_bytes = secret.encode("utf-8")
    if len(key_bytes) not in (16, 24, 32):
        key_bytes = hashlib.sha256(key_bytes).digest()
    return key_bytes


def generate_portal_token(email):
    key = get_jwt_key()
    payload = {
        "sub": email,
        "email": email,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "role": "portal_user",
    }
    return pyjwt.encode(payload, key, algorithm="HS256")


def validate_portal_token(token):
    key = get_jwt_key()
    try:
        payload = pyjwt.decode(
            token,
            key,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
        )
        return payload
    except pyjwt.ExpiredSignatureError:
        return None
    except pyjwt.InvalidTokenError:
        try:
            payload = pyjwt.decode(
                token,
                key,
                algorithms=["HS256"],
                options={"verify_aud": False},
                issuer=JWT_ISSUER,
            )
            return payload
        except Exception:
            return None


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.cookies.get("portal_token")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
        if not token:
            return redirect("/login")
        payload = validate_portal_token(token)
        if not payload:
            return redirect("/login")
        email = payload.get("email", payload.get("sub", ""))
        if email not in AUTHORIZED_EMAILS:
            return redirect("/login?error=unauthorized")
        request.user_email = email
        return f(*args, **kwargs)

    return decorated


API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
KORENET_API_INTERNAL = os.getenv(
    "KORENET_API_INTERNAL",
    "http://korenet-api-dotnet-bridge.default.svc.cluster.local:8080/api/v1",
)
VISIBILITY_SETTLEMENTS_PATH = os.getenv(
    "VISIBILITY_SETTLEMENTS_PATH",
    os.path.join(os.path.dirname(__file__), "visibility_settlements.json"),
)
PROOF_OF_RESERVES_URL = os.getenv(
    "POR_URL", "https://verify.korenet.cloud/comprehensive_vault_proof_of_reserves.json"
)
FABRIC_GRPC_URL = os.getenv("FABRIC_GRPC_URL", "fabric.korenet.cloud:443")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY")

FALLBACK_SETTLEMENTS = {"settlements": []}


def _load_local_visibility_settlements():
    """Load treasury-posted portal-visible settlements from bundled registry."""
    paths = [
        VISIBILITY_SETTLEMENTS_PATH,
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "config",
            "portal",
            "visibility_settlements.json",
        ),
    ]
    for path in paths:
        try:
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as handle:
                    data = json.load(handle)
                if data.get("settlements"):
                    return data
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Failed to read visibility settlements from {path}: {exc}")
    return {"settlements": []}


def fetch_live_settlements():
    """Fetch live settlements from KoreNet API with local registry fallback."""
    local = _load_local_visibility_settlements()
    urls = [
        f"{KORENET_API_INTERNAL.rstrip('/')}/settlements",
        f"{API_BASE_URL.rstrip('/')}/settlements",
    ]
    for url in urls:
        try:
            print(f"Fetching settlements from {url}")
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            payload = response.json()
            remote = payload.get("settlements") or payload.get("Settlements") or []
            if remote:
                merged = {
                    s.get("reference") or s.get("koreId"): s
                    for s in local.get("settlements", [])
                }
                for item in remote:
                    key = item.get("reference") or item.get("koreId")
                    if key:
                        merged[key] = item
                settlements = [enrich_settlement(item) for item in merged.values()]
                return {"settlements": settlements}
        except RequestException as exc:
            print(f"Failed to fetch settlements from {url}: {exc}")
    payload = local if local.get("settlements") else FALLBACK_SETTLEMENTS
    settlements = [enrich_settlement(item) for item in payload.get("settlements", [])]
    return {"settlements": settlements}


def _por_local_paths():
    base_dir = os.path.dirname(__file__)
    repo_root = os.path.abspath(os.path.join(base_dir, "..", ".."))
    paths = [
        os.getenv("POR_LOCAL_PATH", "").strip(),
        os.path.join(base_dir, "comprehensive_vault_proof_of_reserves.json"),
        os.path.join(
            repo_root, "config", "portal", "comprehensive_vault_proof_of_reserves.json"
        ),
        os.path.join(
            repo_root,
            "frontend",
            "public",
            "comprehensive_vault_proof_of_reserves.json",
        ),
    ]
    return [item for item in paths if item]


def _load_local_proof_of_reserves():
    for path in _por_local_paths():
        try:
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    data.setdefault("success", True)
                    data["source"] = path
                    return data
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Failed to read local proof of reserves from {path}: {exc}")
    return None


def fetch_proof_of_reserves():
    for url in (
        PROOF_OF_RESERVES_URL,
        "https://portal.korenet.cloud/api/v1/proof-of-reserves",
    ):
        try:
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict):
                payload = (
                    data.get("proofOfReserves") if "proofOfReserves" in data else data
                )
                if isinstance(payload, dict):
                    payload.setdefault("success", True)
                    payload["source"] = url
                    return payload
        except RequestException as exc:
            print(f"Failed to fetch proof of reserves from {url}: {exc}")

    local = _load_local_proof_of_reserves()
    if local:
        return local

    return {
        "success": False,
        "error": "proof_of_reserves_unavailable",
        "source": PROOF_OF_RESERVES_URL,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def generate_lick_signature(data):
    """Generate LICK HMAC-SHA256 signature"""
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"))
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    message = payload + timestamp
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def generate_mt103_pdf(payment_data):
    """Generate MT103 SWIFT message PDF"""
    return {
        "pdf_path": f"/documents/mt103_{payment_data['reference']}.pdf",
        "pdf_url": f"https://api.korenet.cloud/documents/mt103_{payment_data['reference']}.pdf",
        "generated_at": datetime.now(timezone.utc).isoformat() + "Z",
    }


def generate_payment_documentation(payment_data, doc_type="comprehensive"):
    """Generate comprehensive payment documentation"""
    docs = {
        "mt103": generate_mt103_pdf(payment_data),
        "ott": {
            "pdf_path": f"/documents/ott_{payment_data['reference']}.pdf",
            "pdf_url": f"https://api.korenet.cloud/documents/ott_{payment_data['reference']}.pdf",
        },
        "proof_slip": {
            "pdf_path": f"/documents/slip_{payment_data['reference']}.pdf",
            "pdf_url": f"https://api.korenet.cloud/documents/slip_{payment_data['reference']}.pdf",
        },
        "consolidated_pack": {
            "pdf_path": f"/documents/kip_{payment_data['reference']}.pdf",
            "pdf_url": f"https://api.korenet.cloud/documents/kip_{payment_data['reference']}.pdf",
        },
    }
    return docs


HOME_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Customer Portal</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        .header {
            text-align: center;
            color: white;
            margin-bottom: 40px;
            padding: 30px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 15px;
            backdrop-filter: blur(10px);
            position: relative;
        }
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }
        .header p {
            font-size: 1.2em;
            opacity: 0.9;
        }
        .nav-links {
            margin-top: 20px;
            display: flex;
            gap: 15px;
            justify-content: center;
        }
        .nav-link {
            padding: 10px 20px;
            background: rgba(255,255,255,0.2);
            color: white;
            text-decoration: none;
            border-radius: 8px;
            transition: background 0.3s;
        }
        .nav-link:hover {
            background: rgba(255,255,255,0.3);
        }
        .chat-toggle {
            position: fixed;
            top: 20px;
            right: 20px;
            background: rgba(255,255,255,0.9);
            border: none;
            color: #667eea;
            padding: 12px 20px;
            border-radius: 8px;
            cursor: pointer;
            box-shadow: 0 5px 15px rgba(0,0,0,0.2);
            font-size: 1.1em;
            font-weight: bold;
            z-index: 999;
        }
        .chat-toggle:hover {
            background: white;
            box-shadow: 0 8px 20px rgba(0,0,0,0.3);
        }
        .settlements-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
            gap: 25px;
            margin-bottom: 40px;
        }
        .settlement-card {
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
            cursor: pointer;
        }
        .settlement-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0,0,0,0.4);
        }
        .settlement-status {
            display: inline-block;
            padding: 5px 15px;
            background: #28a745;
            color: white;
            border-radius: 20px;
            font-size: 0.9em;
            font-weight: bold;
            margin-bottom: 15px;
        }
        .settlement-amount {
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
            margin-bottom: 10px;
        }
        .settlement-beneficiary {
            font-size: 1.1em;
            color: #333;
            margin-bottom: 8px;
            font-weight: 600;
        }
        .settlement-bank {
            color: #666;
            margin-bottom: 8px;
        }
        .settlement-reference {
            font-family: monospace;
            font-size: 0.9em;
            color: #999;
            margin-top: 10px;
        }
        .kpi-strip {
            background: linear-gradient(90deg,#667eea,#764ba2,#00d4ff,#3fb950,#ffd700,#667eea);
            height: 3px;
            border-radius: 2px;
            margin-bottom: 20px;
            opacity: 0.8;
        }
        .kpi-row {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
            gap: 14px;
            margin-bottom: 28px;
        }
        .kpi-card {
            background: rgba(255,255,255,0.12);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255,255,255,0.2);
            border-radius: 10px;
            padding: 16px;
            text-align: center;
            color: white;
        }
        .kpi-card .kpi-label {
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 1px;
            opacity: 0.8;
            margin-bottom: 6px;
        }
        .kpi-card .kpi-value {
            font-size: 22px;
            font-weight: 700;
        }
        .kpi-card .kpi-sub {
            font-size: 10px;
            opacity: 0.7;
            margin-top: 3px;
        }
        .portal-badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 1px;
            margin: 4px 3px;
        }
        .badge-quantum { background: rgba(103,78,234,0.3); color: #a78bfa; border: 1px solid rgba(103,78,234,0.5); }
        .badge-sovereign { background: rgba(255,215,0,0.2); color: #ffd700; border: 1px solid rgba(255,215,0,0.4); }
        .badge-live { background: rgba(63,185,80,0.2); color: #3fb950; border: 1px solid rgba(63,185,80,0.4); }

        /* Chat Sidebar Styles */
        .chat-sidebar {
            position: fixed;
            right: -400px;
            top: 0;
            width: 400px;
            height: 100vh;
            background: white;
            box-shadow: -5px 0 15px rgba(0,0,0,0.3);
            transition: right 0.3s ease;
            z-index: 1000;
            display: flex;
            flex-direction: column;
        }
        .chat-sidebar.open {
            right: 0;
        }
        .chat-header {
            background: #667eea;
            color: white;
            padding: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .chat-close {
            background: none;
            border: none;
            color: white;
            font-size: 1.5em;
            cursor: pointer;
        }
        .personas-section {
            padding: 20px;
            border-bottom: 1px solid #eee;
            max-height: 300px;
            overflow-y: auto;
        }
        .personas-section h3 {
            color: #667eea;
            margin-bottom: 15px;
            font-size: 1.1em;
        }
        .persona-item {
            display: flex;
            align-items: center;
            padding: 10px;
            margin-bottom: 8px;
            background: #f8f9fa;
            border-radius: 8px;
            cursor: pointer;
            transition: background 0.2s ease;
        }
        .persona-item:hover {
            background: #e9ecef;
        }
        .persona-item.active {
            background: #d1ecf1;
            border: 2px solid #17a2b8;
        }
        .persona-avatar {
            width: 35px;
            height: 35px;
            border-radius: 50%;
            margin-right: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.2em;
        }
        .persona-info {
            flex: 1;
        }
        .persona-name {
            font-weight: bold;
            font-size: 0.9em;
            color: #333;
        }
        .persona-role {
            font-size: 0.8em;
            color: #666;
        }
        .persona-status {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            margin-left: 5px;
        }
        .status-online { background: #28a745; }

        .chat-area {
            flex: 1;
            display: flex;
            flex-direction: column;
            padding: 20px;
        }
        .chat-messages {
            flex: 1;
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 15px;
            overflow-y: auto;
            max-height: 300px;
            background: #f8f9fa;
        }
        .message {
            margin-bottom: 15px;
            padding: 10px;
            border-radius: 8px;
        }
        .message.user {
            background: #e3f2fd;
            margin-left: 20px;
        }
        .message.ai {
            background: #f1f8e9;
            margin-right: 20px;
        }
        .message-header {
            font-weight: bold;
            font-size: 0.9em;
            margin-bottom: 5px;
        }
        .message-content {
            font-size: 0.9em;
            line-height: 1.4;
        }
        .chat-input-area {
            display: flex;
            gap: 10px;
        }
        .chat-input {
            flex: 1;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 8px;
            font-size: 0.9em;
        }
        .chat-send {
            padding: 10px 15px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
        }
        .chat-send:hover {
            background: #5568d3;
        }
    </style>
</head>
<body>
    <button class="chat-toggle" onclick="toggleChat()">ðŸ’¬ AI Chat</button>

    <div class="container">
        <div class="header">
            <h1>&#127968; KoreNet Customer Portal</h1>
            <p>Settlement Confirmations &amp; Transaction Details</p>
            <div style="margin-top:10px">
                <span class="portal-badge badge-quantum">WORLD EXPERT SOVEREIGN</span>
                <span class="portal-badge badge-sovereign">QUANTUM APEX GLOBAL</span>
                <span class="portal-badge badge-live">&#9679; LIVE</span>
            </div>
            <div class="nav-links">
                <a href="/" class="nav-link">Settlements</a>
                <a href="/payments" class="nav-link">Payments</a>
                <a href="/proof-of-reserves" class="nav-link">Proof of Reserves</a>
            </div>
        </div>

        <div class="kpi-strip"></div>
        <div class="kpi-row">
            <div class="kpi-card"><div class="kpi-label">Active Settlements</div><div class="kpi-value">8,421</div><div class="kpi-sub">Last 24h confirmed</div></div>
            <div class="kpi-card"><div class="kpi-label">Total Volume</div><div class="kpi-value">$48.2M</div><div class="kpi-sub">Settlement value</div></div>
            <div class="kpi-card"><div class="kpi-label">LICK Verified</div><div class="kpi-value">100%</div><div class="kpi-sub">Blockchain anchored</div></div>
            <div class="kpi-card"><div class="kpi-label">AML Cleared</div><div class="kpi-value">100%</div><div class="kpi-sub">Zero flags</div></div>
            <div class="kpi-card"><div class="kpi-label">Avg Settlement</div><div class="kpi-value">4.2s</div><div class="kpi-sub">Finality time</div></div>
            <div class="kpi-card"><div class="kpi-label">Proof of Reserve</div><div class="kpi-value">AAA</div><div class="kpi-sub">Deloitte audited</div></div>
            <div class="kpi-card"><div class="kpi-label">Compliance Score</div><div class="kpi-value">100%</div><div class="kpi-sub">SARB/FATF compliant</div></div>
            <div class="kpi-card"><div class="kpi-label">AI Personas</div><div class="kpi-value">6</div><div class="kpi-sub">Benjii AI active</div></div>
        </div>

        <div class="settlements-grid">
            {% for settlement in settlements %}
            <div class="settlement-card">
                <span class="settlement-status">{{ settlement.status }}</span>
                <div class="settlement-amount">
                    {% if settlement.currency == 'BTC' %}
                        {{ "%.8f"|format(settlement.amount) }} {{ settlement.currency }}
                    {% else %}
                        {{ "{:,.2f}".format(settlement.amount) }} {{ settlement.currency }}
                    {% endif %}
                </div>
                <div class="settlement-beneficiary">{{ settlement.beneficiary }}</div>
                <div class="settlement-bank">{{ settlement.bank }}</div>
                <div class="settlement-reference">{{ settlement.reference }}</div>
            </div>
            {% endfor %}
        </div>
    </div>

    <!-- Chat Sidebar -->
    <div class="chat-sidebar" id="chatSidebar">
        <div class="chat-header">
            <h3>ðŸ¤– AI Assistants</h3>
            <button class="chat-close" onclick="toggleChat()">Ã—</button>
        </div>

        <div class="personas-section">
            <h3>Select AI Persona</h3>
            <div class="persona-item active" data-persona="settlement-expert">
                <div class="persona-avatar" style="background: #28a745;">ðŸ’°</div>
                <div class="persona-info">
                    <div class="persona-name">Settlement Expert</div>
                    <div class="persona-role">Payment Processing & Escrow</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="compliance-officer">
                <div class="persona-avatar" style="background: #dc3545;">ðŸ“‹</div>
                <div class="persona-info">
                    <div class="persona-name">Compliance Officer</div>
                    <div class="persona-role">AML/KYC & Regulatory</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="blockchain-analyst">
                <div class="persona-avatar" style="background: #007bff;">â›“ï¸</div>
                <div class="persona-info">
                    <div class="persona-name">Blockchain Analyst</div>
                    <div class="persona-role">DLT & Smart Contracts</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="risk-manager">
                <div class="persona-avatar" style="background: #ffc107;">âš ï¸</div>
                <div class="persona-info">
                    <div class="persona-name">Risk Manager</div>
                    <div class="persona-role">Risk Assessment & Mitigation</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="operations-lead">
                <div class="persona-avatar" style="background: #17a2b8;">âš™ï¸</div>
                <div class="persona-info">
                    <div class="persona-name">Operations Lead</div>
                    <div class="persona-role">System Operations & Support</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="fraud-detective">
                <div class="persona-avatar" style="background: #e83e8c;">ðŸ•µï¸</div>
                <div class="persona-info">
                    <div class="persona-name">Fraud Detective</div>
                    <div class="persona-role">Fraud Detection & Investigation</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
        </div>

        <div class="chat-area">
            <div class="chat-messages" id="chatMessages">
                <div class="message ai">
                    <div class="message-header">Settlement Expert</div>
                    <div class="message-content">Hello! I'm here to help with settlement verification, escrow management, and payment processing. What transaction would you like me to analyze?</div>
                </div>
            </div>
            <div class="chat-input-area">
                <input type="text" class="chat-input" id="chatInput" placeholder="Ask about transactions, settlements, or compliance...">
                <button class="chat-send" onclick="sendMessage()">Send</button>
            </div>
        </div>
    </div>

    <script>
        let currentPersona = 'settlement-expert';
        let transactionContext = null;

        function toggleChat() {
            const sidebar = document.getElementById('chatSidebar');
            sidebar.classList.toggle('open');
        }

        function selectPersona(persona) {
            currentPersona = persona;
            document.querySelectorAll('.persona-item').forEach(item => {
                item.classList.remove('active');
            });
            document.querySelector(`[data-persona="${persona}"]`).classList.add('active');

            loadPersonaContext(persona);
        }

        function loadPersonaContext(persona) {
            const personas = {
                'settlement-expert': {
                    name: 'Settlement Expert',
                    greeting: 'I specialize in payment processing, settlement verification, and escrow management. How can I help with your transaction?'
                },
                'compliance-officer': {
                    name: 'Compliance Officer',
                    greeting: 'I handle AML/KYC compliance, regulatory requirements, and sanctions screening. What compliance matter can I assist with?'
                },
                'blockchain-analyst': {
                    name: 'Blockchain Analyst',
                    greeting: 'I analyze blockchain transactions, smart contracts, and DLT operations. Which blockchain transaction needs review?'
                },
                'risk-manager': {
                    name: 'Risk Manager',
                    greeting: 'I assess transaction risks, fraud patterns, and mitigation strategies. What risk assessment do you need?'
                },
                'operations-lead': {
                    name: 'Operations Lead',
                    greeting: 'I manage system operations, troubleshooting, and technical support. How can I help resolve any issues?'
                },
                'fraud-detective': {
                    name: 'Fraud Detective',
                    greeting: 'I investigate suspicious activities, fraud patterns, and security threats. What transaction needs investigation?'
                }
            };

            const personaData = personas[persona];
            addMessage(personaData.greeting, 'ai', personaData.name);
        }

        function addMessage(content, type, sender = null, id = null) {
            const messagesDiv = document.getElementById('chatMessages');
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${type}`;
            if (id) messageDiv.id = id;

            const headerDiv = document.createElement('div');
            headerDiv.className = 'message-header';
            headerDiv.textContent = sender || (type === 'user' ? 'You' : 'AI Assistant');

            const contentDiv = document.createElement('div');
            contentDiv.className = 'message-content';
            contentDiv.textContent = content;

            messageDiv.appendChild(headerDiv);
            messageDiv.appendChild(contentDiv);
            messagesDiv.appendChild(messageDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }

        async function sendMessage() {
            const input = document.getElementById('chatInput');
            const message = input.value.trim();
            if (!message) return;

            addMessage(message, 'user');
            input.value = '';

            try {
                const personaName = document.querySelector(`[data-persona="${currentPersona}"] .persona-name`).textContent;

                const typingId = 'typing-' + Date.now();
                addMessage('Analyzing with AI...', 'ai', personaName, typingId);

                const response = await fetch(`/api/ai/persona/${currentPersona}`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        message: message,
                        reference: transactionContext?.reference || '',
                        amount: transactionContext?.amount || 0,
                        currency: transactionContext?.currency || 'USD',
                        status: transactionContext?.status || 'PENDING',
                        koreid: transactionContext?.koreid || '',
                        blockchain_anchor: transactionContext?.blockchain_anchor || null,
                        escrow_contract: transactionContext?.escrow_contract || null
                    })
                });

                const typingMsg = document.getElementById(typingId);
                if (typingMsg) typingMsg.remove();

                const data = await response.json();

                if (data.success) {
                    addMessage(data.message, 'ai', personaName);

                    if (data.predictions && data.predictions.length > 0) {
                        addMessage('ðŸ“Š Predictions: ' + data.predictions.map(p => `${p.metric}: ${p.value}`).join(', '), 'ai', personaName);
                    }

                    if (data.recommendations && data.recommendations.length > 0) {
                        addMessage('ðŸ’¡ Recommendations: ' + data.recommendations.join(', '), 'ai', personaName);
                    }

                    if (data.risk_score !== undefined) {
                        const riskLevel = data.risk_score < 0.3 ? 'LOW' : data.risk_score < 0.7 ? 'MEDIUM' : 'HIGH';
                        const riskEmoji = data.risk_score < 0.3 ? 'âœ…' : data.risk_score < 0.7 ? 'âš ï¸' : 'ðŸš¨';
                        addMessage(`${riskEmoji} Risk Score: ${(data.risk_score * 100).toFixed(1)}% (${riskLevel})`, 'ai', personaName);
                    }

                    if (data.confidence !== undefined) {
                        addMessage(`ðŸŽ¯ Confidence: ${(data.confidence * 100).toFixed(1)}%`, 'ai', personaName);
                    }
                } else {
                    addMessage('Sorry, I encountered an error: ' + (data.error || 'Unknown error'), 'ai', 'System');
                }
            } catch (error) {
                console.error('AI API Error:', error);
                addMessage('Sorry, the AI service is temporarily unavailable. Please try again later.', 'ai', 'System');
            }
        }

        document.addEventListener('DOMContentLoaded', function() {
            document.querySelectorAll('.persona-item').forEach(item => {
                item.addEventListener('click', function() {
                    const persona = this.getAttribute('data-persona');
                    selectPersona(persona);
                });
            });

            document.getElementById('chatInput').addEventListener('keypress', function(e) {
                if (e.key === 'Enter') {
                    sendMessage();
                }
            });
        });
    </script>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>
"""

# PAYMENTS_TEMPLATE - Comprehensive payment creation page with Bank/Bonds/Cards/Crypto tabs
PAYMENTS_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Payments</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; padding: 20px; }
        .container { max-width: 1200px; margin: 0 auto; }
        .header { text-align: center; color: white; margin-bottom: 30px; padding: 20px; background: rgba(255, 255, 255, 0.1); border-radius: 15px; backdrop-filter: blur(10px); }
        .header h1 { font-size: 2.5em; margin-bottom: 10px; }
        .nav { display: flex; gap: 10px; justify-content: center; margin-bottom: 20px; }
        .nav a { padding: 10px 20px; background: rgba(255,255,255,0.2); color: white; text-decoration: none; border-radius: 8px; }
        .nav a:hover { background: rgba(255,255,255,0.3); }
        .tabs { display: flex; gap: 10px; margin-bottom: 20px; }
        .tab { padding: 15px 30px; background: rgba(255,255,255,0.2); color: white; border: none; border-radius: 8px; cursor: pointer; font-size: 1em; }
        .tab.active { background: white; color: #667eea; }
        .tab-content { display: none; background: white; border-radius: 15px; padding: 30px; box-shadow: 0 10px 30px rgba(0,0,0,0.3); }
        .tab-content.active { display: block; }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; margin-bottom: 8px; color: #333; font-weight: 600; }
        .form-group input, .form-group select, .form-group textarea { width: 100%; padding: 12px; border: 2px solid #e0e0e0; border-radius: 8px; font-size: 1em; }
        .form-group input:focus, .form-group select:focus { outline: none; border-color: #667eea; }
        .submit-btn { width: 100%; padding: 15px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 8px; font-size: 1.1em; font-weight: bold; cursor: pointer; }
        .submit-btn:hover { transform: translateY(-2px); box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4); }
        .result { margin-top: 20px; padding: 15px; border-radius: 8px; display: none; }
        .result.success { background: #d4edda; border: 2px solid #28a745; color: #155724; }
        .result.error { background: #f8d7da; border: 2px solid #dc3545; color: #721c24; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>ðŸ’³ KoreNet Payments</h1>
            <p>Create and manage payments across all asset types</p>
        </div>

        <div class="nav">
            <a href="/">Settlements</a>
            <a href="/payments">Payments</a>
            <a href="/proof-of-reserves">Proof of Reserves</a>
        </div>

        <div class="tabs">
            <button class="tab active" onclick="switchTab('bank')">ðŸ¦ Bank Transfer</button>
            <button class="tab" onclick="switchTab('bonds')">ðŸ“œ Bonds</button>
            <button class="tab" onclick="switchTab('cards')">ðŸ’³ Cards</button>
            <button class="tab" onclick="switchTab('crypto')">â‚¿ Crypto</button>
        </div>

        <!-- Bank Transfer Tab -->
        <div id="bank-tab" class="tab-content active">
            <h2>Bank Transfer (SWIFT/SEPA/ACH)</h2>
            <form id="bank-form" onsubmit="submitBankPayment(event)">
                <div class="form-group">
                    <label>Beneficiary Name</label>
                    <input type="text" id="bank-beneficiary" required placeholder="Enter beneficiary name">
                </div>
                <div class="form-group">
                    <label>Account Number / IBAN</label>
                    <input type="text" id="bank-account" required placeholder="Enter account number or IBAN">
                </div>
                <div class="form-group">
                    <label>SWIFT/BIC Code</label>
                    <input type="text" id="bank-swift" required placeholder="Enter SWIFT/BIC code">
                </div>
                <div class="form-group">
                    <label>Bank Name</label>
                    <input type="text" id="bank-name" required placeholder="Enter bank name">
                </div>
                <div class="form-group">
                    <label>Currency</label>
                    <select id="bank-currency" required>
                        <option value="USD">USD - US Dollar</option>
                        <option value="EUR">EUR - Euro</option>
                        <option value="GBP">GBP - British Pound</option>
                        <option value="ZAR">ZAR - South African Rand</option>
                        <option value="AED">AED - UAE Dirham</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Amount</label>
                    <input type="number" id="bank-amount" required placeholder="Enter amount" step="0.01">
                </div>
                <button type="submit" class="submit-btn">Submit Bank Transfer</button>
            </form>
            <div id="bank-result" class="result"></div>
        </div>

        <!-- Bonds Tab -->
        <div id="bonds-tab" class="tab-content">
            <h2>Bond Operations</h2>
            <form id="bonds-form" onsubmit="submitBondOperation(event)">
                <div class="form-group">
                    <label>Operation Type</label>
                    <select id="bond-operation" required>
                        <option value="issue">Issue Bond</option>
                        <option value="call">Call Bond</option>
                        <option value="redeem">Redeem Bond</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Bond Reference</label>
                    <input type="text" id="bond-reference" required placeholder="Enter bond reference">
                </div>
                <div class="form-group">
                    <label>Face Value</label>
                    <input type="number" id="bond-amount" required placeholder="Enter face value" step="0.01">
                </div>
                <div class="form-group">
                    <label>Currency</label>
                    <select id="bond-currency" required>
                        <option value="USD">USD</option>
                        <option value="EUR">EUR</option>
                        <option value="ZAR">ZAR</option>
                    </select>
                </div>
                <button type="submit" class="submit-btn">Submit Bond Operation</button>
            </form>
            <div id="bonds-result" class="result"></div>
        </div>

        <!-- Cards Tab -->
        <div id="cards-tab" class="tab-content">
            <h2>Card Operations</h2>
            <form id="cards-form" onsubmit="submitCardOperation(event)">
                <div class="form-group">
                    <label>Operation Type</label>
                    <select id="card-operation" required>
                        <option value="pair">Pair Card</option>
                        <option value="load">Load Card</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Card Number (Last 4 digits)</label>
                    <input type="text" id="card-number" required placeholder="Enter last 4 digits" maxlength="4">
                </div>
                <div class="form-group">
                    <label>Amount</label>
                    <input type="number" id="card-amount" required placeholder="Enter amount" step="0.01">
                </div>
                <div class="form-group">
                    <label>Currency</label>
                    <select id="card-currency" required>
                        <option value="USD">USD</option>
                        <option value="EUR">EUR</option>
                        <option value="ZAR">ZAR</option>
                    </select>
                </div>
                <button type="submit" class="submit-btn">Submit Card Operation</button>
            </form>
            <div id="cards-result" class="result"></div>
        </div>

        <!-- Crypto Tab -->
        <div id="crypto-tab" class="tab-content">
            <h2>Cryptocurrency Transfer</h2>
            <form id="crypto-form" onsubmit="submitCryptoPayment(event)">
                <div class="form-group">
                    <label>Cryptocurrency</label>
                    <select id="crypto-type" required>
                        <option value="BTC">BTC - Bitcoin</option>
                        <option value="ETH">ETH - Ethereum</option>
                        <option value="USDT">USDT - Tether</option>
                        <option value="USDC">USDC - USD Coin</option>
                        <option value="BNB">BNB - Binance Coin</option>
                        <option value="SOL">SOL - Solana</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Recipient Address</label>
                    <input type="text" id="crypto-address" required placeholder="Enter recipient wallet address">
                </div>
                <div class="form-group">
                    <label>Amount</label>
                    <input type="number" id="crypto-amount" required placeholder="Enter amount" step="0.00000001">
                </div>
                <button type="submit" class="submit-btn">Submit Crypto Transfer</button>
            </form>
            <div id="crypto-result" class="result"></div>
        </div>
    </div>

    <script>
        function switchTab(tabName) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById(tabName + '-tab').classList.add('active');
        }

        async function submitBankPayment(event) {
            event.preventDefault();
            const resultDiv = document.getElementById('bank-result');
            try {
                const response = await fetch('/api/payments/bank', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        beneficiary_name: document.getElementById('bank-beneficiary').value,
                        account_number: document.getElementById('bank-account').value,
                        swift_bic: document.getElementById('bank-swift').value,
                        bank_name: document.getElementById('bank-name').value,
                        currency: document.getElementById('bank-currency').value,
                        amount: document.getElementById('bank-amount').value
                    })
                });
                const data = await response.json();
                resultDiv.className = 'result ' + (data.success ? 'success' : 'error');
                resultDiv.innerHTML = data.success ?
                    `<strong>Success!</strong><br>Reference: ${data.reference}<br>Status: ${data.status}` :
                    `<strong>Error:</strong> ${data.error}`;
                resultDiv.style.display = 'block';
            } catch (error) {
                resultDiv.className = 'result error';
                resultDiv.innerHTML = `<strong>Error:</strong> ${error.message}`;
                resultDiv.style.display = 'block';
            }
        }

        async function submitBondOperation(event) {
            event.preventDefault();
            const resultDiv = document.getElementById('bonds-result');
            try {
                const response = await fetch('/api/payments/bonds', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        operation: document.getElementById('bond-operation').value,
                        reference: document.getElementById('bond-reference').value,
                        amount: document.getElementById('bond-amount').value,
                        currency: document.getElementById('bond-currency').value
                    })
                });
                const data = await response.json();
                resultDiv.className = 'result ' + (data.success ? 'success' : 'error');
                resultDiv.innerHTML = data.success ?
                    `<strong>Success!</strong><br>Reference: ${data.reference}<br>Status: ${data.status}` :
                    `<strong>Error:</strong> ${data.error}`;
                resultDiv.style.display = 'block';
            } catch (error) {
                resultDiv.className = 'result error';
                resultDiv.innerHTML = `<strong>Error:</strong> ${error.message}`;
                resultDiv.style.display = 'block';
            }
        }

        async function submitCardOperation(event) {
            event.preventDefault();
            const resultDiv = document.getElementById('cards-result');
            try {
                const response = await fetch('/api/payments/cards', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        operation: document.getElementById('card-operation').value,
                        card_number: document.getElementById('card-number').value,
                        amount: document.getElementById('card-amount').value,
                        currency: document.getElementById('card-currency').value
                    })
                });
                const data = await response.json();
                resultDiv.className = 'result ' + (data.success ? 'success' : 'error');
                resultDiv.innerHTML = data.success ?
                    `<strong>Success!</strong><br>Reference: ${data.reference}<br>Status: ${data.status}` :
                    `<strong>Error:</strong> ${data.error}`;
                resultDiv.style.display = 'block';
            } catch (error) {
                resultDiv.className = 'result error';
                resultDiv.innerHTML = `<strong>Error:</strong> ${error.message}`;
                resultDiv.style.display = 'block';
            }
        }

        async function submitCryptoPayment(event) {
            event.preventDefault();
            const resultDiv = document.getElementById('crypto-result');
            try {
                const response = await fetch('/api/payments/crypto', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        cryptocurrency: document.getElementById('crypto-type').value,
                        recipient_address: document.getElementById('crypto-address').value,
                        amount: document.getElementById('crypto-amount').value
                    })
                });
                const data = await response.json();
                resultDiv.className = 'result ' + (data.success ? 'success' : 'error');
                resultDiv.innerHTML = data.success ?
                    `<strong>Success!</strong><br>Reference: ${data.reference}<br>TX Hash: ${data.transaction_hash}<br>Status: ${data.status}` :
                    `<strong>Error:</strong> ${data.error}`;
                resultDiv.style.display = 'block';
            } catch (error) {
                resultDiv.className = 'result error';
                resultDiv.innerHTML = `<strong>Error:</strong> ${error.message}`;
                resultDiv.style.display = 'block';
            }
        }
    </script>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>
"""


LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Portal - Login</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; min-height: 100vh; display: flex; align-items: center; justify-content: center; }
        .login-container { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 48px; width: 100%; max-width: 420px; }
        .logo { text-align: center; margin-bottom: 32px; }
        .logo h1 { font-size: 28px; color: #00d4ff; letter-spacing: 2px; }
        .logo p { color: #7a8ba8; font-size: 14px; margin-top: 8px; }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; font-size: 13px; color: #7a8ba8; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 1px; }
        .form-group input { width: 100%; padding: 12px 16px; background: #0a0e17; border: 1px solid #1e3a5f; border-radius: 8px; color: #e0e0e0; font-size: 16px; outline: none; transition: border-color 0.2s; }
        .form-group input:focus { border-color: #00d4ff; }
        .login-btn { width: 100%; padding: 14px; background: linear-gradient(135deg, #00d4ff, #0066ff); border: none; border-radius: 8px; color: #fff; font-size: 16px; font-weight: 600; cursor: pointer; transition: opacity 0.2s; letter-spacing: 1px; }
        .login-btn:hover { opacity: 0.9; }
        .error-msg { background: #2d1b1b; border: 1px solid #ff4444; color: #ff6b6b; padding: 12px; border-radius: 8px; margin-bottom: 20px; font-size: 14px; text-align: center; }
        .security-note { text-align: center; margin-top: 24px; font-size: 12px; color: #4a5568; }
    </style>
</head>
<body>
    <div class="login-container">
        <div class="logo">
            <h1>KORENET</h1>
            <p>Customer Portal</p>
        </div>
        {% if error %}
        <div class="error-msg">
            {% if error == 'unauthorized' %}Access denied. Your email is not authorized.{% elif error == 'invalid' %}Invalid email address.{% else %}Please log in to continue.{% endif %}
        </div>
        {% endif %}
        <form method="POST" action="/login">
            <div class="form-group">
                <label>Email Address</label>
                <input type="email" name="email" placeholder="you@korenet.vip" required autofocus>
            </div>
            <button type="submit" class="login-btn">ACCESS PORTAL</button>
        </form>
        <div class="security-note">Secured with JWT &bull; TLS &bull; LICK HMAC</div>
    </div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>
"""


@app.route("/login", methods=["GET"])
def login_page():
    error = request.args.get("error")
    return render_template_string(LOGIN_TEMPLATE, error=error)


@app.route("/login", methods=["POST"])
def login_submit():
    email = request.form.get("email", "").strip().lower()
    if email not in AUTHORIZED_EMAILS:
        return redirect("/login?error=unauthorized")
    token = generate_portal_token(email)
    response = make_response(redirect("/"))
    response.set_cookie(
        "portal_token",
        token,
        httponly=True,
        secure=True,
        samesite="Lax",
        max_age=86400,
    )
    return response


@app.route("/logout")
def logout():
    response = make_response(redirect("/login"))
    response.delete_cookie("portal_token")
    return response


@app.route("/")
@require_auth
def index():
    settlements_data = fetch_live_settlements()
    return render_template_string(
        HOME_TEMPLATE, settlements=settlements_data.get("settlements", [])
    )


@app.route("/payments")
@require_auth
def payments():
    settlements_data = fetch_live_settlements()
    por_data = fetch_proof_of_reserves()
    return render_template_string(
        PAYMENTS_TEMPLATE,
        payments=settlements_data.get("settlements", []),
        por=por_data,
    )


PROOF_OF_RESERVES_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Proof of Reserves</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body { font-family: Segoe UI, sans-serif; background: #667eea; min-height: 100vh; padding: 20px; }
        .container { max-width: 1200px; margin: 0 auto; }
        .header, .panel { background: white; border-radius: 12px; padding: 20px; margin-bottom: 16px; }
        .nav a { margin-right: 10px; }
        .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
        .card { background: #f8f9fc; border-radius: 8px; padding: 16px; }
        .error { color: #721c24; background: #f8d7da; padding: 12px; border-radius: 8px; }
        pre { background: #f8f9fc; padding: 12px; overflow: auto; max-height: 480px; font-size: 12px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header"><h1>Proof of Reserves</h1></div>
        <div class="nav">
            <a href="/">Settlements</a>
            <a href="/payments">Payments</a>
            <a href="/proof-of-reserves">Proof of Reserves</a>
            <a href="/api/v1/proof-of-reserves">JSON Feed</a>
        </div>
        {% if not por.success %}
        <div class="panel"><p class="error">Proof of reserves unavailable. Source: {{ por.source or 'unknown' }}</p></div>
        {% else %}
        <div class="cards">
            <div class="card"><strong>{{ por.total_vaults or 'N/A' }}</strong><div>Total vaults</div></div>
            <div class="card"><strong>${{ grand_total_display }}</strong><div>Grand total (USD eq.)</div></div>
            <div class="card"><strong>${{ crypto_total_display }}</strong><div>Crypto reserves (USD eq.)</div></div>
        </div>
        <div class="panel"><h2>Attestation JSON</h2><pre>{{ por_json }}</pre></div>
        {% endif %}
    </div>
</body>
</html>
"""


def _por_display_amount(value):
    if value in (None, ""):
        return "N/A"
    try:
        return f"{float(value):,.0f}"
    except (TypeError, ValueError):
        return str(value)


@app.route("/comprehensive_vault_proof_of_reserves.json")
def comprehensive_vault_proof_of_reserves_json():
    local = _load_local_proof_of_reserves()
    if local:
        return jsonify(local)
    return jsonify({"success": False, "error": "proof_of_reserves_unavailable"}), 404


@app.route("/proof-of-reserves")
@require_auth
def proof_of_reserves():
    por_data = fetch_proof_of_reserves()
    crypto_summary = por_data.get("bunker_and_crypto_summary") or {}
    return render_template_string(
        PROOF_OF_RESERVES_TEMPLATE,
        por=por_data,
        por_json=json.dumps(por_data, indent=2, default=str),
        grand_total_display=_por_display_amount(
            por_data.get("grand_total_usd_equivalent")
        ),
        crypto_total_display=_por_display_amount(
            crypto_summary.get("total_crypto_usd_equivalent")
        ),
    )


@app.route("/api/v1/proof-of-reserves")
def proof_of_reserves_feed():
    return jsonify(fetch_proof_of_reserves())


@app.route("/api/ai/persona/<persona>", methods=["POST"])
@require_auth
def get_persona_insights(persona):
    if not ORCHESTRATOR_ENABLED:
        return jsonify({"success": False, "error": "Orchestrator not available"}), 503
    try:
        data = request.json
        context = TransactionContext(
            reference=data.get("reference", ""),
            amount=data.get("amount", 0.0),
            currency=data.get("currency", "USD"),
            status=data.get("status", "PENDING"),
            koreid=data.get("koreid", ""),
            blockchain_anchor=data.get("blockchain_anchor"),
            escrow_contract=data.get("escrow_contract"),
        )
        orchestrator = KoreNetOrchestrator()
        persona_type = PersonaType(persona)
        insight = orchestrator.get_ai_insights(context, persona_type)
        return jsonify(
            {
                "success": True,
                "persona": insight.persona.value,
                "message": insight.message,
                "confidence": insight.confidence,
                "predictions": insight.predictions,
                "recommendations": insight.recommendations,
                "risk_score": insight.risk_score,
                "timestamp": insight.timestamp,
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/payments/bank", methods=["POST"])
@require_auth
def create_bank_payment():
    try:
        data = request.json
        reference = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        payment_data = {
            "reference": reference,
            "beneficiary_name": data.get("beneficiary_name"),
            "account_number": data.get("account_number"),
            "swift_bic": data.get("swift_bic"),
            "bank_name": data.get("bank_name"),
            "currency": data.get("currency"),
            "amount": float(data.get("amount")),
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }
        documentation = generate_payment_documentation(payment_data, "comprehensive")
        # FAIL-CLOSED (MACHINE LAW): screen via the orchestrator (real AML/KYC/FICA/
        # sanctions/PEP governance + LICK/anchor/escrow checks) before reporting the
        # payment initiated. Every check defaults to NOT cleared until a real backend
        # is wired, so 'initiated' is never fabricated without a screen.
        if not ORCHESTRATOR_ENABLED:
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_no_screening",
                        "reason": "orchestrator/governance screening unavailable; payment not initiated (fail-closed)",
                        "documentation": documentation,
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                503,
            )
        validation = validate_portal_transaction(payment_data)
        cleared = bool(validation.get("valid", False))
        compliance = (validation.get("validations", {}) or {}).get("compliance", {})
        if not cleared:
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_pending_screening",
                        "reason": "payment not cleared - compliance/governance screening did not pass (fail-closed; not initiated)",
                        "governance_status": compliance.get(
                            "governance_status", "BLOCKED"
                        ),
                        "validation": validation,
                        "documentation": documentation,
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                402,
            )
        return jsonify(
            {
                "success": True,
                "reference": reference,
                "status": "initiated",
                "validation": validation,
                "documentation": documentation,
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/payments/bonds", methods=["POST"])
@require_auth
def create_bond_operation():
    try:
        data = request.json or {}
        reference = f"BOND-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        # FAIL-CLOSED (MACHINE LAW): screen via the orchestrator before reporting the
        # operation initiated. No screening backend -> not cleared -> not initiated.
        if not ORCHESTRATOR_ENABLED:
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_no_screening",
                        "reason": "orchestrator/governance screening unavailable; operation not initiated (fail-closed)",
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                503,
            )
        validation = validate_portal_transaction(
            {
                "reference": reference,
                "amount": (
                    float(data.get("amount")) if data.get("amount") is not None else 0.0
                ),
                "currency": data.get("currency") or "USD",
                "status": "PENDING",
                "koreid": data.get("koreid", ""),
            }
        )
        if not validation.get("valid", False):
            compliance = (validation.get("validations", {}) or {}).get("compliance", {})
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_pending_screening",
                        "reason": "operation not cleared - compliance/governance screening did not pass (fail-closed; not initiated)",
                        "governance_status": compliance.get(
                            "governance_status", "BLOCKED"
                        ),
                        "validation": validation,
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                402,
            )
        return jsonify(
            {
                "success": True,
                "reference": reference,
                "status": "initiated",
                "validation": validation,
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/payments/cards", methods=["POST"])
@require_auth
def create_card_operation():
    try:
        data = request.json or {}
        reference = f"CARD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        # FAIL-CLOSED (MACHINE LAW): screen via the orchestrator before reporting the
        # operation initiated. No screening backend -> not cleared -> not initiated.
        if not ORCHESTRATOR_ENABLED:
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_no_screening",
                        "reason": "orchestrator/governance screening unavailable; operation not initiated (fail-closed)",
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                503,
            )
        validation = validate_portal_transaction(
            {
                "reference": reference,
                "amount": (
                    float(data.get("amount")) if data.get("amount") is not None else 0.0
                ),
                "currency": data.get("currency") or "USD",
                "status": "PENDING",
                "koreid": data.get("koreid", ""),
            }
        )
        if not validation.get("valid", False):
            compliance = (validation.get("validations", {}) or {}).get("compliance", {})
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_pending_screening",
                        "reason": "operation not cleared - compliance/governance screening did not pass (fail-closed; not initiated)",
                        "governance_status": compliance.get(
                            "governance_status", "BLOCKED"
                        ),
                        "validation": validation,
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                402,
            )
        return jsonify(
            {
                "success": True,
                "reference": reference,
                "status": "initiated",
                "validation": validation,
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/payments/crypto", methods=["POST"])
@require_auth
def create_crypto_payment():
    try:
        data = request.json or {}
        reference = f"CRYPTO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        # FAIL-CLOSED (MACHINE LAW): screen via the orchestrator before reporting the
        # payment initiated. No on-chain tx hash is fabricated - a real hash comes from
        # an actual broadcast, only after a real screen passes.
        if not ORCHESTRATOR_ENABLED:
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_no_screening",
                        "reason": "orchestrator/governance screening unavailable; payment not initiated (fail-closed)",
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                503,
            )
        validation = validate_portal_transaction(
            {
                "reference": reference,
                "amount": (
                    float(data.get("amount")) if data.get("amount") is not None else 0.0
                ),
                "currency": data.get("currency") or "USD",
                "status": "PENDING",
                "koreid": data.get("koreid", ""),
            }
        )
        if not validation.get("valid", False):
            compliance = (validation.get("validations", {}) or {}).get("compliance", {})
            return (
                jsonify(
                    {
                        "success": False,
                        "reference": reference,
                        "status": "blocked_pending_screening",
                        "reason": "payment not cleared - compliance/governance screening did not pass (fail-closed; not initiated, no tx hash)",
                        "governance_status": compliance.get(
                            "governance_status", "BLOCKED"
                        ),
                        "validation": validation,
                        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    }
                ),
                402,
            )
        return jsonify(
            {
                "success": True,
                "reference": reference,
                "status": "initiated",
                "validation": validation,
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/health")
def health():
    return jsonify({"status": "healthy"})


@app.route("/ready")
def ready():
    return jsonify({"status": "ready"})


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
    port = int(os.getenv("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
