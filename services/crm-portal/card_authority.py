"""Card authority delegation client (PCI containment, step 2).

CRM must be reference-only for card credentials (publication checklist
PUB-03/PUB-04). The card control authority — the KoreCard issuing service —
generates each PAN exactly once, returns it once, and persists only the
HMAC token, BIN and last-four. This client is CRM's only path to card
issuance. It never receives or returns sensitive authentication data
(CVV/PIN): the authority does not issue those at all.

Fail-closed: any unreachable/errored authority or missing configuration
raises CardAuthorityError. Callers must treat that as issuance failure and
must NOT fall back to local credential generation.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

import requests

log = logging.getLogger("crm.card_authority")

DEFAULT_AUTHORITY_URL = "https://korecard.korenet.cloud"
TIMEOUT_SECONDS = 15


class CardAuthorityError(Exception):
    """Card control authority unreachable, misconfigured or refused. Fail-closed."""


def _base_url() -> str:
    return (os.environ.get("KORECARD_AUTHORITY_URL") or DEFAULT_AUTHORITY_URL).rstrip("/")


def issue_card(
    *,
    cardholder: str,
    currency: str,
    card_type: str,
    scheme: str,
    correlation_id: str,
    kore_id: str = "",
    validity_years: int = 5,
    bin_prefix: Optional[str] = None,
) -> Dict[str, Any]:
    """Request + issue a card at the card control authority.

    Returns reference-only data safe for CRM storage:
        card_ref   — authority aggregate id (canonical card reference)
        token      — irreversible network token (HMAC of PAN)
        bin        — issuer BIN (not secret)
        last4      — last four digits (displayable)
        expiry     — expiry as returned by the authority
    The clear PAN returned once by the authority is deliberately NOT included:
    CRM has no need to know it and must never persist or forward it.
    """
    url = _base_url()
    headers = {"X-Correlation-Id": correlation_id}
    try:
        req_resp = requests.post(
            f"{url}/api/v1/cards",
            json={
                "cardholder": cardholder,
                "currency": currency,
                "card_type": card_type,
                "scheme": scheme,
                "kore_id": kore_id,
                **({"bin": bin_prefix} if bin_prefix else {}),
            },
            headers=headers,
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise CardAuthorityError(f"card authority unreachable: {exc}") from exc
    if req_resp.status_code >= 400:
        raise CardAuthorityError(
            f"card authority refused card request: {req_resp.status_code} {req_resp.text[:200]}"
        )
    snapshot = (req_resp.json() or {}).get("card") or {}
    card_ref = snapshot.get("aggregateId")
    if not card_ref:
        raise CardAuthorityError("card authority returned no aggregateId")

    try:
        issue_resp = requests.post(
            f"{url}/api/v1/cards/{card_ref}/issue",
            json={"validity_years": validity_years},
            headers=headers,
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise CardAuthorityError(f"card authority unreachable during issue: {exc}") from exc
    if issue_resp.status_code >= 400:
        raise CardAuthorityError(
            f"card authority refused issue: {issue_resp.status_code} {issue_resp.text[:200]}"
        )
    issued = (issue_resp.json() or {}).get("card") or snapshot

    # NOTE: the authority response includes the clear PAN exactly once
    # ("pan" field). We intentionally drop it here — reference-only.
    return {
        "card_ref": card_ref,
        "token": issued.get("token") or "",
        "bin": issued.get("bin") or "",
        "last4": issued.get("last4") or "",
        "expiry": issued.get("expiry") or "",
        "status": issued.get("status") or "",
    }


def activate_card(card_ref: str, *, correlation_id: str) -> Dict[str, Any]:
    """Activate an issued card at the authority."""
    url = _base_url()
    try:
        resp = requests.post(
            f"{url}/api/v1/cards/{card_ref}/activate",
            headers={"X-Correlation-Id": correlation_id},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise CardAuthorityError(f"card authority unreachable during activate: {exc}") from exc
    if resp.status_code >= 400:
        raise CardAuthorityError(
            f"card authority refused activate: {resp.status_code} {resp.text[:200]}"
        )
    return resp.json() or {}
