"""koreliquidity-intel — Liquidity Intelligence control plane (Top-50 #12,#14,#17–#20).

A thin, fail-closed HTTP surface over
``liquidity_intelligence.LiquidityIntelligenceEngine`` (services/shared). It runs
intraday funding control, deterministic cash prediction (ACCURACY-FIRST: supplied
history only, labelled ESTIMATE), liquidity cost optimization, buffer
recommendation, corridor utilisation analytics and the early-warning service. It
does NOT move money.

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

import liquidity_intelligence as li
from fastapi import FastAPI
from liquidity_intelligence import (
    FundingControlError,
    LiquidityIntelError,
    LiquidityIntelligenceEngine,
    PredictionError,
)
from pydantic import BaseModel, Field

VERSION = "1.0.0"
SERVICE = "koreliquidity-intel"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ---------------------------------------------------- optional Service Bus fabric
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KORELIQUIDITY_EVENT_TOPIC", "liquidity-events").strip()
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
                        "eventType": "koreliquidity.bus.connected",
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
                        "eventType": "koreliquidity.bus.unavailable",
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
                            "eventType": "koreliquidity.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )


ENGINE = LiquidityIntelligenceEngine()

app = FastAPI(
    title="KoreNet Liquidity Intelligence",
    version=VERSION,
    description="Intraday funding, cash prediction, cost, buffers, warnings (#12,#14,#17–#20).",
)


# ----------------------------------------------------------------- error mapping
def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(FundingControlError)
async def _funding(_req: Any, exc: FundingControlError) -> Any:  # noqa: ANN401
    return _err(409, "funding_control_error", str(exc))


@app.exception_handler(PredictionError)
async def _prediction(_req: Any, exc: PredictionError) -> Any:  # noqa: ANN401
    return _err(422, "prediction_error", str(exc))


@app.exception_handler(LiquidityIntelError)
async def _liq(_req: Any, exc: LiquidityIntelError) -> Any:  # noqa: ANN401
    return _err(422, "liquidity_intel_error", str(exc))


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
        "corridors": len(ENGINE.corridors.snapshot()),
        "bus": bool(_sb_sender),
    }


# ------------------------------------------------------------------- models
class FundingAssessRequest(BaseModel):
    currency: str
    balances: Dict[str, str] = Field(default_factory=dict)
    obligations: Dict[str, str] = Field(default_factory=dict)
    pool: str = "0"
    caps: Dict[str, str] = Field(default_factory=dict)


class PredictRequest(BaseModel):
    currency: str
    history: List[Dict[str, Any]]
    horizon_days: int


class CostRequest(BaseModel):
    currency: str
    idle_cash: str
    borrowed: str = "0"
    funding_rate_bps: str = "0"
    opportunity_rate_bps: str = "0"
    sweepable: str = "0"
    swept: str = "0"
    days: int = 1


class BufferRequest(BaseModel):
    currency: str
    scope: str
    opening: str
    events: List[Dict[str, Any]]
    floor: str = "0"
    coverage_factor: str = "1.0"


class CorridorLimitRequest(BaseModel):
    corridor: str
    currency: str
    limit: str


class CorridorRecordRequest(BaseModel):
    corridor: str
    currency: str
    amount: str


class EarlyWarningRequest(BaseModel):
    currency: str
    opening: Optional[str] = None
    events: List[Dict[str, Any]] = Field(default_factory=list)
    floor: str = "0"
    concentration: Dict[str, str] = Field(default_factory=dict)
    sweep_failures: List[Dict[str, Any]] = Field(default_factory=list)
    buffer_gap: Optional[Dict[str, str]] = None
    # optional inline funding assessment to fold in a funding-risk alert
    funding: Optional[FundingAssessRequest] = None


# ---------------------------------------------------------- #12 funding control API
@app.post("/api/v1/funding/assess")
def funding_assess(req: FundingAssessRequest) -> Dict[str, Any]:
    plan = ENGINE.funding.assess(
        req.currency,
        balances=req.balances,
        obligations=req.obligations,
        pool=req.pool,
        caps=req.caps or None,
    )
    _event_sink(
        "liquidity.funding.assessed",
        {"currency": req.currency, "feasible": plan.feasible},
    )
    return plan.as_dict()


# ---------------------------------------------------------------- #14 prediction API
@app.post("/api/v1/predict")
def predict(req: PredictRequest) -> Dict[str, Any]:
    pred = ENGINE.predictor.predict(
        req.currency, req.history, horizon_days=req.horizon_days
    )
    _event_sink(
        "liquidity.cash.predicted",
        {"currency": req.currency, "method": pred.method, "horizon": pred.horizon_days},
    )
    return pred.as_dict()


# ----------------------------------------------------------------- #17 cost API
@app.post("/api/v1/cost/analyze")
def cost_analyze(req: CostRequest) -> Dict[str, Any]:
    return ENGINE.cost.analyze(
        req.currency,
        idle_cash=req.idle_cash,
        borrowed=req.borrowed,
        funding_rate_bps=req.funding_rate_bps,
        opportunity_rate_bps=req.opportunity_rate_bps,
        sweepable=req.sweepable,
        swept=req.swept,
        days=req.days,
    ).as_dict()


# --------------------------------------------------------------- #18 buffer API
@app.post("/api/v1/buffer/recommend")
def buffer_recommend(req: BufferRequest) -> Dict[str, Any]:
    rec = ENGINE.buffer.recommend(
        req.currency,
        scope=req.scope,
        opening=req.opening,
        events=req.events,
        floor=req.floor,
        coverage_factor=req.coverage_factor,
    )
    _event_sink(
        "liquidity.buffer.recommended",
        {
            "currency": req.currency,
            "scope": req.scope,
            "buffer": str(rec.recommended_buffer),
        },
    )
    return rec.as_dict()


# ------------------------------------------------------------- #19 corridor API
@app.post("/api/v1/corridors/limit")
def corridor_limit(req: CorridorLimitRequest) -> Dict[str, Any]:
    ENGINE.corridors.set_limit(req.corridor, req.currency, req.limit)
    return ENGINE.corridors.utilization(req.corridor, req.currency).as_dict()


@app.post("/api/v1/corridors/record")
def corridor_record(req: CorridorRecordRequest) -> Dict[str, Any]:
    return ENGINE.corridors.record(req.corridor, req.currency, req.amount).as_dict()


@app.get("/api/v1/corridors")
def corridor_snapshot() -> Dict[str, Any]:
    snap = ENGINE.corridors.snapshot()
    return {"count": len(snap), "corridors": snap}


# ------------------------------------------------------------- #20 early warning API
@app.post("/api/v1/early-warning")
def early_warning(req: EarlyWarningRequest) -> Dict[str, Any]:
    funding_plan = None
    if req.funding is not None:
        funding_plan = ENGINE.funding.assess(
            req.funding.currency,
            balances=req.funding.balances,
            obligations=req.funding.obligations,
            pool=req.funding.pool,
            caps=req.funding.caps or None,
        )
    alerts = ENGINE.early_warning.evaluate(
        req.currency,
        opening=req.opening,
        events=req.events,
        floor=req.floor,
        funding_plan=funding_plan,
        concentration=req.concentration or None,
        sweep_failures=req.sweep_failures,
        buffer_gap=req.buffer_gap,
    )
    _event_sink(
        "liquidity.early_warning",
        {"currency": req.currency, "alerts": len(alerts)},
    )
    return {"count": len(alerts), "alerts": [a.as_dict() for a in alerts]}
