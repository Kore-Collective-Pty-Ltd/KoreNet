"""Event Compliance Monitor — HTTP surface (FastAPI). Read-only / shadow-mode.

Reconciles observed workflow events against expectation rules and fans out
PASS / control-gap events. No financial or state execution.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .config import load_settings
from .engine import ComplianceEngine
from .events import ComplianceEventPublisher
from .models import ControlCheck, ObservedEvent, Verdict
from .rules import default_rules

VERSION = "1.0.0"
SERVICE = "event-compliance-monitor"

app = FastAPI(title="KoreNet Event Compliance Monitor", version=VERSION)

_settings = load_settings()
_engine = ComplianceEngine(default_rules())
_publisher = ComplianceEventPublisher(
    _settings.compliance_topic, _settings.service_bus_fqdn
)

# In-memory check ledger (Phase 1). Production persists to compliance.control_check.
_checks: List[ControlCheck] = []


class EventIn(BaseModel):
    event_type: str
    correlation_id: str
    occurred_at: str  # ISO 8601, tz-aware


class ReconcileReq(BaseModel):
    workflow_type: str
    events: List[EventIn] = Field(default_factory=list)


class RuleReq(BaseModel):
    workflow_type: str
    required: List[str]
    ordering: List[List[str]] = Field(default_factory=list)
    max_latency_seconds: int = 0
    deadline_seconds: int = 3600


def _parse_dt(s: str) -> datetime:
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail=f"invalid occurred_at: {s!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, object]:
    return {
        "status": "ready",
        "service": SERVICE,
        "executionMode": "read-only/shadow",
        "busConfigured": _settings.bus_configured,
        "authEnforced": _settings.auth_enforce,
        "workflowRules": sorted(_engine.rules.keys()),
    }


@app.post("/api/v1/eventcompliance/reconcile")
def reconcile(req: ReconcileReq, x_correlation_id: Optional[str] = Header(None)):
    if _engine.rule_for(req.workflow_type) is None:
        raise HTTPException(
            status_code=404, detail=f"no rule for workflow_type={req.workflow_type!r}"
        )
    try:
        observed = [
            ObservedEvent(
                event_type=e.event_type,
                correlation_id=e.correlation_id,
                occurred_at=_parse_dt(e.occurred_at),
            )
            for e in req.events
        ]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = _engine.reconcile(req.workflow_type, observed)
    _checks.append(result.check)
    _publisher.publish(result.check)
    return {
        "correlationId": result.check.correlation_id or (x_correlation_id or ""),
        "verdict": result.check.verdict.value,
        "check": result.check.to_dict(),
        "fannedOut": result.check.verdict in (Verdict.PASS, Verdict.GAP),
    }


@app.get("/api/v1/eventcompliance/status")
def status() -> Dict[str, object]:
    by_verdict: Dict[str, int] = {}
    for c in _checks:
        by_verdict[c.verdict.value] = by_verdict.get(c.verdict.value, 0) + 1
    return {
        "service": SERVICE,
        "totalChecks": len(_checks),
        "byVerdict": by_verdict,
        "workflowRules": sorted(_engine.rules.keys()),
    }


@app.get("/api/v1/eventcompliance/gaps")
def gaps() -> Dict[str, object]:
    open_gaps = [
        c.to_dict() for c in _checks if c.verdict in (Verdict.GAP, Verdict.STALE)
    ]
    return {"count": len(open_gaps), "gaps": open_gaps}


@app.post("/api/v1/eventcompliance/rules")
def add_rule(req: RuleReq, x_correlation_id: Optional[str] = Header(None)):
    # Gated: mutating expectation rules requires an operator-confirmed runbook.
    raise HTTPException(
        status_code=403,
        detail={
            "error": "gated",
            "runbookId": "RB-EVENTCOMPLIANCE-RULE-UPDATE-001",
            "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-EVENTCOMPLIANCE-RULE-UPDATE-001",
            "note": "Expectation-rule changes are versioned + gated; apply via runbook-executor.",
        },
    )
