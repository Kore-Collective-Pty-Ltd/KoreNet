"""korerecon-ops — Reconciliation & Operational Excellence control plane (Top-50 #41–#50).

A thin, fail-closed HTTP surface over ``reconciliation_ops.ReconciliationOpsEngine``
(services/shared). It performs five-layer reconciliation, drives the exception
workbench, auto-resolves known breaks, emits treasury fabric events, exposes
telemetry/observability, governs dead-letter/retry/replay recovery, controls
migration/rollout, generates double-anchored payment evidence, automates
regulatory reporting and assesses operational readiness. It does NOT move money.

Every authoritative action emits a mandatory structured event to stdout
(NO_EVENT_NO_ACTION); production wiring forwards these to Azure Service Bus.
All doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Mapping, Optional

import reconciliation_ops as ops
from fastapi import Body, FastAPI, HTTPException
from pydantic import BaseModel, Field
from reconciliation_ops import (
    ExceptionError,
    MigrationError,
    OpsError,
    ReadinessError,
    ReconciliationOpsEngine,
    ReconError,
    RecoveryError,
    ReportError,
    ResolutionRule,
)

VERSION = "1.0.0"
SERVICE = "korerecon-ops"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ---------------------------------------------------- optional Service Bus fabric
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KORERECONOPS_EVENT_TOPIC", "settlement-events").strip()
_sb_sender = None


def _init_bus() -> None:
    global _sb_sender
    if not _SB_FQDN:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        client = ServiceBusClient(_SB_FQDN, DefaultAzureCredential())
        _sb_sender = client.get_topic_sender(topic_name=_SB_TOPIC)
        _log.info(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "korerecon-ops.bus.connected",
                        "topic": _SB_TOPIC,
                    },
                    "service": SERVICE,
                }
            )
        )
    except Exception as exc:  # bus is optional; never block startup
        _log.warning(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "korerecon-ops.bus.unavailable",
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )
        )
        _sb_sender = None


_init_bus()


def _event_sink(subject: str, body: Mapping[str, Any]) -> None:
    event = {"eventType": subject, **dict(body)}
    _log.info(
        json.dumps({"korenet_event": event, "service": SERVICE, "version": VERSION})
    )
    if _sb_sender is not None:
        try:
            from azure.servicebus import ServiceBusMessage

            _sb_sender.send_messages(
                ServiceBusMessage(json.dumps(event), subject=subject)
            )
        except Exception as exc:  # transient bus issues must not fail the action
            _log.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "korerecon-ops.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )


ENGINE = ReconciliationOpsEngine(event_sink=_event_sink)

app = FastAPI(
    title="KoreNet Reconciliation & Operational Excellence",
    version=VERSION,
    description="Five-layer recon, exception workbench, recovery, evidence (#41–#50).",
)


# ----------------------------------------------------------------- error mapping
def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(ReconError)
async def _recon(_req: Any, exc: ReconError) -> Any:  # noqa: ANN401
    return _err(422, "recon_error", str(exc))


@app.exception_handler(ExceptionError)
async def _case(_req: Any, exc: ExceptionError) -> Any:  # noqa: ANN401
    return _err(409, "exception_error", str(exc))


@app.exception_handler(RecoveryError)
async def _recovery(_req: Any, exc: RecoveryError) -> Any:  # noqa: ANN401
    return _err(409, "recovery_error", str(exc))


@app.exception_handler(MigrationError)
async def _migration(_req: Any, exc: MigrationError) -> Any:  # noqa: ANN401
    return _err(409, "migration_error", str(exc))


@app.exception_handler(ReportError)
async def _report(_req: Any, exc: ReportError) -> Any:  # noqa: ANN401
    return _err(422, "report_error", str(exc))


@app.exception_handler(ReadinessError)
async def _readiness(_req: Any, exc: ReadinessError) -> Any:  # noqa: ANN401
    return _err(422, "readiness_error", str(exc))


@app.exception_handler(OpsError)
async def _ops(_req: Any, exc: OpsError) -> Any:  # noqa: ANN401
    return _err(422, "ops_error", str(exc))


# ------------------------------------------------------------------- health
@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"status": "LIVE", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "READY",
        "service": SERVICE,
        "version": VERSION,
        "open_cases": len(
            [
                c
                for c in ENGINE.workbench.all()
                if c.status.value not in ("RESOLVED", "WONTFIX")
            ]
        ),
        "dead_letters": len(ENGINE.recovery.dead_letters()),
        "migrations": len(ENGINE.migration.all()),
        "bus": bool(_sb_sender),
    }


# ------------------------------------------------------------------- models
class ReconcileRequest(BaseModel):
    scope: str
    layers: Dict[str, List[Dict[str, Any]]]
    open_cases: bool = False
    severity: str = "MEDIUM"


class OpenCaseRequest(BaseModel):
    kind: str
    reference: str
    severity: str = "MEDIUM"
    detail: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ActorNote(BaseModel):
    actor: str
    note: str = ""


class ActorResolution(BaseModel):
    actor: str
    resolution: str


class ActorReason(BaseModel):
    actor: str
    reason: str


class EmitEventRequest(BaseModel):
    domain: str
    subject: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    correlation_id: str
    severity: str = "LOW"
    causation_id: Optional[str] = None
    idempotency_key: Optional[str] = None


class SpanStartRequest(BaseModel):
    name: str
    correlation_id: str
    trace_id: Optional[str] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)


class MetricRequest(BaseModel):
    name: str
    value: str = "1"


class HealthRequest(BaseModel):
    component: str
    status: str
    detail: str = ""


class CaptureRequest(BaseModel):
    kind: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    error: str = ""
    max_attempts: int = 3


class RecoverRequest(BaseModel):
    # Shadow-mode handler simulation: "success" recovers; any other value fails.
    simulate: str = "success"


class MigrationCreateRequest(BaseModel):
    name: str
    old_target: str
    new_target: str
    stages: List[int]
    fallback_target: Optional[str] = None


class RouteRequest(BaseModel):
    key: str


class FallbackRequest(BaseModel):
    active: bool


class EvidenceRequest(BaseModel):
    correlation_id: str
    settlement_proof: Dict[str, Any]
    traceability: List[Dict[str, Any]] = Field(default_factory=list)
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    redact_keys: List[str] = Field(default_factory=list)


class ReportRequest(BaseModel):
    report_type: str
    period: str
    rows: List[Dict[str, Any]]


class RunbookRequest(BaseModel):
    name: str
    owner: str
    steps: List[str]
    controls: List[str] = Field(default_factory=list)


class ControlRequest(BaseModel):
    control_id: str
    description: str
    owner: str


class AssessRequest(BaseModel):
    service: str
    checks: List[Dict[str, Any]]


# ---------------------------------------------------------- #41/#42 reconciliation
@app.post("/api/v1/reconcile")
def reconcile(req: ReconcileRequest) -> Dict[str, Any]:
    if req.open_cases:
        out = ENGINE.reconcile_and_open_cases(
            req.scope, req.layers, severity=req.severity
        )
        _event_sink(
            "ops.reconcile",
            {"scope": req.scope, "cases": len(out["cases_opened"])},
        )
        return out
    result = ENGINE.reconciliation.reconcile(req.scope, req.layers)
    _event_sink(
        "ops.reconcile",
        {"scope": req.scope, "balanced": result.balanced, "breaks": len(result.breaks)},
    )
    return {"reconciliation": result.as_dict()}


# ---------------------------------------------------------- #42 exception workbench
@app.post("/api/v1/cases", status_code=201)
def open_case(req: OpenCaseRequest) -> Dict[str, Any]:
    case = ENGINE.workbench.open_case(
        kind=req.kind,
        reference=req.reference,
        severity=req.severity,
        detail=req.detail,
        metadata=req.metadata,
    )
    return case.as_dict()


@app.get("/api/v1/cases")
def list_cases(
    status: Optional[str] = None, severity: Optional[str] = None
) -> Dict[str, Any]:
    cases = ENGINE.workbench.search(status=status, severity=severity)
    return {"count": len(cases), "cases": [c.as_dict() for c in cases]}


@app.get("/api/v1/cases/{case_id}")
def get_case(case_id: str) -> Dict[str, Any]:
    return ENGINE.workbench.get(case_id).as_dict()


@app.post("/api/v1/cases/{case_id}/assign")
def assign_case(case_id: str, req: ActorNote) -> Dict[str, Any]:
    return ENGINE.workbench.assign(case_id, req.actor).as_dict()


@app.post("/api/v1/cases/{case_id}/investigate")
def investigate_case(case_id: str, req: ActorNote) -> Dict[str, Any]:
    return ENGINE.workbench.investigate(case_id, req.actor, req.note).as_dict()


@app.post("/api/v1/cases/{case_id}/note")
def note_case(case_id: str, req: ActorNote) -> Dict[str, Any]:
    return ENGINE.workbench.add_note(case_id, req.actor, req.note).as_dict()


@app.post("/api/v1/cases/{case_id}/resolve")
def resolve_case(case_id: str, req: ActorResolution) -> Dict[str, Any]:
    return ENGINE.workbench.resolve(case_id, req.actor, req.resolution).as_dict()


@app.post("/api/v1/cases/{case_id}/escalate")
def escalate_case(case_id: str, req: ActorReason) -> Dict[str, Any]:
    return ENGINE.workbench.escalate(case_id, req.actor, req.reason).as_dict()


@app.post("/api/v1/cases/{case_id}/wontfix")
def wontfix_case(case_id: str, req: ActorReason) -> Dict[str, Any]:
    return ENGINE.workbench.wontfix(case_id, req.actor, req.reason).as_dict()


# ---------------------------------------------------------- #43 auto break resolver
@app.get("/api/v1/resolver/rules")
def resolver_rules() -> Dict[str, Any]:
    return {"rules": ENGINE.resolver.rules()}


@app.post("/api/v1/resolver/run")
def resolver_run() -> Dict[str, Any]:
    result = ENGINE.resolver.resolve_all(ENGINE.workbench)
    _event_sink(
        "ops.resolver.run",
        {"resolved": len([v for v in result.values() if v])},
    )
    return {"results": result}


@app.post("/api/v1/resolver/{case_id}")
def resolver_try(
    case_id: str, req: Dict[str, str] = Body(default={})
) -> Dict[str, Any]:
    actor = req.get("actor", "auto-resolver")
    rule = ENGINE.resolver.try_resolve(ENGINE.workbench, case_id, actor=actor)
    return {"case_id": case_id, "matched_rule": rule, "resolved": rule is not None}


# --------------------------------------------------------- #44 treasury fabric
@app.post("/api/v1/fabric/emit")
def fabric_emit(req: EmitEventRequest) -> Dict[str, Any]:
    return ENGINE.fabric.emit(
        req.domain,
        req.subject,
        req.payload,
        correlation_id=req.correlation_id,
        severity=req.severity,
        causation_id=req.causation_id,
        idempotency_key=req.idempotency_key,
    )


@app.get("/api/v1/fabric/{domain}/recent")
def fabric_recent(domain: str) -> Dict[str, Any]:
    events = ENGINE.fabric.recent(domain)
    return {"domain": domain.upper(), "count": len(events), "events": events}


# --------------------------------------------------------- #45 telemetry
@app.post("/api/v1/telemetry/spans", status_code=201)
def start_span(req: SpanStartRequest) -> Dict[str, Any]:
    span = ENGINE.telemetry.start_span(
        req.name,
        correlation_id=req.correlation_id,
        trace_id=req.trace_id,
        attributes=req.attributes,
    )
    return span.as_dict()


@app.post("/api/v1/telemetry/spans/{span_id}/end")
def end_span(span_id: str, req: Dict[str, str] = Body(default={})) -> Dict[str, Any]:
    return ENGINE.telemetry.end_span(span_id, status=req.get("status", "OK")).as_dict()


@app.get("/api/v1/telemetry/spans")
def get_spans(correlation_id: Optional[str] = None) -> Dict[str, Any]:
    spans = ENGINE.telemetry.spans(correlation_id=correlation_id)
    return {"count": len(spans), "spans": spans}


@app.post("/api/v1/telemetry/counter")
def counter(req: MetricRequest) -> Dict[str, Any]:
    return {
        "name": req.name,
        "value": str(ENGINE.telemetry.counter(req.name, req.value)),
    }


@app.post("/api/v1/telemetry/gauge")
def gauge(req: MetricRequest) -> Dict[str, Any]:
    return {"name": req.name, "value": str(ENGINE.telemetry.gauge(req.name, req.value))}


@app.post("/api/v1/telemetry/observe")
def observe(req: MetricRequest) -> Dict[str, Any]:
    ENGINE.telemetry.observe(req.name, req.value)
    return {"name": req.name, "observed": req.value}


@app.get("/api/v1/telemetry/metrics")
def metrics() -> Dict[str, Any]:
    return ENGINE.telemetry.metrics_snapshot()


@app.post("/api/v1/telemetry/health")
def report_health(req: HealthRequest) -> Dict[str, Any]:
    return ENGINE.telemetry.report_health(req.component, req.status, detail=req.detail)


@app.get("/api/v1/telemetry/health")
def health_snapshot() -> Dict[str, Any]:
    return ENGINE.telemetry.health_snapshot()


# --------------------------------------------------------- #46 recovery framework
def _sim_handler(simulate: str):
    def handler(_payload: Mapping[str, Any]) -> None:
        if simulate != "success":
            raise RuntimeError(simulate or "simulated failure")

    return handler


@app.post("/api/v1/recovery/capture", status_code=201)
def capture(req: CaptureRequest) -> Dict[str, Any]:
    item = ENGINE.recovery.capture(
        req.kind, req.payload, error=req.error, max_attempts=req.max_attempts
    )
    return item.as_dict()


@app.get("/api/v1/recovery/{item_id}")
def get_recovery(item_id: str) -> Dict[str, Any]:
    return ENGINE.recovery.get(item_id).as_dict()


@app.post("/api/v1/recovery/{item_id}/retry")
def retry(item_id: str, req: RecoverRequest) -> Dict[str, Any]:
    return ENGINE.recovery.retry(item_id, _sim_handler(req.simulate)).as_dict()


@app.post("/api/v1/recovery/{item_id}/replay")
def replay(item_id: str, req: RecoverRequest) -> Dict[str, Any]:
    return ENGINE.recovery.replay(item_id, _sim_handler(req.simulate)).as_dict()


@app.get("/api/v1/recovery")
def list_recovery() -> Dict[str, Any]:
    items = [i.as_dict() for i in ENGINE.recovery.all()]
    dead = [i.as_dict() for i in ENGINE.recovery.dead_letters()]
    return {"count": len(items), "items": items, "dead_letters": dead}


# --------------------------------------------------- #47 migration control plane
@app.post("/api/v1/migrations", status_code=201)
def create_migration(req: MigrationCreateRequest) -> Dict[str, Any]:
    m = ENGINE.migration.create(
        name=req.name,
        old_target=req.old_target,
        new_target=req.new_target,
        stages=req.stages,
        fallback_target=req.fallback_target,
    )
    return m.as_dict()


@app.get("/api/v1/migrations")
def list_migrations() -> Dict[str, Any]:
    ms = [m.as_dict() for m in ENGINE.migration.all()]
    return {"count": len(ms), "migrations": ms}


@app.get("/api/v1/migrations/{migration_id}")
def get_migration(migration_id: str) -> Dict[str, Any]:
    return ENGINE.migration.get(migration_id).as_dict()


@app.post("/api/v1/migrations/{migration_id}/advance")
def advance_migration(migration_id: str) -> Dict[str, Any]:
    return ENGINE.migration.advance(migration_id).as_dict()


@app.post("/api/v1/migrations/{migration_id}/rollback")
def rollback_migration(
    migration_id: str, req: Dict[str, str] = Body(...)
) -> Dict[str, Any]:
    reason = req.get("reason")
    if not reason:
        raise HTTPException(status_code=422, detail="rollback reason is required")
    return ENGINE.migration.rollback(migration_id, reason).as_dict()


@app.post("/api/v1/migrations/{migration_id}/fallback")
def set_fallback(migration_id: str, req: FallbackRequest) -> Dict[str, Any]:
    return ENGINE.migration.set_fallback(migration_id, req.active).as_dict()


@app.post("/api/v1/migrations/{migration_id}/route")
def route_migration(migration_id: str, req: RouteRequest) -> Dict[str, Any]:
    return ENGINE.migration.route(migration_id, req.key)


# --------------------------------------------------- #48 payment evidence
@app.post("/api/v1/evidence", status_code=201)
def generate_evidence(req: EvidenceRequest) -> Dict[str, Any]:
    pack = ENGINE.evidence.generate(
        req.correlation_id,
        settlement_proof=req.settlement_proof,
        traceability=req.traceability,
        artifacts=req.artifacts,
        redact_keys=req.redact_keys,
    )
    _event_sink(
        "ops.evidence.generated",
        {"correlation_id": req.correlation_id, "verified": pack.get("verified")},
    )
    return pack


# --------------------------------------------------- #49 regulatory reporting
@app.post("/api/v1/reports", status_code=201)
def generate_report(req: ReportRequest) -> Dict[str, Any]:
    report = ENGINE.reporting.generate(req.report_type, req.period, req.rows)
    _event_sink(
        "ops.report.generated",
        {
            "type": report.report_type.value,
            "period": report.period,
            "rows": report.row_count,
        },
    )
    return report.as_dict()


# --------------------------------------------------- #50 operational readiness
@app.post("/api/v1/runbooks", status_code=201)
def register_runbook(req: RunbookRequest) -> Dict[str, Any]:
    rb = ENGINE.readiness.register_runbook(
        name=req.name, owner=req.owner, steps=req.steps, controls=req.controls
    )
    return rb.as_dict()


@app.get("/api/v1/runbooks")
def list_runbooks() -> Dict[str, Any]:
    rbs = [r.as_dict() for r in ENGINE.readiness.runbooks()]
    return {"count": len(rbs), "runbooks": rbs}


@app.post("/api/v1/controls", status_code=201)
def add_control(req: ControlRequest) -> Dict[str, Any]:
    return ENGINE.readiness.add_control(
        req.control_id, description=req.description, owner=req.owner
    )


@app.get("/api/v1/controls")
def controls_matrix() -> Dict[str, Any]:
    matrix = ENGINE.readiness.controls_matrix()
    return {"count": len(matrix), "controls": matrix}


@app.post("/api/v1/readiness/assess")
def assess_readiness(req: AssessRequest) -> Dict[str, Any]:
    assessment = ENGINE.readiness.assess(req.service, req.checks)
    _event_sink(
        "ops.readiness.assessed",
        {"service": req.service, "ready": assessment.ready, "score": assessment.score},
    )
    return assessment.as_dict()
