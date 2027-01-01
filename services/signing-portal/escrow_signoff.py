"""Escrow settlement dual sign-off bridge for the signing portal.

Surfaces the KoreNet escrow sign-off queue (Treasury/Legal legs) on
signing.korenet.cloud so roster signers can execute sign-offs under their
M365-authenticated identity.

Trust model: the portal mints a short-lived HS256 KoreNet JWT carrying the
signed-in user's email — the same credential contract ``/auth/jwt`` already
accepts — and calls the KoreNet API. The API's escrow signer roster
(``EscrowSignerRoster`` / ``EscrowSettlementService.AuthorizeSigner``) performs
the real authorization: roster membership, leg designation, and the
distinct-signer rule are all enforced server-side. This module never asserts
an identity the session did not authenticate, and never fabricates a result —
upstream failures are returned as errors, not swallowed.

Env:
  ``KORENET_API_BASE``    — API base URL (default https://api.korenet.cloud)
  ``KORENET_JWT_SECRET``  — HS256 signing secret (already present for /auth/jwt)
  ``KORENET_JWT_ISSUER``  — default ``korenet.cloud``
  ``KORENET_JWT_AUDIENCE``— default ``api.korenet.cloud``
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional

import approval_policy
import requests

log = logging.getLogger("signing-portal.escrow")

_TIMEOUT = float(os.environ.get("KORENET_API_TIMEOUT", "30"))


def _api_base() -> str:
    return (os.environ.get("KORENET_API_BASE") or "https://api.korenet.cloud").rstrip(
        "/"
    )


def _jwt_secret() -> str:
    return (os.environ.get("KORENET_JWT_SECRET") or "").strip()


def configured() -> bool:
    return bool(_jwt_secret())


def mint_user_token(user: Dict[str, Any], ttl_seconds: int = 300) -> str:
    """Mint a short-lived KoreNet HS256 JWT asserting the session user's email.

    Mirrors the token contract KoreNet.API validates: HS256, UTF-8 secret
    (``base64:`` prefix honoured), iss ``korenet.cloud``, aud ``api.korenet.cloud``.
    """
    import jwt  # PyJWT — already a signing-portal dependency

    secret = _jwt_secret()
    if not secret:
        raise RuntimeError(
            "KORENET_JWT_SECRET not configured — cannot call KoreNet API"
        )
    if secret.startswith("base64:"):
        import base64

        key = base64.b64decode(secret[len("base64:") :])
    else:
        key = secret.encode("utf-8")

    now = int(time.time())
    claims = {
        "iss": os.environ.get("KORENET_JWT_ISSUER") or "korenet.cloud",
        "aud": os.environ.get("KORENET_JWT_AUDIENCE") or "api.korenet.cloud",
        "iat": now,
        "exp": now + ttl_seconds,
        "sub": user.get("sub") or user.get("email") or "",
        "email": user.get("email") or "",
        "preferred_username": user.get("email") or "",
        "name": user.get("name") or "",
    }
    return jwt.encode(claims, key, algorithm="HS256")


def _request(
    method: str, path: str, user: Dict[str, Any], payload: Optional[dict] = None
):
    token = mint_user_token(user)
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    resp = requests.request(
        method,
        f"{_api_base()}{path}",
        headers=headers,
        json=payload,
        timeout=_TIMEOUT,
    )
    return resp


def fetch_queue(user: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """GET the escrow sign-off queue. Returns parsed JSON or None on failure."""
    if not configured():
        return None
    try:
        resp = _request("GET", "/api/escrow-db/settlement/signoff-queue", user)
        if resp.status_code != 200:
            log.warning("signoff-queue HTTP %s: %s", resp.status_code, resp.text[:200])
            return None
        return resp.json()
    except (
        Exception
    ) as exc:  # noqa: BLE001 — read path must degrade, never 500 the dashboard
        log.warning("signoff-queue fetch failed: %s", exc)
        return None


def fetch_status(escrow_id: str, user: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """GET single-escrow settlement status. Returns parsed dict or None."""
    if not configured():
        return None
    try:
        resp = _request(
            "GET",
            f"/api/escrow-db/settlement/status?escrowId={escrow_id}",
            user,
        )
        if resp.status_code != 200:
            log.warning("escrow status HTTP %s for %s", resp.status_code, escrow_id)
            return None
        data = resp.json()
        return data if isinstance(data, dict) and data.get("success") else None
    except Exception as exc:  # noqa: BLE001
        log.warning("escrow status fetch failed for %s: %s", escrow_id, exc)
        return None


def status_to_item(status: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a settlement-status payload into the queue-item shape the
    detail template renders."""
    return {
        "escrowId": status.get("escrowAddress") or status.get("escrowId") or "",
        "purpose": status.get("purpose"),
        "amount": status.get("amount"),
        "currency": status.get("currency"),
        "beneficiaryAccountName": status.get("beneficiaryAccountName"),
        "beneficiaryBankName": status.get("beneficiaryBankName"),
        "uetr": status.get("uetr"),
        "initiatedAt": status.get("initiatedAt"),
        "treasurySigned": bool(status.get("treasurySignerName")),
        "legalSigned": bool(status.get("legalSignerName")),
        "treasurySignerName": status.get("treasurySignerName"),
        "legalSignerName": status.get("legalSignerName"),
        "finalStatus": status.get("finalStatus"),
    }


