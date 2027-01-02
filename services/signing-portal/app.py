# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""KoreNet Sovereign Signing Portal — signing.korenet.cloud

Human-facing web interface for the KoreNet sovereign signing fabric:

  * M365 (Entra ID) login via the shared ``korenet_auth`` blueprint — the same
    MSAL auth-code flow every KoreNet portal uses.
  * Outstanding approvals — envelopes where the signed-in user is a pending
    signer, with a one-click Review & Sign flow.
  * Approve/sign — adopts a typed or drawn signature, binds it to the
    payload SHA-256, records a hash-chained audit event, and (when
    ``SIGNING_MCP_URL`` is configured) attaches a sovereign hybrid Ed25519
    stamp from ``mcp-sovereign-signing``.
  * New envelope — subject, payload, signer list, and the creator's own
    signature captured at creation time.

State lives in :mod:`signing_store` (atomic JSON store, hash-chained audit).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Optional

import approval_policy
import jwt
from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)
from itsdangerous import BadData, URLSafeTimedSerializer

_shared = os.path.join(os.path.dirname(__file__), "..", "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)

import escrow_signoff  # noqa: E402
import quorum_sign  # noqa: E402
import signing_mcp  # noqa: E402
from quorum_request_validation import validate_request  # noqa: E402
from signing_store import (  # noqa: E402
    EnvelopeStore,
    StoreError,
    payload_digest,
    signature_digest,
)

from korenet_auth import register_auth  # noqa: E402

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("signing-portal")

app = Flask(__name__)
register_auth(
    app,
    service_name="KoreNet Sovereign Signing · signing.korenet.cloud",
    observability_service="signing-portal",
)

# Optional shared layers — degrade, never silently.
try:
    from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

    register_ai_chat_popout(app, brand="Sovereign Signing", service="signing-portal")
except Exception:
    pass
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="Sovereign Signing Portal")
except Exception:
    pass
try:
    from korenet_observability import KoreObservability  # noqa: E402

    KoreObservability(service_name="signing-portal", service_version="7.7.7").init_app(
        app
    )
except Exception:
    pass

STORE = EnvelopeStore()
BULK_MAX_ITEMS = 100


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _correlation_id() -> str:
    return request.headers.get("X-Correlation-Id") or str(uuid.uuid4())


def _current_user() -> dict:
    user = session.get("user") or getattr(g, "_auth_user", None) or {}
    return {
        "email": (user.get("email") or "").strip().lower(),
        "name": user.get("name") or user.get("email") or "",
        "sub": user.get("sub", ""),
        "roles": user.get("roles", []),
        "auth_method": user.get("auth_method"),
        "tenant": user.get("tenant"),
    }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _actor_ip() -> str:
    return (
        request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        or request.remote_addr
        or ""
    )


def _is_signer_pending(env: dict, email: str) -> bool:
    return any(
        s["email"].lower() == email and s["status"] == "pending"
        for s in env.get("signers", [])
    )


def _is_party(env: dict, email: str) -> bool:
    return bool(email) and (
        (env.get("createdBy") or {}).get("email", "").lower() == email
        or any(s.get("email", "").lower() == email for s in env.get("signers", []))
    )


def _quorum_context(env: dict, user: dict) -> Optional[dict]:
    """If this envelope is a quorum-request projection, return signing context."""
    try:
        payload_obj = json.loads(env.get("payload") or "{}")
    except (ValueError, TypeError):
        return None
    if (
        not isinstance(payload_obj, dict)
        or payload_obj.get("kind") != "QUORUM_REQUEST_PROJECTION"
    ):
        return None
    unavailable = {"unverified": True, "canVote": False}
    # Creator-authored JSON cannot confer runbook authority. Only an offline
    # privileged projection binds this server-owned property to the payload.
    digest = payload_digest(env.get("payload") or "")
    if not (
        env.get("trustedQuorumPayloadSha256") == digest == env.get("payloadSha256")
    ):
        return unavailable
    request_doc = payload_obj.get("request")
    try:
        required, authorized = validate_request(request_doc)
    except ValueError:
        return unavailable
    request_id = request_doc["requestId"]
    signers = request_doc["authorizedSigners"]
    signer_id = quorum_sign.EMAIL_TO_SIGNER.get(user["email"])
    registry = quorum_sign.registry_read(request_id)
    if not isinstance(registry, dict) or not isinstance(
        registry.get("signatures"), list
    ):
        return unavailable
    # A signer ID alone is not evidence; count only verified signatures from
    # the authoritative request and its portal registry.
    portal_voted = {
        s.get("signerId")
        for s in registry.get("signatures", [])
        if quorum_sign.verify_signature(request_doc, s)
    }
    file_voted = {
        s.get("signerId")
        for s in request_doc.get("signatures", [])
        if quorum_sign.verify_signature(request_doc, s)
    }
    voted = portal_voted | file_voted
    via_portal = portal_voted

    id_to_email = {sid: email for email, sid in quorum_sign.EMAIL_TO_SIGNER.items()}

    status = {
        "signed": sorted(voted),
        "pending": sorted(authorized - voted),
        "required": required,
        "obtained": len(voted) >= required,
    }
    signer_rows = [
        {
            "signerId": s["signerId"],
            "email": id_to_email.get(s["signerId"], ""),
            "voted": s["signerId"] in voted,
            "viaPortal": s["signerId"] in via_portal,
            "viaFile": s["signerId"] in file_voted,
        }
        for s in request_doc.get("authorizedSigners", [])
    ]

    latest = None
    for s in registry.get("signatures", []):
        if (
            isinstance(s, dict)
            and s.get("signerId") == signer_id
            and quorum_sign.verify_signature(request_doc, s)
        ):
            latest = s

    return {
        "requestId": request_id,
        "runbookId": request_doc.get("runbookId"),
        "status": status,
        "mySignerId": signer_id,
        "myAuthorized": bool(signer_id and signer_id in authorized),
        "myVoted": bool(signer_id and signer_id in voted),
        "mySignature": latest,
        "signerRows": signer_rows,
        "canVote": bool(
            signer_id
            and signer_id in authorized
            and signer_id not in voted
            and not status["obtained"]
            and env.get("status") in ("sent", "completed")
            and _is_party(env, user["email"])
        ),
    }


def _envelope_queues(user: dict) -> dict:
    """Separate work queues from signed envelopes and other closed records."""
    result = {"inbox": [], "pending": [], "outbox": [], "complete": []}
    operator = approval_policy.operator(user)
    for env in STORE.list_envelopes():
        if not _is_party(env, user["email"]) and not (
            operator and approval_policy.reviewable(env)
        ):
            continue
        status = env.get("status")
        quorum = _quorum_context(env, user)
        if status in ("declined", "voided"):
            state, actionable = status, False
        elif quorum is not None:
            # Generic envelope completion is not proof of authoritative quorum.
            if quorum.get("unverified"):
                state, actionable = "verification_required", False
            else:
                state = "completed" if quorum["status"]["obtained"] else "sent"
                actionable = quorum["canVote"]
        else:
            state = status
            actionable = state == "sent" and (
                _is_signer_pending(env, user["email"])
                or (operator and approval_policy.reviewable(env))
            )
        row = {**env, "queueStatus": state, "actionable": actionable}
        row["progress"] = (
            f'{len(quorum["status"]["signed"])}/{quorum["status"]["required"]} verified quorum votes'
            if quorum and not quorum.get("unverified")
            else (
                "Trusted request source required"
                if quorum
                else f'{sum(s.get("status") == "signed" for s in env.get("signers", []))}/{len(env.get("signers", []))} signatures'
            )
        )
        if state == "completed" and (
            quorum
            or (
                env.get("signers")
                and all(
                    s.get("status") == "signed" and s.get("signature")
                    for s in env["signers"]
                )
            )
        ):
            result["outbox"].append(row)
        elif state in ("completed", "declined", "voided", "approved"):
            result["complete"].append(row)
        elif actionable:
            result["inbox"].append(row)
        else:
            result["pending"].append(row)
    return result


def _build_signature(*, envelope: dict, user: dict, method: str, value: str) -> dict:
    """Build the attestation record for a signing event."""
    ts = _now_iso()
    sig = {
        "method": method,  # typed | drawn | supplied
        "value": value,
        "payloadSha256": envelope["payloadSha256"],
        "signedAt": ts,
        "ip": _actor_ip(),
        "signer": {"email": user["email"], "name": user["name"]},
    }
    sig["signatureDigest"] = signature_digest(
        payload_sha256=envelope["payloadSha256"],
        signer_email=user["email"],
        method=method,
        value=value,
        ts=ts,
    )
    # Optional sovereign stamp — best-effort, never faked.
    stamp = signing_mcp.client().sovereign_sign(
        payload_sha256=envelope["payloadSha256"],
        signer_email=user["email"],
        envelope_id=envelope["id"],
        correlation_id=_correlation_id(),
    )
    sig["sovereignStamp"] = stamp
    return sig


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

