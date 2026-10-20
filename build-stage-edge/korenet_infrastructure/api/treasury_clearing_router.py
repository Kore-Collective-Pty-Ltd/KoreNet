"""FastAPI router exposing the Segregated Treasury Clearing Core.

Mounted at ``/api/v1/treasury-clearing``. Read routes are pure (no state change);
flow routes drive the governed clearing pipeline. This router intentionally does
NOT execute any external money movement — it operates the internal clearing
sub-ledger, decisioning and reconciliation that MUST precede any rail dispatch.
"""

from __future__ import annotations

import logging
from datetime import date as _date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.treasury_clearing import (
    AccountDomain,
    Allocation,
    Beneficiary,
    CanonicalEntry,
    CanonicalPayment,
    CashFlowDirection,
    CashFlowEvent,
    CouponPayment,
    DomainAccount,
    EncumbranceState,
    FlowType,
    InstrumentType,
    LiquidityClass,
    Money,
    PayoutRequest,
    PostalAddress,
    RoutingMode,
    ScenarioType,
    SecuritiesInstrument,
    StressScenario,
    TreasuryClearingError,
    Urgency,
    build_default_service,
)

logger = logging.getLogger("KoreNet.TreasuryClearingRouter")

treasury_clearing_router = APIRouter(
    prefix="/api/v1/treasury-clearing", tags=["Treasury Clearing"]
)


def _service():
    return build_default_service()


# ── request models ──────────────────────────────────────────────────────
class AccountModel(BaseModel):
    account_id: str
    domain: str
    currency: str
    display_name: str = ""
    bank_bic: str = ""
    account_number: str = ""
    sweep_target: bool = False


class FlowRequest(BaseModel):
    source_id: str
    dest_id: str
    amount: str = Field(..., description="Decimal amount as string, e.g. '1000.00'")
    currency: str
    uetr: Optional[str] = None
    correlation_id: Optional[str] = None
    corridor: str = ""
    rail: str = ""


class TypedFlowRequest(BaseModel):
    flow_type: str = Field(..., description="INBOUND|OUTBOUND|PAYROLL|PREFUND|SWEEP")
    source_id: str
    dest_id: str
    amount: str
    currency: str
    uetr: Optional[str] = None
    correlation_id: Optional[str] = None
    corridor: str = ""
    rail: str = ""


def _err(exc: Exception) -> HTTPException:
    if isinstance(exc, TreasuryClearingError):
        return HTTPException(status_code=422, detail=exc.to_dict())
    return HTTPException(
        status_code=500, detail={"code": "INTERNAL", "message": str(exc)}
    )


# ── health ──────────────────────────────────────────────────────────────
@treasury_clearing_router.get("/health")
async def health() -> Dict[str, Any]:
    return {"status": "OK", "service": "treasury-clearing-core", "healthy": True}


# ── topology ────────────────────────────────────────────────────────────
@treasury_clearing_router.get("/topology")
async def get_topology() -> Dict[str, Any]:
    svc = _service()
    return {"accounts": [a.to_dict() for a in svc.registry.all()]}


@treasury_clearing_router.post("/topology/accounts")
async def register_account(account: AccountModel) -> Dict[str, Any]:
    svc = _service()
    try:
        domain = AccountDomain(account.domain)
        registered = svc.register_account(
            DomainAccount(
                account_id=account.account_id,
                domain=domain,
                currency=account.currency,
                display_name=account.display_name,
                bank_bic=account.bank_bic,
                account_number=account.account_number,
                sweep_target=account.sweep_target,
            )
        )
        return {"registered": registered.to_dict()}
    except ValueError:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_DOMAIN", "message": account.domain}
        )
    except Exception as exc:
        raise _err(exc)


