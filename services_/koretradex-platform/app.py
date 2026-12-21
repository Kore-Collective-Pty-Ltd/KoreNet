"""KoreTradeX Trade Finance — HTTP surface (FastAPI).

Exposes three authenticated trade-operation bounded contexts:

  Documentary credit (UCP 600) ... draft / issue / present documents / examine /
      PROPOSE payment (gated) / reject / cancel  + audit
  Receivables & supply-chain finance ... register / verify / PROPOSE finance
      (gated advance) / PROPOSE settlement (gated) / dispute / write-off + audit
  Counterparty risk ............... register / assess (deterministic score) /
      set limit / set exposure (over-limit guard) / suspend / reactivate

DOCTRINE — nothing executes value movement. A compliant letter of credit reaches
PAYMENT_PROPOSED; a financed invoice reaches FINANCE_PROPOSED / SETTLEMENT_PROPOSED
— the actual disbursement/settlement is a gated runbook-executor action
(CONFIRM RUNBOOK EXECUTION + PNR preflight). Money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose-payment/propose-finance/propose-settlement transitions are internal
# outcomes that advance workflow — each is preceded by a durable
# InternalOutcomeDecision. These services NEVER hold settlement evidence:
# payment-adjacent responses carry canonicalEvidenceClass=None.
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from domain import (  # noqa: E402
    CounterpartyProfile,
    Invoice,
    LetterOfCredit,
    TradeError,
)
from auth import AuthorizationError, verify_operator  # noqa: E402
from ecosystem_control_center import (  # noqa: E402
    build_autoheal_proposal,
    build_gaps,
    build_overview,
    build_product_fabric,
    probe_portals,
    render_control_center_html,
)
from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402
from ucp import Presentation, PresentedDocument  # noqa: E402

VERSION = "1.0.0"
SERVICE = "koretradex-platform"
LC_PAYMENT_RUNBOOK = "RB-TRADE-LC-PAYMENT-001"
INVOICE_FINANCE_RUNBOOK = "RB-TRADE-INVOICE-FINANCE-001"
INVOICE_SETTLE_RUNBOOK = "RB-TRADE-INVOICE-SETTLE-001"

app = FastAPI(title="KoreTradeX Trade Finance", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_lcs = Repository(_store, _publisher, LetterOfCredit.rehydrate)
_invoices = Repository(_store, _publisher, Invoice.rehydrate)
_counterparties = Repository(_store, _publisher, CounterpartyProfile.rehydrate)

# Durable internal-outcome decisions (KORETRADEX_PLATFORM_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORETRADEX_PLATFORM_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:koretradex-platform",
    )
    if _tw is not None
    else None
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str,
    next_action: str,
) -> None:
    """Audit-only decision record; never blocks the domain transition."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        pass


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(d: Dict[str, Any]) -> Money:
    try:
        return Money.of(d["amount"], d["currency"])
    except (KeyError, MoneyError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid money: {exc}")


def _parse_date(s: str, label: str) -> date:
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400, detail=f"invalid {label} (expected YYYY-MM-DD): {s!r}"
        )


def _gate(runbook_id: str, note: str) -> Dict[str, Any]:
    return {
        "runbookId": runbook_id,
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
        "note": note,
    }


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    protected_trade_data = request.url.path.startswith("/api/v1/")
    protected_control_command = request.method not in {"GET", "HEAD", "OPTIONS"} and request.url.path.startswith("/api/ecosystem-control/")
    if protected_trade_data or protected_control_command:
        try:
            claims = verify_operator(request)
            request.state.operator = {
                "subject": claims.get("sub"),
                "email": claims.get("email"),
                "roles": claims.get("roles") or [claims.get("role")],
            }
        except AuthorizationError as error:
            emit_error(
                "compliance",
                error.code,
                error.message,
                correlation_id=cid,
                severity="HIGH" if error.status_code == 403 else "MEDIUM",
            )
            response = JSONResponse(
                status_code=error.status_code,
                content={
                    "error": error.code,
                    "detail": error.message,
                    "correlationId": cid,
                },
            )
            response.headers["X-Correlation-Id"] = cid
            return response
    try:
        response = await call_next(request)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        emit_error(
            "infrastructure",
            "UNHANDLED",
            str(exc),
            correlation_id=cid,
            severity="CRITICAL",
        )
        return JSONResponse(
            status_code=500, content={"error": "internal", "correlationId": cid}
        )
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "ready",
        "service": SERVICE,
        "version": VERSION,
        "executionMode": "operator-workflow",
        "financialSettlementMode": "approval-gated",
        "persistence": {"backend": _store.backend, "durable": _store.durable},
        "eventBus": {"ready": _publisher.ready},
        "runbooks": [
            LC_PAYMENT_RUNBOOK,
            INVOICE_FINANCE_RUNBOOK,
            INVOICE_SETTLE_RUNBOOK,
        ],
    }


