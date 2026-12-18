"""Fetch settlement payloads from live KoreNet.API (no static fallbacks)."""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List

import requests

logger = logging.getLogger(__name__)

# Canonical payment-truth posture: rows returned here are upstream API
# reports relayed verbatim. They are NOT verified settlement, destination
# posting, or beneficiary-credit evidence — the envelope therefore carries
# canonicalEvidenceClass=None and settlementVerified=False so downstream
# consumers cannot collapse an unverified upstream claim into a canonical
# evidence class.
_LIVE_SETTLEMENTS_TRUTH = {
    "provenance": "upstream-api-report-unverified",
    "canonicalEvidenceClass": None,
    "settlementVerified": False,
    "sourceAuthenticityVerified": False,
    "truthNote": (
        "settlement rows are caller/upstream-supplied reports; canonical "
        "evidence classes require independently recorded facts"
    ),
}


def api_v1_base(api_url: str | None = None) -> str:
    base = (api_url or os.getenv("KORENET_API_URL", "https://api.korenet.cloud")).rstrip("/")
    if base.endswith("/api/v1"):
        return base
    if base.endswith("/api"):
        return f"{base}/v1"
    return f"{base}/api/v1"


def fetch_settlements_payload(
    api_url: str | None = None,
    *,
    timeout: float = 15.0,
    headers: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    """Return settlements list from KoreNet.API or an empty payload when unavailable."""
    url = f"{api_v1_base(api_url)}/settlements"
    try:
        response = requests.get(url, timeout=timeout, headers=headers or {})
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict):
            settlements = payload.get("settlements")
            if isinstance(settlements, list):
                return {**payload, **_LIVE_SETTLEMENTS_TRUTH}
            if isinstance(payload.get("data"), list):
                return {
                    "settlements": payload["data"],
                    "source": "live",
                    **_LIVE_SETTLEMENTS_TRUTH,
                }
        if isinstance(payload, list):
            return {
                "settlements": payload,
                "source": "live",
                **_LIVE_SETTLEMENTS_TRUTH,
            }
    except requests.RequestException as exc:
        logger.warning("Live settlements fetch failed for %s: %s", url, exc)
    return {
        "settlements": [],
        "source": "live",
        "error": "UPSTREAM_UNAVAILABLE",
        **_LIVE_SETTLEMENTS_TRUTH,
    }


def settlements_index(
    api_url: str | None = None,
    *,
    timeout: float = 15.0,
    headers: Dict[str, str] | None = None,
) -> Dict[str, Dict[str, Any]]:
    payload = fetch_settlements_payload(api_url, timeout=timeout, headers=headers)
    rows: List[Dict[str, Any]] = payload.get("settlements") or []
    index: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        ref = row.get("reference") or row.get("payment_reference") or row.get("id")
        if ref:
            index[str(ref)] = row
    return index
