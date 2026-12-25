"""Unified-settlement API — ISO20022-DLT-UNIFIED-SETTLEMENT-001.

Exposes the unified beneficiary routing and settlement engine to every
payment service as an opt-in surface:

  * Evaluation endpoints (ingest/verify/compliance/route) are available to
    all services — they never move money.
  * ``POST /submit`` performs money movement and is restricted to the
    owner-activated live-fire actors from scope.liveFireActivation
    (BENJII_PRIME, KORENET_PRIME, HARDKORE_TEAM), identified by the
    ``X-Kore-Actor`` header or the request ``actor`` field.
  * Registries/gateways/providers resolve lazily; missing ones fail closed
    inside the engine (COMPLIANCE_PROVIDER_MISSING, BANK_GATEWAY_MISSING,
    EVIDENCE_VERIFIER_MISSING, ...).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from unified_settlement.engine import (  # noqa: E402
    SettlementInstruction,
    UnifiedSettlementEngine,
)
from unified_settlement.korenet_wiring import (  # noqa: E402
    SqlSettlementStore,
    build_engine,
)
from unified_settlement.native_policy import (  # noqa: E402
    NativePolicyError,
    resolve_native_route,
)
from unified_settlement.orchestrator import UnifiedSettlementOrchestrator  # noqa: E402
from unified_settlement.routing import BANK_ROUTE_TYPES  # noqa: E402
from unified_settlement.spec import load_spec  # noqa: E402

unified_settlement_router = APIRouter(
    prefix="/api/unified-settlement",
    tags=["Unified Settlement"],
)

_engine: Optional[UnifiedSettlementEngine] = None
_bank_gateway: Any = None
_store: Optional[SqlSettlementStore] = None


def _spec():
    return load_spec()


def _engine_instance() -> UnifiedSettlementEngine:
    global _engine, _bank_gateway
    if _engine is None:
        _engine, _bank_gateway = build_engine()
    return _engine


def _gateway():
    _engine_instance()
    return _bank_gateway


def _state_store() -> SqlSettlementStore:
    global _store
    if _store is None:
        _store = SqlSettlementStore()
    return _store


def _load(engine: UnifiedSettlementEngine, payment_id: str) -> None:
    store = _state_store()
    if store.configured and not store.durable:
        raise HTTPException(503, "configured settlement state store is unavailable")
    store.load(engine, payment_id)
    if payment_id not in engine.instructions:
        # Unknown payments must 404, never crash downstream engine methods
        # with KeyError — instructions live in memory per replica until saved.
        raise HTTPException(404, "unknown payment")


def _save(engine: UnifiedSettlementEngine) -> None:
    store = _state_store()
    if store.configured and not store.durable:
        raise HTTPException(503, "configured settlement state store is unavailable")
    store.save(engine)


def _resolve_actor(
    request_actor: Optional[str], header_actor: Optional[str]
) -> Optional[str]:
    return header_actor or request_actor or os.environ.get("UNIFIED_SETTLEMENT_ACTOR")


class IngestRequest(BaseModel):
    origin: str = "ISO20022"
    payload: Any = None
    payment_id: Optional[str] = None
    # DLT fields
    dlt_network_id: str = ""
    dlt_transaction_hash: str = ""
    dlt_asset_id: str = ""
    dlt_amount: str = ""
    dlt_source_address: str = ""
    dlt_destination_address: str = ""
    dlt_settlement_model: str = "DLT_NATIVE_ASSET"
    dlt_bridge_id: str = ""
    dlt_contract_address: str = ""
    wallet_address: str = ""
    wallet_network_id: str = ""
    end_to_end_id: str = ""
    uetr: str = ""
    settlement_beneficiary_token: str = ""
    actor: Optional[str] = None


class OrchestrateRequest(IngestRequest):
    maker: Optional[str] = None
    checker: Optional[str] = None
    submit: bool = False
    settle: bool = False
    bridge_id: Optional[str] = None


class ActorRequest(BaseModel):
    actor: Optional[str] = None
    maker: Optional[str] = None
    checker: Optional[str] = None


class EvidenceRequest(BaseModel):
    evidence: Dict[str, Any] = Field(default_factory=dict)
    actor: Optional[str] = None


def _instruction(req: IngestRequest) -> SettlementInstruction:
    ins = SettlementInstruction(
        origin=req.origin,
        payload=req.payload,
        dlt_network_id=req.dlt_network_id,
        dlt_transaction_hash=req.dlt_transaction_hash,
        dlt_asset_id=req.dlt_asset_id,
        dlt_amount=req.dlt_amount,
        dlt_source_address=req.dlt_source_address,
        dlt_destination_address=req.dlt_destination_address,
        dlt_settlement_model=req.dlt_settlement_model,
        dlt_bridge_id=req.dlt_bridge_id,
        dlt_contract_address=req.dlt_contract_address,
        wallet_address=req.wallet_address,
        wallet_network_id=req.wallet_network_id,
        end_to_end_id=req.end_to_end_id,
        uetr=req.uetr,
        settlement_beneficiary_token=req.settlement_beneficiary_token,
    )
    if req.payment_id:
        ins.payment_id = req.payment_id
    return ins


@unified_settlement_router.get("/health")
def health() -> Dict[str, Any]:
    spec = _spec()
    return {
        "status": "LIVE",
        "fixId": spec.fix_id,
        "schemaVersion": spec.schema_version,
        "productionActivation": spec.production_activation,
        "liveFire": spec.live_fire_activation,
        "supportedOrigins": spec.supported_origins,
    }


def _resolve_native(rail: str, **options):
    try:
        return resolve_native_route(rail, **options)
    except NativePolicyError as exc:
        code = str(exc)
        raise HTTPException(503 if code == "NATIVE_POLICY_INVALID" else 422, code) from exc


async def _selectors(request: Request):
    """Never silently discard a route selector supplied to an auto-routing endpoint."""
    keys = {"rail", "route", "route_type", "routeType", "network", "pipeline", "engine",
            "settlementMode", "settlement_mode", "policyRevision", "mode"}
    found = {}
    try:
        payload = await request.json() if await request.body() else {}
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, "INVALID_ROUTE_PAYLOAD") from exc
    if not isinstance(payload, dict):
        raise HTTPException(422, "INVALID_ROUTE_PAYLOAD")
    for k, value in [*request.query_params.multi_items(), *payload.items()]:
        if k not in keys:
            continue
        key = {"route": "rail", "route_type": "rail", "routeType": "rail", "mode": "settlementMode",
               "settlement_mode": "settlementMode"}.get(k, k)
        if key in found or not isinstance(value, str) or not value.strip():
            raise HTTPException(422, "INVALID_OR_DUPLICATE_ROUTE_SELECTOR")
        found[key] = value
    return found


@unified_settlement_router.get("/native-route")
def native_route(rail: str, selectors: Dict[str, str] = Depends(_selectors)) -> Dict[str, Any]:
    """Read-only discovery. Membership, authority and reservations remain separate."""
    options = {k: v for k, v in selectors.items() if k != "rail"}
    return _resolve_native(rail, **options)


async def _no_implicit_route(request: Request):
    if await _selectors(request):
        raise HTTPException(409, "EXPLICIT_ROUTE_REQUIRES_SELECT_ROUTE_OR_NODE_DESK")


@unified_settlement_router.post("/orchestrate", dependencies=[Depends(_no_implicit_route)])
def orchestrate(req: OrchestrateRequest,
                x_kore_actor: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Run the governed pipeline. submit=True only succeeds for live-fire
    activated actors."""
    engine = _engine_instance()
    actor = _resolve_actor(req.actor, x_kore_actor)
    report = UnifiedSettlementOrchestrator(engine).orchestrate(
        _instruction(req),
        maker=req.maker,
        checker=req.checker,
        actor=actor,
        submit=req.submit,
        bridge_id=req.bridge_id,
    )
    out = report.to_dict()
    if req.settle and out.get("state") == "SETTLEMENT_PENDING":
        pid = out["payment_id"]
        gw = _gateway()
        evidence = (
            gw.evidence_for(pid)
            if gw is not None and hasattr(gw, "evidence_for")
            else {}
        )
        engine.record_external_settlement(pid, evidence)
        res = engine.reconcile(pid)
        out["state"] = res.state
        out["settled"] = res.settled
        out["steps"].append(
            {
                "step": "settle",
                "state": res.state,
                "detail": "external-settlement evidence + ledger reconciliation",
                "error_code": res.error_code or "",
            }
        )
        out["blocked_rule"] = res.error_code or out.get("blocked_rule")
    _save(engine)
    return out