def _control_overview(request: Request, probe: bool) -> Dict[str, Any]:
    return build_overview(
        "koretradex",
        local_routes=(getattr(route, "path", "") for route in app.routes),
        peer_status=probe_portals("koretradex") if probe else None,
        correlation_id=request.headers.get("X-Correlation-Id"),
        causation_id=request.headers.get("X-Causation-Id"),
    )


@app.get("/control-center", response_class=HTMLResponse)
def control_center() -> str:
    return render_control_center_html("koretradex")


@app.get("/api/ecosystem-control/overview")
def ecosystem_control_overview(request: Request, probe: bool = False) -> Dict[str, Any]:
    return _control_overview(request, probe)


@app.get("/api/ecosystem-control/gaps")
def ecosystem_control_gaps(request: Request, probe: bool = False) -> Dict[str, Any]:
    return build_gaps(_control_overview(request, probe))


@app.get("/api/ecosystem-control/product-fabric")
def ecosystem_control_product_fabric(request: Request) -> Dict[str, Any]:
    return build_product_fabric(
        "koretradex",
        correlation_id=request.headers.get("X-Correlation-Id"),
        causation_id=request.headers.get("X-Causation-Id"),
    )


@app.post("/api/ecosystem-control/autoheal/proposals")
def ecosystem_control_autoheal(
    request: Request, body: Dict[str, Any] = Body(...)
) -> Dict[str, Any]:
    signals = body.get("signals")
    if not isinstance(signals, list) or not signals:
        raise HTTPException(status_code=400, detail="signals must be a non-empty array")
    return build_autoheal_proposal(
        "koretradex",
        signals,
        correlation_id=request.headers.get("X-Correlation-Id"),
        causation_id=request.headers.get("X-Causation-Id"),
    )


# ================================================================= models

class MoneyReq(BaseModel):
    amount: str
    currency: str


class LcDraftReq(BaseModel):
    applicant: str
    beneficiary: str
    issuing_bank: str
    amount: MoneyReq
    expiry_date: str
    latest_shipment_date: str
    required_documents: List[str]
    tolerance_pct: int = 0
    presentation_period_days: int = 21
    allow_partial_shipment: bool = False
    incoterm: str = ""
    description: str = ""


class PresentedDocReq(BaseModel):
    doc_type: str
    reference: str = ""
    issued: bool = True


class PresentReq(BaseModel):
    presentation_date: str
    shipment_date: str
    drawn_amount: MoneyReq
    documents: List[PresentedDocReq] = Field(default_factory=list)
    partial_shipment: bool = False


class ExamineReq(BaseModel):
    examination_date: str


class InvoiceRegisterReq(BaseModel):
    seller: str
    debtor: str
    face_amount: MoneyReq
    issue_date: str
    due_date: str
    program: str = "receivables"


class FinanceReq(BaseModel):
    as_of: str
    advance_rate_bps: int
    discount_rate_bps: int
    day_count: int = 360


class CounterpartyRegisterReq(BaseModel):
    name: str
    country: str
    kore_id: str = ""


class AssessReq(BaseModel):
    features: Dict[str, Any]


# ================================================================= letters of credit