_BASE = """
<!DOCTYPE html>
<html>
<head>
    <title>{{ title }} · KoreNet Signing</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #050810; color: #e6edf3; min-height: 100vh;
        }
        .gradient-strip {
            height: 3px;
            background: linear-gradient(90deg,#ff0080,#ff4d00,#ffd700,#00ff88,#00d4ff,#a78bfa,#ff0080);
            background-size: 200% 100%; animation: shimmer 4s linear infinite;
        }
        @keyframes shimmer { 0%{background-position:0% 0%} 100%{background-position:200% 0%} }
        header {
            display: flex; align-items: center; justify-content: space-between;
            padding: 16px 28px; border-bottom: 1px solid #21262d;
        }
        .brand { font-size: 18px; font-weight: 700; letter-spacing: 0.4px; }
        .brand span { color: #00d4ff; }
        nav a { color: #8b949e; text-decoration: none; margin-left: 18px; font-size: 13px; }
        nav a:hover { color: #00d4ff; }
        .user-chip { font-size: 12px; color: #8b949e; }
        .user-chip b { color: #e6edf3; }
        .container { max-width: 1200px; margin: 0 auto; padding: 24px; }
        .kpi-strip {
            display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 22px;
            padding: 14px 18px; background: #0d1117; border: 1px solid #21262d; border-radius: 10px;
        }
        .kpi-item { flex: 1; min-width: 110px; text-align: center; }
        .kpi-item .kv { font-size: 20px; font-weight: 700; color: #00d4ff; }
        .kpi-item .kv.warn { color: #ffd700; }
        .kpi-item .kl { font-size: 10px; color: #8b949e; text-transform: uppercase; letter-spacing: 0.5px; margin-top: 2px; }
        .card {
            background: #0d1117; border: 1px solid #21262d; border-radius: 10px;
            padding: 20px; margin-bottom: 22px;
        }
        .card h2 { font-size: 15px; margin-bottom: 14px; color: #e6edf3; }
        .card h2 .count { color: #00d4ff; }
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th { text-align: left; color: #8b949e; font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; padding: 8px 10px; border-bottom: 1px solid #21262d; }
        td { padding: 10px; border-bottom: 1px solid #161b22; vertical-align: middle; }
        tr:hover td { background: #11161d; }
        a.env-link { color: #00d4ff; text-decoration: none; font-weight: 600; }
        a.env-link:hover { text-decoration: underline; }
        .pill { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px; }
        .pill.sent { background: rgba(0,212,255,0.12); color: #00d4ff; }
        .pill.completed { background: rgba(0,255,136,0.12); color: #00ff88; }
        .pill.declined { background: rgba(255,77,0,0.15); color: #ff4d00; }
        .pill.voided { background: rgba(139,148,158,0.15); color: #8b949e; }
        .pill.pending { background: rgba(255,215,0,0.12); color: #ffd700; }
        .pill.signed { background: rgba(0,255,136,0.12); color: #00ff88; }
        .btn {
            display: inline-block; padding: 8px 16px; border-radius: 8px; border: 1px solid #30363d;
            background: #161b22; color: #e6edf3; font-size: 13px; font-weight: 600;
            cursor: pointer; text-decoration: none;
        }
        .btn:hover { border-color: #00d4ff; }
        .btn.primary { background: #00d4ff; color: #050810; border-color: #00d4ff; }
        .btn.primary:hover { filter: brightness(1.1); }
        .btn.danger { background: transparent; border-color: #ff4d00; color: #ff4d00; }
        .btn.danger:hover { background: rgba(255,77,0,0.12); }
        .btn.small { padding: 5px 12px; font-size: 12px; }
        .empty { color: #8b949e; font-size: 13px; padding: 14px 4px; }
        label { display: block; font-size: 12px; color: #8b949e; margin: 14px 0 6px; text-transform: uppercase; letter-spacing: 0.5px; }
        input[type=text], input[type=email], textarea {
            width: 100%; background: #0d1117; border: 1px solid #30363d; border-radius: 8px;
            color: #e6edf3; padding: 10px 12px; font-size: 14px; font-family: inherit;
        }
        textarea { min-height: 180px; font-family: 'Cascadia Code', Consolas, monospace; font-size: 13px; }
        input:focus, textarea:focus { outline: none; border-color: #00d4ff; }
        .hint { font-size: 11px; color: #6e7681; margin-top: 4px; }
        .payload-box {
            background: #0d1117; border: 1px solid #30363d; border-radius: 8px;
            padding: 16px; font-family: 'Cascadia Code', Consolas, monospace;
            font-size: 13px; white-space: pre-wrap; word-break: break-word; max-height: 400px; overflow: auto;
        }
        .sig-block { border: 1px dashed #30363d; border-radius: 8px; padding: 14px; margin-top: 10px; font-size: 12px; }
        .sig-block .sig-name { font-family: 'Segoe Script', 'Brush Script MT', cursive; font-size: 22px; color: #00d4ff; }
        .sig-block img { max-height: 60px; display: block; }
        .sig-meta { color: #6e7681; font-size: 11px; margin-top: 6px; word-break: break-all; }
        .flash { padding: 10px 14px; border-radius: 8px; margin-bottom: 14px; font-size: 13px; }
        .flash.ok { background: rgba(0,255,136,0.1); border: 1px solid rgba(0,255,136,0.3); color: #00ff88; }
        .flash.err { background: rgba(255,77,0,0.1); border: 1px solid rgba(255,77,0,0.4); color: #ff8a5c; }
        .audit { font-size: 12px; color: #8b949e; }
        .audit li { margin: 6px 0; list-style: none; }
        .audit .ev { color: #e6edf3; font-weight: 600; }
        #sigpad { width: 100%; height: 160px; background: #fff; border-radius: 8px; cursor: crosshair; touch-action: none; }
        .row { display: flex; gap: 14px; flex-wrap: wrap; }
        .row > div { flex: 1; min-width: 260px; }
    </style>
</head>
<body>
    <div class="gradient-strip"></div>
    <header>
        <div class="brand">KoreNet <span>Sovereign Signing</span></div>
        <nav>
            <a href="{{ url_for('dashboard') }}">Dashboard</a>
            <a href="{{ url_for('new_envelope') }}">New Envelope</a>
            <a href="{{ url_for('korenet_auth.auth_me') }}">Whoami</a>
            <a href="{{ url_for('korenet_auth.logout') }}">Sign out</a>
        </nav>
        <div class="user-chip">Signed in as <b>{{ user.name }}</b><br>{{ user.email }}</div>
    </header>
    <div class="container">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% for cat, msg in messages %}
                <div class="flash {{ cat }}">{{ msg }}</div>
            {% endfor %}
        {% endwith %}
        {{ body|safe }}
    </div>
</body>
</html>
"""


def _approval_workflow_url() -> str:
    # Target the Admin Portal backed by KoreNet API /api/v1/approvals.
    # The exact-request handoff never selects another approval or grants a vote.
    route = "https://admin.korenet.cloud/approvals-console"
    configured = os.environ.get("APPROVAL_WORKFLOW_URL", route)
    return route if configured == route else ""


_APPROVAL_FORM = """
{% macro approval_form(token) %}
<form action="{{ url_for('approve_pending') }}" method="post">
    <input type="hidden" name="token" value="{{ token }}">
    <label>Reason for approval<input name="reason" type="text" maxlength="500" required></label>
    <button class="btn primary small" type="submit">Approve override in my name</button>
    <p class="hint">Closes this internal approval. No one else's signature will be recorded.</p>
</form>
{% endmacro %}
"""


def _forms():
    return URLSafeTimedSerializer(app.secret_key, salt="internal-approval-v1")


def _form_token(user, kind, item, revision, *, key_ready=None):
    if not approval_policy.operator(user) or not revision:
        return None
    if kind != "envelope":
        if key_ready is None:
            key_ready = approval_policy.portal_approval_key_ready()
        if not key_ready:
            return None
    return _forms().dumps([user["sub"], kind, item, revision])


def _workflow_rows(user):
    response = escrow_signoff.fetch_pending_approvals(user)
    if isinstance(response, dict):
        return response.get("approvals") or [], response.get("error")
    return response or [], "Approval queue unavailable" if response is None else None


def _bulk_catalog(user):
    actions = {}
    reviewer = approval_policy.operator(user)
    key_ready = bool(reviewer) and approval_policy.portal_approval_key_ready()

    def add(kind, item, revision, label, **detail):
        if not revision:
            return
        key = kind + ":" + item
        actions[key] = {
            "key": key,
            "kind": kind,
            "item": item,
            "revision": revision,
            "label": label,
            "source": kind.split("-")[0] + ":" + item,
            **detail,
        }

    for env in STORE.list_envelopes():
        if env.get("status") != "sent" or _quorum_context(env, user) is not None:
            continue
        revision = approval_policy.envelope_revision(env)
        detail = {"subject": env["subject"], "payload": env["payload"]}
        if _is_party(env, user["email"]) and _is_signer_pending(env, user["email"]):
            add("envelope-sign", env["id"], revision, "Sign envelope", **detail)
        if reviewer and approval_policy.reviewable(env):
            add("envelope", env["id"], revision, "Approve internal override", **detail)
    queue = escrow_signoff.fetch_queue(user)
    groups = escrow_signoff.split_queue(queue, user)
    for item in groups["inbox"] + groups["pending"]:
        revision = item.get("revision") or payload_digest(
            json.dumps(item, sort_keys=True)
        )
        detail = {
            "subject": item.get("purpose") or item["escrowId"],
            "amount": item.get("amount"),
            "currency": item.get("currency"),
            "beneficiary": item.get("beneficiaryAccountName"),
            "account": item.get("beneficiaryAccountNumber"),
            "bank": item.get("beneficiaryBankName"),
            "uetr": item.get("uetr"),
        }
        if item.get("possibleDuplicate") is True:
            detail["possibleDuplicate"] = True
        legs = escrow_signoff.eligible_legs(
            item,
            escrow_signoff.caller_role(queue),
            user["name"],
            (queue or {}).get("callerSignerId"),
        )
        if legs:
            add(
                "escrow-sign",
                item["escrowId"],
                revision,
                "Sign " + legs[0],
                leg=legs[0],
                **detail,
            )
        if (
            reviewer
            and escrow_signoff.escrow_override_eligible(item, legs)
            and key_ready
        ):
            add(
                "escrow",
                item["escrowId"],
                item.get("revision"),
                "Approve internal override",
                **detail,
            )
    workflow, workflow_error = _workflow_rows(user)
    for row in workflow or []:
        detail = {
            "subject": row.get("paymentType") or row["requestId"],
            "amount": row.get("amount"),
            "currency": row.get("currency"),
            "beneficiary": row.get("beneficiary"),
            "account": row.get("beneficiaryAccount") or row.get("toAddress"),
        }
        revision = row.get("revision") or payload_digest(
            json.dumps(row, sort_keys=True)
        )
        if row.get("canAct") is True:
            add(
                "workflow-vote",
                row["requestId"],
                revision,
                "Approve assigned request",
                **detail,
            )
        if reviewer and row.get("canOverride") is True and key_ready:
            add(
                "workflow",
                row["requestId"],
                row.get("revision"),
                "Approve internal override",
                **detail,
            )
    return actions, queue is None or bool(workflow_error)


