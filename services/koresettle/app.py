"""koresettle — Settlement Modernization control plane (Top-50 #21–#30).

A thin, fail-closed HTTP surface over ``settlement_modernization.SettlementEngine``
(services/shared). It governs the settlement lifecycle and records an immutable,
double-anchored trace of every state change. It does NOT move money — settlement
release, ledger posting and payment execution remain gated in their own systems
(shadow-mode / NO_DIRECT_PAYMENT_EXECUTION_BYPASS).

Every authoritative action emits a mandatory structured event to stdout
(NO_EVENT_NO_ACTION); production wiring forwards these to Azure Service Bus.
All doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

import settlement_modernization as sm
from fastapi import Body, FastAPI, HTTPException
from kore_pipeline_integration import (
    GateBlockedError,
    GatedSettlementInitiator,
    NullScreeningProvider,
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from settlement_modernization import (
    Decision,
    ExposureBreach,
    GovernanceGate,
    GovernanceRejected,
    IllegalTransition,
    Priority,
    SettlementEngine,
    SettlementError,
    SettlementState,
)

VERSION = "1.1.0"
SERVICE = "koresettle"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ---------------------------------------------------- optional Service Bus fabric
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KORESETTLE_EVENT_TOPIC", "settlement-events").strip()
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
                        "eventType": "koresettle.bus.connected",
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
                        "eventType": "koresettle.bus.unavailable",
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )
        )
        _sb_sender = None


_init_bus()


def _event_sink(subject: str, body: Mapping[str, Any]) -> None:
    """Authoritative event emission: structured JSON to stdout (never raises)."""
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
                            "eventType": "koresettle.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )


ENGINE = SettlementEngine(event_sink=_event_sink)

app = FastAPI(
    title="KoreNet Settlement Modernization",
    version=VERSION,
    description="Governed, fail-closed settlement lifecycle (Top-50 #21–#30).",
)


# ----------------------------------------------------------------- error mapping
@app.exception_handler(IllegalTransition)
async def _illegal(_req: Any, exc: IllegalTransition) -> Any:  # noqa: ANN401
    return _err(409, "illegal_transition", str(exc))


@app.exception_handler(GovernanceRejected)
async def _gov(_req: Any, exc: GovernanceRejected) -> Any:  # noqa: ANN401
    return _err(403, "governance_rejected", str(exc))


@app.exception_handler(ExposureBreach)
async def _exp(_req: Any, exc: ExposureBreach) -> Any:  # noqa: ANN401
    return _err(409, "exposure_breach", str(exc))


@app.exception_handler(SettlementError)
async def _settle_err(_req: Any, exc: SettlementError) -> Any:  # noqa: ANN401
    return _err(422, "settlement_error", str(exc))


@app.exception_handler(GateBlockedError)
async def _gate_blocked(_req: Any, exc: GateBlockedError) -> Any:  # noqa: ANN401
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=409,
        content={
            "error": "gate_blocked",
            "message": str(exc),
            "service": SERVICE,
            "gate": exc.result.as_dict(),
        },
    )


def _err(status: int, code: str, message: str) -> Any:
    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


# ---------------------------------------------------- payments/{uetr} contract
# Read-only UETR lookup (OMEGA-777-V1.4). Auth context is injected by the
# ingress/gateway after JWT/mTLS validation; this service fails closed when the
# principal envelope is absent.
_UETR_V4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
_UETR_RL_PER_MIN = int(os.getenv("KORESETTLE_UETR_RL_PER_MIN", "60"))
_TENANT_META_KEYS = ("tenantId", "tenant_id", "tenant")


def _valid_uetr(value: str) -> bool:
    return bool(_UETR_V4_RE.fullmatch(value or ""))


def _problem(status: int, title: str, detail: str, correlation_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": f"https://korenet.cloud/problems/{title}",
            "title": title,
            "status": status,
            "detail": detail,
            "instance": correlation_id,
            "service": SERVICE,
            "correlationId": correlation_id,
        },
    )


class _Principal:
    """Authenticated caller envelope forwarded by the ingress/gateway."""

    def __init__(self, request: Request) -> None:
        self.id = ""
        self.permissions = set()
        self.tenant = ""
        self.error_status = 401
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return
        try:
            from quest_security import QuestConfig, QuestError, QuestValidator
        except ImportError:
            self.error_status = 503
            return
        config = QuestConfig.from_env()
        if config.jwt_algorithm != "RS256":
            self.error_status = 503
            return
        try:
            claims = QuestValidator(config).verify_jwt(token.strip())
        except QuestError as exc:
            self.error_status = exc.status
            return
        subject = claims.get("sub")
        scope = claims.get("scp")
        tenant = claims.get("tenantId") or claims.get("tid")
        self.id = subject.strip() if isinstance(subject, str) else ""
        self.permissions = set(scope.split()) if isinstance(scope, str) else set()
        self.tenant = tenant.strip() if isinstance(tenant, str) else ""


class _RateLimiter:
    def __init__(self, per_minute: int) -> None:
        self._per_minute = per_minute
        self._hits: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            self._hits = {k: recent for k, times in self._hits.items()
                          if (recent := [t for t in times if now - t < 60.0])}
            if key not in self._hits and len(self._hits) >= 10000:
                return False
            hits = self._hits.get(key, [])
            if len(hits) >= self._per_minute:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


_UETR_RL = _RateLimiter(_UETR_RL_PER_MIN)


def _mask(value: str) -> str:
    v = (value or "").strip()
    if len(v) <= 8:
        return "***"
    return v[:4] + "***" + v[-4:]


def _record_tenant(inst: Any) -> Optional[str]:
    for key in _TENANT_META_KEYS:
        val = inst.metadata.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


# ------------------------------------------------- durable UETR store (decision 3)
# Write-through projection of UETR-carrying instructions into SQL Server so the
# tenant-isolation boundary survives pod restarts. None in dev/test (memory
# mode); a provisioned-but-failing store fails closed (503) at read time.
try:
    from uetr_store import UetrStore, UetrStoreError

    _UETR_STORE = UetrStore.from_env()
except ImportError:  # module absent — memory mode, honestly degraded
    UetrStore = None  # type: ignore[assignment]

    class UetrStoreError(Exception):  # type: ignore[no-redef]
        pass

    _UETR_STORE = None


def _uetr_row(inst: Any) -> Optional[Dict[str, Any]]:
    """Read-model row for one instruction, or None when it is not persistable.

    Rows without a tenant ownership claim are never persisted: they remain
    memory-scoped and become hidden after restart (fail-closed direction).
    """
    uetr = (inst.uetr or "").strip().lower()
    tenant = _record_tenant(inst)
    if not uetr or not tenant:
        return None
    return {
        "uetr": uetr,
        "tenant_id": tenant,
        "settlement_id": inst.id,
        "state": inst.state.value,
        "terminal": 1 if inst.is_terminal else 0,
        "currency": inst.currency,
        "amount": str(inst.amount),
        "corridor": inst.corridor,
        "rail": inst.rail,
        "priority": inst.priority.name,
        "debtor_masked": _mask(inst.debtor),
        "creditor_masked": _mask(inst.creditor),
        "created_at_utc": inst.created_at.isoformat(),
    }


def _sync_uetr_store() -> None:
    """Write-through sync of every persistable UETR instruction.

    Sync failure is emitted, not raised: the engine mutation already succeeded
    and the failure direction after restart is hiding (404), never leaking.
    """
    if _UETR_STORE is None:
        return
    try:
        for inst in ENGINE.machine.all():
            row = _uetr_row(inst)
            if row is not None:
                _UETR_STORE.upsert(row)
    except Exception as exc:  # noqa: BLE001 - emit, never break the mutation path
        _event_sink(
            "koresettle.uetrstore.sync_failed",
            {"reason": str(exc), "correlationId": str(uuid.uuid4()),
             "causationId": str(uuid.uuid4()),
             "timestampUtc": datetime.now(timezone.utc).isoformat()},
        )


@app.middleware("http")
async def _uetr_store_write_through(request: Request, call_next: Any) -> Any:
    """After every successful mutating request, project UETR rows durably."""
    response = await call_next(request)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and response.status_code < 400:
        _sync_uetr_store()
    return response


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
        "settlements": len(ENGINE.machine.all()),
        "queue_depth": len(ENGINE.queue),
        "bus": bool(_sb_sender),
    }


# ------------------------------------------------------------------- models
class InitiateRequest(BaseModel):
    debtor: str = Field(..., description="Debtor KoreID")
    creditor: str = Field(..., description="Creditor KoreID")
    amount: str = Field(..., description="Decimal amount as string")
    currency: str = Field(..., min_length=3, max_length=3)
    corridor: str
    rail: str
    priority: str = "NORMAL"
    uetr: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ScreeningListsModel(BaseModel):
    sanctioned_names: List[str] = Field(default_factory=list)
    pep_names: List[str] = Field(default_factory=list)
    high_risk_countries: List[str] = Field(default_factory=list)


class GatedInitiateRequest(BaseModel):
    """Initiate a settlement ONLY if the KoreID/AML pre-routing gate clears."""

    object: Dict[str, Any] = Field(..., description="KoreID / AML data object")
    corridor: str
    rail: str
    priority: str = "NORMAL"
    uetr: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    screening: Optional[ScreeningListsModel] = None


class RefRequest(BaseModel):
    actor: str
    reference_id: str


class ActorReason(BaseModel):
    actor: str
    reason: str


class DecisionModel(BaseModel):
    domain: str
    passed: bool
    reason: str = ""


class ReleaseRequest(BaseModel):
    actor: str
    funding_id: str
    funding: DecisionModel
    compliance: DecisionModel
    risk: DecisionModel


class LegModel(BaseModel):
    creditor: str
    amount: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SplitRequest(BaseModel):
    legs: List[LegModel]


class OptimizeRequest(BaseModel):
    settlement_ids: List[str]


class ObligationModel(BaseModel):
    id: str
    debtor: str
    creditor: str
    amount: str


class GridlockRequest(BaseModel):
    obligations: List[ObligationModel]
    liquidity: Dict[str, str]
    apply_netting: bool = True


class LimitRequest(BaseModel):
    scope_key: str
    limit: str


class SlaTargetRequest(BaseModel):
    scope: str
    to_state: str
    max_seconds: int


# ------------------------------------------------------------- payments read API
@app.get("/payments/{uetr}")
@app.get("/api/v1/payments/{uetr}")
def get_payment_by_uetr(uetr: str, request: Request) -> Any:
    """Read-only payment lookup by UETR (OMEGA-777-V1.4 contract).

    Fails closed in order: 400 format, 401 unauthenticated, 403 missing
    permission / tenant isolation, 429 rate limited, 409 ambiguous match,
    404 not found, 503 store unavailable. All errors are problem+json.
    """
    corr = str(uuid.uuid4())
    outcome = "ok"

    def _emit() -> None:
        _event_sink(
            "payments.uetr.read",
            {"uetr": uetr if _valid_uetr(uetr) else None, "outcome": outcome,
             "correlationId": corr, "causationId": corr,
             "timestampUtc": datetime.now(timezone.utc).isoformat()},
        )

    if not _valid_uetr(uetr):
        outcome = "invalid_uetr"
        _emit()
        return _problem(400, "invalid_uetr", "uetr must be a UUIDv4", corr)

    principal = _Principal(request)
    if not principal.id:
        outcome = "unauthenticated"
        _emit()
        return _problem(principal.error_status, "unauthenticated", "verified authentication required", corr)
    if not principal.tenant:
        outcome = "missing_tenant"
        _emit()
        return _problem(403, "forbidden", "signed tenant claim required", corr)
    if "payments:read:uetr" not in principal.permissions:
        outcome = "forbidden_permission"
        _emit()
        return _problem(
            403, "forbidden", "missing permission payments:read:uetr", corr
        )
    if not _UETR_RL.allow(principal.id):
        outcome = "rate_limited"
        _emit()
        return _problem(429, "rate_limited", "too many requests", corr)

    if _UETR_STORE is not None:
        # Durable path: SQL Server is authoritative for the lookup surface.
        # A configured-but-failing store fails closed (503); memory is never
        # silently substituted for the durable record.
        try:
            rows = [
                r for r in _UETR_STORE.lookup(uetr.lower())
                if r["tenant_id"] == principal.tenant
            ]
        except UetrStoreError:
            outcome = "upstream_unavailable"
            _emit()
            return _problem(503, "upstream_unavailable", "durable settlement store unavailable", corr)
        if len(rows) > 1:
            outcome = "ambiguous_match"
            _emit()
            return _problem(
                409, "ambiguous_match", "uetr matches multiple payment records", corr
            )
        if not rows:
            outcome = "not_found"
            _emit()
            return _problem(404, "not_found", "no payment found for uetr", corr)
        row = rows[0]
        _emit()
        return {
            "uetr": row["uetr"],
            "settlementId": row["settlement_id"],
            "state": row["state"],
            "terminal": row["terminal"] in ("1", "True"),
            "currency": row["currency"],
            "amount": row["amount"],
            "corridor": row["corridor"],
            "rail": row["rail"],
            "priority": row["priority"],
            "debtor": row["debtor_masked"],
            "creditor": row["creditor_masked"],
            "createdAtUtc": row["created_at_utc"],
            "correlationId": corr,
        }

    # Memory mode (dev/test — no durable store provisioned).
    try:
        matches = [
            i
            for i in ENGINE.machine.all()
            if (i.uetr or "").lower() == uetr.lower()
        ]
    except Exception:  # noqa: BLE001 - store failure must not stack-trace out
        outcome = "upstream_unavailable"
        _emit()
        return _problem(503, "upstream_unavailable", "settlement store unavailable", corr)

    matches = [i for i in matches if principal.tenant and _record_tenant(i) == principal.tenant]
    if len(matches) > 1:
        outcome = "ambiguous_match"
        _emit()
        return _problem(
            409, "ambiguous_match", "uetr matches multiple payment records", corr
        )
    if not matches:
        outcome = "not_found"
        _emit()
        return _problem(404, "not_found", "no payment found for uetr", corr)

    inst = matches[0]
    _emit()
    return {
        "uetr": inst.uetr,
        "settlementId": inst.id,
        "state": inst.state.value,
        "terminal": inst.is_terminal,
        "currency": inst.currency,
        "amount": str(inst.amount),
        "corridor": inst.corridor,
        "rail": inst.rail,
        "priority": inst.priority.name,
        "debtor": _mask(inst.debtor),
        "creditor": _mask(inst.creditor),
        "createdAtUtc": inst.created_at.isoformat(),
        "correlationId": corr,
    }


# ---------------------------------------------------------------- lifecycle API
@app.post("/api/v1/settlements", status_code=201)
def initiate(req: InitiateRequest) -> Any:
    if req.uetr is not None and not _valid_uetr(req.uetr):
        return _problem(
            400, "invalid_uetr", "uetr must be a UUIDv4", str(uuid.uuid4())
        )
    inst = ENGINE.initiate(
        debtor=req.debtor,
        creditor=req.creditor,
        amount=req.amount,
        currency=req.currency,
        corridor=req.corridor,
        rail=req.rail,
        priority=req.priority,
        uetr=req.uetr,
        metadata=req.metadata,
    )
    return inst.as_dict()


@app.post("/api/v1/settlements/gated", status_code=201)
def initiate_gated(req: GatedInitiateRequest) -> Any:
    """AML-gated initiation: the KoreID/AML pre-routing gate MUST clear first.

    The gate validates the object, runs independent sanctions/PEP screening and
    cross-checks the declared compliance; only a CLEARED outcome reaches
    ``SettlementEngine.initiate``. HOLD_FOR_REVIEW / BLOCKED fail-closed (HTTP 409)
    and no settlement is created. Real sanctions/PEP list data stays gated; the
    optional in-memory ``screening`` lists are for dev/test only.
    """
    if req.uetr is not None and not _valid_uetr(req.uetr):
        return _problem(
            400, "invalid_uetr", "uetr must be a UUIDv4", str(uuid.uuid4())
        )
    if req.screening is not None:
        provider = StaticScreeningProvider(
            sanctioned_names=req.screening.sanctioned_names,
            pep_names=req.screening.pep_names,
            high_risk_countries=req.screening.high_risk_countries,
        )
    else:
        provider = NullScreeningProvider()
    initiator = GatedSettlementInitiator(
        ENGINE.initiate,
        gate=SettlementPreRoutingGate(screening_provider=provider),
        event_sink=_event_sink,
    )
    result = initiator.initiate(
        req.object,
        corridor=req.corridor,
        rail=req.rail,
        priority=req.priority,
        uetr=req.uetr,
        metadata=req.metadata,
    )
    return result.as_dict()


@app.get("/api/v1/settlements")
def list_settlements() -> Dict[str, Any]:
    items = [i.as_dict() for i in ENGINE.machine.all()]
    return {"count": len(items), "settlements": items}


@app.get("/api/v1/settlements/{sid}")
def get_settlement(sid: str) -> Dict[str, Any]:
    return ENGINE.machine.get(sid).as_dict()


@app.post("/api/v1/settlements/{sid}/clear")
def clear(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.clear(sid, actor=req.actor, clearing_id=req.reference_id).as_dict()


@app.post("/api/v1/settlements/{sid}/reserve")
def reserve(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.reserve(
        sid, actor=req.actor, reservation_id=req.reference_id
    ).as_dict()


@app.post("/api/v1/settlements/{sid}/release")
def release(sid: str, req: ReleaseRequest) -> Dict[str, Any]:
    gate = GovernanceGate(
        funding=Decision(**req.funding.model_dump()),
        compliance=Decision(**req.compliance.model_dump()),
        risk=Decision(**req.risk.model_dump()),
    )
    inst = ENGINE.release_to_funded(
        sid, gate, actor=req.actor, funding_id=req.funding_id
    )
    return {"settlement": inst.as_dict(), "gate": gate.as_dict()}


@app.post("/api/v1/settlements/{sid}/settle")
def settle(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.settle(sid, actor=req.actor, settlement_id=req.reference_id).as_dict()


@app.post("/api/v1/settlements/{sid}/reconcile")
def reconcile(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.reconcile(
        sid, actor=req.actor, reconciliation_id=req.reference_id
    ).as_dict()


@app.post("/api/v1/settlements/{sid}/finalize")
def finalize(sid: str, req: Dict[str, str] = Body(...)) -> Dict[str, Any]:
    actor = req.get("actor")
    if not actor:
        raise SettlementError("actor is required to finalize")
    cert = ENGINE.finalize(sid, actor=actor)
    return {
        "certificate": cert.as_dict(),
        "settlement": ENGINE.machine.get(sid).as_dict(),
    }


@app.post("/api/v1/settlements/{sid}/cancel")
def cancel(sid: str, req: ActorReason) -> Dict[str, Any]:
    return ENGINE.cancel(sid, actor=req.actor, reason=req.reason).as_dict()


@app.post("/api/v1/settlements/{sid}/reject")
def reject(sid: str, req: ActorReason) -> Dict[str, Any]:
    return ENGINE.reject(sid, actor=req.actor, reason=req.reason).as_dict()


@app.get("/api/v1/settlements/{sid}/chain")
def verify_chain(sid: str) -> Dict[str, Any]:
    inst = ENGINE.machine.get(sid)
    return {
        "settlement_id": sid,
        "state": inst.state.value,
        "chain_verified": ENGINE.machine.verify_chain(sid),
        "history_head": inst.latest_anchor(),
        "events": len(inst.history),
    }


@app.get("/api/v1/settlements/{sid}/certificate")
def get_certificate(sid: str) -> Dict[str, Any]:
    cert = ENGINE.finality.certificate(sid)
    if cert is None:
        raise HTTPException(
            status_code=404, detail=f"no finality certificate for {sid}"
        )
    return cert.as_dict()


# --------------------------------------------------------------------- queue API
@app.get("/api/v1/queue")
def queue_snapshot() -> Dict[str, Any]:
    return {
        "depth": len(ENGINE.queue),
        "release_order": ENGINE.queue.releasable_order(),
        "entries": ENGINE.queue.snapshot(),
    }


@app.post("/api/v1/queue/{sid}/hold")
def hold(sid: str, req: Dict[str, str] = Body(default={})) -> Dict[str, Any]:
    ENGINE.queue.hold(sid, reason=req.get("reason", ""))
    _event_sink("settlement.queue.held", {"sid": sid})
    return {"sid": sid, "held": True}


@app.post("/api/v1/queue/{sid}/resume")
def resume(sid: str) -> Dict[str, Any]:
    ENGINE.queue.resume(sid)
    _event_sink("settlement.queue.resumed", {"sid": sid})
    return {"sid": sid, "held": False}


# --------------------------------------------------------------- multi-party API
@app.post("/api/v1/settlements/{sid}/split", status_code=201)
def split(sid: str, req: SplitRequest) -> Dict[str, Any]:
    parent = ENGINE.machine.get(sid)
    legs = [leg.model_dump() for leg in req.legs]
    children = ENGINE.multiparty.split(parent, legs)
    return {
        "parent": parent.id,
        "count": len(children),
        "children": [c.as_dict() for c in children],
    }


# ------------------------------------------------------------- funding / gridlock
@app.post("/api/v1/funding/optimize")
def optimize(req: OptimizeRequest) -> Dict[str, Any]:
    instructions = [ENGINE.machine.get(sid) for sid in req.settlement_ids]
    return ENGINE.funding.optimize(instructions).as_dict()


@app.post("/api/v1/gridlock/resolve")
def resolve_gridlock(req: GridlockRequest) -> Dict[str, Any]:
    obligations = [(o.id, o.debtor, o.creditor, o.amount) for o in req.obligations]
    report = ENGINE.gridlock.resolve(
        obligations, req.liquidity, apply_netting=req.apply_netting
    )
    return report.as_dict()


# ------------------------------------------------------------------ exposure API
@app.post("/api/v1/exposure/limits")
def set_limit(req: LimitRequest) -> Dict[str, Any]:
    ENGINE.exposure.set_limit(req.scope_key, req.limit)
    return {"scope_key": req.scope_key, "limit": req.limit}


@app.get("/api/v1/exposure")
def exposure_snapshot() -> Dict[str, Any]:
    return {"exposure": ENGINE.exposure.snapshot()}


# ----------------------------------------------------------------------- SLA API
@app.post("/api/v1/sla/targets", status_code=201)
def register_sla(req: SlaTargetRequest) -> Dict[str, Any]:
    target = ENGINE.sla.register(req.scope, req.to_state, req.max_seconds)
    return target.as_dict()


@app.get("/api/v1/settlements/{sid}/sla")
def evaluate_sla(sid: str) -> Dict[str, Any]:
    inst = ENGINE.machine.get(sid)
    evals = ENGINE.sla.evaluate(inst)
    return {
        "settlement_id": sid,
        "evaluations": [e.as_dict() for e in evals],
        "any_breached": any(e.breached for e in evals),
    }