def sign_off(
    user: Dict[str, Any],
    escrow_id: str,
    leg: str,
    expected_revision: Optional[str] = None,
) -> Dict[str, Any]:
    """POST a sign-off leg to the KoreNet escrow API.

    Returns ``{"ok": bool, "error": str|None, "result": dict|None}``.
    """
    if leg not in ("Treasury_Signer", "Legal_Signer"):
        return {"ok": False, "error": f"invalid leg '{leg}'", "result": None}
    if not configured():
        return {
            "ok": False,
            "error": "KORENET_JWT_SECRET not configured",
            "result": None,
        }
    body = {
        "escrowId": escrow_id,
        "signerName": user.get("name") or user.get("email") or "",
        "signerRole": leg,
        "signerEmail": user.get("email") or "",
        "autoApprove": False,
        "expectedRevision": expected_revision,
    }
    try:
        resp = _request(
            "POST", "/api/escrow/ops/settlement/sign-off", user, payload=body
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"KoreNet API unreachable: {exc}", "result": None}
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:500]}
    if resp.status_code == 200 and isinstance(data, dict) and data.get("success"):
        return {"ok": True, "error": None, "result": data}
    err = ""
    if isinstance(data, dict):
        err = data.get("errorMessage") or data.get("error") or data.get("message") or ""
    if not err:
        err = f"HTTP {resp.status_code}"
    return {
        "ok": False,
        "error": err,
        "result": data if isinstance(data, dict) else None,
    }


def caller_role(queue: Optional[Dict[str, Any]]) -> Optional[str]:
    """The caller's mapped sign-off role from the queue payload."""
    if not queue:
        return None
    return queue.get("callerRole")


# Keep this vocabulary aligned with EscrowStatusController.GetSignOffQueue.
# These are upstream record statuses, not proof of external bank finality.
TERMINAL_STATUSES = frozenset(
    {"SETTLED", "ROLLED_BACK", "ROLLBACK_COMPLETE", "FAILED_ROLLED_BACK"}
)


def terminal(item: Dict[str, Any]) -> bool:
    return str(item.get("finalStatus") or "").strip().upper() in TERMINAL_STATUSES


def escrow_override_eligible(item, legs):
    """Do not offer an internal override to a current or recorded sign-off actor."""
    return (
        item.get("canOverride") is True
        and not terminal(item)
        and not legs
        and item.get("signedByCaller") is not True
    )


