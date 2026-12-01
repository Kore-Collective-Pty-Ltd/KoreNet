"""KoreTax — HTTP surface (FastAPI).

Exposes three bounded contexts. Tax math (VAT/GST net & gross, withholding,
compound) is exact-decimal; the only externally-consequential actions (filing a
return, remitting withholding) are propose-only and gated:

  Regimes ........ create / add rate / activate / retire / compute (read-only) / get + audit.
  Assessments .... create / add line / assess (freeze total) / PROPOSE filing
      (gated) / mark filed / get + audit.
  Certificates ... create (withholding split) / issue / PROPOSE remittance
      (gated) / mark remitted / get + audit.

DOCTRINE — nothing moves value. An assessed set reaches FILING_PROPOSED and a
certificate reaches REMITTANCE_PROPOSED; the filing / remittance is a gated
runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight). All money is
exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose/mark-remitted transitions are internal outcomes that advance
# workflow — each is preceded by a durable InternalOutcomeDecision, and the
# remitted completion claim must resolve a recorded decision (fail-closed).
# These services NEVER hold settlement evidence: payment-adjacent responses
# carry canonicalEvidenceClass=None.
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
    TaxAssessment,
    TaxDomainError,
    TaxRegime,
    WithholdingCertificate,
)
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from store import (  # noqa: E402
    ConcurrencyError,
    EventPublisher,
    EventStore,
    Repository,
    emit_error,
)
from tax import TaxError, compound_tax  # noqa: E402

VERSION = "1.0.0"
SERVICE = "koretax"
FILE_RUNBOOK = "RB-TAX-FILE-001"
REMIT_RUNBOOK = "RB-TAX-REMIT-001"

app = FastAPI(title="KoreTax", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_regimes = Repository(_store, _publisher, TaxRegime.rehydrate)
_assessments = Repository(_store, _publisher, TaxAssessment.rehydrate)
_certs = Repository(_store, _publisher, WithholdingCertificate.rehydrate)

# Durable internal-outcome decisions (KORETAX_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement
# evidence. Guarded completion endpoints resolve decision_id against this
# recorder's durable index (fail-closed).
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORETAX_DECISION_LOG_PATH", "").strip() or None,
        decider="korenet:koretax",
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
) -> Optional[Dict[str, Any]]:
    """Audit decision record; returns the recorded body (None on degrade)."""
    if _DECISIONS is None:
        return None
    try:
        return _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        return None


def _resolve_recorded_decision(
    decision: Any, *, context: str, scope: str
) -> Dict[str, Any]:
    """Return the durable decision record referenced by ``decision_id``.

    Caller-minted decision fields are never trusted: only the recorded
    record is returned. Anything that does not resolve to a recorded,
    in-scope, non-fail_closed decision fails closed (409/503).
    """
    if _tw is None or _DECISIONS is None:
        raise HTTPException(
            status_code=503, detail="payment-truth controls unavailable"
        )
    try:
        return _DECISIONS.resolve(decision, context=context, scope=scope)
    except _tw.DecisionResolutionError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(amount: str, currency: str) -> Money:
    try:
        return Money.of(amount, currency)
    except (MoneyError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid money: {exc}")


def _gate(runbook_id: str, note: str) -> Dict[str, Any]:
    return {
        "runbookId": runbook_id,
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
        "note": note,
    }


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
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
        "executionMode": "propose-only",
        "runbooks": [FILE_RUNBOOK, REMIT_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class CreateRegimeReq(BaseModel):
    jurisdiction: str
    name: str
    currency: str


class AddRateReq(BaseModel):
    code: str
    kind: str
    rate: str


class ComputeReq(BaseModel):
    code: str
    base: MoneyReq
    mode: str = "net"


class ReasonReq(BaseModel):
    reason: str = ""


class CreateAssessmentReq(BaseModel):
    reference: str
    currency: str


class AddTaxLineReq(BaseModel):
    code: str
    base: MoneyReq
    tax: MoneyReq


class FiledReq(BaseModel):
    filing_reference: str


class CreateCertificateReq(BaseModel):
    payee: str
    gross: MoneyReq
    rate: str


class IssueCertReq(BaseModel):
    certificate_number: str


class RemittedReq(BaseModel):
    remittance_reference: str
    # Must carry ``decision_id`` of a server-recorded outcome decision —
    # caller-minted decision objects are rejected (fail-closed).
    decision: Dict[str, Any]


class OutcomeDecisionReq(BaseModel):
    """Request body for POST /api/v1/outcome-decisions."""

    decision: str
    scope: str
    rule_id: str = ""
    rule_version: str = "1"
    next_authorised_action: str
    evidence_ref: str = ""


class CompoundReq(BaseModel):
    base: MoneyReq
    rates: List[str]


# ================================================================= regimes


def _regime_or_404(rid: str) -> TaxRegime:
    r = _regimes.load(rid)
    if r is None:
        raise HTTPException(status_code=404, detail="regime not found")
    return r


@app.post("/api/v1/regimes")
def create_regime(
    req: CreateRegimeReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        r, evt = TaxRegime.create(
            jurisdiction=req.jurisdiction,
            name=req.name,
            currency=req.currency,
            correlation_id=cid,
        )
    except TaxDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _regimes.save_new(r.aggregate_id, [evt])
    return r.snapshot()


@app.post("/api/v1/regimes/{regime_id}/rates")
def add_rate(
    regime_id: str, req: AddRateReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_regime(
        regime_id,
        "add_rate",
        _cid(x_correlation_id),
        code=req.code,
        kind=req.kind,
        rate=req.rate,
    )


@app.post("/api/v1/regimes/{regime_id}/activate")
def activate_regime(
    regime_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_regime(regime_id, "activate", _cid(x_correlation_id))


@app.post("/api/v1/regimes/{regime_id}/retire")
def retire_regime(
    regime_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_regime(
        regime_id, "retire", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/regimes/{regime_id}/compute")
def compute_regime(regime_id: str, req: ComputeReq) -> Dict[str, Any]:
    r = _regime_or_404(regime_id)
    base = _money(req.base.amount, req.base.currency)
    try:
        result = r.compute(req.code, base, req.mode)
    except TaxDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"regimeId": regime_id, "code": req.code, "mode": req.mode, **result}


@app.get("/api/v1/regimes/{regime_id}")
def get_regime(regime_id: str) -> Dict[str, Any]:
    return _regime_or_404(regime_id).snapshot()


@app.get("/api/v1/regimes/{regime_id}/audit")
def regime_audit(regime_id: str) -> Dict[str, Any]:
    _regime_or_404(regime_id)
    return {"regimeId": regime_id, "events": _regimes.audit_trail(regime_id)}


def _mutate_regime(
    regime_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    r = _regime_or_404(regime_id)
    version = r.version
    try:
        evt = getattr(r, command)(correlation_id=cid, **kwargs)
        _regimes.append(regime_id, [evt], version)
    except (TaxDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return r.snapshot()


# ================================================================= assessments


def _assessment_or_404(aid: str) -> TaxAssessment:
    a = _assessments.load(aid)
    if a is None:
        raise HTTPException(status_code=404, detail="assessment not found")
    return a


@app.post("/api/v1/assessments")
def create_assessment(
    req: CreateAssessmentReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        a, evt = TaxAssessment.create(
            reference=req.reference, currency=req.currency, correlation_id=cid
        )
    except TaxDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _assessments.save_new(a.aggregate_id, [evt])
    return a.snapshot()


@app.post("/api/v1/assessments/{assessment_id}/lines")
def add_tax_line(
    assessment_id: str,
    req: AddTaxLineReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    base = _money(req.base.amount, req.base.currency)
    tax = _money(req.tax.amount, req.tax.currency)
    return _mutate_assessment(
        assessment_id,
        "add_line",
        _cid(x_correlation_id),
        code=req.code,
        base=base,
        tax=tax,
    )


@app.post("/api/v1/assessments/{assessment_id}/assess")
def assess(
    assessment_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_assessment(assessment_id, "assess", _cid(x_correlation_id))


@app.post("/api/v1/assessments/{assessment_id}/propose-filing")
def propose_filing(
    assessment_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_assessment(
        assessment_id, "propose_filing", _cid(x_correlation_id), runbook_id=FILE_RUNBOOK
    )
    snap["gatedExecution"] = _gate(
        FILE_RUNBOOK,
        "Tax filing is not executed here — confirm the runbook to file / remit.",
    )
    return snap


@app.post("/api/v1/assessments/{assessment_id}/filed")
def mark_filed(
    assessment_id: str, req: FiledReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_assessment(
        assessment_id,
        "mark_filed",
        _cid(x_correlation_id),
        filing_reference=req.filing_reference,
    )


@app.get("/api/v1/assessments/{assessment_id}")
def get_assessment(assessment_id: str) -> Dict[str, Any]:
    return _assessment_or_404(assessment_id).snapshot()


@app.get("/api/v1/assessments/{assessment_id}/audit")
def assessment_audit(assessment_id: str) -> Dict[str, Any]:
    _assessment_or_404(assessment_id)
    return {
        "assessmentId": assessment_id,
        "events": _assessments.audit_trail(assessment_id),
    }


def _mutate_assessment(
    assessment_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    a = _assessment_or_404(assessment_id)
    version = a.version
    try:
        evt = getattr(a, command)(correlation_id=cid, **kwargs)
        _assessments.append(assessment_id, [evt], version)
    except (TaxDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return a.snapshot()


# ================================================================= certificates


def _cert_or_404(cid_: str) -> WithholdingCertificate:
    c = _certs.load(cid_)
    if c is None:
        raise HTTPException(status_code=404, detail="certificate not found")
    return c


@app.post("/api/v1/certificates")
def create_certificate(
    req: CreateCertificateReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    gross = _money(req.gross.amount, req.gross.currency)
    try:
        c, evt = WithholdingCertificate.create(
            payee=req.payee, gross=gross, rate=req.rate, correlation_id=cid
        )
    except TaxDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _certs.save_new(c.aggregate_id, [evt])
    return c.snapshot()


@app.post("/api/v1/certificates/{certificate_id}/issue")
def issue_certificate(
    certificate_id: str,
    req: IssueCertReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    return _mutate_cert(
        certificate_id,
        "issue",
        _cid(x_correlation_id),
        certificate_number=req.certificate_number,
    )


@app.post("/api/v1/certificates/{certificate_id}/propose-remittance")
def propose_remittance(
    certificate_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_cert(
        certificate_id,
        "propose_remittance",
        _cid(x_correlation_id),
        runbook_id=REMIT_RUNBOOK,
    )
    recorded = _record_decision(
        scope=f"koretax:certificate:{certificate_id}",
        decision="accept_for_purpose",
        rule_id="tax.propose-remittance",
        evidence_ref=REMIT_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before remittance",
    )
    if recorded:
        snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        REMIT_RUNBOOK,
        "Withholding remittance is not executed here — confirm the runbook to remit.",
    )
    return snap


@app.post("/api/v1/outcome-decisions")
def record_outcome_decision(
    req: OutcomeDecisionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """Record a durable InternalOutcomeDecision (KoreID-chained, JSONL).

    This is the ONLY way a ``decision_id`` becomes resolvable by the guarded
    completion endpoint (``/certificates/{id}/remitted``) — decisions are
    never minted inline on the completion call itself. Use the aggregate
    scope (e.g. ``koretax:certificate:{id}``) so the decision binds to the
    object it authorises.
    """
    if _DECISIONS is None or not _DECISIONS.available:
        raise HTTPException(
            status_code=503, detail="payment-truth controls unavailable"
        )
    try:
        return _DECISIONS.record(
            scope=req.scope,
            decision=req.decision,
            rule_id=req.rule_id,
            rule_version=req.rule_version,
            next_authorised_action=req.next_authorised_action,
            evidence_ref=req.evidence_ref,
            strict=True,
        )
    except RuntimeError as exc:
        detail = str(exc)
        status = 422 if "rejected" in detail else 503
        raise HTTPException(status_code=status, detail=detail)


@app.post("/api/v1/certificates/{certificate_id}/remitted")
def mark_remitted(
    certificate_id: str,
    req: RemittedReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    recorded = _resolve_recorded_decision(
        req.decision,
        context="certificate.mark_remitted",
        scope=f"koretax:certificate:{certificate_id}",
    )
    snap = _mutate_cert(
        certificate_id,
        "mark_remitted",
        _cid(x_correlation_id),
        remittance_reference=req.remittance_reference,
    )
    _record_decision(
        scope=f"koretax:certificate:{certificate_id}",
        decision="accept_for_purpose",
        rule_id="tax.mark-remitted",
        evidence_ref=req.remittance_reference or "unspecified",
        next_action="reconcile remittance against settlement evidence via korerecon",
    )
    snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "remitted status is an internal claim against caller-supplied "
        "reference — not verified settlement or beneficiary credit evidence"
    )
    return snap


@app.get("/api/v1/certificates/{certificate_id}")
def get_certificate(certificate_id: str) -> Dict[str, Any]:
    return _cert_or_404(certificate_id).snapshot()


@app.get("/api/v1/certificates/{certificate_id}/audit")
def certificate_audit(certificate_id: str) -> Dict[str, Any]:
    _cert_or_404(certificate_id)
    return {
        "certificateId": certificate_id,
        "events": _certs.audit_trail(certificate_id),
    }


def _mutate_cert(
    certificate_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    c = _cert_or_404(certificate_id)
    version = c.version
    try:
        evt = getattr(c, command)(correlation_id=cid, **kwargs)
        _certs.append(certificate_id, [evt], version)
    except (TaxDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return c.snapshot()


# ================================================================= compound (read-only)


@app.post("/api/v1/compute/compound")
def compute_compound(req: CompoundReq) -> Dict[str, Any]:
    base = _money(req.base.amount, req.base.currency)
    try:
        return compound_tax(base, list(req.rates))
    except TaxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
