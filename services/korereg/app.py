"""KoreReg — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only for regulator-facing actions:

  Transaction reports ... draft (real LEI validation) / validate / PROPOSE
      submission (gated) / acknowledge / reject + audit.
  SARs .................. open / review / PROPOSE filing (gated) / dismiss /
      close + audit.
  Obligations ........... register / record period end (computes deadline) /
      suspend / reactivate + audit.

DOCTRINE — nothing files or submits to a regulator. A validated report reaches
SUBMISSION_PROPOSED; a reviewed SAR reaches FILING_PROPOSED — the actual
regulator submission is a gated runbook-executor action (CONFIRM RUNBOOK
EXECUTION + PNR preflight). Money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from domain import (
    RegError,
    ReportingObligation,
    SuspiciousActivityReport,  # noqa: E402
    TransactionReport,
)
from money import Money, MoneyError  # noqa: E402
from store import (
    ConcurrencyError,
    EventPublisher,
    EventStore,  # noqa: E402
    Repository,
    emit_error,
)

VERSION = "1.0.0"
SERVICE = "korereg"
SUBMIT_RUNBOOK = "RB-REG-SUBMIT-001"
SAR_FILE_RUNBOOK = "RB-REG-SAR-FILE-001"

app = FastAPI(title="KoreReg", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_reports = Repository(_store, _publisher, TransactionReport.rehydrate)
_sars = Repository(_store, _publisher, SuspiciousActivityReport.rehydrate)
_obligations = Repository(_store, _publisher, ReportingObligation.rehydrate)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(amount: str, currency: str) -> Money:
    try:
        return Money.of(amount, currency)
    except (MoneyError, TypeError) as exc:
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
        "runbooks": [SUBMIT_RUNBOOK, SAR_FILE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class DraftReportReq(BaseModel):
    reporting_entity_lei: str
    buyer_lei: str
    seller_lei: str
    instrument_id: str
    quantity: str
    price: MoneyReq
    trade_datetime: str
    venue: str = ""


class SubmitReq(BaseModel):
    regime: str = "MiFIR"


class AckReq(BaseModel):
    regulator_reference: str


class ReasonReq(BaseModel):
    reason: str = ""


class OpenSarReq(BaseModel):
    subject: str
    activity_type: str
    amount: MoneyReq
    narrative: str = ""


class FileSarReq(BaseModel):
    fiu: str = ""


class RegisterObligationReq(BaseModel):
    name: str
    frequency: str
    jurisdiction: str = ""
    lag_business_days: int = 0


class PeriodEndReq(BaseModel):
    period_end: str


# ================================================================= transaction reports


def _report_or_404(report_id: str) -> TransactionReport:
    r = _reports.load(report_id)
    if r is None:
        raise HTTPException(status_code=404, detail="report not found")
    return r


@app.post("/api/v1/reports")
def draft_report(
    req: DraftReportReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    price = _money(req.price.amount, req.price.currency)
    try:
        rep, evt = TransactionReport.draft(
            reporting_entity_lei=req.reporting_entity_lei,
            buyer_lei=req.buyer_lei,
            seller_lei=req.seller_lei,
            instrument_id=req.instrument_id,
            quantity=req.quantity,
            price=price,
            trade_datetime=req.trade_datetime,
            venue=req.venue,
            correlation_id=cid,
        )
    except RegError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _reports.save_new(rep.aggregate_id, [evt])
    return rep.snapshot()


@app.post("/api/v1/reports/{report_id}/validate")
def validate_report(
    report_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_report(report_id, "validate", _cid(x_correlation_id))


@app.post("/api/v1/reports/{report_id}/propose-submission")
def propose_submission(
    report_id: str, req: SubmitReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_report(
        report_id,
        "propose_submission",
        cid,
        runbook_id=SUBMIT_RUNBOOK,
        regime=req.regime,
    )
    snap["gatedExecution"] = _gate(
        SUBMIT_RUNBOOK,
        "Regulator submission is not sent here — confirm the runbook to submit.",
    )
    return snap


@app.post("/api/v1/reports/{report_id}/acknowledge")
def acknowledge_report(
    report_id: str, req: AckReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_report(
        report_id,
        "acknowledge",
        _cid(x_correlation_id),
        regulator_reference=req.regulator_reference,
    )


@app.post("/api/v1/reports/{report_id}/reject")
def reject_report(
    report_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_report(
        report_id, "reject", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/reports/{report_id}")
def get_report(report_id: str) -> Dict[str, Any]:
    return _report_or_404(report_id).snapshot()


@app.get("/api/v1/reports/{report_id}/audit")
def report_audit(report_id: str) -> Dict[str, Any]:
    _report_or_404(report_id)
    return {"reportId": report_id, "events": _reports.audit_trail(report_id)}


def _mutate_report(
    report_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    rep = _report_or_404(report_id)
    version = rep.version
    try:
        evt = getattr(rep, command)(correlation_id=cid, **kwargs)
        _reports.append(report_id, [evt], version)
    except (RegError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return rep.snapshot()


# ================================================================= SARs


def _sar_or_404(sar_id: str) -> SuspiciousActivityReport:
    s = _sars.load(sar_id)
    if s is None:
        raise HTTPException(status_code=404, detail="SAR not found")
    return s


@app.post("/api/v1/sars")
def open_sar(
    req: OpenSarReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        sar, evt = SuspiciousActivityReport.open(
            subject=req.subject,
            activity_type=req.activity_type,
            amount=amount,
            narrative=req.narrative,
            correlation_id=cid,
        )
    except RegError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _sars.save_new(sar.aggregate_id, [evt])
    return sar.snapshot()


@app.post("/api/v1/sars/{sar_id}/review")
def review_sar(
    sar_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sar(sar_id, "review", _cid(x_correlation_id))


@app.post("/api/v1/sars/{sar_id}/propose-filing")
def propose_filing(
    sar_id: str, req: FileSarReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_sar(
        sar_id, "propose_filing", cid, runbook_id=SAR_FILE_RUNBOOK, fiu=req.fiu
    )
    snap["gatedExecution"] = _gate(
        SAR_FILE_RUNBOOK,
        "SAR filing is not sent to the FIU here — confirm the runbook to file.",
    )
    return snap


@app.post("/api/v1/sars/{sar_id}/dismiss")
def dismiss_sar(
    sar_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sar(sar_id, "dismiss", _cid(x_correlation_id), reason=req.reason)


@app.post("/api/v1/sars/{sar_id}/close")
def close_sar(
    sar_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sar(sar_id, "close", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/sars/{sar_id}")
def get_sar(sar_id: str) -> Dict[str, Any]:
    return _sar_or_404(sar_id).snapshot()


@app.get("/api/v1/sars/{sar_id}/audit")
def sar_audit(sar_id: str) -> Dict[str, Any]:
    _sar_or_404(sar_id)
    return {"sarId": sar_id, "events": _sars.audit_trail(sar_id)}


def _mutate_sar(sar_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    sar = _sar_or_404(sar_id)
    version = sar.version
    try:
        evt = getattr(sar, command)(correlation_id=cid, **kwargs)
        _sars.append(sar_id, [evt], version)
    except (RegError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return sar.snapshot()


# ================================================================= reporting obligations


def _obligation_or_404(obligation_id: str) -> ReportingObligation:
    o = _obligations.load(obligation_id)
    if o is None:
        raise HTTPException(status_code=404, detail="obligation not found")
    return o


@app.post("/api/v1/obligations")
def register_obligation(
    req: RegisterObligationReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        ob, evt = ReportingObligation.register(
            name=req.name,
            frequency=req.frequency,
            jurisdiction=req.jurisdiction,
            lag_business_days=req.lag_business_days,
            correlation_id=cid,
        )
    except RegError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _obligations.save_new(ob.aggregate_id, [evt])
    return ob.snapshot()


@app.post("/api/v1/obligations/{obligation_id}/period-end")
def record_period_end(
    obligation_id: str,
    req: PeriodEndReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    period_end = _parse_date(req.period_end, "period_end")
    return _mutate_obligation(
        obligation_id,
        "record_period_end",
        _cid(x_correlation_id),
        period_end=period_end,
    )


@app.post("/api/v1/obligations/{obligation_id}/suspend")
def suspend_obligation(
    obligation_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_obligation(
        obligation_id, "suspend", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/obligations/{obligation_id}/reactivate")
def reactivate_obligation(
    obligation_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_obligation(obligation_id, "reactivate", _cid(x_correlation_id))


@app.get("/api/v1/obligations/{obligation_id}")
def get_obligation(obligation_id: str) -> Dict[str, Any]:
    return _obligation_or_404(obligation_id).snapshot()


@app.get("/api/v1/obligations/{obligation_id}/audit")
def obligation_audit(obligation_id: str) -> Dict[str, Any]:
    _obligation_or_404(obligation_id)
    return {
        "obligationId": obligation_id,
        "events": _obligations.audit_trail(obligation_id),
    }


def _mutate_obligation(
    obligation_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    ob = _obligation_or_404(obligation_id)
    version = ob.version
    try:
        evt = getattr(ob, command)(correlation_id=cid, **kwargs)
        _obligations.append(obligation_id, [evt], version)
    except (RegError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return ob.snapshot()
