"""koreshadow — Shadow-mode extensions control plane (q1–q12).

A thin, fail-closed HTTP surface over ``shadow_extensions`` (services/shared): the
twelve read-only shadow capabilities that extend the Top-50 platform. It computes
aggregates, projections, reconciliations, forecasts and indices over supplied
source-of-truth inputs — it moves NO money, mutates no state, and anchors produced
artifacts with a KoreID content hash (ACCURACY-FIRST / shadow-mode).

Every doctrine violation returns an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Mapping, Optional

import shadow_extensions as sx
from fastapi import FastAPI
from pydantic import BaseModel, Field
from shadow_extensions import ShadowExtensionError

VERSION = "1.0.0"
SERVICE = "koreshadow"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


def _event(subject: str, body: Mapping[str, Any]) -> None:
    _log.info(
        json.dumps(
            {"korenet_event": {"eventType": subject, **dict(body)}, "service": SERVICE}
        )
    )


app = FastAPI(
    title="KoreNet Shadow Extensions",
    version=VERSION,
    description="Read-only shadow-mode capabilities q1–q12 (fail-closed, no money movement).",
)


def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(ShadowExtensionError)
async def _shadow_err(_req: Any, exc: ShadowExtensionError) -> Any:  # noqa: ANN401
    return _err(422, "shadow_extension_error", str(exc))


# --------------------------------------------------------------------- health
@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"status": "LIVE", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "READY",
        "service": SERVICE,
        "version": VERSION,
        "capabilities": 12,
    }


# --------------------------------------------------------------------- models
class Rows(BaseModel):
    rows: List[Dict[str, Any]]


class ReleaseRequest(BaseModel):
    items: List[Dict[str, Any]]
    budget: str
    currency: str


class ReconRequest(BaseModel):
    entries: List[Dict[str, Any]]
    expected: List[Dict[str, Any]]


class ClassifyRequest(BaseModel):
    message_type: Optional[str] = None
    status: Optional[str] = None
    reason_code: Optional[str] = None
    is_return: bool = False


class CutoffRequest(BaseModel):
    rail_id: str
    open_hhmm: Optional[str] = None
    close_hhmm: Optional[str] = None
    at: Optional[str] = None


class CasesRequest(BaseModel):
    cases: List[Dict[str, Any]]
    at: Optional[str] = None


class ItemsRequest(BaseModel):
    items: List[Dict[str, Any]]
    base_backoff_seconds: int = 5


class AccountsRequest(BaseModel):
    accounts: List[Dict[str, Any]]
    currency: str


class PlansRequest(BaseModel):
    plans: List[Dict[str, Any]]


class LcrRequest(BaseModel):
    hqla: str
    outflows: str
    inflows: str = "0"
    threshold: str = "1.0"
    currency: str = "USD"


class AlertsRequest(BaseModel):
    alerts: List[Dict[str, Any]]


class ConsumptionRequest(BaseModel):
    consumption: Dict[str, str]


# ------------------------------------------------------------------- endpoints
@app.post("/api/v1/q1/settlement-batch")
def q1_settlement_batch(req: Rows) -> Dict[str, Any]:
    out = sx.SettlementBatchAggregator().aggregate(req.rows)
    _event("shadow.q1.aggregate", {"rows": out["row_count"]})
    return out


@app.post("/api/v1/q2/release-projection")
def q2_release_projection(req: ReleaseRequest) -> Dict[str, Any]:
    return sx.SettlementReleaseProjector().project(
        req.items, budget=req.budget, currency=req.currency
    )


@app.post("/api/v1/q3/statement-recon")
def q3_statement_recon(req: ReconRequest) -> Dict[str, Any]:
    return sx.StatementReconView().reconcile(req.entries, req.expected)


@app.post("/api/v1/q4/return-classify")
def q4_return_classify(req: ClassifyRequest) -> Dict[str, Any]:
    return sx.ReturnMessageClassifier().classify(req.model_dump())


@app.post("/api/v1/q5/rail-cutoff")
def q5_rail_cutoff(req: CutoffRequest) -> Dict[str, Any]:
    return sx.RailCutoffCalendar().evaluate(
        rail_id=req.rail_id,
        open_hhmm=req.open_hhmm,
        close_hhmm=req.close_hhmm,
        at=req.at,
    )


@app.post("/api/v1/q6/exception-aging")
def q6_exception_aging(req: CasesRequest) -> Dict[str, Any]:
    return sx.ExceptionAgingBuckets().bucketize(req.cases, at=req.at)


@app.post("/api/v1/q7/deadletter-forecast")
def q7_deadletter_forecast(req: ItemsRequest) -> Dict[str, Any]:
    return sx.RecoveryDeadLetterForecast(
        base_backoff_seconds=req.base_backoff_seconds
    ).forecast(req.items)


@app.post("/api/v1/q8/sweep-to-core")
def q8_sweep_to_core(req: AccountsRequest) -> Dict[str, Any]:
    out = sx.SweepToCorePlanner().plan(req.accounts, currency=req.currency)
    _event("shadow.q8.sweep", {"legs": out["leg_count"], "swept": out["swept_total"]})
    return out


@app.post("/api/v1/q9/funding-rollup")
def q9_funding_rollup(req: PlansRequest) -> Dict[str, Any]:
    return sx.MultiCurrencyFundingRollup().rollup(req.plans)


@app.post("/api/v1/q10/liquidity-coverage")
def q10_liquidity_coverage(req: LcrRequest) -> Dict[str, Any]:
    return sx.LiquidityCoverageRatio().compute(
        hqla=req.hqla,
        outflows=req.outflows,
        inflows=req.inflows,
        threshold=req.threshold,
        currency=req.currency,
    )


@app.post("/api/v1/q11/early-warning-rollup")
def q11_early_warning_rollup(req: AlertsRequest) -> Dict[str, Any]:
    return sx.ConsolidatedEarlyWarning().consolidate(req.alerts)


@app.post("/api/v1/q12/corridor-concentration")
def q12_corridor_concentration(req: ConsumptionRequest) -> Dict[str, Any]:
    return sx.CorridorConcentrationIndex().compute(req.consumption)