@unified_settlement_router.post("/ingest", dependencies=[Depends(_no_implicit_route)])
def ingest(req: IngestRequest) -> Dict[str, Any]:
    engine = _engine_instance()
    res = engine.ingest(_instruction(req))
    # Persist immediately — engine state is per-replica memory; without a
    # durable write every subsequent endpoint on another replica 404s/500s.
    _save(engine)
    return {
        "payment_id": res.payment_id,
        "state": res.state,
        "error_code": res.error_code,
    }


@unified_settlement_router.post("/{payment_id}/verify-beneficiary")
def verify_beneficiary(payment_id: str) -> Dict[str, Any]:
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.verify_beneficiary(payment_id)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state}


@unified_settlement_router.post("/{payment_id}/approve-compliance")
def approve_compliance(payment_id: str) -> Dict[str, Any]:
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.approve_compliance(payment_id)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state}


@unified_settlement_router.post("/{payment_id}/select-route")
def select_route(payment_id: str, bridge_id: Optional[str] = None,
                 selectors: Dict[str, str] = Depends(_selectors)) -> Dict[str, Any]:
    route_type = None
    if selectors:
        rail = selectors.get("rail", "USETTL")
        if bridge_id is not None:
            raise HTTPException(422, "CONFLICTING_BRIDGE_AND_ROUTE")
        if rail in BANK_ROUTE_TYPES and len(selectors) == 1:
            route_type = rail
        else:
            # Never persist an internal handoff as a selected bank route.
            options = {k: v for k, v in selectors.items() if k != "rail"}
            return {"payment_id": payment_id, **_resolve_native(rail, **options)}
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.select_route(payment_id, bridge_id=bridge_id, route_type=route_type)
    _save(engine)
    out = {"payment_id": res.payment_id, "state": res.state}
    if res.route is not None:
        out["route"] = {
            "route_type": res.route.route_type,
            "network": res.route.network_id,
            "root": res.route.root_reference,
        }
    return out