# ── flows ───────────────────────────────────────────────────────────────
@treasury_clearing_router.post("/flows")
async def run_flow(req: TypedFlowRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        flow = FlowType(req.flow_type)
        amount = Money.of(req.amount, req.currency)
        inst = svc.run_flow(
            flow_type=flow,
            source_id=req.source_id,
            dest_id=req.dest_id,
            amount=amount,
            uetr=req.uetr,
            correlation_id=req.correlation_id,
            corridor=req.corridor,
            rail=req.rail,
        )
        return {"instruction": inst.to_dict()}
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_FLOW_TYPE", "message": str(exc)}
        )
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/flows/inbound")
async def inbound(req: FlowRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        inst = svc.inbound(
            external_ref=req.source_id,
            switch_id=req.dest_id,
            amount=Money.of(req.amount, req.currency),
            uetr=req.uetr,
            correlation_id=req.correlation_id,
            corridor=req.corridor,
            rail=req.rail,
        )
        return {"instruction": inst.to_dict()}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/flows/outbound")
async def outbound(req: FlowRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        inst = svc.outbound(
            settlement_id=req.source_id,
            external_ref=req.dest_id,
            amount=Money.of(req.amount, req.currency),
            uetr=req.uetr,
            correlation_id=req.correlation_id,
            corridor=req.corridor,
            rail=req.rail,
        )
        return {"instruction": inst.to_dict()}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/flows/payroll")
async def payroll(req: FlowRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        inst = svc.payroll(
            payroll_id=req.source_id,
            external_ref=req.dest_id,
            amount=Money.of(req.amount, req.currency),
            uetr=req.uetr,
            correlation_id=req.correlation_id,
        )
        return {"instruction": inst.to_dict()}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/flows/prefund")
async def prefund(req: FlowRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        inst = svc.prefund(
            treasury_core_id=req.source_id,
            operational_id=req.dest_id,
            amount=Money.of(req.amount, req.currency),
            correlation_id=req.correlation_id,
        )
        return {"instruction": inst.to_dict()}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/flows/{clearing_id}")
async def get_flow(clearing_id: str) -> Dict[str, Any]:
    svc = _service()
    try:
        return {"instruction": svc.clearing.get(clearing_id).to_dict()}
    except Exception as exc:
        raise _err(exc)


# ── liquidity, reconciliation, KPIs ────────────────────────────────────
@treasury_clearing_router.get("/liquidity/positions")
async def liquidity_positions() -> Dict[str, Any]:
    return _service().liquidity_snapshot()


@treasury_clearing_router.get("/reconciliation/clearing")
async def clearing_reconciliation() -> Dict[str, Any]:
    return _service().clearing_reconciliation()


@treasury_clearing_router.get("/kpis")
async def kpis() -> Dict[str, Any]:
    return _service().validation_kpis()


@treasury_clearing_router.get("/telemetry/recent")
async def recent_telemetry(
    limit: int = 100, event_type: Optional[str] = None
) -> Dict[str, Any]:
    return {"events": _service().telemetry.recent(limit=limit, event_type=event_type)}


# ── sweep / ZBA ─────────────────────────────────────────────────────────
@treasury_clearing_router.get("/sweep/plan")
async def sweep_plan() -> Dict[str, Any]:
    return _service().sweep.build_plan().to_dict()


@treasury_clearing_router.post("/sweep/execute")
async def sweep_execute() -> Dict[str, Any]:
    svc = _service()
    try:
        results = svc.sweep.execute()
        return {"swept": results, "zba_residual": svc.sweep.verify_zba()}
    except Exception as exc:
        raise _err(exc)


# ── Tier 2: cutoff/calendar (#22), rail decisioning (#17), queue (#9) ───
@treasury_clearing_router.get("/calendar/status")
async def calendar_status() -> Dict[str, Any]:
    return _service().calendar.status()


class RailDecisionRequest(BaseModel):
    amount: str
    currency: str
    corridor: str = ""
    urgency: str = "NORMAL"
    beneficiary_instant_capable: bool = True


@treasury_clearing_router.post("/routing/decide")
async def routing_decide(req: RailDecisionRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.decide_rail(
            amount=Money.of(req.amount, req.currency),
            corridor=req.corridor,
            urgency=Urgency(req.urgency),
            beneficiary_instant_capable=req.beneficiary_instant_capable,
        )
    except ValueError:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_URGENCY", "message": req.urgency}
        )
    except Exception as exc:
        raise _err(exc)


class SettlementSubmitRequest(BaseModel):
    flow_type: str
    source_id: str
    dest_id: str
    amount: str
    currency: str
    rail: Optional[str] = None
    urgency: str = "NORMAL"
    corridor: str = ""
    uetr: Optional[str] = None
    correlation_id: Optional[str] = None
    beneficiary_instant_capable: bool = True


@treasury_clearing_router.post("/settlement-queue/submit")
async def settlement_submit(req: SettlementSubmitRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.submit_for_settlement(
            flow_type=FlowType(req.flow_type),
            source_id=req.source_id,
            dest_id=req.dest_id,
            amount=Money.of(req.amount, req.currency),
            rail=req.rail,
            urgency=Urgency(req.urgency),
            corridor=req.corridor,
            uetr=req.uetr,
            correlation_id=req.correlation_id,
            beneficiary_instant_capable=req.beneficiary_instant_capable,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_ENUM", "message": str(exc)}
        )
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/settlement-queue")
async def settlement_queue_snapshot() -> Dict[str, Any]:
    return _service().settlement_queue.snapshot()


@treasury_clearing_router.post("/settlement-queue/release-ready")
async def settlement_release_ready(limit: Optional[int] = None) -> Dict[str, Any]:
    svc = _service()
    try:
        return {"released": svc.release_ready(limit=limit)}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/settlement-queue/{clearing_id}/release")
async def settlement_release_one(clearing_id: str) -> Dict[str, Any]:
    svc = _service()
    try:
        return {"entry": svc.settlement_queue.release(clearing_id).to_dict()}
    except Exception as exc:
        raise _err(exc)


# ── Tier 3: ISO 20022 (#6), reconciliation (#13), exception workbench (#14) ─
class Iso20022Request(BaseModel):
    amount: str
    currency: str
    debtor_name: str
    debtor_account: str
    debtor_agent_bic: str
    creditor_name: str
    creditor_account: str
    creditor_agent_bic: str
    uetr: Optional[str] = None
    remittance_info: str = ""
    message: str = "pain.001"  # pain.001 | pacs.008


@treasury_clearing_router.post("/iso20022/build")
async def iso20022_build(req: Iso20022Request) -> Dict[str, Any]:
    svc = _service()
    try:
        payment = CanonicalPayment(
            amount=Money.of(req.amount, req.currency),
            debtor_name=req.debtor_name,
            debtor_account=req.debtor_account,
            debtor_agent_bic=req.debtor_agent_bic,
            creditor_name=req.creditor_name,
            creditor_account=req.creditor_account,
            creditor_agent_bic=req.creditor_agent_bic,
            uetr=req.uetr or "",
            remittance_info=req.remittance_info,
        )
        if req.message == "pacs.008":
            xml = svc.iso20022.to_pacs008(payment)
        else:
            xml = svc.iso20022.to_pain001(payment)
        return {"message": req.message, "uetr": payment.uetr, "xml": xml}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/reconciliation/multilayer")
async def reconciliation_multilayer() -> Dict[str, Any]:
    return _service().run_multilayer_reconciliation()


@treasury_clearing_router.get("/exceptions")
async def list_exceptions(include_resolved: bool = False) -> Dict[str, Any]:
    svc = _service()
    return {
        "summary": svc.workbench.summary(),
        "items": svc.list_exceptions(include_resolved=include_resolved),
    }


@treasury_clearing_router.post("/exceptions/{clearing_id}/retry")
async def exception_retry(clearing_id: str) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.workbench.retry(clearing_id)
    except Exception as exc:
        raise _err(exc)


class ResolveRequest(BaseModel):
    note: str


@treasury_clearing_router.post("/exceptions/{clearing_id}/resolve")
async def exception_resolve(clearing_id: str, req: ResolveRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.workbench.resolve(clearing_id, req.note)
    except Exception as exc:
        raise _err(exc)


# ── Tier 4: forecasting (#15), stress (#16), dead-letter (#27) ─────────────
class CashFlowEventRequest(BaseModel):
    value_date: str
    currency: str
    direction: str  # INFLOW | OUTFLOW
    amount: str
    source: str = ""
    confidence: float = 1.0
    domain: str = ""
    description: str = ""


@treasury_clearing_router.post("/forecast/schedule")
async def forecast_schedule(req: CashFlowEventRequest) -> Dict[str, Any]:
    from datetime import date as _date

    svc = _service()
    try:
        ev = CashFlowEvent(
            value_date=_date.fromisoformat(req.value_date),
            currency=req.currency,
            direction=CashFlowDirection(req.direction),
            amount_minor=Money.of(req.amount, req.currency).minor,
            source=req.source,
            confidence=req.confidence,
            domain=req.domain,
            description=req.description,
        )
        return {"scheduled": svc.schedule_cash_flow(ev).to_dict()}
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_EVENT", "message": str(exc)}
        )
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/forecast")
async def forecast(
    currency: str, horizon_days: int = 14, buffer: Optional[str] = None
) -> Dict[str, Any]:
    svc = _service()
    try:
        buf = Money.of(buffer, currency) if buffer else None
        return svc.forecast_liquidity(
            currency=currency, horizon_days=horizon_days, buffer=buf
        )
    except Exception as exc:
        raise _err(exc)


class StressRequest(BaseModel):
    scenario: str
    currency: str
    horizon_days: int = 14
    factor: float = 1.0
    shift_days: int = 0
    source_match: str = ""
    inject_amount: Optional[str] = None
    inject_date: Optional[str] = None
    buffer: Optional[str] = None


@treasury_clearing_router.post("/stress/run")
async def stress_run(req: StressRequest) -> Dict[str, Any]:
    from datetime import date as _date

    svc = _service()
    try:
        scenario = StressScenario(
            scenario=ScenarioType(req.scenario),
            factor=req.factor,
            shift_days=req.shift_days,
            source_match=req.source_match,
            inject_amount_minor=(
                Money.of(req.inject_amount, req.currency).minor
                if req.inject_amount
                else 0
            ),
            inject_date=(
                _date.fromisoformat(req.inject_date) if req.inject_date else None
            ),
            inject_currency=req.currency,
        )
        buf = Money.of(req.buffer, req.currency) if req.buffer else None
        return svc.run_stress(
            scenario, currency=req.currency, horizon_days=req.horizon_days, buffer=buf
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_SCENARIO", "message": str(exc)}
        )
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/deadletter")
async def deadletter_snapshot() -> Dict[str, Any]:
    return _service().deadletter.snapshot()


@treasury_clearing_router.post("/deadletter/replay")
async def deadletter_replay(
    kind: Optional[str] = None, max_entries: Optional[int] = None
) -> Dict[str, Any]:
    svc = _service()
    return {
        "replayed": [
            e.to_dict()
            for e in svc.deadletter.replay(kind=kind, max_entries=max_entries)
        ]
    }


@treasury_clearing_router.get("/deadletter/resync-plan")
async def deadletter_resync_plan() -> Dict[str, Any]:
    return _service().deadletter.resync_plan()


# ── Tier 5: exposure (#20), fee analytics (#21), migration/rollback (#28) ──
@treasury_clearing_router.get("/exposure")
async def exposure_snapshot() -> Dict[str, Any]:
    return _service().exposure_snapshot()


@treasury_clearing_router.get("/fees/analytics")
async def fee_analytics() -> Dict[str, Any]:
    return _service().fee_analytics()


@treasury_clearing_router.get("/migration/status")
async def migration_status() -> Dict[str, Any]:
    return _service().migration_status()


@treasury_clearing_router.get("/migration/rollback-triggers")
async def migration_rollback_triggers() -> Dict[str, Any]:
    return _service().evaluate_rollback()


class MigrationModeRequest(BaseModel):
    domain: str
    reason: str = ""


@treasury_clearing_router.post("/migration/rollback")
async def migration_rollback(req: MigrationModeRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.migration.rollback(
            AccountDomain(req.domain), reason=req.reason or "manual rollback"
        )
    except ValueError:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_DOMAIN", "message": req.domain}
        )
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.post("/migration/activate")
async def migration_activate(req: MigrationModeRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.migration.activate(
            AccountDomain(req.domain), reason=req.reason or "re-activated"
        )
    except ValueError:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_DOMAIN", "message": req.domain}
        )
    except Exception as exc:
        raise _err(exc)


# ── Tier 6: beneficiary validation (#7), batch payout (#11), multi-party (#12) ─
class AddressModel(BaseModel):
    country: str = ""
    town_name: str = ""
    street_name: str = ""
    building_number: str = ""
    post_code: str = ""
    address_lines: List[str] = []


class BeneficiaryModel(BaseModel):
    name: str
    account: str
    agent_bic: str = ""
    address: AddressModel = AddressModel()


@treasury_clearing_router.post("/beneficiary/validate")
async def beneficiary_validate(req: BeneficiaryModel) -> Dict[str, Any]:
    svc = _service()
    ben = Beneficiary(
        name=req.name,
        account=req.account,
        agent_bic=req.agent_bic,
        address=PostalAddress(
            country=req.address.country,
            town_name=req.address.town_name,
            street_name=req.address.street_name,
            building_number=req.address.building_number,
            post_code=req.address.post_code,
            address_lines=list(req.address.address_lines),
        ),
    )
    return svc.validate_beneficiary(ben)


class PayoutItem(BaseModel):
    reference: str
    settlement_id: str
    external_ref: str
    amount: str
    currency: str
    corridor: str = ""
    rail: Optional[str] = None
    urgency: str = "NORMAL"


class PayoutBatchRequest(BaseModel):
    correlation_id: Optional[str] = None
    payouts: List[PayoutItem]


@treasury_clearing_router.post("/payouts/batch")
async def payouts_batch(req: PayoutBatchRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        requests = [
            PayoutRequest(
                reference=p.reference,
                settlement_id=p.settlement_id,
                external_ref=p.external_ref,
                amount=Money.of(p.amount, p.currency),
                corridor=p.corridor,
                rail=p.rail,
                urgency=Urgency(p.urgency),
            )
            for p in req.payouts
        ]
        return svc.submit_payout_batch(requests, correlation_id=req.correlation_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_PAYOUT", "message": str(exc)}
        )
    except Exception as exc:
        raise _err(exc)


class AllocationModel(BaseModel):
    beneficiary_id: str
    external_ref: str
    amount: str
    rail: str = ""


class MultiPartyCreateRequest(BaseModel):
    total: str
    currency: str
    settlement_source_id: str
    treasury_core_id: str
    correlation_id: Optional[str] = None
    allocations: List[AllocationModel]


@treasury_clearing_router.post("/multiparty/execute")
async def multiparty_execute(req: MultiPartyCreateRequest) -> Dict[str, Any]:
    """Create -> allocate -> fund -> disburse in one governed call."""
    svc = _service()
    try:
        total = Money.of(req.total, req.currency)
        settlement = svc.multiparty.create(
            total=total,
            settlement_source_id=req.settlement_source_id,
            correlation_id=req.correlation_id,
        )
        allocations = [
            Allocation(
                beneficiary_id=a.beneficiary_id,
                external_ref=a.external_ref,
                amount=Money.of(a.amount, req.currency),
                rail=a.rail,
            )
            for a in req.allocations
        ]
        svc.multiparty.allocate(settlement.settlement_id, allocations)
        svc.multiparty.fund(
            settlement.settlement_id, treasury_core_id=req.treasury_core_id
        )
        result = svc.multiparty.disburse(settlement.settlement_id)
        return {"settlement": result.to_dict()}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/multiparty/{settlement_id}")
async def multiparty_get(settlement_id: str) -> Dict[str, Any]:
    svc = _service()
    try:
        return {"settlement": svc.multiparty.get(settlement_id).to_dict()}
    except Exception as exc:
        raise _err(exc)


class InstantReadinessRequest(BaseModel):
    amount: str
    currency: str
    source_id: str
    corridor: str = ""
    beneficiary_instant_capable: bool = True
    approved: bool = False


@treasury_clearing_router.post("/instant/readiness")
async def instant_readiness(req: InstantReadinessRequest) -> Dict[str, Any]:
    svc = _service()
    try:
        return svc.assess_instant_readiness(
            amount=Money.of(req.amount, req.currency),
            source_id=req.source_id,
            corridor=req.corridor,
            beneficiary_instant_capable=req.beneficiary_instant_capable,
            approved=req.approved,
        )
    except Exception as exc:
        raise _err(exc)


# ── #5: bank connectivity adapters (reference adapter; live adapters via KV) ──
@treasury_clearing_router.get("/bank-adapters")
async def bank_adapters_list() -> Dict[str, Any]:
    return {"adapters": _service().bank_adapters.list_adapters()}


@treasury_clearing_router.get("/bank-adapters/{bank_id}/balance")
async def bank_adapter_balance(
    bank_id: str, account_ref: str, currency: str
) -> Dict[str, Any]:
    svc = _service()
    try:
        adapter = svc.bank_adapters.get(bank_id)
        bal = adapter.get_balance(account_ref, currency)
        return {
            "bank_id": bank_id,
            "account_ref": account_ref,
            "balance": bal.to_dict(),
        }
    except Exception as exc:
        raise _err(exc)


class InitiatePaymentRequest(BaseModel):
    source_account_ref: str
    beneficiary_ref: str
    amount: str
    currency: str
    corridor: str = ""
    rail: str = ""
    uetr: str = ""


@treasury_clearing_router.post("/bank-adapters/{bank_id}/initiate-payment")
async def bank_adapter_initiate(
    bank_id: str, req: InitiatePaymentRequest
) -> Dict[str, Any]:
    svc = _service()
    try:
        from korenet_infrastructure.treasury_clearing import PaymentInstruction

        adapter = svc.bank_adapters.get(bank_id)
        result = adapter.initiate_payment(
            PaymentInstruction(
                source_account_ref=req.source_account_ref,
                beneficiary_ref=req.beneficiary_ref,
                amount=Money.of(req.amount, req.currency),
                corridor=req.corridor,
                rail=req.rail,
                uetr=req.uetr,
            )
        )
        return result.to_dict()
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/bank-adapters/{bank_id}/statement")
async def bank_adapter_statement(
    bank_id: str, account_ref: str, currency: str
) -> Dict[str, Any]:
    svc = _service()
    try:
        adapter = svc.bank_adapters.get(bank_id)
        entries = adapter.fetch_statement(account_ref, currency)
        return {
            "bank_id": bank_id,
            "account_ref": account_ref,
            "entries": [e.to_dict() for e in entries],
        }
    except Exception as exc:
        raise _err(exc)


# ── UETR utility ────────────────────────────────────────────────────────
@treasury_clearing_router.get("/uetr/generate")
async def uetr_generate(prefix: str = "") -> Dict[str, Any]:
    return {"uetr": _service().uetr.generate(prefix=prefix)}


@treasury_clearing_router.get("/uetr/validate")
async def uetr_validate(value: str) -> Dict[str, Any]:
    svc = _service()
    valid = svc.uetr.is_valid(value)
    out: Dict[str, Any] = {"input": value, "valid": valid}
    if not valid:
        try:
            out["normalized"] = svc.uetr.normalize(value)
            out["valid"] = True
        except TreasuryClearingError as exc:
            out["error"] = exc.to_dict()
    return out


# ── securities overlay (#67-#71) ─────────────────────────────────
class CouponModel(BaseModel):
    pay_date: str = Field(..., description="ISO date YYYY-MM-DD")
    amount_minor: int


class InstrumentModel(BaseModel):
    instrument_id: str
    instrument_type: str = Field(..., description="BOND|NCD|TBILL")
    issuer: str
    currency: str
    face_value_minor: int
    issue_date: str = Field(..., description="ISO date YYYY-MM-DD")
    maturity_date: str = Field(..., description="ISO date YYYY-MM-DD")
    coupon_rate_bps: int = 0
    coupons: List[CouponModel] = Field(default_factory=list)
    liquidity_class: str = "NON_HQLA"
    encumbrance: str = "FREE"
    reserve: bool = False
    custody: str = ""


def _parse_date(value: str) -> _date:
    try:
        return _date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "BAD_DATE", "message": value}
        ) from exc


@treasury_clearing_router.post("/securities/instruments")
async def register_instrument(inst: InstrumentModel) -> Dict[str, Any]:
    svc = _service()
    try:
        registered = svc.securities.register(
            SecuritiesInstrument(
                instrument_id=inst.instrument_id,
                instrument_type=InstrumentType.coerce(inst.instrument_type),
                issuer=inst.issuer,
                currency=inst.currency,
                face_value_minor=inst.face_value_minor,
                issue_date=_parse_date(inst.issue_date),
                maturity_date=_parse_date(inst.maturity_date),
                coupon_rate_bps=inst.coupon_rate_bps,
                coupons=tuple(
                    CouponPayment(_parse_date(c.pay_date), c.amount_minor)
                    for c in inst.coupons
                ),
                liquidity_class=LiquidityClass.coerce(inst.liquidity_class),
                encumbrance=EncumbranceState.coerce(inst.encumbrance),
                reserve=inst.reserve,
                custody=inst.custody,
            )
        )
        return {"registered": registered.to_dict()}
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/securities/inventory")
async def securities_inventory(currency: Optional[str] = None) -> Dict[str, Any]:
    svc = _service()
    items = svc.securities.by_currency(currency) if currency else svc.securities.all()
    return {"instruments": [i.to_dict() for i in items]}


@treasury_clearing_router.get("/securities/position")
async def securities_position(
    currency: str, as_of: Optional[str] = None
) -> Dict[str, Any]:
    svc = _service()
    day = _parse_date(as_of) if as_of else _date.today()
    try:
        return svc.securities_positions.position(currency, day).to_dict()
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/securities/maturity-ladder")
async def securities_maturity_ladder(
    currency: str, as_of: Optional[str] = None
) -> Dict[str, Any]:
    svc = _service()
    day = _parse_date(as_of) if as_of else _date.today()
    try:
        return svc.maturity_ladder.build(currency, day).to_dict()
    except Exception as exc:
        raise _err(exc)


@treasury_clearing_router.get("/securities/forecast-events")
async def securities_forecast_events(
    currency: str, horizon_days: int = 90, as_of: Optional[str] = None
) -> Dict[str, Any]:
    svc = _service()
    day = _parse_date(as_of) if as_of else _date.today()
    try:
        events = svc.securities_forecast_bridge.events(currency, day, horizon_days)
        return {
            "currency": currency.upper(),
            "as_of": day.isoformat(),
            "horizon_days": horizon_days,
            "events": [e.to_dict() for e in events],
        }
    except Exception as exc:
        raise _err(exc)
