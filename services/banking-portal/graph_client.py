"""
KoreNet Banking Portal — Microsoft Graph API client
====================================================

Talks to Microsoft Graph using the same Azure AD app registration that
underpins M365 OAuth login (``AZURE_CLIENT_ID``, ``AZURE_CLIENT_SECRET``,
``AZURE_TENANT_ID``). Client-credentials flow → ``.default`` scope.

Used for:
  - Sending Teams channel messages to the MSTeamsNotification fleet
  - Sending mail from bryan@korenet.cloud / ops@korenet.cloud
  - Looking up users in the tenant for the AI flyout / ticketing
    assignment dropdown

Channel IDs come from the ``teams-secrets`` k8s secret:
  TEAMS_TEAM_ID, TEAMS_OPS_CHANNEL_ID, TEAMS_TREASURY_CHANNEL_ID,
  TEAMS_COMPLIANCE_CHANNEL_ID, TEAMS_BANK_ESCALATIONS_CHANNEL_ID

Endpoints:
  GET  /api/graph/health
  POST /api/graph/teams/post     {channel: "ops|treasury|compliance|bank-escalations", message, html?}
  POST /api/graph/mail/send      {from: "bryan|ops", to:[...], subject, body, html?}
  GET  /api/graph/users          search?q=<query>
"""

from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

import requests
from flask import Blueprint, jsonify, request
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.graph")

bp = Blueprint("graph", __name__, url_prefix="/api/graph")


_TENANT = os.environ.get("AZURE_TENANT_ID", "")
_CLIENT_ID = os.environ.get("AZURE_CLIENT_ID", "")
_CLIENT_SEC = os.environ.get("AZURE_CLIENT_SECRET", "")
_TEAM_ID = os.environ.get("TEAMS_TEAM_ID", "")
_CHANNELS = {
    "ops": os.environ.get("TEAMS_OPS_CHANNEL_ID", ""),
    "treasury": os.environ.get("TEAMS_TREASURY_CHANNEL_ID", ""),
    "compliance": os.environ.get("TEAMS_COMPLIANCE_CHANNEL_ID", ""),
    "bank-escalations": os.environ.get("TEAMS_BANK_ESCALATIONS_CHANNEL_ID", ""),
}
_MAIL_FROM = {
    "bryan": "bryan@korenet.cloud",
    "ops": "ops@korenet.cloud",
}


_TOKEN_LOCK = threading.Lock()
_TOKEN_CACHE: Dict[str, Any] = {"access_token": "", "expires_at": 0}


def _get_token() -> str:
    """Client-credentials grant against AAD. Cached until 60s before expiry."""
    if not (_TENANT and _CLIENT_ID and _CLIENT_SEC):
        return ""
    with _TOKEN_LOCK:
        if (
            _TOKEN_CACHE["access_token"]
            and _TOKEN_CACHE["expires_at"] > time.time() + 60
        ):
            return _TOKEN_CACHE["access_token"]
        url = f"https://login.microsoftonline.com/{_TENANT}/oauth2/v2.0/token"
        resp = requests.post(
            url,
            data={
                "client_id": _CLIENT_ID,
                "client_secret": _CLIENT_SEC,
                "grant_type": "client_credentials",
                "scope": "https://graph.microsoft.com/.default",
            },
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json()
        _TOKEN_CACHE["access_token"] = payload["access_token"]
        _TOKEN_CACHE["expires_at"] = time.time() + int(payload.get("expires_in", 3600))
        return _TOKEN_CACHE["access_token"]


def _graph(method: str, path: str, body: Any = None) -> Dict[str, Any]:
    try:
        token = _get_token()
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": f"token_error: {exc}"}
    if not token:
        return {"status": "absent", "reason": "AZURE_* env vars not set"}

    url = f"https://graph.microsoft.com/v1.0{path}"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    try:
        resp = requests.request(method, url, json=body, headers=headers, timeout=15)
    except requests.exceptions.RequestException as exc:
        return {"status": "error", "error": str(exc)[:200]}

    if resp.status_code in (200, 201, 202):
        try:
            return {"status": "ok", "data": resp.json()}
        except ValueError:
            return {"status": "ok", "data": {}}
    if resp.status_code == 204:
        return {"status": "ok", "data": {}}
    return {"status": "error", "http": resp.status_code, "body": resp.text[:500]}


# ── HTTP endpoints ──────────────────────────────────────────────────────


@bp.route("/health", methods=["GET"])
def graph_health():
    return jsonify(
        {
            "tenant_configured": bool(_TENANT and _CLIENT_ID and _CLIENT_SEC),
            "team_id_set": bool(_TEAM_ID),
            "channels": {k: bool(v) for k, v in _CHANNELS.items()},
            "mailboxes": list(_MAIL_FROM),
        }
    )


@bp.route("/teams/post", methods=["POST"])
@enforce_omega_full("LICK")
def graph_teams_post():
    body = request.get_json(silent=True) or {}
    channel = body.get("channel", "ops")
    message = body.get("message", "")
    html = body.get("html")
    if not message:
        return jsonify({"error": "message required"}), 400
    channel_id = _CHANNELS.get(channel, "")
    if not (_TEAM_ID and channel_id):
        return (
            jsonify(
                {
                    "status": "absent",
                    "reason": f"TEAMS_TEAM_ID or channel '{channel}' not configured",
                }
            ),
            412,
        )

    content_type = "html" if html else "text"
    content = html if html else message
    result = _graph(
        "POST",
        f"/teams/{_TEAM_ID}/channels/{channel_id}/messages",
        {"body": {"contentType": content_type, "content": content}},
    )

    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    audit_anchor.write(
        "teams_post",
        {"channel": channel, "message": message[:200], "result": result.get("status")},
        correlation_id=corr,
    )
    return jsonify(result)


@bp.route("/mail/send", methods=["POST"])
@enforce_omega_full("LICK")
def graph_mail_send():
    body = request.get_json(silent=True) or {}
    sender_key = body.get("from", "ops")
    to: List[str] = body.get("to", [])
    subject = body.get("subject", "")
    text_body = body.get("body", "")
    html = body.get("html")
    sender = _MAIL_FROM.get(sender_key)
    if not (sender and to and subject and (text_body or html)):
        return jsonify({"error": "from, to, subject and body|html required"}), 400

    content_type = "HTML" if html else "Text"
    content = html if html else text_body
    payload = {
        "message": {
            "subject": subject,
            "body": {"contentType": content_type, "content": content},
            "toRecipients": [{"emailAddress": {"address": addr}} for addr in to],
        },
        "saveToSentItems": True,
    }
    result = _graph("POST", f"/users/{sender}/sendMail", payload)
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    audit_anchor.write(
        "mail_send",
        {"from": sender, "to": to, "subject": subject, "result": result.get("status")},
        correlation_id=corr,
    )
    return jsonify(result)


@bp.route("/users", methods=["GET"])
@enforce_omega_full("LICK")
def graph_users():
    q = request.args.get("q", "").strip()
    path = "/users" + (f'?$search="displayName:{q}" OR "mail:{q}"' if q else "?$top=50")
    return jsonify(_graph("GET", path))


__all__ = ["bp"]
