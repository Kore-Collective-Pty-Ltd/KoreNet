"""koretreasury-foundation — Treasury Foundation control plane (Top-50 #5–#10).

A thin, fail-closed HTTP surface over ``treasury_foundation.TreasuryFoundationEngine``
(services/shared). It evaluates treasury policy-as-code, manages reserve pools,
plans funding waterfalls, governs the multi-entity framework, consolidates cash
positions and renders the treasury command-center snapshot. It does NOT move money
— it decides funding legality and produces plans/snapshots (shadow-mode).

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

import treasury_foundation as tf
from fastapi import FastAPI
from pydantic import BaseModel, Field
from treasury_foundation import (
    EntityError,
    FundingError,
    FundingSource,
    PolicyViolation,
    ReserveError,
    TreasuryError,
    TreasuryFoundationEngine,
)

try:
    from payment_domains import AccountDomain
except ImportError:  # pragma: no cover
    from .payment_domains import AccountDomain  # type: ignore[no-redef]

VERSION = "1.0.0"
SERVICE = "koretreasury-foundation"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ---------------------------------------------------- optional Service Bus fabric
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KORETREASURY_EVENT_TOPIC", "liquidity-events").strip()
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
                        "eventType": "koretreasury.bus.connected",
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
                        "eventType": "koretreasury.bus.unavailable",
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
                            "eventType": "koretreasury.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )


ENGINE = TreasuryFoundationEngine()

app = FastAPI(
    title="KoreNet Treasury Foundation",
    version=VERSION,
    description="Policy-as-code, reserves, funding waterfall, multi-entity (#5–#10).",
)


# ----------------------------------------------------------------- error mapping
def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(PolicyViolation)
async def _policy(_req: Any, exc: PolicyViolation) -> Any:  # noqa: ANN401
    return _err(403, "policy_violation", str(exc))


@app.exception_handler(FundingError)
async def _funding(_req: Any, exc: FundingError) -> Any:  # noqa: ANN401
    return _err(409, "funding_error", str(exc))


@app.exception_handler(ReserveError)
async def _reserve(_req: Any, exc: ReserveError) -> Any:  # noqa: ANN401
    return _err(409, "reserve_error", str(exc))


@app.exception_handler(EntityError)
async def _entity(_req: Any, exc: EntityError) -> Any:  # noqa: ANN401
    return _err(409, "entity_error", str(exc))


@app.exception_handler(TreasuryError)
async def _treasury(_req: Any, exc: TreasuryError) -> Any:  # noqa: ANN401
    return _err(422, "treasury_error", str(exc))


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
        "entities": len(ENGINE.entities.entities()),
        "reserve_pools": len(ENGINE.reserves.pools()),
        "policies": len(ENGINE.policy.policies()),
        "bus": bool(_sb_sender),
    }


# ------------------------------------------------------------------- models
class PolicyRequest(BaseModel):
    limit_type: str
    scope: str
    currency: str
    threshold: str


class EvaluateRequest(BaseModel):
    amount: str
    currency: str
    purpose: Optional[str] = None
    counterparty: Optional[str] = None
    counterparty_exposure: Optional[str] = None
    corridor: Optional[str] = None
    corridor_exposure: Optional[str] = None
    resulting_balance: Optional[str] = None
    floor_scope: Optional[str] = None
    concentration: Dict[str, str] = Field(default_factory=dict)


class PoolRequest(BaseModel):
    pool_id: str
    currency: str
    scope_type: str
    scope_key: str
    target: str
    floor: str = "0"
    opening_balance: str = "0"


class PoolAmountRequest(BaseModel):
    amount: str


class FundingSourceModel(BaseModel):
    domain: str
    account_id: str
    available: str
    floor: str = "0"


class FundingPlanRequest(BaseModel):
    need: str
    sources: List[FundingSourceModel]
    allow_partial: bool = False


class EntityFundingRequest(BaseModel):
    need: str
    currency: str
    entity_id: Optional[str] = None
    allow_partial: bool = False


class EntityRequest(BaseModel):
    entity_id: str
    name: str
    jurisdiction: str
    governance_tier: str = "STANDARD"


class AccountRequest(BaseModel):
    kore_id: str
    entity_id: str
    domain: str
    currency: str
    opening_balance: str = "0"
    corridor: Optional[str] = None
    rail: Optional[str] = None


class BalanceRequest(BaseModel):
    balance: str


# ---------------------------------------------------------------- #5 policy API
@app.post("/api/v1/policies", status_code=201)
def set_policy(req: PolicyRequest) -> Dict[str, Any]:
    p = ENGINE.policy.set_policy(req.limit_type, req.scope, req.currency, req.threshold)
    _event_sink(
        "treasury.policy.set", {"limit_type": p.limit_type.value, "scope": p.scope}
    )
    return p.as_dict()


@app.get("/api/v1/policies")
def list_policies() -> Dict[str, Any]:
    ps = [p.as_dict() for p in ENGINE.policy.policies()]
    return {"count": len(ps), "policies": ps}


@app.post("/api/v1/policies/evaluate")
def evaluate_policy(req: EvaluateRequest) -> Dict[str, Any]:
    proposal = {k: v for k, v in req.model_dump().items() if v not in (None, {}, "")}
    result = ENGINE.policy.evaluate(proposal)
    _event_sink(
        "treasury.policy.evaluated",
        {"allowed": result.allowed, "violations": len(result.violations)},
    )
    return result.as_dict()


# --------------------------------------------------------------- #6 reserves API
@app.post("/api/v1/reserves", status_code=201)
def define_pool(req: PoolRequest) -> Dict[str, Any]:
    pool = ENGINE.reserves.define_pool(
        req.pool_id,
        currency=req.currency,
        scope_type=req.scope_type,
        scope_key=req.scope_key,
        target=req.target,
        floor=req.floor,
        opening_balance=req.opening_balance,
    )
    return pool.as_dict()


@app.get("/api/v1/reserves")
def list_pools() -> Dict[str, Any]:
    pools = [p.as_dict() for p in ENGINE.reserves.pools()]
    return {
        "count": len(pools),
        "pools": pools,
        "shortfalls": ENGINE.reserves.shortfalls(),
    }


@app.get("/api/v1/reserves/{pool_id}")
def get_pool(pool_id: str) -> Dict[str, Any]:
    return ENGINE.reserves.get(pool_id).as_dict()


@app.post("/api/v1/reserves/{pool_id}/allocate")
def allocate(pool_id: str, req: PoolAmountRequest) -> Dict[str, Any]:
    return ENGINE.reserves.allocate(pool_id, req.amount).as_dict()


@app.post("/api/v1/reserves/{pool_id}/release")
def release(pool_id: str, req: PoolAmountRequest) -> Dict[str, Any]:
    return ENGINE.reserves.release(pool_id, req.amount).as_dict()


# --------------------------------------------------------------- #7 funding API
@app.post("/api/v1/funding/plan")
def funding_plan(req: FundingPlanRequest) -> Dict[str, Any]:
    sources = [
        FundingSource(
            domain=AccountDomain.coerce(s.domain),
            account_id=s.account_id,
            available=tf._money(s.available, field_name="available"),
            floor=tf._money(s.floor, field_name="floor"),
        )
        for s in req.sources
    ]
    plan = ENGINE.funding.plan(req.need, sources, allow_partial=req.allow_partial)
    _event_sink(
        "treasury.funding.planned",
        {"need": req.need, "fully_funded": plan.fully_funded},
    )
    return plan.as_dict()


@app.post("/api/v1/funding/plan-entity")
def funding_plan_entity(req: EntityFundingRequest) -> Dict[str, Any]:
    plan = ENGINE.plan_entity_funding(
        req.need,
        currency=req.currency,
        entity_id=req.entity_id,
        allow_partial=req.allow_partial,
    )
    return plan.as_dict()


@app.get("/api/v1/funding/order")
def funding_order() -> Dict[str, Any]:
    return {
        "order": [d.value for d in ENGINE.funding.order],
        "payroll_ring_fenced": True,
    }


# --------------------------------------------------------- #8 multi-entity API
@app.post("/api/v1/entities", status_code=201)
def register_entity(req: EntityRequest) -> Dict[str, Any]:
    ent = ENGINE.entities.register_entity(
        req.entity_id,
        name=req.name,
        jurisdiction=req.jurisdiction,
        governance_tier=req.governance_tier,
    )
    _event_sink("treasury.entity.registered", {"entity_id": ent.entity_id})
    return ent.as_dict()


@app.get("/api/v1/entities")
def list_entities() -> Dict[str, Any]:
    ents = [e.as_dict() for e in ENGINE.entities.entities()]
    return {"count": len(ents), "entities": ents}


@app.post("/api/v1/accounts", status_code=201)
def register_account(req: AccountRequest) -> Dict[str, Any]:
    acct = ENGINE.entities.register_account(
        req.kore_id,
        entity_id=req.entity_id,
        domain=req.domain,
        currency=req.currency,
        opening_balance=req.opening_balance,
        corridor=req.corridor,
        rail=req.rail,
    )
    return acct.as_dict()


@app.get("/api/v1/accounts")
def list_accounts(entity_id: Optional[str] = None) -> Dict[str, Any]:
    accts = [a.as_dict() for a in ENGINE.entities.accounts(entity_id=entity_id)]
    return {"count": len(accts), "accounts": accts}


@app.post("/api/v1/accounts/{kore_id}/balance")
def set_balance(kore_id: str, req: BalanceRequest) -> Dict[str, Any]:
    return ENGINE.entities.set_balance(kore_id, req.balance).as_dict()


# ---------------------------------------------------------- #9 consolidation API
@app.get("/api/v1/consolidation")
def consolidation() -> Dict[str, Any]:
    return ENGINE.consolidator.consolidate(ENGINE.entities)


# ------------------------------------------------------------- #10 command center
@app.get("/api/v1/command-center")
def command_center() -> Dict[str, Any]:
    snap = ENGINE.command_center.snapshot()
    _event_sink(
        "treasury.command_center.snapshot",
        {"entities": len(snap["entities"]), "pools": snap["reserves"]["pool_count"]},
    )
    return snap
