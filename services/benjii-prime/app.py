"""Benjii Prime control-plane service — HTTP surface for the KoreNet doctrine.

Exposes the canonical KoreID primitive and the Benjii Prime single-authority
orchestrator (services/shared) over a small FastAPI. This is the deployable
control plane: a single-replica authority (SINGLE_AUTHORITY) that other Benjii
instances register with, that gates ML deployments, aggregates decisions, and
mints/verifies KoreIDs.

Every authoritative action emits a mandatory structured event to stdout
(NO_EVENT_NO_ACTION); production wiring can forward these to Azure Service Bus /
KoreChain. All doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import benjii_prime as bp
import koreid
from benjii_prime import AlignmentState, BenjiiPrime, BenjiiPrimeError, Decision
from koreid import KoreIdError

VERSION = "1.0.0"
SERVICE = "benjii-prime"

# ---------------------------------------------------------------- logging / events
logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


def _event_sink(event: Dict[str, Any]) -> None:
    """Authoritative event emission: structured JSON to stdout (never raises).

    A production build can additionally publish to Azure Service Bus / anchor to
    KoreChain here; logging is the always-available durable record that satisfies
    NO_EVENT_NO_ACTION so the action may proceed.
    """
    _log.info(json.dumps({"korenet_event": event, "service": SERVICE, "version": VERSION}))


# ---------------------------------------------------------------- single authority
_CANON = AlignmentState(
    alignment_version=os.getenv("BENJII_ALIGNMENT_VERSION", "v1"),
    model_version=os.getenv("BENJII_MODEL_VERSION", "gpt-4o"),
    memory_digest=os.getenv("BENJII_MEMORY_DIGEST", "genesis"),
)
PRIME = BenjiiPrime(canonical=_CANON, event_sink=_event_sink)

app = FastAPI(title="Benjii Prime", version=VERSION, description="KoreNet single-authority control plane")


# ---------------------------------------------------------------- models
class MintReq(BaseModel):
    type: str
    domain: str
    payload: Any
    parent: str = koreid.GENESIS_ROOT


class VerifyReq(BaseModel):
    kore_id: str
    type: str
    domain: str
    payload: Any
    parent: str = koreid.GENESIS_ROOT


class ValidateReq(BaseModel):
    kore_id: str


class RegisterReq(BaseModel):
    instance_id: str
    kore_id: str
    alignment_version: str
    model_version: str
    memory_digest: str


class MlDeployReq(BaseModel):
    kore_id: str
    model_version: str
    signature: str
    approver: str


class DecisionIn(BaseModel):
    kore_id: str
    instance_id: str
    choice: str
    confidence: float = 1.0


class AggregateReq(BaseModel):
    decisions: List[DecisionIn]
    quorum: float = Field(default=0.5, gt=0, le=1)


# ---------------------------------------------------------------- health
@app.get("/health")
@app.get("/healthz")
def health() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "service": SERVICE,
        "version": VERSION,
        "authority": PRIME.authority_kore_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------- KoreID
@app.post("/api/v1/koreid/mint")
def koreid_mint(req: MintReq) -> Dict[str, str]:
    try:
        return {"kore_id": koreid.mint(req.type, req.domain, req.payload, parent=req.parent)}
    except KoreIdError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/v1/koreid/verify")
def koreid_verify(req: VerifyReq) -> Dict[str, bool]:
    return {"verified": koreid.verify(req.kore_id, req.type, req.domain, req.payload, parent=req.parent)}


@app.post("/api/v1/koreid/validate")
def koreid_validate(req: ValidateReq) -> Dict[str, Any]:
    if not koreid.is_valid(req.kore_id):
        return {"valid": False}
    p = koreid.parse(req.kore_id)
    return {"valid": True, "type": p.type, "domain": p.domain, "date": p.date, "hash": p.hash}


# ---------------------------------------------------------------- Benjii Prime
def _state_dict(s: bp.InstanceState) -> Dict[str, Any]:
    return {
        "instance_id": s.instance_id,
        "kore_id": s.kore_id,
        "alignment_version": s.alignment_version,
        "model_version": s.model_version,
        "memory_digest": s.memory_digest,
        "status": s.status,
        "last_seen": s.last_seen.astimezone(timezone.utc).isoformat(),
    }


@app.get("/api/v1/prime/status")
def prime_status() -> Dict[str, Any]:
    return {
        "authority_kore_id": PRIME.authority_kore_id,
        "canonical": {
            "alignment_version": PRIME.canonical.alignment_version,
            "model_version": PRIME.canonical.model_version,
            "memory_digest": PRIME.canonical.memory_digest,
        },
        "instance_count": len(PRIME.instances()),
        "drifted_count": len(PRIME.drifted_instances()),
    }


@app.post("/api/v1/prime/instances")
def register_instance(req: RegisterReq) -> Dict[str, Any]:
    try:
        st = PRIME.register_instance(
            req.instance_id, req.kore_id, req.alignment_version, req.model_version, req.memory_digest
        )
        return _state_dict(st)
    except BenjiiPrimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/v1/prime/instances")
def list_instances() -> List[Dict[str, Any]]:
    return [_state_dict(s) for s in PRIME.instances()]


@app.get("/api/v1/prime/drift")
def drift() -> List[Dict[str, Any]]:
    return [_state_dict(s) for s in PRIME.drifted_instances()]


@app.post("/api/v1/prime/ml-deployments/approve")
def approve_ml(req: MlDeployReq) -> Dict[str, Any]:
    ap = PRIME.approve_ml_deployment(req.model_dump())
    return {
        "kore_id": ap.kore_id,
        "deployment_kore_id": ap.deployment_kore_id,
        "model_version": ap.model_version,
        "approved": ap.approved,
        "reason": ap.reason,
    }


@app.post("/api/v1/prime/decisions/aggregate")
def aggregate(req: AggregateReq) -> Dict[str, Any]:
    decisions = [Decision(d.kore_id, d.instance_id, d.choice, d.confidence) for d in req.decisions]
    try:
        agg = PRIME.aggregate_decisions(decisions, quorum=req.quorum)
    except BenjiiPrimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {
        "kore_id": agg.kore_id,
        "choice": agg.choice,
        "weight": agg.weight,
        "total_weight": agg.total_weight,
        "quorum": agg.quorum,
        "contributors": list(agg.contributors),
    }