def split_queue(
    queue: Optional[Dict[str, Any]], user: Dict[str, Any]
) -> Dict[str, list]:
    """A read-only projection; never mutate or delete upstream records."""
    result = {"inbox": [], "pending": [], "complete": []}
    if not queue:
        return result
    # Outbox includes partial signatures; only terminal records are history.
    active = queue.get("pending")
    if active is None:
        active = queue.get("settlements") or []
    by_id = {}
    # A terminal observation wins over a stale active row with the same ID.
    history = [
        item
        for item in [*(queue.get("outbox") or []), *(queue.get("completed") or [])]
        if isinstance(item, dict) and terminal(item)
    ]
    for item in [*active, *history]:
        if not isinstance(item, dict) or not item.get("escrowId"):
            continue
        key = item["escrowId"]
        old = by_id.get(key)
        if old is None or (terminal(item) and not terminal(old)):
            by_id[key] = item
    role = caller_role(queue)
    signer_id = queue.get("callerSignerId")
    reviewer = approval_policy.operator(user)
    key_ready = bool(reviewer) and approval_policy.portal_approval_key_ready()
    for item in by_id.values():
        if terminal(item):
            result["complete"].append(item)
        else:
            legs = eligible_legs(item, role, user.get("name") or "", signer_id)
            if legs or (
                escrow_override_eligible(item, legs)
                and item.get("revision")
                and reviewer
                and key_ready
            ):
                result["inbox"].append(item)
            else:
                result["pending"].append(item)
    return result


def eligible_legs(
    item: Dict[str, Any],
    role: Optional[str],
    user_name: str,
    signer_id: Optional[str] = None,
) -> List[str]:
    """Legs this caller may attempt, mirroring the API's roster rules.

    The API remains the enforcement point — this only shapes the UI so signers
    are not offered legs that would be rejected (wrong designation, already
    signed, or same-person second leg).
    """
    if (
        terminal(item)
        or item.get("fullySigned") is True
        or (
            item.get("signoffPolicy")
            and item.get("signoffPolicy")
            != "Awaiting verified posting evidence or approval"
        )
        or item.get("finalStatus") in {"RELEASED_PENDING_CREDIT", "SETTLED_INTERNAL"}
    ):
        return []
    legs: List[str] = []
    if not isinstance(item.get("treasurySigned"), bool) or not isinstance(
        item.get("legalSigned"), bool
    ):
        return []
    treasury_signed = item["treasurySigned"]
    legal_signed = item["legalSigned"]
    if not treasury_signed and role in (
        "Owner_Signer",
        "Dual_Signer",
        "Treasury_Signer",
    ):
        legs.append("Treasury_Signer")
    if not legal_signed and role in ("Owner_Signer", "Dual_Signer", "Legal_Signer"):
        legs.append("Legal_Signer")
    # Same-person second leg is rejected server-side; hide it client-side too.
    name = (user_name or "").strip().lower()
    signer_id = (signer_id or "").strip().lower()

    def signed_by_me(recorded: str) -> bool:
        value = (recorded or "").strip().lower()
        return bool(
            (name and value == name)
            or (signer_id and (value == signer_id or f"<{signer_id}>" in value))
        )

    if (
        "Treasury_Signer" in legs
        and legal_signed
        and signed_by_me(item.get("legalSignerName"))
    ):
        legs.remove("Treasury_Signer")
    if (
        "Legal_Signer" in legs
        and treasury_signed
        and signed_by_me(item.get("treasurySignerName"))
    ):
        legs.remove("Legal_Signer")
    return legs


