"""
Live SWIFT GPI polling (mirrors RailSync SwiftGpiExternalTracker).

GET {api_url}/payments/{uetr} with Bearer token.
Fail-closed when API key is not configured (no simulated ACSC/ACCC).
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger("KoreNet.SWIFT.GPI.Live")

DEFAULT_GPI_API_URL = "https://gpi-tracker.swift.com/api/v1"

_NON_GPI_STATUSES = frozenset(
    {
        "NOT_CONFIGURED",
        "GPI_QUERY_FAILED",
        "GPI_QUERY_ERROR",
        "UNSUPPORTED_RAIL",
        "UNKNOWN",
    }
)


def resolve_gpi_api_key(explicit: Optional[str] = None) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    return (
        os.environ.get("SWIFT_GPI_API_KEY", "").strip()
        or os.environ.get("SwiftGpi__ApiKey", "").strip()
    )


def resolve_gpi_api_url(explicit: Optional[str] = None) -> str:
    if explicit and explicit.strip():
        return explicit.strip().rstrip("/")
    raw = (
        os.environ.get("SWIFT_GPI_API_URL", "").strip()
        or os.environ.get("SwiftGpi__ApiUrl", "").strip()
        or DEFAULT_GPI_API_URL
    )
    return raw.rstrip("/")


def gpi_status_description(status: str) -> str:
    return {
        "ACSP": "Accepted Settlement In Process",
        "ACCC": "Accepted Settlement Completed",
        "ACSC": "Accepted Settlement Completed Debitor Account",
        "RJCT": "Rejected",
        "PDNG": "Pending",
        "CANC": "Cancelled",
        "ACWC": "Accepted With Change",
    }.get(status.upper(), status)


def poll_gpi_payment(
    uetr: str,
    *,
    api_key: Optional[str] = None,
    api_url: Optional[str] = None,
    timeout_seconds: float = 30.0,
) -> Dict[str, Any]:
    """
    Poll the live SWIFT GPI API for a UETR.

    Returns a dict with: status, description, trackerSource, isSimulated,
    trackerAvailable, lastUpdated (ISO-8601 when known).
    """
    now = datetime.now(timezone.utc).isoformat()
    key = resolve_gpi_api_key(api_key)
    base_url = resolve_gpi_api_url(api_url)

    if not key:
        logger.warning(
            "SWIFT GPI: ApiKey not configured; NOT_CONFIGURED for UETR %s",
            uetr,
        )
        return {
            "status": "NOT_CONFIGURED",
            "description": (
                "SWIFT GPI tracker API key not configured (SWIFT_GPI_API_KEY / SwiftGpi__ApiKey). "
                "Simulated ACSC/ACCC responses are disabled."
            ),
            "trackerSource": "NONE",
            "isSimulated": False,
            "trackerAvailable": False,
            "lastUpdated": now,
        }

    url = f"{base_url}/payments/{uetr}"
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
    }

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.get(url, headers=headers)

        if not response.is_success_status:
            logger.warning(
                "SWIFT GPI HTTP %s for UETR %s",
                response.status_code,
                uetr,
            )
            return {
                "status": "GPI_QUERY_FAILED",
                "description": f"SWIFT GPI HTTP {response.status_code}",
                "trackerSource": "SWIFT_GPI_LIVE",
                "isSimulated": False,
                "trackerAvailable": True,
                "lastUpdated": now,
            }

        payload = response.json()
        status = (payload.get("status") or "UNKNOWN").strip()
        last_updated = payload.get("lastUpdated") or now
        return {
            "status": status if status else "UNKNOWN",
            "description": gpi_status_description(status),
            "trackerSource": "SWIFT_GPI_LIVE",
            "isSimulated": False,
            "trackerAvailable": True,
            "lastUpdated": last_updated,
        }
    except Exception as exc:
        logger.error("SWIFT GPI query failed for UETR %s: %s", uetr, exc)
        return {
            "status": "GPI_QUERY_ERROR",
            "description": str(exc),
            "trackerSource": "SWIFT_GPI_LIVE",
            "isSimulated": False,
            "trackerAvailable": True,
            "lastUpdated": now,
        }


def is_actionable_gpi_status(status: str) -> bool:
    """True when status can be merged into an in-memory tracker."""
    return status.upper() not in _NON_GPI_STATUSES
