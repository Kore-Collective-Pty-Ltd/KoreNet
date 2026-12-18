# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, scaffold
# stubs NOT_EVIDENCED, and outbound-payload/evidence-gated literals left
# intact. Same-file status consumers updated atomically; labels assert
# local completion or unconfirmed rail state only.
"""Operational evidence pack endpoints - live generators, no REGISTERED stubs."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel, Field

from korenet_infrastructure.services.evidence_pack_service import (
    execute_deal_finality_pack,
    execute_employment_contracts,
    execute_payroll_audit_pack,
    read_pack_status,
)

ops_evidence_router = APIRouter(prefix="/api/v1/ops/evidence", tags=["Ops Evidence"])

_JOBS: Dict[str, Dict[str, Any]] = {}


class PayrollAuditPackRequest(BaseModel):
    period: Optional[str] = None
    rosterSource: str = Field(default="merge", alias="roster_source")
    limit: int = 0
    outputDir: Optional[str] = Field(default=None, alias="output_dir")
    skipPaypack: bool = Field(default=False, alias="skip_paypack")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")
    asyncMode: bool = Field(default=False, alias="async_mode")

    model_config = {"populate_by_name": True}


class DealFinalityPackRequest(BaseModel):
    limit: int = 0
    outputDir: Optional[str] = Field(default=None, alias="output_dir")
    since: Optional[str] = None
    until: Optional[str] = None
    skipHistory: bool = Field(default=False, alias="skip_history")
    skipCrm: bool = Field(default=False, alias="skip_crm")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")
    asyncMode: bool = Field(default=False, alias="async_mode")

    model_config = {"populate_by_name": True}


class EmploymentContractsRequest(BaseModel):
    execute: bool = True
    outputDir: Optional[str] = Field(default=None, alias="output_dir")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")
    asyncMode: bool = Field(default=False, alias="async_mode")

    model_config = {"populate_by_name": True}


def _job_id() -> str:
    return f"OPS-EVIDENCE-{uuid.uuid4().hex[:12].upper()}"


def _schedule(background: BackgroundTasks, job_id: str, runner) -> Dict[str, Any]:
    _JOBS[job_id] = {"jobId": job_id, "status": "RUNNING"}

    def _wrap() -> None:
        try:
            _JOBS[job_id] = {"jobId": job_id, "status": "COMPLETED_LOCAL", "result": runner()}
        except Exception as exc:  # noqa: BLE001
            _JOBS[job_id] = {"jobId": job_id, "status": "FAILED", "error": str(exc)}

    background.add_task(_wrap)
    return {"success": True, "jobId": job_id, "status": "RUNNING"}


@ops_evidence_router.get("/health")
async def ops_evidence_health() -> Dict[str, Any]:
    return {
        "success": True,
        "service": "ops-evidence",
        "generators": [
            "payroll-audit-pack",
            "deal-finality-pack",
            "employment-contracts",
        ],
        "mode": "LIVE",
    }


@ops_evidence_router.post("/payroll-audit-pack/generate")
async def generate_payroll_audit_pack(
    body: PayrollAuditPackRequest,
    background: BackgroundTasks,
) -> Dict[str, Any]:
    correlation_id = body.correlationId or _job_id()

    def _run() -> Dict[str, Any]:
        return execute_payroll_audit_pack(
            period=body.period,
            roster_source=body.rosterSource,
            limit=body.limit,
            output_dir=body.outputDir,
            skip_paypack=body.skipPaypack,
            correlation_id=correlation_id,
        )

    if body.asyncMode:
        return _schedule(background, correlation_id, _run)
    result = _run()
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@ops_evidence_router.post("/deal-finality-pack/generate")
async def generate_deal_finality_pack(
    body: DealFinalityPackRequest,
    background: BackgroundTasks,
) -> Dict[str, Any]:
    correlation_id = body.correlationId or _job_id()

    def _run() -> Dict[str, Any]:
        return execute_deal_finality_pack(
            limit=body.limit,
            output_dir=body.outputDir,
            since=body.since,
            until=body.until,
            skip_history=body.skipHistory,
            skip_crm=body.skipCrm,
            correlation_id=correlation_id,
        )

    if body.asyncMode:
        return _schedule(background, correlation_id, _run)
    result = _run()
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@ops_evidence_router.post("/employment-contracts/generate")
async def generate_employment_contracts(
    body: EmploymentContractsRequest,
    background: BackgroundTasks,
) -> Dict[str, Any]:
    correlation_id = body.correlationId or _job_id()

    def _run() -> Dict[str, Any]:
        return execute_employment_contracts(
            execute=body.execute,
            output_dir=body.outputDir,
            correlation_id=correlation_id,
        )

    if body.asyncMode:
        return _schedule(background, correlation_id, _run)
    result = _run()
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@ops_evidence_router.get("/jobs/{job_id}")
async def get_evidence_job(job_id: str) -> Dict[str, Any]:
    job = _JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail={"error": "job_not_found", "jobId": job_id})
    return job


@ops_evidence_router.get("/status")
async def get_pack_status(
    pack_type: str = Query(..., description="payroll-audit | deal-finality | employment-contracts"),
    output_dir: str = Query(..., alias="outputDir"),
) -> Dict[str, Any]:
    try:
        return read_pack_status(pack_type, output_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
