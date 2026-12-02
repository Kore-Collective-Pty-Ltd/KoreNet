from __future__ import annotations

import logging
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Any

import jwt
import requests
from flask import Flask, jsonify, render_template_string, request
from flask_cors import CORS

SHARED_PATH = Path(__file__).resolve().parent.parent / "shared"
if str(SHARED_PATH) not in sys.path:
    sys.path.insert(0, str(SHARED_PATH))
import truth_panel  # noqa: E402

from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402
from korenet_auth import register_auth  # noqa: E402

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)

app = Flask(__name__)
CORS(app)

LEDGER_API_URL = os.getenv(
    "FABRIC_LEDGER_API_URL", "http://fabric-data:8081/api/v1/ledger"
).rstrip("/")
JWT_ISSUER = os.getenv("KORENET_JWT_ISSUER", "korenet.cloud")
JWT_AUDIENCE = os.getenv("KORENET_JWT_AUDIENCE", "api.korenet.cloud").split(",")[0]
REQUEST_TIMEOUT_SECONDS = float(os.getenv("LEDGER_BOARD_TIMEOUT_SECONDS", "5"))

BOARD_FIELDS = {
    "status": str,
    "executionMode": str,
    "entryCount": int,
    "accountCount": int,
    "transactionCount": int,
    "auditEntryCount": int,
    "reconciliationCount": int,
    "completedReconciliationCount": int,
    "unmatchedEntryCount": int,
    "blockchainAnchoringStatus": str,
    "verifiedExternalAnchorCount": int,
    "movementExecuted": bool,
    "generatedAtUtc": str,
}


class BoardUnavailable(RuntimeError):
    pass


def _service_token() -> str:
    secret = os.getenv("KORENET_JWT_SECRET", "").strip()
    if not secret:
        raise BoardUnavailable("KORENET_JWT_SECRET is not configured")
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "sub": "ledger-dashboard",
            "jti": str(uuid.uuid4()),
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(minutes=5),
            "service": "ledger-dashboard",
            "role": "service-account",
            "ledger_scope": "shadow.write",
        },
        secret,
        algorithm="HS256",
    )