def _apply_bulk_item(user, item, reason, typed):
    kind, identity = item["kind"], item["item"]
    if kind == "envelope-sign":
        env = STORE.get(identity)
        if not env or approval_policy.envelope_revision(env) != item["revision"]:
            return False, "Envelope changed since review"
        signature = _build_signature(
            envelope=env, user=user, method="typed", value=typed
        )
        STORE.record_signature(
            envelope_id=identity,
            signer_email=user["email"],
            signature=signature,
            actor_ip=_actor_ip(),
            expected_revision=item["revision"],
        )
        return True, "Signature recorded"
    if kind == "escrow-sign":
        result = escrow_signoff.sign_off(
            user, identity, item["leg"], expected_revision=item["revision"]
        )
        return result["ok"], "Signature recorded" if result["ok"] else result["error"]
    if kind == "workflow-vote":
        response = escrow_signoff._request(
            "POST",
            "/api/Approval/vote",
            user,
            {
                "requestId": identity,
                "decision": 0,
                "reason": reason,
                "expectedRevision": item["revision"],
            },
        )
        return response.status_code == 200, (
            "Vote recorded"
            if response.status_code == 200
            else "Vote refused by owning service"
        )
    actor = approval_policy.operator(user)
    if not actor:
        raise StoreError("Owner approval identity unavailable")
    if kind == "envelope":
        STORE.approve_pending(
            envelope_id=identity,
            actor=actor,
            reason=reason,
            revision=item["revision"],
            correlation_id=_correlation_id(),
        )
        return True, "Internal override recorded; no signature fabricated"
    proof = approval_policy.portal_proof(user, kind, identity, item["revision"], reason)
    accepted = escrow_signoff.approve_internal(user, proof)
    return accepted, (
        "Internal override recorded"
        if accepted
        else "Approval unconfirmed; inspect source before retrying"
    )


def _page(title: str, body: str, **ctx) -> str:
    ctx.setdefault("approval_workflow_url", _approval_workflow_url())
    ctx.setdefault("user", _current_user())
    return render_template_string(
        _BASE,
        title=title,
        user=_current_user(),
        body=render_template_string(_APPROVAL_FORM + body, **ctx),
    )


def _pill(status: str) -> str:
    return f'<span class="pill {status}">{status}</span>'


_DASHBOARD_BODY = """
<div class="kpi-strip">
    <div class="kpi-item"><div class="kv warn">{{ counts.inbox }}</div><div class="kl">Awaiting my signature or approval</div></div>
    <div class="kpi-item"><div class="kv">{{ counts.pending }}</div><div class="kl">Pending</div></div>
    <div class="kpi-item"><div class="kv">{{ counts.outbox }}</div><div class="kl">Signed envelopes</div></div>
</div>
<nav aria-label="Signing queue" style="display:flex;gap:12px;margin-bottom:18px;flex-wrap:wrap">
    {% for key, label in [('inbox','Inbox'),('pending','Pending'),('outbox','Outbox'),('complete','History')] %}
    <a class="btn {{ 'primary' if tab == key else '' }}" {% if tab == key %}aria-current="page"{% endif %} href="{{ url_for('dashboard', tab=key) }}">{{ label }} ({{ counts[key] }})</a>
    {% endfor %}
</nav>
{% if tab in ('inbox', 'pending') %}<div class="card"><a class="btn primary" href="{{ url_for('bulk_actions') }}">Bulk sign / approve / override</a><p>Inbox: actions available to you. Pending: waiting on another person, required configuration, or downstream processing.</p>{% if reviewer and not approval_key_ready %}<p class="flash err">Internal override signing key configuration is missing or invalid. Your normal signature actions remain available; an operator must provision the approved signing-key reference.</p>{% endif %}</div>{% endif %}
{% if escrow_error %}<div class="flash err">Escrow queue unavailable: {{ escrow_error }}. Counts exclude unavailable escrow records.</div>{% endif %}
{% if workflow_error %}<div class="flash err">Per-user workflow approval queue unavailable. Pending coverage cannot be verified. Counts exclude that source.</div>{% endif %}
{% if tab == 'pending' %}
<div class="card"><h2>Pending review</h2><p>Other open items in your scope. Select an item to review it.</p>
{% if reviewer and approval_key_ready %}<p>Override approval is available for eligible internal requests. Your name and reason will be recorded.</p>{% endif %}
{% if escrow_role == 'Owner_Signer' %}<p>Owner review enabled</p>{% endif %}</div>
{% elif tab == 'outbox' %}
<div class="card"><h2>Signed envelopes</h2><p>All required signatures or verified quorum votes are present.</p></div>
{% elif tab == 'complete' %}
<div class="card"><h2>History</h2><p>Internal approvals, withdrawals, declines and terminal escrow records. Signed envelopes are in Outbox.</p></div>
{% endif %}
<div class="card">
    <h2>{{ 'Outstanding approvals for you' if tab == 'inbox' else ('Open envelopes' if tab == 'pending' else ('Signed envelopes' if tab == 'outbox' else 'Envelope history')) }}</h2>
    {% if envelopes %}
    <table>
        <tr><th>Subject</th><th>From</th><th>Created</th><th>Status</th><th>Progress</th><th></th></tr>
        {% for e in envelopes %}
        <tr>
            <td><a class="env-link" href="{{ url_for('envelope_detail', envelope_id=e.id) }}">{{ e.subject }}</a></td>
            <td>{{ e.createdBy.name or e.createdBy.email }}</td>
            <td>{{ e.createdAt[:19].replace('T',' ') }} UTC</td>
            <td>{{ e.queueStatus }}</td><td>{{ e.progress }}</td>
            <td><a class="btn {{ 'primary' if e.actionable else '' }} small" href="{{ url_for('envelope_detail', envelope_id=e.id) }}">{{ 'Review & Sign / Approve' if e.actionable else 'View / review' }}</a>{% if e.formToken %}{{ approval_form(e.formToken) }}{% endif %}</td>
        </tr>
        {% endfor %}
    </table>
    {% elif tab == 'inbox' %}<div class="empty">Nothing awaiting your envelope signature.</div>
    {% else %}<div class="empty">No envelopes in this view.</div>{% endif %}
</div>
{% if tab in ('inbox', 'pending') %}
<div class="card"><h2>Workflow assignments</h2>
{% if workflow_error %}<div class="empty">Current assignments could not be retrieved. Contact the owning approval workflow.</div>
{% elif workflow_approvals %}
<table><tr><th>Request</th><th>Type</th><th>Created</th><th>Decision access</th></tr>
{% for approval in workflow_approvals %}
<tr><td>{{ approval.requestId }}<br>{{ approval.amount }} {{ approval.currency }}
{% if approval.formToken %}{{ approval_form(approval.formToken) }}{% endif %}</td><td>{{ approval.paymentType or 'Workflow' }}</td><td>{{ approval.createdAt or 'Unknown' }}</td><td>{% if approval_workflow_url %}<a class="btn small" href="{{ approval_workflow_url }}?requestId={{ approval.requestId|urlencode }}">Check exact request in Admin Portal</a>{% else %}Contact owning service{% endif %}</td></tr>
{% endfor %}</table>
{% else %}<div class="empty">No workflow approvals returned for your authenticated identity.</div>{% endif %}
{% if not approval_workflow_url %}<p class="hint">Approval workflow link unavailable: contact the owning service.</p>{% endif %}
<div class="hint">This is your authenticated work queue, not a global inventory. Assignment discovery, including roster matches, does not establish vote authority. The exact-request Admin Portal handoff checks the current authenticated actor and claimed roles against the owning KoreNet API. If no authorized match exists, it shows no request; envelope signatures do not approve these records.</div>
</div>
{% endif %}
"""


