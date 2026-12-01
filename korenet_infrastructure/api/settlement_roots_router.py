"""Settlement-roots API — KORENET_SETTLEMENT_ROOT_HANDOFF.

Read/operate surface for the ZAR (EFT/RTGS) and USD (ACH/FEDWIRE) settlement
roots. Everything on this router runs the governed engine in fail-closed
mode:

  * no bank gateways are wired — submission attempts always block with
    BANK_GATEWAY_MISSING until a verified bank channel is registered;
  * no compliance provider is wired — payments block with
    COMPLIANCE_PROVIDER_MISSING until Compliance SA is connected;
  * evidence is only accepted from authenticated external bank sources
    (env KORENET_TRUSTED_BANK_SOURCES, comma-separated); platform-reported
    status is never evidence;
  * production activation is impossible while the spec's
    productionActivationAuthorized is false.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

# settlement_roots is a repo-root package; make it importable when this
# router is loaded inside the FastAPI process.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from settlement_roots import (  # noqa: E402
    BankEvidence, ErrorDispatcher, PaymentInstruction, SettlementBlocked,
    SettlementRootEngine, SettlementRootRegistry, ServiceBusOutbox,
    StaticEvidenceAuthenticator, TeamsErrorRouter, VerificationService,
    load_spec)

settlement_roots_router = APIRouter(
    prefix="/api/settlement-roots",
    tags=["Settlement Roots"],
)


# ---------------------------------------------------------------------------
# Singleton engine (in-memory, non-production posture)
# ---------------------------------------------------------------------------

def _trusted_sources() -> List[str]:
    raw = os.environ.get("KORENET_TRUSTED_BANK_SOURCES", "")
    return [s.strip() for s in raw.split(",") if s.strip()]


def _build_engine():
    spec = load_spec()
    registry = SettlementRootRegistry.from_spec(spec)
    outbox = ServiceBusOutbox(spec)          # transport unwired: events queue
    teams = TeamsErrorRouter(spec)           # sender unwired: messages recorded
    engine = SettlementRootEngine(
        spec, registry,
        compliance=None,                     # fail closed until Compliance SA wired
        vault=None,                          # fail closed until KoreVault wired
        evidence_authenticator=StaticEvidenceAuthenticator(_trusted_sources()),
        gateways={},                         # no bank gateways: submit blocks
        dispatcher=ErrorDispatcher(outbox, teams),
        ledger=None,                         # fail closed until KoreLedger wired
    )
    verifier = VerificationService(
        spec,
        authenticator=StaticEvidenceAuthenticator(_trusted_sources()),
        authorized_reviewers=[
            r.strip()
            for r in os.environ.get("KORENET_BANK_REVIEWERS", "").split(",")
            if r.strip()],
    )
    return engine, verifier


_ENGINE, _VERIFIER = _build_engine()


def _spec():
    return _ENGINE.spec


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class EvidenceIn(BaseModel):
    evidence_type: str
    source: str
    artifact_hash: str
    recorded_by: str
    detail: str = ""


class ApproveRouteIn(BaseModel):
    reviewer_one: str
    reviewer_two: str


class PaymentIn(BaseModel):
    payment_id: str
    correlation_id: str
    settlement_root_id: str
    rail: str
    originator_id: str
    beneficiary_id: str
    currency: str
    amount: str
    payment_purpose: str
    effective_date: str
    authorization_id: str = "pending"
    compliance_case_id: str
    originator_account_token: str = ""
    beneficiary_account_token: str = ""
    idempotency_key: str = ""
    extra: Dict[str, Any] = Field(default_factory=dict)


class AuthorizeIn(BaseModel):
    maker: str
    checker: str


class EvidenceMapIn(BaseModel):
    evidence: Dict[str, Any]


# ---------------------------------------------------------------------------
# Root status (read-only)
# ---------------------------------------------------------------------------

def _route_view(route) -> Dict[str, Any]:
    return {
        "rail": route.rail,
        "enabled": route.enabled,
        "status": route.status,
        "bankStatus": route.bank_status,
        "bankRouteVerified": route.bank_route_verified,
        "missingEvidence": route.missing_evidence(_spec().required_evidence),
        "evidenceCount": len(route.evidence),
        "reviewerApprovals": route.reviewer_approvals,
        "attributes": {k: ("<set>" if v else None)
                       for k, v in route.attributes.items()},
    }


def _root_view(root) -> Dict[str, Any]:
    return {
        "rootId": root.root_id,
        "name": root.name,
        "jurisdiction": root.jurisdiction,
        "currency": root.currency,
        "status": root.status,
        "enabled": root.enabled,
        "originator": {
            "legalName": root.originator.legal_name,
            "legalEntityId": root.originator.legal_entity_id,
            "kycStatus": root.originator.kyc_status,
            "accountOwnershipStatus": root.originator.account_ownership_status,
        },
        "beneficiary": {
            "legalName": root.beneficiary.legal_name,
            "kycStatus": root.beneficiary.kyc_status,
            "accountOwnershipStatus": root.beneficiary.account_ownership_status,
        },
        "routes": {rail: _route_view(r) for rail, r in root.routes.items()},
    }


@settlement_roots_router.get("")
def list_roots() -> Dict[str, Any]:
    return {
        "configurationType": _spec().configuration_type,
        "implementationStatus": _spec().handoff.get("implementationStatus"),
        "productionActivationAuthorized": _spec().production_activation_authorized,
        "roots": [_root_view(r) for r in _ENGINE.registry.all()],
    }


@settlement_roots_router.get("/{root_id}")
def get_root(root_id: str) -> Dict[str, Any]:
    root = _ENGINE.registry.get(root_id)
    if root is None:
        raise HTTPException(404, f"settlement root {root_id} not found")
    return _root_view(root)


@settlement_roots_router.get("/{root_id}/activation-readiness")
def activation_readiness(root_id: str) -> Dict[str, Any]:
    root = _ENGINE.registry.get(root_id)
    if root is None:
        raise HTTPException(404, f"settlement root {root_id} not found")
    return {
        "rootId": root_id,
        "productionActivationAuthorized": _spec().production_activation_authorized,
        "unmetConditions": _VERIFIER.activation_readiness(root),
    }


# ---------------------------------------------------------------------------
# Bank evidence + route verification (SETTLEMENT-006)
# ---------------------------------------------------------------------------

@settlement_roots_router.post("/{root_id}/routes/{rail}/evidence")
def register_evidence(root_id: str, rail: str, body: EvidenceIn) -> Dict[str, Any]:
    root = _ENGINE.registry.get(root_id)
    route = root.routes.get(rail) if root else None
    if route is None:
        raise HTTPException(404, f"route {rail} not found on {root_id}")
    try:
        ev = BankEvidence(evidence_type=body.evidence_type, source=body.source,
                          artifact_hash=body.artifact_hash,
                          recorded_by=body.recorded_by, detail=body.detail)
        _VERIFIER.register_evidence(route, ev)
    except SettlementBlocked as exc:
        _ENGINE._emit(exc)
        raise HTTPException(422, exc.error_code) from exc
    return _route_view(route)


@settlement_roots_router.post("/{root_id}/routes/{rail}/approve")
def approve_route(root_id: str, rail: str, body: ApproveRouteIn) -> Dict[str, Any]:
    root = _ENGINE.registry.get(root_id)
    route = root.routes.get(rail) if root else None
    if route is None:
        raise HTTPException(404, f"route {rail} not found on {root_id}")
    try:
        _VERIFIER.approve_route(route, reviewer_one=body.reviewer_one,
                                reviewer_two=body.reviewer_two)
    except SettlementBlocked as exc:
        _ENGINE._emit(exc)
        raise HTTPException(422, exc.error_code) from exc
    return _route_view(route)


@settlement_roots_router.post("/{root_id}/activate")
def activate_root(root_id: str) -> Dict[str, Any]:
    """Attempt production activation — always blocked until
    productionActivationAuthorized is true and every condition is met."""
    root = _ENGINE.registry.get(root_id)
    if root is None:
        raise HTTPException(404, f"settlement root {root_id} not found")
    try:
        _VERIFIER.activate_root(root)
    except SettlementBlocked as exc:
        _ENGINE._emit(exc)
        raise HTTPException(422, exc.error_code) from exc
    return _root_view(root)


# ---------------------------------------------------------------------------
# Payment workflow (fail-closed engine)
# ---------------------------------------------------------------------------

def _payment_view(p) -> Dict[str, Any]:
    return {
        "paymentId": p.instruction.payment_id,
        "correlationId": p.instruction.correlation_id,
        "settlementRootId": p.instruction.settlement_root_id,
        "rail": p.instruction.rail,
        "state": p.state,
        "blockedReason": p.blocked_reason,
        "externalReference": p.external_reference,
    }


@settlement_roots_router.post("/payments")
def create_payment(body: PaymentIn) -> Dict[str, Any]:
    ins = PaymentInstruction(
        payment_id=body.payment_id, correlation_id=body.correlation_id,
        settlement_root_id=body.settlement_root_id, rail=body.rail,
        originator_id=body.originator_id, beneficiary_id=body.beneficiary_id,
        currency=body.currency, amount=body.amount,
        payment_purpose=body.payment_purpose, effective_date=body.effective_date,
        authorization_id=body.authorization_id,
        compliance_case_id=body.compliance_case_id,
        originator_account_token=body.originator_account_token,
        beneficiary_account_token=body.beneficiary_account_token,
        idempotency_key=body.idempotency_key, extra=dict(body.extra))
    try:
        payment = _ENGINE.create_payment(ins)
    except SettlementBlocked as exc:
        raise HTTPException(422, exc.error_code) from exc
    return _payment_view(payment)


@settlement_roots_router.post("/payments/{payment_id}/authorize")
def authorize_payment(payment_id: str, body: AuthorizeIn) -> Dict[str, Any]:
    try:
        payment = _ENGINE.authorize(payment_id, maker=body.maker,
                                    checker=body.checker)
    except SettlementBlocked as exc:
        raise HTTPException(422, exc.error_code) from exc
    return _payment_view(payment)


@settlement_roots_router.post("/payments/{payment_id}/submit")
def submit_payment(payment_id: str) -> Dict[str, Any]:
    """Submission attempt — always fails closed until a verified bank
    gateway is wired (BANK_GATEWAY_MISSING)."""
    try:
        payment = _ENGINE.submit(payment_id)
    except SettlementBlocked as exc:
        raise HTTPException(422, exc.error_code) from exc
    return _payment_view(payment)


@settlement_roots_router.post("/payments/{payment_id}/bank-acceptance")
def bank_acceptance(payment_id: str, body: EvidenceMapIn) -> Dict[str, Any]:
    try:
        payment = _ENGINE.record_bank_acceptance(payment_id, dict(body.evidence))
    except SettlementBlocked as exc:
        raise HTTPException(422, exc.error_code) from exc
    return _payment_view(payment)


@settlement_roots_router.post("/payments/{payment_id}/settled")
def settled(payment_id: str, body: EvidenceMapIn) -> Dict[str, Any]:
    try:
        payment = _ENGINE.record_settled(payment_id, dict(body.evidence))
    except SettlementBlocked as exc:
        raise HTTPException(422, exc.error_code) from exc
    return _payment_view(payment)


@settlement_roots_router.post("/payments/{payment_id}/reconcile")
def reconcile(payment_id: str, body: EvidenceMapIn) -> Dict[str, Any]:
    try:
        payment = _ENGINE.reconcile(payment_id, dict(body.evidence))
    except SettlementBlocked as exc:
        raise HTTPException(422, exc.error_code) from exc
    return _payment_view(payment)


@settlement_roots_router.get("/payments/{payment_id}")
def get_payment(payment_id: str) -> Dict[str, Any]:
    payment = _ENGINE.payments.get(payment_id)
    if payment is None:
        raise HTTPException(404, f"payment {payment_id} not found")
    view = _payment_view(payment)
    view["audit"] = [e for e in _ENGINE.audit.entries
                     if e["payment_id"] == payment_id]
    return view


# ---------------------------------------------------------------------------
# Error outbox (read-only observability)
# ---------------------------------------------------------------------------

@settlement_roots_router.get("/errors/outbox")
def error_outbox() -> Dict[str, Any]:
    dispatcher = _ENGINE.dispatcher
    records = getattr(dispatcher.outbox, "records", []) if dispatcher else []
    return {
        "count": len(records),
        "deadLetters": len([r for r in records if r.status == "DEAD_LETTER"]),
        "records": [
            {"topic": r.topic, "status": r.status, "attempts": r.attempts,
             "payload": r.payload}
            for r in records],
    }
