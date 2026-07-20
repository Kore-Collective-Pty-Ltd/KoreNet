"""Domain models for the search-event pipeline.

Deterministic, auditable event envelopes. Each event carries the memo-mandated
fields: correlationId, timestamp, domain, query, and resultCount | error. The
searchable memo name (``SEARCH_QUERY`` / ``SEARCH_RESULT`` / ``SEARCH_ERROR``) is
preserved in ``event`` alongside a versioned dotted ``eventType``.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_correlation_id() -> str:
    return str(uuid.uuid4())


class SearchEventName(str, enum.Enum):
    """Memo-searchable event names."""

    QUERY = "SEARCH_QUERY"
    RESULT = "SEARCH_RESULT"
    ERROR = "SEARCH_ERROR"


# Versioned dotted event types (canonical) keyed by the searchable name.
_EVENT_TYPE = {
    SearchEventName.QUERY: "korenet.search.query.v1",
    SearchEventName.RESULT: "korenet.search.result.v1",
    SearchEventName.ERROR: "korenet.search.error.v1",
}

_SEVERITY = {
    SearchEventName.QUERY: "INFO",
    SearchEventName.RESULT: "INFO",
    SearchEventName.ERROR: "HIGH",
}


def build_envelope(
    name: SearchEventName,
    correlation_id: str,
    domain: str,
    query: str,
    *,
    result_count: Optional[int] = None,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic event envelope for one search event."""
    envelope: Dict[str, Any] = {
        "event": name.value,  # searchable memo name (SEARCH_QUERY/RESULT/ERROR)
        "eventType": _EVENT_TYPE[name],  # canonical versioned type
        "severity": _SEVERITY[name],
        "source": "search-events",
        "correlationId": correlation_id,
        "timestampUtc": utcnow_iso(),
        "domain": domain,
        "query": query,
    }
    if result_count is not None:
        envelope["resultCount"] = int(result_count)
    if error is not None:
        envelope["error"] = str(error)
    return envelope