_ENVELOPE_BODY = """
<div class="card">
    <h2>{{ env.subject }} &nbsp; {{ pill(env.status) }}</h2>
    {% if env.message %}<p style="color:#8b949e;font-size:13px;margin-bottom:12px">{{ env.message }}</p>{% endif %}
    <div class="row">
        <div><label>Envelope ID</label><div style="font-size:13px">{{ env.id }}</div></div>
        <div><label>Created by</label><div style="font-size:13px">{{ env.createdBy.name }} &lt;{{ env.createdBy.email }}&gt;</div></div>
        <div><label>Created</label><div style="font-size:13px">{{ env.createdAt[:19].replace('T',' ') }} UTC</div></div>
        <div><label>Payload SHA-256</label><div style="font-size:11px;word-break:break-all;color:#8b949e">{{ env.payloadSha256 }}</div></div>
    </div>
</div>

<div class="card">
    <h2>Payload</h2>
    <div class="payload-box">{{ env.payload }}</div>
</div>

<div class="card">
    {% if form_token %}{{ approval_form(form_token) }}{% endif %}
    {% if env.approval %}<h2>Approved by {{ env.approval.actor }}</h2>
    <p>{{ env.approval.reason }} · {{ env.approval.approvedAt }}</p><p>Internal approval closed. Only actual signatures are listed below.</p>{% endif %}
    <h2>Signers</h2>
    <table>
        <tr><th>#</th><th>Signer</th><th>Status</th><th>Signature</th></tr>
        {% for s in env.signers %}
        <tr>
            <td>{{ s.order }}</td>
            <td>{{ s.name }} &lt;{{ s.email }}&gt;{% if s.email == user.email %} <b style="color:#00d4ff">(you)</b>{% endif %}</td>
            <td>{{ 'Unsigned · approval closed' if env.approval and s.status == 'pending' else pill(s.status) }}{% if s.signedAt %}<div class="hint">{{ s.signedAt[:19].replace('T',' ') }} UTC</div>{% endif %}</td>
            <td>
                {% if s.signature %}
                <div class="sig-block">
                    {% if s.signature.method == 'drawn' %}
                        <img src="{{ s.signature.value }}" alt="signature">
                    {% else %}
                        <div class="sig-name">{{ s.signature.value if s.signature.method == 'typed' else s.signature.value[:64] }}</div>
                    {% endif %}
                    <div class="sig-meta">
                        {{ s.signature.method }} · {{ s.signature.signedAt[:19].replace('T',' ') }} UTC
                        {% if s.signature.ip %} · {{ s.signature.ip }}{% endif %}<br>
                        digest: {{ s.signature.signatureDigest }}<br>
                        sovereign stamp: {% if s.signature.sovereignStamp and s.signature.sovereignStamp.stamped %}<span style="color:#00ff88">attached ({{ s.signature.sovereignStamp.tool }})</span>{% else %}{{ (s.signature.sovereignStamp or {}).get('reason','—') }}{% endif %}
                    </div>
                </div>
                {% elif s.status == 'declined' %}
                    <span style="color:#ff8a5c">Declined{% if s.declineReason %}: {{ s.declineReason }}{% endif %}</span>
                {% else %}—{% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>
</div>

{% if quorum and quorum.unverified %}
<div class="card"><h2>Quorum source verification required</h2>
<p>This projection is read-only until the authorized publisher reconciles the exact reviewed request payload. A portal envelope cannot itself establish quorum authority.</p>
</div>
{% elif quorum %}
<div class="card">
    <h2>Sovereign quorum — {{ quorum.runbookId }}</h2>
    <div class="row">
        <div><label>Request</label><div style="font-size:12px;word-break:break-all">{{ quorum.requestId }}</div></div>
        <div><label>Quorum</label><div style="font-size:13px">{{ quorum.status.signed|length }}/{{ quorum.status.required }} required</div></div>
        <div><label>State</label><div style="font-size:13px">{% if quorum.status.obtained %}<span style="color:#00ff88">QUORUM REACHED (portal registry)</span>{% else %}collecting signatures{% endif %}</div></div>
    </div>
    <table>
        <tr><th>Signer</th><th>Email</th><th>Quorum vote</th></tr>
        {% for row in quorum.signerRows %}
        <tr>
            <td>{{ row.signerId }}</td>
            <td>{{ row.email }}</td>
            <td>{% if row.voted %}<span style="color:#00ff88">signed{% if row.viaPortal %} (portal){% elif row.viaFile %} (committed){% endif %}</span>{% else %}<span style="color:#8b949e">pending</span>{% endif %}</td>
        </tr>
        {% endfor %}
    </table>
    <div class="hint" style="margin-top:8px">
        This button casts the <b>authoritative</b> Ed25519 quorum signature using your
        sovereign signing key held in Key Vault (signing-portal-wi, secret-scoped).
        The private key never leaves the vault boundary; only the signature is recorded.
        Signatures must still be merged into
        <code>docs/runbooks/registration/QUORUM_REQUEST_*.json</code> to satisfy the runbook gate.
    </div>
    {% if quorum.mySignature %}
    <div class="sig-block" style="margin-top:10px">
        <div class="sig-meta">Your quorum signature ({{ quorum.mySignature.signerId }}):<br>
        <span style="word-break:break-all">{{ quorum.mySignature.signatureB64 }}</span><br>
        signed {{ quorum.mySignature.signedUtc }}</div>
    </div>
    {% endif %}
    {% if quorum.canVote %}
    <form method="post" action="{{ url_for('quorum_sign_envelope', envelope_id=env.id) }}" style="margin-top:12px" onsubmit="return confirm('Cast your sovereign Ed25519 quorum signature for {{ quorum.requestId }}? This is the authoritative governance vote.')">
        <button type="submit" class="btn primary">Cast quorum signature as {{ quorum.mySignerId }}</button>
    </form>
    {% elif quorum.myVoted %}
    <div class="hint" style="margin-top:10px;color:#00ff88">You have already voted in this quorum.</div>
    {% elif not quorum.myAuthorized %}
    <div class="hint" style="margin-top:10px">Your account is not an authorized signer on this request.</div>
    {% endif %}
</div>
{% endif %}

{% if env.creatorSignature %}
<div class="card">
    <h2>Creator signature</h2>
    <div class="sig-block">
        <div class="sig-name">{{ env.creatorSignature.value if env.creatorSignature.method != 'drawn' else '' }}</div>
        {% if env.creatorSignature.method == 'drawn' %}<img src="{{ env.creatorSignature.value }}">{% endif %}
        <div class="sig-meta">digest: {{ env.creatorSignature.signatureDigest }}</div>
    </div>
</div>
{% endif %}

{% if can_sign %}
<div class="card">
    <h2>Sign this envelope</h2>
    <form method="post" action="{{ url_for('sign_envelope', envelope_id=env.id) }}" id="signform">
        <label>Adopt signature — type your full name</label>
        <input type="text" name="typed_signature" id="typed_signature" placeholder="{{ user.name }}" autocomplete="off">
        <div class="hint">…or draw below (drawn signature takes precedence if present)</div>
        <canvas id="sigpad"></canvas>
        <input type="hidden" name="drawn_signature" id="drawn_signature">
        <input type="hidden" name="payload_sha256" value="{{ env.payloadSha256 }}">
        <div style="margin-top:14px;display:flex;gap:10px">
            <button type="submit" class="btn primary">Approve &amp; Sign</button>
            <button type="button" class="btn" onclick="clearPad()">Clear</button>
        </div>
    </form>
    <form method="post" action="{{ url_for('decline_envelope', envelope_id=env.id) }}" style="margin-top:14px" onsubmit="return confirm('Decline this envelope? This voids it for all signers.')">
        <input type="text" name="reason" placeholder="Reason for declining (optional)" style="margin-bottom:8px">
        <button type="submit" class="btn danger small">Decline</button>
    </form>
</div>
<script>
(function(){
    var c = document.getElementById('sigpad'), ctx = c.getContext('2d'), drawing=false, dirty=false;
    function resize(){ c.width = c.offsetWidth; c.height = 160; ctx.lineWidth=2; ctx.lineCap='round'; ctx.strokeStyle='#050810'; }
    resize(); window.addEventListener('resize', resize);
    function pos(e){ var r=c.getBoundingClientRect(); var p=e.touches?e.touches[0]:e; return [p.clientX-r.left, p.clientY-r.top]; }
    function start(e){ drawing=true; dirty=true; var p=pos(e); ctx.beginPath(); ctx.moveTo(p[0],p[1]); e.preventDefault(); }
    function move(e){ if(!drawing)return; var p=pos(e); ctx.lineTo(p[0],p[1]); ctx.stroke(); e.preventDefault(); }
    function end(){ drawing=false; if(dirty){ document.getElementById('drawn_signature').value=c.toDataURL('image/png'); } }
    c.addEventListener('mousedown',start); c.addEventListener('mousemove',move); window.addEventListener('mouseup',end);
    c.addEventListener('touchstart',start,{passive:false}); c.addEventListener('touchmove',move,{passive:false}); c.addEventListener('touchend',end);
    window.clearPad = function(){ ctx.clearRect(0,0,c.width,c.height); dirty=false; document.getElementById('drawn_signature').value=''; };
    document.getElementById('signform').addEventListener('submit', function(e){
        if(!document.getElementById('drawn_signature').value && !document.getElementById('typed_signature').value.trim()){
            e.preventDefault(); alert('Adopt a signature first — type your name or draw it.');
        }
    });
})();
</script>
{% endif %}

{% if quorum %}
<div class="card"><p>Quorum decline, withdrawal or replacement must be actioned through the authoritative request workflow; an envelope action cannot revoke quorum votes.</p><p class="hint">Contact the authoritative runbook request publisher; this portal cannot revoke a quorum vote.</p></div>
{% endif %}
{% if is_creator and env.status == 'sent' and not quorum %}
<div class="card">
    <form method="post" action="{{ url_for('void_envelope', envelope_id=env.id) }}" onsubmit="return confirm('Void this envelope? Signers will no longer be able to sign.')">
        <label>Reason for withdrawing this authorization request</label>
        <input type="text" name="reason" required maxlength="500" placeholder="Reason">
        <button class="btn danger small">Void envelope</button>
    </form>
</div>
{% endif %}

<div class="card">
    <h2>Audit trail {% if chain.ok %}<span style="color:#00ff88;font-size:11px">✓ chain verified ({{ chain.entries }} events)</span>{% else %}<span style="color:#ff4d00;font-size:11px">✗ chain broken at event {{ chain.breakAt }}</span>{% endif %}</h2>
    <ul class="audit">
        {% for a in env.audit %}
        <li><span class="ev">{{ a.event }}</span> — {{ a.actor }} · {{ a.ts[:19].replace('T',' ') }} UTC
            <div class="hint">{{ a.chainHash[:24] }}…</div></li>
        {% endfor %}
    </ul>
</div>
"""


_APPROVAL_DASH_BODY = """
<div class="card">
    <h2>Workflow approvals for you</h2>
    {% if approval_error %}
    <div class="empty">Approval queue unavailable: {{ approval_error }}. Pending coverage cannot be verified.</div>
    {% elif approval_items %}
    <table>
        <tr><th>Request</th><th>Type</th><th>Amount</th><th>Votes</th><th>Expires</th></tr>
        {% for item in approval_items %}
        <tr>
            <td>{{ item.requestId }}</td>
            <td>{{ item.paymentType or '—' }}</td>
            <td>{{ item.amount }} {{ item.currency }}</td>
            <td>{{ item.currentVotes }} / {{ item.requiredVotes }}</td>
            <td>{{ item.expiresAt or '—' }}</td>
        </tr>
        {% endfor %}
    </table>
    {% else %}
    <div class="empty">No workflow approvals returned for your authenticated identity.</div>
    {% endif %}
    <p><a class="btn small" href="https://approvals.korenet.cloud/">Open authoritative approval workflow</a></p>
    <div class="hint">This is the live per-user workflow queue, not a global inventory. Decisions remain subject to source-system authorization, maker-checker and signature requirements. Portal envelope signatures do not approve these requests.</div>
</div>
"""


