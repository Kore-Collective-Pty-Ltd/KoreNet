"""korepipeline — Kore Financial Pipeline control plane (Core ID/AML + gate).

A thin, fail-closed HTTP surface over the pipeline validator
(``kore_financial_pipeline``) and the integration controls
(``kore_pipeline_integration``): validate a Core ID/AML object, produce an AML
clearance decision, run independent sanctions/PEP screening, and evaluate the
settlement pre-routing gate. Shadow-mode: it validates, screens and decides — it
moves no money, touches no vault, executes no settlement.

Screening uses an in-memory StaticScreeningProvider seeded per-request for
dev/test ONLY; a live sanctions/PEP provider is a separate, gated integration
(no real list data is bundled here). All doctrine violations return an explicit
error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Mapping, Optional

from fastapi import FastAPI
from kore_financial_pipeline import CoreIdAmlValidator, KoreFinancialPipelineError
from kore_pipeline_integration import (
    NullScreeningProvider,
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)
from pydantic import BaseModel, Field

VERSION = "1.0.0"
SERVICE = "korepipeline"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


def _event(subject: str, body: Mapping[str, Any]) -> None:
    _log.info(
        json.dumps(
            {"korenet_event": {"eventType": subject, **dict(body)}, "service": SERVICE}
        )
    )


VALIDATOR = CoreIdAmlValidator()

app = FastAPI(
    title="KoreNet Financial Pipeline",
    version=VERSION,
    description="Core ID/AML validation, screening & settlement pre-routing gate (shadow-mode).",
)


def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(KoreFinancialPipelineError)
async def _pipe_err(_req: Any, exc: KoreFinancialPipelineError) -> Any:  # noqa: ANN401
    return _err(422, "pipeline_error", str(exc))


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
        "screening": "static-dev-only (live provider gated)",
    }


# --------------------------------------------------------------------- models
class CoreAmlRequest(BaseModel):
    """The Core ID / AML data object (board-spec schema)."""

    model_config = {"extra": "allow"}
    coreId: str
    entityType: str
    legalName: str
    jurisdiction: str
    account: Dict[str, Any]
    transaction: Dict[str, Any]
    routing: Dict[str, Any]
    risk: Dict[str, Any]
    compliance: Dict[str, Any]


class ScreeningLists(BaseModel):
    sanctioned_names: List[str] = Field(default_factory=list)
    pep_names: List[str] = Field(default_factory=list)
    high_risk_countries: List[str] = Field(default_factory=list)


class GateRequest(BaseModel):
    object: CoreAmlRequest
    settlement_amount: Optional[str] = None
    settlement_currency: Optional[str] = None
    # optional in-memory screening lists (dev/test only); omit to skip screening
    screening: Optional[ScreeningLists] = None


# --------------------------------------------------------------------- endpoints
@app.post("/api/v1/coreaml/validate")
def validate(req: CoreAmlRequest) -> Dict[str, Any]:
    obj = VALIDATOR.validate(req.model_dump())
    return {"valid": True, "object": obj.as_dict()}


@app.post("/api/v1/coreaml/assess")
def assess(req: CoreAmlRequest) -> Dict[str, Any]:
    d = VALIDATOR.assess(req.model_dump())
    _event("pipeline.aml.assessed", {"clearance": d.clearance.value})
    return d.as_dict()


@app.post("/api/v1/gate/pre-routing")
def pre_routing(req: GateRequest) -> Dict[str, Any]:
    if req.screening is not None:
        provider = StaticScreeningProvider(
            sanctioned_names=req.screening.sanctioned_names,
            pep_names=req.screening.pep_names,
            high_risk_countries=req.screening.high_risk_countries,
        )
    else:
        provider = NullScreeningProvider()
    gate = SettlementPreRoutingGate(validator=VALIDATOR, screening_provider=provider)
    result = gate.evaluate(
        req.object.model_dump(),
        settlement_amount=req.settlement_amount,
        settlement_currency=req.settlement_currency,
    )
    _event(
        "pipeline.gate.evaluated",
        {"outcome": result.outcome.value, "may_route": result.may_route},
    )
    return result.as_dict()
