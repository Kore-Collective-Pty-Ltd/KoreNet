"""FNB QA harness -- HTTP surface (FastAPI).

Exposes the FNB QA gateway to KoreNet callers for integration testing. It is a
conduit, never a simulator:

  * It fails CLOSED. Without QA credentials /readyz is 503 and every call is
    refused with the unmet requirements named.
  * It NEVER fabricates an instruction id, a status, or a balance. A refusal is
    always distinguishable from a bank response.
  * It is pinned to the QA host, so QA credentials can never reach -- or appear
    to validate -- the production FNB rail served by services/fnb-edge.
  * Payment submission needs two independent switches: the deployment-level
    FNB_QA_ALLOW_SEND and an explicit send flag on the request.

Secrets are projected from Azure Key Vault (never inline). Errors are logged as
structured JSON and routed to Service Bus with the caller's correlationId.
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import eventbus  # noqa: E402
from fastapi import FastAPI, Header, Path as PathParam  # noqa: E402
from fastapi.responses import JSONResponse, PlainTextResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import qa_calendar  # noqa: E402
from config import FnbQaConfig, FnbQaConfigError, load_config  # noqa: E402
from fnb_qa_client import FnbQaClient, FnbQaError, build_credit_transfer  # noqa: E402

VERSION = "1.0.3"
SERVICE = "fnb-qa-harness"

app = FastAPI(title="KoreNet FNB QA Harness", version=VERSION)

_counters: Counter = Counter()
_config: Optional[FnbQaConfig] = None
_config_error: str = ""
_client: Optional[FnbQaClient] = None


def _startup() -> None:
    global _config, _config_error
    try:
        _config = load_config()
        _config_error = ""
    except FnbQaConfigError as exc:
        _config = None
        _config_error = str(exc)


_startup()


def _log(correlation_id: str, severity: str, message: str, **data: Any) -> None:
    sys.stdout.write(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": SERVICE,
                "correlationId": correlation_id,
                "severity": severity,
                "message": message,
                **({"data": data} if data else {}),
            }
        )
        + "\n"
    )
    sys.stdout.flush()


def _corr(header: Optional[str]) -> str:
    return header or str(uuid.uuid4())


def _client_for(config: FnbQaConfig) -> FnbQaClient:
    global _client
    if _client is None:
        _client = FnbQaClient(config)
    return _client


def _allow_send() -> bool:
    return os.environ.get("FNB_QA_ALLOW_SEND", "").strip().lower() in {"1", "true", "yes", "on"}


def _refuse(
    correlation_id: str,
    code: str,
    message: str,
    *,
    status: int = 503,
    category: str = "infrastructure",
    severity: str = "HIGH",
    context: Optional[Dict[str, Any]] = None,
) -> JSONResponse:
    """Every refusal is logged, routed to Service Bus, and clearly not a bank response."""
    _counters["refusals"] += 1
    _counters[f"refusal:{code}"] += 1
    _log(correlation_id, severity, message, code=code, **(context or {}))
    published = eventbus.publish_error(
        correlation_id,
        code,
        message,
        severity=severity,
        category=category,
        context={"service": SERVICE, **(context or {})},
    )
    return JSONResponse(
        status_code=status,
        content={
            "status": "refused",
            "service": SERVICE,
            "correlationId": correlation_id,
            "error": {"code": code, "message": message},
            "eventPublished": published,
        },
    )


def _require_config(correlation_id: str):
    if _config is None:
        return None, _refuse(
            correlation_id,
            "FNB_QA_CONFIG_INVALID",
            _config_error or "FNB QA configuration is invalid",
            status=500,
        )
    gaps = _config.unmet_requirements()
    if gaps:
        return None, _refuse(
            correlation_id,
            "FNB_QA_CREDENTIALS_ABSENT",
            "FNB QA credentials are not provisioned (fail-closed)",
            context={"unmetRequirements": gaps},
        )
    return _config, None


# -- models ----------------------------------------------------------------
class StatementRequest(BaseModel):
    fromDate: str = ""
    toDate: str = ""
    days: int = Field(default=7, ge=1, le=93)
    accountId: str = ""


class PaymentRequest(BaseModel):
    amount: float = Field(gt=0)
    creditorName: str
    creditorAccount: str
    creditorBranchId: str
    debtorName: str = "Kore Collective (Pty) Ltd"
    debtorAccount: str = ""
    currency: str = "ZAR"
    remittance: str = ""
    initiatingPartyBIC: str = ""
    executionDate: str = ""
    idempotencyId: str = ""
    send: bool = False


class UnpaidsRequest(BaseModel):
    filters: Dict[str, Any] = Field(default_factory=dict)


# -- liveness / readiness --------------------------------------------------
@app.get("/health")
def health() -> Dict[str, Any]:
    """Liveness -- 200 whenever the process is up, regardless of credentials."""
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz(x_correlation_id: Optional[str] = Header(None)) -> JSONResponse:
    """Readiness -- fail closed until QA credentials exist.

    Plan coverage is deliberately NOT a readiness gate. An expired plan stops
    the harness defaulting a QA date; it does not stop it reaching or
    authenticating to FNB. Gating readiness on it removed a working pod from
    the Service endpoints and made a live rail look dead.
    """
    correlation_id = _corr(x_correlation_id)
    gaps: list[str] = []
    advisories: list[str] = []
    plan: Dict[str, Any] = {}

    if _config is None:
        gaps.append(_config_error or "configuration invalid")
    else:
        gaps.extend(_config.unmet_requirements())

    try:
        plan = qa_calendar.plan_status()
        if plan["expired"]:
            advisories.append(
                f"FNB QA plan expired on {plan['coverageTo']}; request a new plan from FNB. "
                "Routes that default a QA date refuse until then; supply explicit dates to proceed."
            )
    except qa_calendar.QaCalendarError as exc:
        advisories.append(str(exc))

    ready = not gaps
    if not ready:
        _log(correlation_id, "MEDIUM", "readiness gate closed", unmetRequirements=gaps)
    if advisories:
        _log(correlation_id, "LOW", "readiness advisory", advisories=advisories)
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not-ready",
            "service": SERVICE,
            "version": VERSION,
            "environment": "qa",
            "correlationId": correlation_id,
            "baseUrl": _config.base_url if _config else None,
            "unmetRequirements": gaps,
            "advisories": advisories,
            "plan": plan,
            "eventBus": {"enabled": eventbus.enabled()},
        },
    )


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    lines = [
        "# HELP fnb_qa_harness_up Service is running.",
        "# TYPE fnb_qa_harness_up gauge",
        "fnb_qa_harness_up 1",
    ]
    try:
        plan = qa_calendar.plan_status()
        lines += [
            "# HELP fnb_qa_plan_days_remaining Days until the FNB QA plan stops covering today.",
            "# TYPE fnb_qa_plan_days_remaining gauge",
            f"fnb_qa_plan_days_remaining {plan['daysRemaining']}",
            "# HELP fnb_qa_plan_expired FNB QA plan no longer covers today.",
            "# TYPE fnb_qa_plan_expired gauge",
            f"fnb_qa_plan_expired {1 if plan['expired'] else 0}",
        ]
    except qa_calendar.QaCalendarError:
        lines += [
            "# TYPE fnb_qa_plan_expired gauge",
            "fnb_qa_plan_expired 1",
        ]
    lines += [
        "# HELP fnb_qa_calls_total Calls by outcome.",
        "# TYPE fnb_qa_calls_total counter",
    ]
    for key, value in sorted(_counters.items()):
        safe = key.replace(":", "_").replace("-", "_")
        lines.append(f'fnb_qa_calls_total{{outcome="{safe}"}} {value}')
    return PlainTextResponse("\n".join(lines) + "\n")


# -- calendar --------------------------------------------------------------
@app.get("/api/v1/qa/calendar")
def calendar(x_correlation_id: Optional[str] = Header(None)) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    try:
        return JSONResponse(content={"correlationId": correlation_id, "plan": qa_calendar.plan_status()})
    except qa_calendar.QaCalendarError as exc:
        return _refuse(correlation_id, "FNB_QA_CALENDAR_UNAVAILABLE", str(exc))


@app.get("/api/v1/qa/dates")
def dates(
    actual_date: str = "",
    x_correlation_id: Optional[str] = Header(None),
) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    try:
        target = date.fromisoformat(actual_date) if actual_date else date.today()
    except ValueError as exc:
        return _refuse(
            correlation_id, "FNB_QA_BAD_DATE", f"actual_date must be ISO yyyy-mm-dd: {exc}", status=400
        )
    try:
        qa = qa_calendar.qa_date_for(target)
    except qa_calendar.QaCalendarError as exc:
        return _refuse(correlation_id, "FNB_QA_DATE_UNMAPPED", str(exc), status=422, severity="MEDIUM")
    return JSONResponse(
        content={
            "correlationId": correlation_id,
            "actualDate": target.isoformat(),
            "qaDate": qa,
            "offsetDays": (date.fromisoformat(qa) - target).days,
            "qaHoliday": qa_calendar.qa_holiday(qa),
        }
    )


# -- bank calls ------------------------------------------------------------
@app.post("/api/v1/qa/token")
def token(x_correlation_id: Optional[str] = Header(None)) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    config, refusal = _require_config(correlation_id)
    if refusal:
        return refusal
    started = time.monotonic()
    try:
        body = _client_for(config).fetch_token()
    except FnbQaError as exc:
        return _refuse(
            correlation_id,
            "FNB_QA_AUTH_FAILED",
            str(exc),
            status=502,
            context={"upstreamStatus": exc.status, "upstreamBody": exc.body},
        )
    _counters["token_ok"] += 1
    _log(correlation_id, "LOW", "FNB QA authentication succeeded")
    return JSONResponse(
        content={
            "status": "authenticated",
            "correlationId": correlation_id,
            "elapsedMs": round((time.monotonic() - started) * 1000),
            "tokenResponse": body,
        }
    )


@app.post("/api/v1/qa/statement")
def statement(
    request: StatementRequest,
    x_correlation_id: Optional[str] = Header(None),
) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    config, refusal = _require_config(correlation_id)
    if refusal:
        return refusal
    try:
        to_date = request.toDate or qa_calendar.qa_date_for(date.today())
        from_date = request.fromDate or (
            date.fromisoformat(to_date) - timedelta(days=request.days)
        ).isoformat()
    except qa_calendar.QaCalendarError as exc:
        return _refuse(correlation_id, "FNB_QA_DATE_UNMAPPED", str(exc), status=422, severity="MEDIUM")
    except ValueError as exc:
        return _refuse(correlation_id, "FNB_QA_BAD_DATE", str(exc), status=400)

    try:
        result = _client_for(config).retrieve_statement(
            from_date, to_date, account_id=request.accountId, correlation_id=correlation_id
        )
    except FnbQaError as exc:
        return _refuse(
            correlation_id,
            "FNB_QA_STATEMENT_FAILED",
            str(exc),
            status=502,
            context={"upstreamStatus": exc.status, "upstreamBody": exc.body},
        )
    _counters["statement_ok"] += 1
    return JSONResponse(
        content={
            "correlationId": correlation_id,
            "accountId": request.accountId or config.account_id,
            "fromDate": from_date,
            "toDate": to_date,
            "response": result,
        }
    )


@app.post("/api/v1/qa/payment")
def payment(
    request: PaymentRequest,
    x_correlation_id: Optional[str] = Header(None),
) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    config, refusal = _require_config(correlation_id)
    if refusal:
        return refusal
    try:
        execution_date = request.executionDate or qa_calendar.qa_date_for(date.today())
    except qa_calendar.QaCalendarError as exc:
        return _refuse(correlation_id, "FNB_QA_DATE_UNMAPPED", str(exc), status=422, severity="MEDIUM")

    try:
        payload = build_credit_transfer(
            requested_execution_date=execution_date,
            debtor_name=request.debtorName,
            debtor_account=request.debtorAccount or config.account_id,
            creditor_name=request.creditorName,
            creditor_account=request.creditorAccount,
            creditor_branch_id=request.creditorBranchId,
            amount=request.amount,
            currency=request.currency,
            remittance=request.remittance,
            initiating_party_bic=request.initiatingPartyBIC,
        )
    except FnbQaError as exc:
        return _refuse(correlation_id, "FNB_QA_PAYMENT_INVALID", str(exc), status=400, category="payment")

    envelope: Dict[str, Any] = {
        "correlationId": correlation_id,
        "requestedExecutionDate": execution_date,
        "request": payload,
    }
    holiday = qa_calendar.qa_holiday(execution_date)
    if holiday:
        envelope["warning"] = f"QA execution date {execution_date} is a {holiday} public holiday"

    if not request.send:
        _counters["payment_built"] += 1
        envelope["status"] = "built-not-sent"
        return JSONResponse(content=envelope)

    if not _allow_send():
        return _refuse(
            correlation_id,
            "FNB_QA_SEND_DISABLED",
            "payment submission is disabled on this deployment (FNB_QA_ALLOW_SEND is not set)",
            status=403,
            category="payment",
            severity="MEDIUM",
        )

    try:
        envelope["response"] = _client_for(config).initiate_payment(
            payload, idempotency_id=request.idempotencyId, correlation_id=correlation_id
        )
    except FnbQaError as exc:
        return _refuse(
            correlation_id,
            "FNB_QA_PAYMENT_FAILED",
            str(exc),
            status=502,
            category="payment",
            context={"upstreamStatus": exc.status, "upstreamBody": exc.body},
        )
    _counters["payment_submitted"] += 1
    envelope["status"] = "submitted"
    _log(correlation_id, "LOW", "FNB QA payment submitted", executionDate=execution_date)
    return JSONResponse(content=envelope)


@app.get("/api/v1/qa/report/{instruction_id}")
def report(
    instruction_id: str = PathParam(..., min_length=1),
    x_correlation_id: Optional[str] = Header(None),
) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    config, refusal = _require_config(correlation_id)
    if refusal:
        return refusal
    try:
        result = _client_for(config).retrieve_report(instruction_id, correlation_id=correlation_id)
    except FnbQaError as exc:
        return _refuse(
            correlation_id,
            "FNB_QA_REPORT_FAILED",
            str(exc),
            status=502,
            category="payment",
            context={"upstreamStatus": exc.status, "upstreamBody": exc.body},
        )
    _counters["report_ok"] += 1
    return JSONResponse(
        content={"correlationId": correlation_id, "instructionId": instruction_id, "response": result}
    )


@app.post("/api/v1/qa/unpaids")
def unpaids(
    request: UnpaidsRequest,
    x_correlation_id: Optional[str] = Header(None),
) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    config, refusal = _require_config(correlation_id)
    if refusal:
        return refusal
    try:
        result = _client_for(config).retrieve_filtered_unpaids(
            request.filters, correlation_id=correlation_id
        )
    except FnbQaError as exc:
        return _refuse(
            correlation_id,
            "FNB_QA_UNPAIDS_FAILED",
            str(exc),
            status=502,
            category="payment",
            context={"upstreamStatus": exc.status, "upstreamBody": exc.body},
        )
    _counters["unpaids_ok"] += 1
    return JSONResponse(content={"correlationId": correlation_id, "response": result})