@unified_settlement_router.post("/{payment_id}/authorize")
def authorize(payment_id: str, req: ActorRequest) -> Dict[str, Any]:
    if not req.maker or not req.checker:
        raise HTTPException(400, "maker and checker are required")
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.request_authorization(payment_id, maker=req.maker, checker=req.checker)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state}


@unified_settlement_router.post("/{payment_id}/submit", dependencies=[Depends(_no_implicit_route)])
def submit(payment_id: str, req: ActorRequest,
           x_kore_actor: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Money movement — live-fire actors only."""
    actor = _resolve_actor(req.actor, x_kore_actor)
    spec = _spec()
    if not spec.actor_has_live_fire(actor):
        raise HTTPException(
            403, "actor is not live-fire activated for unified settlement"
        )
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.submit(payment_id, actor=actor)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state}


@unified_settlement_router.post("/{payment_id}/external-settlement")
def external_settlement(payment_id: str, req: EvidenceRequest) -> Dict[str, Any]:
    evidence = req.evidence
    if not evidence:
        gw = _gateway()
        if gw is not None and hasattr(gw, "evidence_for"):
            evidence = gw.evidence_for(payment_id)
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.record_external_settlement(payment_id, evidence)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state}


@unified_settlement_router.post("/{payment_id}/dlt-evidence")
def dlt_evidence(payment_id: str, req: EvidenceRequest) -> Dict[str, Any]:
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.record_dlt_settlement_evidence(payment_id, req.evidence)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state}


@unified_settlement_router.post("/{payment_id}/finality")
def finality(
    payment_id: str, expected: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.evaluate_dlt_finality(payment_id, expected)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state, "detail": res.detail}


@unified_settlement_router.post("/{payment_id}/reconcile")
def reconcile(payment_id: str) -> Dict[str, Any]:
    engine = _engine_instance()
    _load(engine, payment_id)
    res = engine.reconcile(payment_id)
    _save(engine)
    return {"payment_id": res.payment_id, "state": res.state, "settled": res.settled}


@unified_settlement_router.get("/{payment_id}/state")
def state(payment_id: str) -> Dict[str, Any]:
    engine = _engine_instance()
    _load(engine, payment_id)
    if payment_id not in engine.instructions:
        raise HTTPException(404, "unknown payment")
    return {
        "payment_id": payment_id,
        "state": engine.state_of(payment_id),
        "dlt_state": engine.states_dlt.get(payment_id),
        "suspended_reason": engine.suspended.get(payment_id),
    }


_connector: Optional[Any] = None


def _coreledger_connector():
    global _connector
    if _connector is None:
        from unified_settlement.korenet_wiring import CoreLedgerBankConnector

        engine = _engine_instance()
        _connector = CoreLedgerBankConnector(ledger=engine.ledger, gateway=None)
    return _connector


@unified_settlement_router.post("/coreledger-sync")
def coreledger_sync(
    req: Optional[ActorRequest] = None,
    retry_blocked: bool = False,
    x_kore_actor: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """Dispatch the external bank leg for SETTLED core-ledger payments.

    Reads durable settlement state, and for each SETTLED bank-rail
    instruction attempts dispatch through the armed external gateway using the
    persisted route. Records every attempt in
    public.coreledger_bank_dispatches. Never falls back to the internal
    node-desk gateway.
    """
    actor = _resolve_actor(req.actor if req else None, x_kore_actor)
    spec = _spec()
    if not spec.actor_has_production_activation(actor) or not spec.actor_has_submission(
        actor
    ):
        raise HTTPException(
            403, "actor is not live-fire activated for external bank dispatch"
        )
    connector = _coreledger_connector()
    return connector.sync(retry_blocked=retry_blocked)


@unified_settlement_router.get("/coreledger-dispatches")
def coreledger_dispatches(limit: int = 100) -> Dict[str, Any]:
    return _coreledger_connector().dispatches(limit=min(limit, 500))