_ESCROW_DASH_BODY = """
<div class="card">
    <h2>{{ 'Escrows needing your signature' if tab == 'inbox' else ('Escrow workflows pending' if tab == 'pending' else 'Terminal escrow record history') }} <span class="count">({{ escrow_items|length }})</span></h2>
    {% if escrow_error %}
    <div class="empty">Escrow sign-off queue unavailable: {{ escrow_error }}. Signing actions are disabled until the KoreNet API is reachable.</div>
    {% elif escrow_items %}
    <table>
        <tr><th>Purpose</th><th>Amount</th><th>Beneficiary</th><th>Treasury leg</th><th>Legal leg</th><th>Workflow status</th><th>Initiated</th><th></th></tr>
        {% for e in escrow_items %}
        <tr>
            <td>{{ e.purpose or '—' }}<div class="hint" style="word-break:break-all">{{ e.escrowId[:18] }}…</div></td>
            <td>{{ e.amount }} {{ e.currency }}</td>
            <td>{{ e.beneficiaryAccountName or '—' }}<div class="hint">{{ e.beneficiaryBankName or '' }}</div></td>
            <td>{% if e.signoffPolicy and not e.treasurySigned %}—{% elif e.treasurySigned %}<span style="color:#00ff88">signed{% if e.treasurySignerName %} · {{ e.treasurySignerName }}{% endif %}</span>{% else %}<span style="color:#ffd700">pending</span>{% endif %}</td>
            <td>{% if e.signoffPolicy and not e.legalSigned %}—{% elif e.legalSigned %}<span style="color:#00ff88">signed{% if e.legalSignerName %} · {{ e.legalSignerName }}{% endif %}</span>{% else %}<span style="color:#ffd700">pending</span>{% endif %}</td>
            <td>{{ e.finalStatus or 'Unknown' }}{% if e.possibleDuplicate is sameas true %}<div class="flash err">Possible duplicate escrow — reconcile before signing. This is a review flag, not a confirmed duplicate.</div>{% endif %}{% if e.signoffPolicy %}<div class="hint">{{ e.signoffPolicy }}</div>{% endif %}{% if e.pendingExplanations %}<div class="hint"><b>Why is this pending?</b><ul>{% for reason in e.pendingExplanations %}<li>{{ reason }}</li>{% endfor %}</ul></div>{% endif %}</td>
            <td>{{ (e.initiatedAt or '')[:19].replace('T',' ') }} UTC</td>
            <td><a class="btn small {{ 'primary' if tab == 'inbox' else '' }}" href="{{ url_for('escrow_detail', escrow_id=e.escrowId) }}">{{ 'Review & Sign' if e.legs else 'View / review' }}</a>{% for leg in e.legs %}<form method="post" action="{{ url_for('escrow_sign', escrow_id=e.escrowId) }}"><input type="hidden" name="leg" value="{{ leg }}"><button class="btn primary small" type="submit">Sign {{ 'Treasury' if leg == 'Treasury_Signer' else 'Legal' }}</button></form>{% endfor %}{% if e.formToken %}{{ approval_form(e.formToken) }}{% endif %}</td>
        </tr>
        {% endfor %}
    </table>
    {% if not escrow_role and tab != 'complete' %}
    <div class="hint" style="margin-top:10px">Your account is not on the escrow signer roster — items are visible read-only. Signing requires a roster designation (Treasury / Legal / dual).</div>
    {% endif %}
    {% else %}
    <div class="empty">No escrow records in this view.</div>
    {% endif %}
</div>
"""


_ESCROW_DETAIL_BODY = """
<div class="card">
    <h2>Escrow settlement &nbsp; {{ item.finalStatus or ('Signatures recorded' if done else 'Pending review') }}</h2>
    {% if item.possibleDuplicate is sameas true %}<p class="flash err">Possible duplicate escrow — reconcile before signing. This is a review flag, not a confirmed duplicate.</p>{% endif %}
    <div class="row">
        <div><label>Escrow ID</label><div style="font-size:12px;word-break:break-all">{{ item.escrowId }}</div></div>
        <div><label>Purpose</label><div style="font-size:13px">{{ item.purpose or '—' }}</div></div>
        <div><label>Amount</label><div style="font-size:13px">{{ item.amount }} {{ item.currency }}</div></div>
        <div><label>Beneficiary</label><div style="font-size:13px">{{ item.beneficiaryAccountName or '—' }}{% if item.beneficiaryBankName %} · {{ item.beneficiaryBankName }}{% endif %}</div></div>
        <div><label>UETR</label><div style="font-size:12px;word-break:break-all">{{ item.uetr or '—' }}</div></div>
        <div><label>Initiated</label><div style="font-size:13px">{{ (item.initiatedAt or '')[:19].replace('T',' ') }} UTC</div></div>
    </div>
</div>

{% if pending_explanations %}<div class="card"><h2>Why is this pending?</h2>
<ul>{% for reason in pending_explanations %}<li>{{ reason }}</li>{% endfor %}</ul></div>{% endif %}
<div class="card">
    {% if form_token %}{{ approval_form(form_token) }}{% endif %}
    {% if item.signoffPolicy %}<h2>Sign-off policy</h2><p>{{ item.signoffPolicy }}</p>{% else %}
    <h2>Dual sign-off legs</h2>
    <table>
        <tr><th>Leg</th><th>Status</th><th>Signer</th><th>Signed at</th></tr>
        <tr>
            <td><b>Treasury</b></td>
            <td>{% if item.treasurySigned %}<span style="color:#00ff88">signed</span>{% else %}<span style="color:#ffd700">pending</span>{% endif %}</td>
            <td>{{ item.treasurySignerName or '—' }}</td>
            <td>—</td>
        </tr>
        <tr>
            <td><b>Legal</b></td>
            <td>{% if item.legalSigned %}<span style="color:#00ff88">signed</span>{% else %}<span style="color:#ffd700">pending</span>{% endif %}</td>
            <td>{{ item.legalSignerName or '—' }}</td>
            <td>—</td>
        </tr>
    </table>
    <div class="hint" style="margin-top:10px">
        Signing records a LICK HMAC-SHA256 signature server-side under your authenticated
        identity ({{ user.email }}). Dual sign-off requires <b>two distinct people</b> —
        one person can never complete both legs. After both legs are signed, the bank
        leg is dispatched separately.
    </div>{% endif %}
</div>

{% if not in_queue %}
<div class="card"><div class="empty">
    This escrow is not currently actionable in the sign-off queue. Recorded status:
    <b>{{ item.finalStatus or 'unknown' }}</b>. Bank-leg evidence is separate.
</div></div>
{% endif %}

{% if legs %}
<div class="card">
    <h2>Sign this settlement</h2>
    {% for leg in legs %}
    <form method="post" action="{{ url_for('escrow_sign', escrow_id=item.escrowId) }}" style="margin-bottom:12px" onsubmit="return confirm('Sign the {{ 'Treasury' if leg == 'Treasury_Signer' else 'Legal' }} leg of escrow {{ item.escrowId }} as {{ user.name }}? This is a recorded dual sign-off attestation.')">
        <input type="hidden" name="leg" value="{{ leg }}">
        <button type="submit" class="btn primary">Sign {{ 'Treasury' if leg == 'Treasury_Signer' else 'Legal' }} leg</button>
        <span class="hint">as {{ user.name }} &lt;{{ user.email }}&gt;</span>
    </form>
    {% endfor %}
</div>
{% elif not done and not item.signoffPolicy %}
<div class="card"><div class="empty">
    {% if escrow_role %}
    No legs available for you to sign — either both legs are complete, your roster designation does not cover the pending leg, or you already signed the other leg (two distinct signers required).
    {% else %}
    Your account ({{ user.email }}) is not on the escrow signer roster — signing is fail-closed.
    {% endif %}
</div></div>
{% endif %}
"""


_NEW_ENVELOPE_BODY = """
<div class="card">
    <h2>New signing envelope</h2>
    <form method="post" action="{{ url_for('new_envelope') }}">
        <label>Subject</label>
        <input type="text" name="subject" required maxlength="200" placeholder="e.g. Settlement instruction — Q4 vault reconciliation">

        <label>Message to signers (optional)</label>
        <input type="text" name="message" maxlength="500" placeholder="Context shown to signers on the envelope page">

        <label>Payload</label>
        <textarea name="payload" required placeholder="The document or instruction to be signed — text or JSON. Its SHA-256 is what every signer attests to."></textarea>
        <div class="hint">Signed over, not encrypted — signers see this content in the clear.</div>

        <label>Signers — comma-separated email addresses (signing order)</label>
        <input type="text" name="signers" required placeholder="alice@korenet.cloud, bob@korenet.cloud">
        <div class="hint">Include yourself ({{ user.email }}) if you also need to sign. Each signer must hold a KoreNet M365 login.</div>

        <label>Your signature (creator)</label>
        <input type="text" name="creator_signature" placeholder="{{ user.name }}">
        <div class="hint">Typed name adopted as your signature on the payload at creation.</div>

        <div style="margin-top:18px">
            <button type="submit" class="btn primary">Send envelope</button>
            <a class="btn" href="{{ url_for('dashboard') }}">Cancel</a>
        </div>
    </form>
</div>
"""


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/health")
@app.route("/health/live")
def health():
    return jsonify({"status": "ok", "service": "signing-portal"}), 200


@app.route("/health/ready")
def health_ready():
    try:
        STORE.list_envelopes()
    except (StoreError, OSError, ValueError) as exc:
        return (
            jsonify(
                {
                    "status": "not-ready",
                    "service": "signing-portal",
                    "reason": str(exc)[:200],
                }
            ),
            503,
        )
    # Keep pod/store readiness independent of the optional approval capability.
    # A healthy portal is not evidence that internal approval proofs can be
    # accepted by the API or that any production action is authorized.
    return (
        jsonify(
            {
                "status": "ready",
                "service": "signing-portal",
                "internalApproval": approval_policy.local_approval_key_status(),
            }
        ),
        200,
    )


@app.route("/")
def dashboard():
    user = _current_user()
    tab = request.args.get("tab", "inbox")
    if tab not in ("inbox", "pending", "outbox", "complete"):
        abort(400)
    key_ready = approval_policy.portal_approval_key_ready()
    envelopes = _envelope_queues(user)
    escrow_queue = escrow_signoff.fetch_queue(user)
    escrows = escrow_signoff.split_queue(escrow_queue, user)
    workflow, workflow_error = _workflow_rows(user)
    escrows["outbox"] = []
    counts = {key: len(envelopes[key]) + len(escrows[key]) for key in envelopes}
    assignments = []
    for rows in envelopes.values():
        for row in rows:
            row["formToken"] = (
                _form_token(
                    user,
                    "envelope",
                    row["id"],
                    approval_policy.envelope_revision(STORE.get(row["id"])),
                )
                if approval_policy.reviewable(row)
                else None
            )
    for rows in escrows.values():
        for row in rows:
            row["legs"] = escrow_signoff.eligible_legs(
                row,
                escrow_signoff.caller_role(escrow_queue),
                user["name"],
                (escrow_queue or {}).get("callerSignerId"),
            )
            row["formToken"] = (
                _form_token(
                    user,
                    "escrow",
                    row["escrowId"],
                    row.get("revision"),
                    key_ready=key_ready,
                )
                if escrow_signoff.escrow_override_eligible(row, row["legs"])
                else None
            )
            row["pendingExplanations"] = escrow_signoff.pending_explanations(
                row,
                in_queue=not escrow_signoff.terminal(row),
                legs=row["legs"],
                role=escrow_signoff.caller_role(escrow_queue),
                reviewer=approval_policy.operator(user),
                key_ready=key_ready,
                form_ready=bool(row["formToken"]),
            )
    for row in workflow or []:
        target = (
            "inbox"
            if (
                row.get("canAct") is True
                or (
                    row.get("canOverride") is True
                    and row.get("revision")
                    and approval_policy.operator(user)
                    and key_ready
                )
                or ("canAct" not in row and "canOverride" not in row)
            )
            else "pending"
        )
        counts[target] += 1
        if target == tab:
            token = (
                _form_token(
                    user,
                    "workflow",
                    row["requestId"],
                    row.get("revision"),
                    key_ready=key_ready,
                )
                if row.get("canOverride") is True
                else None
            )
            assignments.append({**row, "formToken": token})
    escrow_error = None
    if escrow_queue is None and escrow_signoff.configured():
        escrow_error = "queue request failed"
    elif escrow_queue is None:
        escrow_error = "KORENET_JWT_SECRET not configured"
    return _page(
        "Dashboard",
        _DASHBOARD_BODY + (_ESCROW_DASH_BODY if tab != "outbox" else ""),
        tab=tab,
        counts=counts,
        workflow_approvals=assignments,
        reviewer=approval_policy.operator(user),
        approval_key_ready=key_ready,
        workflow_error=bool(workflow_error),
        envelopes=envelopes[tab],
        pill=_pill,
        escrow_items=escrows[tab],
        escrow_role=escrow_signoff.caller_role(escrow_queue),
        escrow_error=escrow_error,
    )