def pending_explanations(
    item, *, in_queue, legs, role, reviewer, key_ready, form_ready
):
    """Describe only observed queue facts; do not infer release or bank credit."""
    if terminal(item):
        return []
    if not in_queue:
        return [
            "Current sign-off eligibility is unavailable. Check the owning escrow service."
        ]
    reasons = []
    status = str(item.get("finalStatus") or "").strip().upper()
    policy = item.get("signoffPolicy")
    treasury = item.get("treasurySigned")
    legal = item.get("legalSigned")

    if status == "RELEASED_PENDING_CREDIT":
        reasons.append(
            "Recorded status: awaiting beneficiary credit evidence. No bank credit is established here."
        )
    elif status == "SETTLED_INTERNAL":
        reasons.append(
            "Internal settlement is recorded; external posting and beneficiary credit are not established here."
        )
    elif treasury is True and legal is True:
        reasons.append(
            "Both sign-off legs are recorded. Check downstream processing and settlement evidence; do not sign again."
        )
    elif policy and policy != "Awaiting verified posting evidence or approval":
        reasons.append(
            "The owning service reports a sign-off policy; review that policy and its evidence requirements."
        )
    elif not isinstance(treasury, bool) or not isinstance(legal, bool):
        reasons.append(
            "Sign-off state is incomplete. The owning service must confirm the required signatures."
        )
    else:
        missing = [
            name
            for name, signed in (("Treasury", treasury), ("Legal", legal))
            if not signed
        ]
        if missing:
            reasons.append("Outstanding sign-off: " + " and ".join(missing) + ".")
        if legs:
            reasons.append("Your available sign-off legs are listed below.")
        elif not role:
            reasons.append("No escrow signer designation returned for your identity.")
        else:
            reasons.append(
                "No sign-off leg is available to your identity. Check the roster and distinct-signer requirement."
            )
    if policy == "Awaiting verified posting evidence or approval":
        reasons.append(
            "Verified posting evidence or an authorised internal approval is outstanding according to the owning service."
        )
    if item.get("canOverride") is True:
        if not reviewer:
            reasons.append("Internal approval requires an authorised reviewer.")
        elif not item.get("revision"):
            reasons.append(
                "Internal approval unavailable: source revision missing. Refresh or contact the owning service."
            )
        elif not key_ready:
            reasons.append(
                "Internal approval unavailable: approved portal signing-key configuration missing or invalid. Contact the platform operator."
            )
        elif form_ready:
            reasons.append(
                "An internal approval review is available in your name; it does not release funds or prove settlement."
            )
    return reasons


def fetch_pending_approvals(user: Dict[str, Any]) -> Dict[str, Any]:
    """Read assigned work, plus eligible reviews only with a signed operator proof."""
    unavailable = {"approvals": [], "error": "Approval queue unavailable"}
    if not configured() or not user.get("email"):
        return unavailable
    try:
        if (
            approval_policy.operator(user)
            and approval_policy.portal_approval_key_ready()
        ):
            proof = approval_policy.portal_proof(
                user, "queue", "pending", "current", "Review"
            )
            response = _request(
                "POST", "/api/Approval/signing-queue", user, {"proof": proof}
            )
        else:
            response = _request("GET", "/api/approval/pending", user)
        if response.status_code != 200:
            log.warning(
                "per-user workflow approval queue HTTP %s", response.status_code
            )
            return unavailable
        doc = response.json()
        if not isinstance(doc, dict) or doc.get("success") is not True:
            return unavailable
        rows = doc.get("approvals")
        if not isinstance(rows, list) or not all(
            isinstance(row, dict)
            and isinstance(row.get("requestId"), str)
            and 0 < len(row["requestId"]) <= 200
            and row["requestId"] == row["requestId"].strip()
            for row in rows
        ):
            return unavailable
        return {"approvals": rows, "error": None}
    except Exception as exc:
        log.warning("per-user workflow approval queue failed: %s", type(exc).__name__)
        return unavailable


def approve_internal(user, proof):
    """The API verifies the proof again against the current record and its own roster."""
    try:
        response = _request(
            "POST", "/api/Approval/internal-approval", user, {"proof": proof}
        )
        return response.status_code == 200 and response.json().get("approved") is True
    except (requests.RequestException, RuntimeError, ValueError, AttributeError):
        log.warning("Internal approval could not be confirmed")
        return False
