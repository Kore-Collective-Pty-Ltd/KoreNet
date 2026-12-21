"""KoreNet Universal M365 Approval Engine client.

Thin, fail-closed client for the authoritative approval workflow service in
Teams.Integration.Module (teams.korenet.cloud / api/teams/m365-approvals).

Authentication: the client mints a short-lived KoreNet service JWT
(HS256, iss ``korenet.cloud``, aud ``teams.korenet.cloud``) from
``KORENET_JWT_SECRET`` — the same secret the Teams service already mounts —
so no new credential is required. When that is unavailable it falls back to
the shared ``KORENET_AGENT_AUTH_KEY`` presented in ``X-Agent-Auth-Key``.
Missing configuration fails closed with 503.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger("korenet.m365_approval_client")

DEFAULT_BASE_URL = "https://teams.korenet.cloud"
_TIMEOUT_SECONDS = 30


class M365ApprovalClientError(Exception):
    """Raised when the approval engine rejects or cannot be reached."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class M365ApprovalNotConfiguredError(Exception):
    """Raised when required client configuration is absent (fail closed)."""


def _base_url() -> str:
    return (
        os.environ.get("KORENET_TEAMS_INTEGRATION_BASE_URL", DEFAULT_BASE_URL).strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")


def _service_jwt() -> str:
    secret = os.environ.get("KORENET_JWT_SECRET", "").strip()
    if not secret:
        raise M365ApprovalNotConfiguredError(
            "KORENET_JWT_SECRET is not configured — M365 approval calls fail closed"
        )
    import jwt

    now = int(time.time())
    return jwt.encode(
        {
            "iss": "korenet.cloud",
            "aud": "teams.korenet.cloud",
            "sub": "korenet-agent-service",
            "iat": now,
            "nbf": now - 30,
            "exp": now + 300,
            "jti": uuid.uuid4().hex,
        },
        secret,
        algorithm="HS256",
    )


def _agent_key() -> str:
    return os.environ.get("KORENET_AGENT_AUTH_KEY", "").split(",")[0].strip()


def _auth_headers() -> Dict[str, str]:
    """Primary credential: the shared agent key (validated identically on the
    engine side). Falls back to a KoreNet service JWT when no key is mounted."""
    key = _agent_key()
    if key:
        return {"X-Agent-Auth-Key": key}
    if os.environ.get("KORENET_JWT_SECRET", "").strip():
        return {"Authorization": f"Bearer {_service_jwt()}"}
    raise M365ApprovalNotConfiguredError(
        "Neither KORENET_AGENT_AUTH_KEY nor KORENET_JWT_SECRET is configured "
        "— M365 approval calls fail closed"
    )


def _call(
    method: str,
    path: str,
    correlation_id: str,
    json_body: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    url = f"{_base_url()}{path}"
    headers = {
        "X-Correlation-ID": correlation_id,
        "Accept": "application/json",
        **_auth_headers(),
    }
    try:
        response = requests.request(
            method,
            url,
            json=json_body,
            headers=headers,
            timeout=_TIMEOUT_SECONDS,
        )
    except M365ApprovalNotConfiguredError:
        raise
    except requests.RequestException as exc:
        logger.error("M365 approval engine unreachable: %s", type(exc).__name__)
        raise M365ApprovalClientError(502, "Approval engine unreachable") from exc

    if response.status_code >= 400:
        detail = "Approval engine rejected the request"
        try:
            detail = str(response.json().get("error") or detail)[:300]
        except ValueError:
            pass
        raise M365ApprovalClientError(response.status_code, detail)
    try:
        return response.json() if response.content else {}
    except ValueError as exc:
        raise M365ApprovalClientError(502, "Approval engine returned an invalid response") from exc


def create_approval(spec: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
    """Create an approval request; delivers actionable Teams cards."""
    return _call("POST", "/api/teams/m365-approvals", correlation_id, spec)


def get_approval(id_or_reference: str, correlation_id: str) -> Dict[str, Any]:
    """Fetch approval workflow state by id or KAPR reference."""
    return _call("GET", f"/api/teams/m365-approvals/{id_or_reference}", correlation_id)


def get_audit(id_or_reference: str, correlation_id: str) -> Dict[str, Any]:
    """Fetch the hash-chained audit trail for a request."""
    return _call(
        "GET", f"/api/teams/m365-approvals/{id_or_reference}/audit", correlation_id
    )


def delegate_approval(
    id_or_reference: str,
    approver_aad_id: str,
    delegate_aad_id: str,
    delegate_display_name: str,
    correlation_id: str,
) -> Dict[str, Any]:
    return _call(
        "POST",
        f"/api/teams/m365-approvals/{id_or_reference}/delegate",
        correlation_id,
        {
            "approverAadId": approver_aad_id,
            "delegateAadId": delegate_aad_id,
            "delegateDisplayName": delegate_display_name,
        },
    )


def revoke_approval(
    id_or_reference: str, reason: str, correlation_id: str
) -> Dict[str, Any]:
    return _call(
        "POST",
        f"/api/teams/m365-approvals/{id_or_reference}/revoke",
        correlation_id,
        {"reason": reason},
    )


def cancel_approval(
    id_or_reference: str, reason: str, correlation_id: str
) -> Dict[str, Any]:
    return _call(
        "POST",
        f"/api/teams/m365-approvals/{id_or_reference}/cancel",
        correlation_id,
        {"reason": reason},
    )


def deliver_card(
    card: Dict[str, Any],
    team_id: Optional[str],
    channel_id: Optional[str],
    fallback_text: str,
    correlation_id: str,
) -> Dict[str, Any]:
    """Post an arbitrary Adaptive Card to a Teams channel via Graph."""
    return _call(
        "POST",
        "/api/teams/m365-approvals/deliver-card",
        correlation_id,
        {
            "teamId": team_id,
            "channelId": channel_id,
            "card": card,
            "fallbackText": fallback_text,
        },
    )


def new_correlation_id() -> str:
    return str(uuid.uuid4())