_BULK_BODY = """
<div class="card"><h2>Bulk sign, approve or override</h2>
<p>Review the exact items below. One confirmation submits only your selections. Each source service still enforces authority. This does not dispatch payments or establish bank credit.</p>
{% if queue_unavailable %}<p class="flash err">A source queue is unavailable; this list is incomplete. No hidden items will be included.</p>{% endif %}
{% if batch %}
<p>Batch {{ batch.id }} · {{ batch.status }}</p>
{% if batch.status == 'prepared' %}
<table><tr><th>Action</th><th>Request and reviewed payload</th><th>Value / beneficiary</th></tr>
{% for row in batch['items'] %}<tr><td>{{ row.label }}</td><td>{{ row.subject }}<br>{{ row.item }}{% if row.possibleDuplicate is sameas true %}<div class="flash err">Possible duplicate escrow — reconcile before signing.</div>{% endif %}{% if row.payload %}<pre class="payload-box">{{ row.payload }}</pre>{% endif %}</td><td>{{ row.amount or '' }} {{ row.currency or '' }}<br>{{ row.beneficiary or '' }} {{ row.account or '' }} {{ row.bank or '' }}</td></tr>{% endfor %}</table>
<form method="post" action="{{ url_for('bulk_confirm', batch_id=batch.id) }}">
<input type="hidden" name="token" value="{{ batch_token }}">
<label>Reason<input name="reason" required maxlength="500"></label>
<label>Adopt your signature (typed name)<input name="typed_signature" required maxlength="200" placeholder="{{ user.name }}"></label>
<label><input type="checkbox" name="consent" value="yes" required> I confirm these exact selections in my own authenticated identity.</label>
<button class="btn primary" type="submit">Confirm selected actions once</button></form>
{% else %}
<table><tr><th>Item</th><th>Result</th></tr>{% for row in batch.results %}<tr><td>{{ row.item }}</td><td>{{ row.status }} · {{ row.message }}</td></tr>{% endfor %}</table>
{% if batch.status == 'processing' %}<p>Processing or interrupted. Results not yet recorded are unconfirmed; do not blindly resubmit.</p>{% endif %}
{% endif %}
{% else %}
<form id="bulk-selection" data-limit="{{ max_items }}" action="{{ url_for('bulk_review') }}" method="post"><table><tr><th>Select one action per item</th><th>Request</th><th>Value / beneficiary</th></tr>
{% for row in actions %}<tr><td><input type="checkbox" name="selection" value="{{ row.token }}" data-source="{{ row.source }}" data-duplicate="{{ 'true' if row.possibleDuplicate is sameas true else 'false' }}" aria-label="{{ row.label }} {{ row.item }}">{{ row.label }}</td><td>{{ row.subject }}<br>{{ row.item }}{% if row.possibleDuplicate is sameas true %}<div class="flash err">Possible duplicate escrow — reconcile before signing.</div>{% endif %}</td><td>{{ row.amount or '' }} {{ row.currency or '' }}<br>{{ row.beneficiary or '' }} {{ row.account or '' }} {{ row.bank or '' }}</td></tr>{% else %}<tr><td colspan="3">No currently authorized actions returned. Check your identity, signer designation and source-service configuration.</td></tr>{% endfor %}</table>
{% if actions %}
<p id="bulk-selection-count" role="status" aria-live="polite">Select 1–{{ max_items }} distinct items per batch.</p>
<button type="button" class="btn" id="bulk-select-all">Select all unflagged primary actions (up to {{ max_items }})</button>
<button type="button" class="btn" id="bulk-clear">Clear selection</button>
<button class="btn primary" type="submit">Review selected items</button>
{% else %}
<p>No eligible items can be submitted. Return to Pending to inspect the reason for each escrow.</p>
{% endif %}</form>
{% if actions %}<script>
(() => {
    const form = document.getElementById('bulk-selection');
    const fields = Array.from(form.querySelectorAll('input[name=selection]'));
    const limit = Number(form.dataset.limit);
    const status = document.getElementById('bulk-selection-count');
    const selected = () => fields.filter(field => field.checked);
    const update = (message = '') => {
        status.textContent = selected().length + ' / ' + limit + ' selected. ' + message;
    };
    document.getElementById('bulk-select-all').addEventListener('click', () => {
        const seen = new Set();
        fields.forEach(field => {
            field.checked = field.dataset.duplicate !== 'true' &&
                !seen.has(field.dataset.source) && seen.size < limit;
            if (field.checked) seen.add(field.dataset.source);
        });
        update('Flagged duplicates are excluded from select-all. Review any remaining items in a separate batch.');
    });
    document.getElementById('bulk-clear').addEventListener('click', () => {
        fields.forEach(field => { field.checked = false; });
        update();
    });
    fields.forEach(field => field.addEventListener('change', () => {
        if (field.checked) {
            const others = selected().filter(item => item !== field);
            if (others.some(item => item.dataset.source === field.dataset.source)) {
                field.checked = false;
                update('Choose only one action per item.');
                return;
            }
            if (others.length >= limit) {
                field.checked = false;
                update('Batch limit reached. Review this batch before selecting more items.');
                return;
            }
        }
        update();
    }));
    form.addEventListener('submit', event => {
        const items = selected();
        if (!items.length || items.length > limit ||
            new Set(items.map(item => item.dataset.source)).size !== items.length) {
            event.preventDefault();
            update('Select between 1 and ' + limit + ' distinct items.');
        }
    });
    update();
})();
</script>{% endif %}
{% endif %}<a class="btn" href="{{ url_for('dashboard') }}">Return to Inbox</a> <a class="btn" href="{{ url_for('dashboard', tab='pending') }}">Return to Pending</a></div>
"""


@app.get("/bulk")
def bulk_actions():
    user = _current_user()
    if not user["sub"] or not user["email"]:
        abort(403)
    catalog, unavailable = _bulk_catalog(user)
    actions = [
        {
            **row,
            "token": _forms().dumps(
                [user["sub"], row["kind"], row["item"], row["revision"]]
            ),
        }
        for row in catalog.values()
    ]
    return _page(
        "Bulk actions",
        _BULK_BODY,
        actions=actions,
        max_items=BULK_MAX_ITEMS,
        batch=None,
        queue_unavailable=unavailable,
    )


@app.post("/bulk/review")
def bulk_review():
    user = _current_user()
    selections = request.form.getlist("selection")
    if not user["sub"]:
        abort(400)
    if not 0 < len(selections) <= BULK_MAX_ITEMS:
        abort(400, f"Select between 1 and {BULK_MAX_ITEMS} distinct items per batch.")
    catalog, unavailable = _bulk_catalog(user)
    items, seen = [], set()
    for token in selections:
        try:
            sub, kind, identity, revision = _forms().loads(token, max_age=600)
        except (BadData, ValueError, TypeError):
            abort(403)
        row = catalog.get(kind + ":" + identity)
        source = kind.split("-")[0] + ":" + identity
        if (
            sub != user["sub"]
            or not row
            or row["revision"] != revision
            or source in seen
        ):
            abort(
                409, "Selection changed or duplicates another action; reload and review"
            )
        seen.add(source)
        items.append(row)
    batch = STORE.create_batch(user["sub"], items)
    token = _forms().dumps([user["sub"], "batch", batch["id"], batch["createdAt"]])
    return _page(
        "Confirm bulk actions",
        _BULK_BODY,
        batch=batch,
        batch_token=token,
        queue_unavailable=unavailable,
    )


@app.post("/bulk/<batch_id>/confirm")
def bulk_confirm(batch_id):
    user = _current_user()
    try:
        sub, kind, identity, created = _forms().loads(
            request.form.get("token", ""), max_age=600
        )
        batch = STORE.get_batch(batch_id, user["sub"])
    except (BadData, ValueError, TypeError, StoreError):
        abort(403)
    if (
        sub != user["sub"]
        or kind != "batch"
        or identity != batch_id
        or created != batch["createdAt"]
    ):
        abort(403)
    reason = request.form.get("reason", "").strip()
    typed = request.form.get("typed_signature", "").strip()
    if (
        not 0 < len(reason) <= 500
        or not 0 < len(typed) <= 200
        or request.form.get("consent") != "yes"
    ):
        abort(400)
    catalog, _ = _bulk_catalog(user)
    try:
        STORE.claim_batch(batch_id, user["sub"])
    except StoreError:
        return redirect(url_for("bulk_result", batch_id=batch_id))
    for item in batch["items"]:
        status, message = (
            "UNCONFIRMED",
            "Outcome unavailable; inspect source before retrying",
        )
        try:
            current = catalog.get(item["key"])
            if not current or current != item:
                status, message = "SKIPPED", "Request or authority changed since review"
            else:
                accepted, message = _apply_bulk_item(user, item, reason, typed)
                status = "RECORDED" if accepted else "UNCONFIRMED"
        except Exception:
            log.exception(
                "Bulk action failed; batch=%s kind=%s", batch_id, item["kind"]
            )
        result = {
            "item": item["item"],
            "kind": item["kind"],
            "status": status,
            "message": message,
            "reason": reason,
            "actor": user["email"],
            "timestampUtc": _now_iso(),
            "correlationId": batch_id,
            "causationId": item["key"],
            "eventType": "SigningBulkItemResult",
        }
        STORE.record_batch_result(batch_id, user["sub"], result)
        log.info(
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k not in ("reason", "message", "actor")
                }
            )
        )
    return redirect(url_for("bulk_result", batch_id=batch_id))


