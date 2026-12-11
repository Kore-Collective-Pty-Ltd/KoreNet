"""Arena intelligence read model (OmegaPrime Wave 009).

Aggregates the arena's own operational state — cases, SLA breaches, audit
chain — into one assessment endpoint. Read-only: it computes over live
stores and mutates nothing.

Honest-scope note: case/SLA/audit stores are pod-local in-memory rings, so
the report describes this replica's view. ``scope`` says so explicitly
rather than implying cluster-wide truth.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional


def _parse_ts(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _age_seconds(opened_at: Any, now: datetime) -> Optional[float]:
    ts = _parse_ts(opened_at)
    if ts is None:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return max(0.0, (now - ts).total_seconds())


def compute_intelligence(cases: Iterable[Dict[str, Any]],
                         sla_breaches: List[Dict[str, Any]],
                         audit_verify: Dict[str, Any],
                         *,
                         now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    case_list = list(cases)

    by_kind: Dict[str, int] = {}
    by_status: Dict[str, int] = {}
    by_severity: Dict[str, int] = {}
    open_ages: List[float] = []
    governed = {"PROPOSED": 0, "APPROVED": 0, "REJECTED": 0, "HANDED_OFF": 0}

    for c in case_list:
        kind = c.get("kind") or "UNKNOWN"
        status = c.get("status") or "UNKNOWN"
        by_kind[kind] = by_kind.get(kind, 0) + 1
        by_status[status] = by_status.get(status, 0) + 1
        sev = c.get("severity") or "UNKNOWN"
        by_severity[sev] = by_severity.get(sev, 0) + 1
        if status == "OPEN":
            age = _age_seconds(c.get("openedAt"), now)
            if age is not None:
                open_ages.append(age)
        if kind == "GOVERNED_PROPOSAL":
            key = status.upper().replace(" ", "_")
            if key in governed:
                governed[key] += 1

    decided = governed["APPROVED"] + governed["REJECTED"]
    approval_rate = (
        round(100.0 * governed["APPROVED"] / decided, 1) if decided else None
    )

    breaches_by_sev: Dict[str, int] = {}
    for b in sla_breaches:
        sev = (b.get("severity") or "UNKNOWN").upper()
        breaches_by_sev[sev] = breaches_by_sev.get(sev, 0) + 1

    oldest_open = round(max(open_ages), 1) if open_ages else None
    aging_buckets = {"lt1h": 0, "1_24h": 0, "gt24h": 0}
    for age in open_ages:
        if age < 3600:
            aging_buckets["lt1h"] += 1
        elif age < 86400:
            aging_buckets["1_24h"] += 1
        else:
            aging_buckets["gt24h"] += 1

    return {
        "schema": "korenet.arena-intelligence/v1",
        "generatedAt": now.isoformat(),
        "scope": "pod-local replica view (in-memory stores)",
        "cases": {
            "total": len(case_list),
            "byKind": by_kind,
            "byStatus": by_status,
            "bySeverity": by_severity,
            "open": by_status.get("OPEN", 0),
            "oldestOpenAgeSeconds": oldest_open,
            "agingBuckets": aging_buckets,
        },
        "governedProposals": {
            **governed,
            "decided": decided,
            "approvalRatePct": approval_rate,
        },
        "sla": {
            "activeBreaches": len(sla_breaches),
            "bySeverity": breaches_by_sev,
        },
        "audit": {
            "chainValid": bool(audit_verify.get("valid")),
            "records": audit_verify.get("records"),
            "persistent": audit_verify.get("persistent"),
        },
    }