def _validate_board(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise BoardUnavailable("Fabric ledger board returned a non-object response")
    for field, expected_type in BOARD_FIELDS.items():
        value = payload.get(field)
        if expected_type is int and isinstance(value, bool):
            raise BoardUnavailable(f"Fabric ledger board field {field} is invalid")
        if not isinstance(value, expected_type):
            raise BoardUnavailable(
                f"Fabric ledger board field {field} is missing or invalid"
            )
    if payload["executionMode"].upper() != "SHADOW":
        raise BoardUnavailable("Fabric ledger board is not in SHADOW mode")
    if payload["movementExecuted"]:
        raise BoardUnavailable("Fabric ledger board reported forbidden value movement")
    return payload


def _load_board(correlation_id: str) -> dict[str, Any]:
    try:
        response = requests.get(
            f"{LEDGER_API_URL}/board",
            headers={
                "Authorization": f"Bearer {_service_token()}",
                "X-Correlation-ID": correlation_id,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return _validate_board(response.json())
    except BoardUnavailable:
        raise
    except (requests.RequestException, ValueError) as exc:
        raise BoardUnavailable(f"Fabric ledger board is unavailable: {exc}") from exc


def _timestamp(value: Any) -> str:
    if not value:
        return "No persisted evidence"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except ValueError:
        return "Invalid persisted timestamp"


def _metric(label: str, value: Any, note: str) -> str:
    return (
        '<section class="metric">'
        f'<span class="metric-label">{escape(label)}</span>'
        f"<strong>{escape(str(value))}</strong>"
        f"<small>{escape(note)}</small>"
        "</section>"
    )


def _board_content(board: dict[str, Any], section: str) -> str:
    status_class = "attention" if board["status"] == "ATTENTION" else "ready"
    metrics = "".join(
        [
            _metric("Entries", board["entryCount"], "Persisted shadow records"),
            _metric("Accounts", board["accountCount"], "Distinct shadow account IDs"),
            _metric(
                "Transactions", board["transactionCount"], "Observed transaction logs"
            ),
            _metric("Audit Evidence", board["auditEntryCount"], "Immutable audit rows"),
            _metric(
                "Reconciliations",
                f'{board["completedReconciliationCount"]}/{board["reconciliationCount"]}',
                "Completed / total",
            ),
            _metric("Unmatched", board["unmatchedEntryCount"], "Persisted variance"),
        ]
    )
    evidence_rows = "".join(
        f"<tr><th>{escape(label)}</th><td>{escape(_timestamp(board.get(field)))}</td></tr>"
        for label, field in [
            ("Latest entry", "latestEntryAt"),
            ("Latest transaction", "latestTransactionAt"),
            ("Latest audit", "latestAuditAt"),
            ("Latest reconciliation", "latestReconciliationAt"),
            ("Snapshot generated", "generatedAtUtc"),
        ]
    )
    return f"""
    <header class="page-heading">
      <div><span class="eyebrow">{escape(section)}</span><h1>Shadow Ledger Control Board</h1></div>
      <span class="status {status_class}">{escape(board['status'])}</span>
    </header>
    <div class="mode-strip"><strong>SHADOW MODE</strong><span>Read-only observability. No payment, settlement, posting, or value movement.</span></div>
    <div class="metrics">{metrics}</div>
    <div class="panels">
      <section class="panel"><h2>Evidence Freshness</h2><table>{evidence_rows}</table></section>
      <section class="panel"><h2>External Finality</h2>
        <dl><dt>Blockchain adapter</dt><dd>{escape(board['blockchainAnchoringStatus'])}</dd>
        <dt>Verified external anchors</dt><dd>{board['verifiedExternalAnchorCount']}</dd>
        <dt>Movement executed</dt><dd>FALSE</dd></dl>
        <p class="warning">Submission, reconciliation, and internal hashes are not bank credit confirmation or blockchain finality.</p>
      </section>
    </div>"""


SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ title }} | KoreNet Ledger</title>
<style>
:root{--ink:#151719;--muted:#62686d;--paper:#f5f3ee;--panel:#fff;--line:#d8d4ca;--red:#a33125;--green:#176b4d;--gold:#a66c13;--nav:#20292b}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:"IBM Plex Sans","Segoe UI",sans-serif;letter-spacing:0}
.top{height:64px;background:var(--nav);color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 28px;border-bottom:4px solid #d2a347}.brand{font-family:Georgia,serif;font-size:20px}.brand b{color:#e4bd68}.top small{color:#b8c1c1}
.layout{display:grid;grid-template-columns:230px 1fr;min-height:calc(100vh - 64px)}nav{background:#e8e5dd;border-right:1px solid var(--line);padding:24px 14px}nav a{display:block;color:#354042;text-decoration:none;padding:9px 12px;margin:2px 0;border-left:3px solid transparent;font-size:13px}nav a:hover,nav a.active{background:#fff;border-color:var(--gold)}nav h3{font-size:10px;text-transform:uppercase;color:var(--muted);margin:20px 12px 7px}main{padding:32px;max-width:1450px;width:100%;margin:auto}.page-heading{display:flex;align-items:end;justify-content:space-between;margin-bottom:18px}.eyebrow{font-size:11px;text-transform:uppercase;color:var(--gold);font-weight:700}.page-heading h1{font-family:Georgia,serif;font-size:34px;margin:5px 0 0}.status{padding:7px 12px;font-size:11px;font-weight:800;border:1px solid}.status.ready{color:var(--green);background:#e4f0ea}.status.attention{color:var(--red);background:#f4e7e5}.mode-strip{display:flex;gap:18px;align-items:center;padding:12px 16px;background:#242d2f;color:#dce3e2;margin-bottom:18px;font-size:13px}.mode-strip strong{color:#f0c86e}.metrics{display:grid;grid-template-columns:repeat(6,minmax(135px,1fr));gap:10px}.metric{background:var(--panel);border:1px solid var(--line);padding:16px;min-height:114px}.metric-label{display:block;color:var(--muted);font-size:10px;text-transform:uppercase}.metric strong{display:block;font-family:Georgia,serif;font-size:27px;margin:10px 0 5px}.metric small{color:var(--muted)}.panels{display:grid;grid-template-columns:1.4fr 1fr;gap:16px;margin-top:16px}.panel{background:var(--panel);border:1px solid var(--line);padding:20px}.panel h2{font-family:Georgia,serif;font-size:18px;margin:0 0 14px}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;border-bottom:1px solid #ece8df;font-size:12px}th{color:var(--muted);font-weight:500}dl{display:grid;grid-template-columns:1fr auto;gap:10px;font-size:13px}dt{color:var(--muted)}dd{margin:0;font-weight:700}.warning{border-left:3px solid var(--red);padding:9px 12px;background:#f7efed;font-size:12px;color:#6f2922}.error{background:#fff;border:1px solid #d8aaa5;padding:24px}.error h1{color:var(--red);font-family:Georgia,serif}.error code{font-size:12px}
@media(max-width:1000px){.layout{grid-template-columns:1fr}nav{display:none}.metrics{grid-template-columns:repeat(2,1fr)}.panels{grid-template-columns:1fr}main{padding:20px}}
</style></head><body><header class="top"><div class="brand"><b>KORENET</b> Ledger</div><small>Authenticated operational evidence</small></header>
<div class="layout"><nav><h3>Ledger</h3>{{ nav|safe }}<h3>Control Planes</h3><a href="https://controlcenter.korenet.cloud">Control Center</a><a href="https://command-dashboard.korenet.cloud">Command</a><a href="https://superadmin.korenet.cloud">SuperAdmin</a></nav><main>{{ content|safe }}</main></div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script></body></html>"""

SECTIONS = [
    ("Overview", "/"),
    ("Entries", "/entries"),
    ("Accounts", "/accounts"),
    ("Transactions", "/transactions"),
    ("Reconciliation", "/reconciliation"),
    ("Audit", "/audit"),
]


def _render_board(section: str, active_path: str):
    correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    try:
        content = _board_content(_load_board(correlation_id), section)
        status_code = 200
    except BoardUnavailable as exc:
        app.logger.error(
            "ledger board unavailable correlationId=%s error=%s", correlation_id, exc
        )
        content = (
            '<section class="error"><h1>Ledger evidence unavailable</h1>'
            "<p>The board fails closed when its persisted read model cannot be verified.</p>"
            f"<code>correlationId={escape(correlation_id)}</code></section>"
        )
        status_code = 503
    nav = "".join(
        f'<a href="{path}" class="{"active" if path == active_path else ""}">{escape(label)}</a>'
        for label, path in SECTIONS
    )
    return (
        render_template_string(SHELL, title=section, nav=nav, content=content),
        status_code,
        {"X-Correlation-ID": correlation_id},
    )


@app.route("/")
def overview_page():
    return _render_board("Overview", "/")


for section_name, section_path in SECTIONS[1:]:
    app.add_url_rule(
        section_path,
        endpoint=f"section_{section_name.lower()}",
        view_func=lambda name=section_name, path=section_path: _render_board(
            name, path
        ),
    )


@app.route("/api/board")
def board_api():
    correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    try:
        return (
            jsonify(_load_board(correlation_id)),
            200,
            {"X-Correlation-ID": correlation_id},
        )
    except BoardUnavailable as exc:
        app.logger.error(
            "ledger board API unavailable correlationId=%s error=%s",
            correlation_id,
            exc,
        )
        return (
            jsonify(
                {
                    "status": "UNAVAILABLE",
                    "executionMode": "SHADOW",
                    "correlationId": correlation_id,
                }
            ),
            503,
            {"X-Correlation-ID": correlation_id},
        )


@app.route("/health")
@app.route("/health/live")
def health():
    # The dashboard only views a SHADOW board and refuses any other mode.
    return jsonify(
        {**truth_panel.process_health("ledger-dashboard"), "executionMode": "SHADOW"}
    )


@app.route("/health/ready")
def ready():
    correlation_id = str(uuid.uuid4())
    try:
        board = _load_board(correlation_id)
        return jsonify(
            {
                "status": "ready",
                "service": "ledger-dashboard",
                "executionMode": board["executionMode"],
                "correlationId": correlation_id,
            }
        )
    except BoardUnavailable as exc:
        app.logger.error(
            "ledger dashboard readiness failed correlationId=%s error=%s",
            correlation_id,
            exc,
        )
        return (
            jsonify(
                {
                    "status": "not_ready",
                    "service": "ledger-dashboard",
                    "correlationId": correlation_id,
                }
            ),
            503,
        )


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; frame-ancestors 'self'"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=()"
    )
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not Found"}), 404


register_auth(app, service_name="Ledger Dashboard - ledger.korenet.cloud")
register_ai_chat_popout(app, brand="Ledger", service="ledger-dashboard")

try:
    from korenet_observability import KoreObservability

    KoreObservability(
        service_name="ledger-dashboard", service_version="78.0.0"
    ).init_app(app)
except Exception:
    app.logger.warning("KoreNet observability extension is unavailable")

try:
    from apex_elite_control_plane import register_apex_elite

    register_apex_elite(app, "ledger")
except Exception:
    app.logger.warning("Apex Elite control-plane extension is unavailable")