@app.get("/bulk/<batch_id>")
def bulk_result(batch_id):
    try:
        batch = STORE.get_batch(batch_id, _current_user()["sub"])
    except StoreError:
        abort(404)
    return _page(
        "Bulk action results", _BULK_BODY, batch=batch, queue_unavailable=False
    )


@app.post("/pending/approve")
def approve_pending():
    user = _current_user()
    actor = approval_policy.operator(user)
    if not actor:
        abort(403)
    try:
        sub, kind, item, revision = _forms().loads(
            request.form.get("token", ""), max_age=600
        )
    except (BadData, ValueError, TypeError):
        abort(403)
    if sub != user["sub"]:
        abort(403)
    reason = request.form.get("reason", "").strip()
    if not 0 < len(reason) <= 500:
        abort(400)
    if kind == "envelope":
        try:
            STORE.approve_pending(
                envelope_id=item,
                actor=actor,
                reason=reason,
                revision=revision,
                correlation_id=_correlation_id(),
            )
        except StoreError:
            abort(409)
    else:
        if kind == "escrow":
            current, queue = _escrow_item(item, user)
            if current is None or current.get("revision") != revision:
                abort(409, "Escrow changed since review. Refresh before retrying.")
            legs = escrow_signoff.eligible_legs(
                current,
                escrow_signoff.caller_role(queue),
                user.get("name") or "",
                (queue or {}).get("callerSignerId"),
            )
            if not escrow_signoff.escrow_override_eligible(current, legs):
                abort(403, "Escrow sign-off and override require separation of actors.")
        proof = approval_policy.portal_proof(user, kind, item, revision, reason)
        if not escrow_signoff.approve_internal(user, proof):
            abort(409, "Approval could not be confirmed. Refresh before retrying.")
    flash("Internal approval recorded in your name.", "ok")
    return redirect(url_for("dashboard", tab="pending"))


@app.post("/api/internal-approval/queue")
def agent_pending():
    body = request.get_json()
    proof = body.get("proof") if isinstance(body, dict) else None
    try:
        claims = approval_policy.agent_approval(proof, "queue", "pending", read=True)
        if claims["revision"] != "current":
            abort(403)
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        abort(403)
    rows = [
        {
            "item": env["id"],
            "kind": "envelope",
            "revision": approval_policy.envelope_revision(env),
            "payloadSha256": env["payloadSha256"],
        }
        for env in STORE.list_envelopes()
        if approval_policy.reviewable(env)
    ]
    return jsonify(items=rows)


@app.post("/api/internal-approval/<kind>/<item>")
def agent_approve(kind, item):
    # The authenticated transport alone is insufficient. Require a signed verdict.
    if kind not in ("envelope", "escrow", "workflow"):
        abort(404)
    body = request.get_json()
    proof = body.get("proof") if isinstance(body, dict) else None
    try:
        claims = approval_policy.agent_approval(proof, kind, item)
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        abort(403)
    if kind == "envelope":
        try:
            STORE.approve_pending(
                envelope_id=item,
                actor=approval_policy.AGENT,
                revision=claims["revision"],
                reason=claims["reason"],
                evidence=claims["evidence"],
                correlation_id=claims["jti"],
            )
        except StoreError:
            abort(409)
    elif not escrow_signoff.approve_internal(_current_user(), proof):
        abort(409)
    return jsonify(approved=True, actor=approval_policy.AGENT)


@app.route("/envelope/new", methods=["GET", "POST"])
def new_envelope():
    user = _current_user()
    if request.method == "GET":
        return _page("New Envelope", _NEW_ENVELOPE_BODY, user=user)

    subject = request.form.get("subject", "")
    message = request.form.get("message", "")
    payload = request.form.get("payload", "")
    signer_emails = [
        e.strip()
        for e in (request.form.get("signers", "") or "").split(",")
        if e.strip()
    ]
    signers = [{"email": e} for e in signer_emails]

    try:
        proposed = json.loads(payload)
    except (ValueError, TypeError):
        proposed = None
    if (
        isinstance(proposed, dict)
        and proposed.get("kind") == "QUORUM_REQUEST_PROJECTION"
    ):
        flash(
            "Quorum requests must be published by the authorized request projector.",
            "err",
        )
        return _page("New Envelope", _NEW_ENVELOPE_BODY, user=user), 400

    creator_sig = None
    typed = (request.form.get("creator_signature") or "").strip()
    if typed:
        ts = _now_iso()
        creator_sig = {
            "method": "typed",
            "value": typed,
            "payloadSha256": payload_digest(payload),
            "signedAt": ts,
            "signer": {"email": user["email"], "name": user["name"]},
            "signatureDigest": signature_digest(
                payload_sha256=payload_digest(payload),
                signer_email=user["email"],
                method="typed",
                value=typed,
                ts=ts,
            ),
        }

    try:
        env = STORE.create_envelope(
            subject=subject,
            payload=payload,
            created_by={"name": user["name"], "email": user["email"]},
            signers=signers,
            message=message,
            creator_signature=creator_sig,
        )
    except StoreError as exc:
        flash(str(exc), "err")
        return _page("New Envelope", _NEW_ENVELOPE_BODY, user=user), 400

    flash(f"Envelope {env['id']} sent to {len(env['signers'])} signer(s).", "ok")
    return redirect(url_for("envelope_detail", envelope_id=env["id"]))


@app.route("/envelope/<envelope_id>")
def envelope_detail(envelope_id: str):
    user = _current_user()
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)
    is_creator = (env.get("createdBy") or {}).get("email", "").lower() == user["email"]
    is_party = _is_party(env, user["email"])
    can_review = (
        approval_policy.operator(user)
        and approval_policy.reviewable(env)
        and not _is_signer_pending(env, user["email"])
    )
    if not is_party and not can_review:
        abort(403)
    try:
        chain = STORE.verify_audit_chain(envelope_id)
    except StoreError:
        chain = {"ok": False, "entries": 0}
    quorum = _quorum_context(env, user)
    return _page(
        env["subject"],
        _ENVELOPE_BODY,
        env=env,
        user=user,
        pill=_pill,
        chain=chain,
        form_token=(
            _form_token(
                user, "envelope", envelope_id, approval_policy.envelope_revision(env)
            )
            if can_review and chain["ok"]
            else None
        ),
        quorum=quorum,
        can_sign=quorum is None
        and env.get("status") == "sent"
        and _is_signer_pending(env, user["email"]),
        is_creator=is_creator,
    )


@app.route("/envelope/<envelope_id>/quorum-sign", methods=["POST"])
def quorum_sign_envelope(envelope_id: str):
    """Cast the authoritative Ed25519 quorum vote for a projected request.

    The signature is produced with the signer's sovereign-signing-key-* secret
    fetched from Key Vault via the pod's dedicated workload identity. The key
    is used in memory only; only the signatureB64 is persisted (registry on
    the shared volume + this envelope's audit trail).
    """
    user = _current_user()
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)
    if not _is_party(env, user["email"]):
        abort(403)
    quorum = _quorum_context(env, user)
    if quorum is None:
        abort(404)
    if not quorum.get("canVote"):
        flash("You are not an eligible pending signer for this quorum request.", "err")
        return redirect(url_for("envelope_detail", envelope_id=envelope_id))

    try:
        payload_obj = json.loads(env.get("payload") or "{}")
        request_doc = payload_obj["request"]
        signature = quorum_sign.sign_quorum_request(request_doc, quorum["mySignerId"])
    except quorum_sign.QuorumSignError as exc:
        log.warning(
            "quorum sign failed env=%s signer=%s: %s", envelope_id, user["email"], exc
        )
        flash(f"Quorum signing failed (fail-closed): {exc}", "err")
        return redirect(url_for("envelope_detail", envelope_id=envelope_id))
    except Exception as exc:  # noqa: BLE001
        log.exception("quorum sign unexpected error")
        flash(f"Quorum signing failed: {type(exc).__name__}", "err")
        return redirect(url_for("envelope_detail", envelope_id=envelope_id))

    quorum_sign.registry_add(quorum["requestId"], signature)

    # Also mark the portal envelope signer as signed so the UI reflects it.
    if _is_signer_pending(env, user["email"]):
        ts = _now_iso()
        env_signature = {
            "method": "quorum-ed25519",
            "value": signature["signatureB64"],
            "payloadSha256": env.get("payloadSha256"),
            "signedAt": ts,
            "signer": {"email": user["email"], "name": user["name"]},
            "signatureDigest": signature_digest(
                payload_sha256=env.get("payloadSha256") or "",
                signer_email=user["email"],
                method="quorum-ed25519",
                value=signature["signatureB64"],
                ts=ts,
            ),
            "quorumRequestId": quorum["requestId"],
            "quorumSignerId": quorum["mySignerId"],
        }
        try:
            STORE.record_signature(
                envelope_id=envelope_id,
                signer_email=user["email"],
                signature=env_signature,
                actor_ip=_actor_ip(),
            )
        except StoreError as exc:
            log.warning("envelope signature record failed: %s", exc)

    result = _quorum_context(env, user)
    obtained = bool(
        result and not result.get("unverified") and result["status"]["obtained"]
    )
    flash(
        f"Quorum signature cast as {quorum['mySignerId']} "
        f"(signatureB64 recorded in portal registry). "
        + (
            "QUORUM REACHED in portal registry."
            if obtained
            else "Waiting on remaining signers."
        ),
        "ok",
    )
    return redirect(url_for("envelope_detail", envelope_id=envelope_id))