@app.post("/api/v1/letters-of-credit")
def draft_lc(req: LcDraftReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        lc, evt = LetterOfCredit.draft(
            applicant=req.applicant, beneficiary=req.beneficiary, issuing_bank=req.issuing_bank,
            amount=_money(req.amount.model_dump()),
            expiry_date=_parse_date(req.expiry_date, "expiry_date"),
            latest_shipment_date=_parse_date(req.latest_shipment_date, "latest_shipment_date"),
            required_documents=req.required_documents, tolerance_pct=req.tolerance_pct,
            presentation_period_days=req.presentation_period_days,
            allow_partial_shipment=req.allow_partial_shipment, incoterm=req.incoterm,
            description=req.description, correlation_id=cid)
        _lcs.save_new(lc.aggregate_id, [evt])
        return {"correlationId": cid, "letterOfCredit": lc.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/letters-of-credit/{lc_id}/issue")
def issue_lc(lc_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    lc = _lc_or_404(lc_id)
    try:
        v = lc.version
        evt = lc.issue(correlation_id=cid)
        _lcs.append(lc.aggregate_id, [evt], v)
        return {"correlationId": cid, "letterOfCredit": lc.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/letters-of-credit/{lc_id}/present")
def present_documents(lc_id: str, req: PresentReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    lc = _lc_or_404(lc_id)
    try:
        presentation = Presentation(
            presentation_date=_parse_date(req.presentation_date, "presentation_date"),
            shipment_date=_parse_date(req.shipment_date, "shipment_date"),
            drawn_amount=_money(req.drawn_amount.model_dump()),
            documents=tuple(PresentedDocument(doc_type=d.doc_type, reference=d.reference,
                                              issued=d.issued) for d in req.documents),
            partial_shipment=req.partial_shipment)
        v = lc.version
        evt = lc.present_documents(presentation=presentation, correlation_id=cid)
        _lcs.append(lc.aggregate_id, [evt], v)
        return {"correlationId": cid, "letterOfCredit": lc.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/letters-of-credit/{lc_id}/examine")
def examine_lc(lc_id: str, req: ExamineReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    lc = _lc_or_404(lc_id)
    try:
        v = lc.version
        evt = lc.examine(examination_date=_parse_date(req.examination_date, "examination_date"),
                         correlation_id=cid)
        _lcs.append(lc.aggregate_id, [evt], v)
        return {"correlationId": cid, "compliant": evt.compliant,
                "discrepancies": evt.discrepancies, "letterOfCredit": lc.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/letters-of-credit/{lc_id}/propose-payment")
def propose_lc_payment(lc_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    lc = _lc_or_404(lc_id)
    try:
        v = lc.version
        evt = lc.propose_payment(runbook_id=LC_PAYMENT_RUNBOOK, correlation_id=cid)
        _lcs.append(lc.aggregate_id, [evt], v)
        _record_decision(
            scope=f"koretradex-platform:lc:{lc_id}",
            decision="accept_for_purpose",
            rule_id="tradex.propose-lc-payment",
            evidence_ref=LC_PAYMENT_RUNBOOK,
            next_action="gated runbook-executor confirms runbook before payment",
        )
        return {"correlationId": cid, "letterOfCredit": lc.snapshot(),
                "executionMode": "propose-only",
                "canonicalEvidenceClass": None,
                "truthNote": "internal proposal only — no settlement evidence class is asserted",
                "gatedExecution": _gate(LC_PAYMENT_RUNBOOK,
                    "Beneficiary payment on a compliant credit is executed by the gated "
                    "runbook-executor with PNR preflight. This service only proposes.")}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/letters-of-credit/{lc_id}/reject")
def reject_lc(lc_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    lc = _lc_or_404(lc_id)
    try:
        v = lc.version
        evt = lc.reject(correlation_id=cid)
        _lcs.append(lc.aggregate_id, [evt], v)
        return {"correlationId": cid, "letterOfCredit": lc.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/letters-of-credit/{lc_id}/cancel")
def cancel_lc(lc_id: str, reason: str = Body("", embed=True),
              x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    lc = _lc_or_404(lc_id)
    try:
        v = lc.version
        evt = lc.cancel(reason=reason, correlation_id=cid)
        _lcs.append(lc.aggregate_id, [evt], v)
        return {"correlationId": cid, "letterOfCredit": lc.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/letters-of-credit/{lc_id}")
def get_lc(lc_id: str):
    return _lc_or_404(lc_id).snapshot()


@app.get("/api/v1/letters-of-credit/{lc_id}/audit")
def lc_audit(lc_id: str):
    trail = _lcs.audit_trail(lc_id)
    if not trail:
        raise HTTPException(status_code=404, detail="letter of credit not found")
    return {"letterOfCreditId": lc_id, "events": trail}


# ================================================================= invoices

@app.post("/api/v1/invoices")
def register_invoice(req: InvoiceRegisterReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        inv, evt = Invoice.register(
            seller=req.seller, debtor=req.debtor, face_amount=_money(req.face_amount.model_dump()),
            issue_date=_parse_date(req.issue_date, "issue_date"),
            due_date=_parse_date(req.due_date, "due_date"), program=req.program,
            correlation_id=cid)
        _invoices.save_new(inv.aggregate_id, [evt])
        return {"correlationId": cid, "invoice": inv.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/invoices/{invoice_id}/verify")
def verify_invoice(invoice_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    inv = _invoice_or_404(invoice_id)
    try:
        v = inv.version
        evt = inv.verify(correlation_id=cid)
        _invoices.append(inv.aggregate_id, [evt], v)
        return {"correlationId": cid, "invoice": inv.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/invoices/{invoice_id}/propose-finance")
def propose_invoice_finance(invoice_id: str, req: FinanceReq,
                            x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    inv = _invoice_or_404(invoice_id)
    try:
        v = inv.version
        evt = inv.propose_finance(
            as_of=_parse_date(req.as_of, "as_of"), advance_rate_bps=req.advance_rate_bps,
            discount_rate_bps=req.discount_rate_bps, day_count=req.day_count,
            runbook_id=INVOICE_FINANCE_RUNBOOK, correlation_id=cid)
        _invoices.append(inv.aggregate_id, [evt], v)
        _record_decision(
            scope=f"koretradex-platform:invoice:{invoice_id}",
            decision="accept_for_purpose",
            rule_id="tradex.propose-invoice-finance",
            evidence_ref=INVOICE_FINANCE_RUNBOOK,
            next_action="gated runbook-executor confirms runbook before disbursement",
        )
        return {"correlationId": cid, "invoice": inv.snapshot(), "quote": evt.quote,
                "executionMode": "propose-only",
                "canonicalEvidenceClass": None,
                "truthNote": "internal proposal only — no settlement evidence class is asserted",
                "gatedExecution": _gate(INVOICE_FINANCE_RUNBOOK,
                    "Disbursement of the advance is executed by the gated runbook-executor "
                    "with PNR preflight. This service only proposes.")}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/invoices/{invoice_id}/propose-settlement")
def propose_invoice_settlement(invoice_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    inv = _invoice_or_404(invoice_id)
    try:
        v = inv.version
        evt = inv.propose_settlement(runbook_id=INVOICE_SETTLE_RUNBOOK, correlation_id=cid)
        _invoices.append(inv.aggregate_id, [evt], v)
        _record_decision(
            scope=f"koretradex-platform:invoice:{invoice_id}",
            decision="accept_for_purpose",
            rule_id="tradex.propose-invoice-settlement",
            evidence_ref=INVOICE_SETTLE_RUNBOOK,
            next_action="gated runbook-executor confirms runbook before settlement",
        )
        return {"correlationId": cid, "invoice": inv.snapshot(), "executionMode": "propose-only",
                "canonicalEvidenceClass": None,
                "truthNote": "internal proposal only — no settlement evidence class is asserted",
                "gatedExecution": _gate(INVOICE_SETTLE_RUNBOOK,
                    "Debtor settlement at maturity is executed by the gated runbook-executor "
                    "with PNR preflight. This service only proposes.")}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/invoices/{invoice_id}/dispute")
def dispute_invoice(invoice_id: str, reason: str = Body("", embed=True),
                    x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    inv = _invoice_or_404(invoice_id)
    try:
        v = inv.version
        evt = inv.dispute(reason=reason, correlation_id=cid)
        _invoices.append(inv.aggregate_id, [evt], v)
        return {"correlationId": cid, "invoice": inv.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/invoices/{invoice_id}/write-off")
def write_off_invoice(invoice_id: str, reason: str = Body("", embed=True),
                      x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    inv = _invoice_or_404(invoice_id)
    try:
        v = inv.version
        evt = inv.write_off(reason=reason, correlation_id=cid)
        _invoices.append(inv.aggregate_id, [evt], v)
        return {"correlationId": cid, "invoice": inv.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/invoices/{invoice_id}")
def get_invoice(invoice_id: str):
    return _invoice_or_404(invoice_id).snapshot()


@app.get("/api/v1/invoices/{invoice_id}/audit")
def invoice_audit(invoice_id: str):
    trail = _invoices.audit_trail(invoice_id)
    if not trail:
        raise HTTPException(status_code=404, detail="invoice not found")
    return {"invoiceId": invoice_id, "events": trail}


# ================================================================= counterparties

@app.post("/api/v1/counterparties")
def register_counterparty(req: CounterpartyRegisterReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        cp, evt = CounterpartyProfile.register(
            name=req.name, country=req.country, kore_id=req.kore_id, correlation_id=cid)
        _counterparties.save_new(cp.aggregate_id, [evt])
        return {"correlationId": cid, "counterparty": cp.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/counterparties/{cp_id}/assess")
def assess_counterparty(cp_id: str, req: AssessReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    cp = _counterparty_or_404(cp_id)
    try:
        v = cp.version
        evt = cp.assess(features=req.features, correlation_id=cid)
        _counterparties.append(cp.aggregate_id, [evt], v)
        return {"correlationId": cid, "counterparty": cp.snapshot(), "assessment": evt.assessment}
    except TradeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/counterparties/{cp_id}/limit")
def set_limit(cp_id: str, limit: MoneyReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    cp = _counterparty_or_404(cp_id)
    try:
        v = cp.version
        evt = cp.set_limit(limit=_money(limit.model_dump()), correlation_id=cid)
        _counterparties.append(cp.aggregate_id, [evt], v)
        return {"correlationId": cid, "counterparty": cp.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/counterparties/{cp_id}/exposure")
def set_exposure(cp_id: str, exposure: MoneyReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    cp = _counterparty_or_404(cp_id)
    try:
        v = cp.version
        evt = cp.set_exposure(exposure=_money(exposure.model_dump()), correlation_id=cid)
        _counterparties.append(cp.aggregate_id, [evt], v)
        return {"correlationId": cid, "counterparty": cp.snapshot(),
                "overLimit": cp.over_limit, "limitUtilisation": cp.limit_utilisation()}
    except TradeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/counterparties/{cp_id}/suspend")
def suspend_counterparty(cp_id: str, reason: str = Body("", embed=True),
                         x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    cp = _counterparty_or_404(cp_id)
    try:
        v = cp.version
        evt = cp.suspend(reason=reason, correlation_id=cid)
        _counterparties.append(cp.aggregate_id, [evt], v)
        return {"correlationId": cid, "counterparty": cp.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/counterparties/{cp_id}/reactivate")
def reactivate_counterparty(cp_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    cp = _counterparty_or_404(cp_id)
    try:
        v = cp.version
        evt = cp.reactivate(correlation_id=cid)
        _counterparties.append(cp.aggregate_id, [evt], v)
        return {"correlationId": cid, "counterparty": cp.snapshot()}
    except TradeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/counterparties/{cp_id}")
def get_counterparty(cp_id: str):
    return _counterparty_or_404(cp_id).snapshot()


@app.get("/api/v1/counterparties/{cp_id}/audit")
def counterparty_audit(cp_id: str):
    trail = _counterparties.audit_trail(cp_id)
    if not trail:
        raise HTTPException(status_code=404, detail="counterparty not found")
    return {"counterpartyId": cp_id, "events": trail}


# ================================================================= collections (read-only)

def _snapshots_by_kind(repo: Repository, type_prefix: str) -> List[Dict[str, Any]]:
    """Snapshots of every aggregate whose FIRST event type matches the prefix.

    Read-only: enumerates the shared event store, classifies each stream by its
    genesis event type (aggregate ids are plain UUIDs, so the first event is the
    type discriminator), and returns the current snapshot. Never mutates state,
    never proposes or executes value movement.
    """
    items: List[Dict[str, Any]] = []
    for agg_id in _store.all_ids():
        events = _store.load(agg_id)
        if events and events[0].event_type.startswith(type_prefix):
            agg = repo.load(agg_id)
            if agg is not None:
                items.append(agg.snapshot())
    return items


@app.get("/api/v1/letters-of-credit")
def list_letters_of_credit(x_correlation_id: Optional[str] = Header(None)) -> Dict[str, Any]:
    items = _snapshots_by_kind(_lcs, "korenet.trade.lc_")
    return {"correlationId": _cid(x_correlation_id), "count": len(items), "items": items}


@app.get("/api/v1/invoices")
def list_invoices(x_correlation_id: Optional[str] = Header(None)) -> Dict[str, Any]:
    items = _snapshots_by_kind(_invoices, "korenet.trade.invoice_")
    return {"correlationId": _cid(x_correlation_id), "count": len(items), "items": items}


@app.get("/api/v1/counterparties")
def list_counterparties(x_correlation_id: Optional[str] = Header(None)) -> Dict[str, Any]:
    items = _snapshots_by_kind(_counterparties, "korenet.trade.counterparty_")
    return {"correlationId": _cid(x_correlation_id), "count": len(items), "items": items}


# ================================================================= helpers

def _lc_or_404(lc_id: str) -> LetterOfCredit:
    lc = _lcs.load(lc_id)
    if lc is None:
        raise HTTPException(status_code=404, detail="letter of credit not found")
    return lc


def _invoice_or_404(invoice_id: str) -> Invoice:
    inv = _invoices.load(invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="invoice not found")
    return inv


def _counterparty_or_404(cp_id: str) -> CounterpartyProfile:
    cp = _counterparties.load(cp_id)
    if cp is None:
        raise HTTPException(status_code=404, detail="counterparty not found")
    return cp