@app.route("/envelope/<envelope_id>/sign", methods=["POST"])
def sign_envelope(envelope_id: str):
    user = _current_user()
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)

    if not _is_party(env, user["email"]):
        abort(403)
    if (
        _quorum_context(env, user) is not None
        or env.get("status") != "sent"
        or not _is_signer_pending(env, user["email"])
    ):
        abort(409)
    drawn = (request.form.get("drawn_signature") or "").strip()
    typed = (request.form.get("typed_signature") or "").strip()
    if drawn:
        if not drawn.startswith("data:image/") or len(drawn) > 2_000_000:
            flash("Invalid drawn signature payload.", "err")
            return redirect(url_for("envelope_detail", envelope_id=envelope_id))
        method, value = "drawn", drawn
    elif typed:
        method, value = "typed", typed
    else:
        flash("Adopt a signature first — type your name or draw it.", "err")
        return redirect(url_for("envelope_detail", envelope_id=envelope_id))

    # Fail closed: what the signer saw must be what is signed.
    client_hash = request.form.get("payload_sha256", "")
    if client_hash and client_hash != env.get("payloadSha256"):
        flash(
            "Payload changed since you loaded this page — reload and review before signing.",
            "err",
        )
        return redirect(url_for("envelope_detail", envelope_id=envelope_id))

    signature = _build_signature(envelope=env, user=user, method=method, value=value)
    try:
        env = STORE.record_signature(
            envelope_id=envelope_id,
            signer_email=user["email"],
            signature=signature,
            actor_ip=_actor_ip(),
        )
    except StoreError as exc:
        flash(str(exc), "err")
        return redirect(url_for("envelope_detail", envelope_id=envelope_id))

    if env["status"] == "completed":
        flash("Envelope fully signed — all signatures collected.", "ok")
    else:
        remaining = sum(1 for s in env["signers"] if s["status"] == "pending")
        flash(f"Signature recorded. {remaining} signer(s) remaining.", "ok")
    return redirect(url_for("envelope_detail", envelope_id=envelope_id))


@app.route("/envelope/<envelope_id>/decline", methods=["POST"])
def decline_envelope(envelope_id: str):
    user = _current_user()
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)
    if not _is_party(env, user["email"]):
        abort(403)
    if _quorum_context(env, user) is not None:
        abort(409)
    try:
        STORE.record_decline(
            envelope_id=envelope_id,
            signer_email=user["email"],
            reason=request.form.get("reason", ""),
            actor_ip=_actor_ip(),
        )
        flash("Envelope declined.", "ok")
    except StoreError as exc:
        flash(str(exc), "err")
    return redirect(url_for("envelope_detail", envelope_id=envelope_id))


@app.route("/envelope/<envelope_id>/void", methods=["POST"])
def void_envelope(envelope_id: str):
    user = _current_user()
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)
    if not _is_party(env, user["email"]):
        abort(403)
    if _quorum_context(env, user) is not None:
        abort(409)
    try:
        STORE.void_envelope(
            envelope_id=envelope_id,
            actor_email=user["email"],
            reason=request.form.get("reason", ""),
        )
        flash("Envelope voided.", "ok")
    except StoreError as exc:
        flash(str(exc), "err")
    return redirect(url_for("envelope_detail", envelope_id=envelope_id))


# ---------------------------------------------------------------------------
# Escrow settlement sign-off (dual Treasury/Legal legs via KoreNet API)
# ---------------------------------------------------------------------------


def _escrow_item(escrow_id: str, user: dict):
    """Locate an escrow in the sign-off queue. Returns (item, queue) or (None, queue)."""
    queue = escrow_signoff.fetch_queue(user)
    groups = escrow_signoff.split_queue(queue, user)
    for item in groups["complete"] + groups["pending"] + groups["inbox"]:
        if item.get("escrowId") == escrow_id:
            return item, queue
    return None, queue


@app.route("/escrow/<escrow_id>")
def escrow_detail(escrow_id: str):
    user = _current_user()
    item, queue = _escrow_item(escrow_id, user)
    in_queue = item is not None and not escrow_signoff.terminal(item)
    if item is None:
        # Fully-signed / completed escrows leave the sign-off queue — fall back
        # to the settlement status endpoint so the page still renders instead
        # of 404ing after the final signature redirect.
        status = escrow_signoff.fetch_status(escrow_id, user)
        if status:
            item = escrow_signoff.status_to_item(status)
    if item is None:
        abort(404)
    role = escrow_signoff.caller_role(queue)
    legs = (
        escrow_signoff.eligible_legs(
            item, role, user.get("name") or "", (queue or {}).get("callerSignerId")
        )
        if in_queue
        else []
    )
    done = bool(item.get("treasurySigned")) and bool(item.get("legalSigned"))
    form_token = (
        _form_token(user, "escrow", escrow_id, item.get("revision"))
        if in_queue and escrow_signoff.escrow_override_eligible(item, legs)
        else None
    )
    return _page(
        f"Escrow {escrow_id[:14]}",
        _ESCROW_DETAIL_BODY,
        item=item,
        user=user,
        pill=_pill,
        legs=legs,
        form_token=form_token,
        pending_explanations=escrow_signoff.pending_explanations(
            item,
            in_queue=in_queue,
            legs=legs,
            role=role,
            reviewer=approval_policy.operator(user),
            key_ready=approval_policy.portal_approval_key_ready(),
            form_ready=bool(form_token),
        ),
        done=done,
        in_queue=in_queue,
        escrow_role=role,
    )


@app.route("/escrow/<escrow_id>/sign", methods=["POST"])
def escrow_sign(escrow_id: str):
    user = _current_user()
    leg = (request.form.get("leg") or "").strip()
    item, queue = _escrow_item(escrow_id, user)
    if item is None:
        abort(404)
    role = escrow_signoff.caller_role(queue)
    allowed = escrow_signoff.eligible_legs(
        item, role, user.get("name") or "", (queue or {}).get("callerSignerId")
    )
    if leg not in allowed:
        flash(
            "That leg is not available for you to sign — check your roster "
            "designation, whether it is already signed, or the distinct-signer rule.",
            "err",
        )
        return redirect(url_for("escrow_detail", escrow_id=escrow_id))
    outcome = escrow_signoff.sign_off(user, escrow_id, leg)
    if outcome["ok"]:
        leg_name = "Treasury" if leg == "Treasury_Signer" else "Legal"
        flash(
            f"{leg_name} leg signed for escrow {escrow_id} — signature recorded by KoreNet.",
            "ok",
        )
    else:
        flash(f"Sign-off failed: {outcome['error']}", "err")
    return redirect(url_for("escrow_detail", escrow_id=escrow_id))


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------


@app.route("/api/envelopes", methods=["POST"])
def api_create_envelope():
    user = _current_user()
    if not user["email"]:
        abort(403)
    if not request.is_json:
        return jsonify({"error": "application/json required"}), 415
    if request.content_length is None or request.content_length > 262144:
        return (
            jsonify({"error": "request must have a bounded body of at most 256 KiB"}),
            413,
        )
    spec = request.get_json(silent=True)
    allowed = {"subject", "payload", "message", "signers", "quorum_size"}
    key = request.headers.get("Idempotency-Key", "").strip()
    if not isinstance(spec, dict) or set(spec) - allowed or not key:
        return (
            jsonify({"error": "valid envelope fields and Idempotency-Key required"}),
            400,
        )
    if not all(
        isinstance(spec.get(k, ""), str) for k in ("subject", "payload", "message")
    ):
        return jsonify({"error": "subject, payload and message must be strings"}), 400
    signers = spec.get("signers")
    if (
        not isinstance(signers, list)
        or not 1 <= len(signers) <= 100
        or any(
            not isinstance(s, dict)
            or set(s) - {"email", "name", "order"}
            or not isinstance(s.get("email"), str)
            or not isinstance(s.get("name", ""), str)
            or ("order" in s and (type(s["order"]) is not int or s["order"] < 1))
            for s in signers
        )
    ):
        return jsonify({"error": "one to 100 valid signers required"}), 400
    if "quorum_size" in spec and type(spec["quorum_size"]) is not int:
        return jsonify({"error": "quorum_size must be an integer"}), 400
    try:
        env = STORE.create_envelope(
            **spec,
            created_by={"email": user["email"], "name": user["name"]},
            idempotency_key=key,
        )
    except StoreError as exc:
        status = 409 if "idempotency key already used" in str(exc) else 400
        return jsonify({"error": str(exc)}), status
    cid = _correlation_id()
    log.info("envelope submission accepted id=%s correlationId=%s", env["id"], cid)
    return jsonify(
        {
            "id": env["id"],
            "status": env["status"],
            "reviewPath": url_for("envelope_detail", envelope_id=env["id"]),
            "correlationId": cid,
            "causationId": key,
            "timestampUtc": _now_iso(),
            "eventType": "signing.envelope.submitted",
        }
    )


@app.route("/api/envelopes")
def api_envelopes():
    user = _current_user()
    scope = request.args.get("scope", "mine")
    if scope in ("outstanding", "inbox", "pending", "outbox", "complete"):
        envs = _envelope_queues(user)["inbox" if scope == "outstanding" else scope]
    elif scope == "sent":
        envs = STORE.created_by(user["email"])
    else:
        # "mine" = created by me OR addressed to me
        mine = {e["id"]: e for e in STORE.created_by(user["email"])}
        for e in STORE.list_envelopes():
            if any(s["email"].lower() == user["email"] for s in e.get("signers", [])):
                mine[e["id"]] = e
        envs = sorted(mine.values(), key=lambda e: e.get("createdAt", ""), reverse=True)
    return jsonify({"envelopes": envs, "count": len(envs)})


@app.route("/api/envelopes/<envelope_id>")
def api_envelope(envelope_id: str):
    user = _current_user()
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)
    is_party = (env.get("createdBy") or {}).get("email", "").lower() == user[
        "email"
    ] or any(s["email"].lower() == user["email"] for s in env.get("signers", []))
    if not is_party:
        abort(403)
    return jsonify(env)


@app.route("/api/envelopes/<envelope_id>/audit/verify")
def api_verify_audit(envelope_id: str):
    try:
        return jsonify(STORE.verify_audit_chain(envelope_id))
    except StoreError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404


@app.route("/api/envelopes/<envelope_id>/verify-stamp", methods=["POST"])
def api_verify_stamp(envelope_id: str):
    """Ask sovereign-signing MCP to verify a signer's sovereign stamp."""
    env = STORE.get(envelope_id)
    if env is None:
        abort(404)
    signer_email = request.form.get("signer", "")
    sig = next(
        (
            s.get("signature")
            for s in env.get("signers", [])
            if s["email"] == signer_email
        ),
        None,
    )
    if not sig:
        return jsonify({"verified": False, "reason": "no signature for signer"}), 404
    stamp = sig.get("sovereignStamp") or {}
    result = signing_mcp.client().verify_signature(
        payload_sha256=env["payloadSha256"],
        signature=stamp.get("signature", sig["signatureDigest"]),
        correlation_id=_correlation_id(),
    )
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
