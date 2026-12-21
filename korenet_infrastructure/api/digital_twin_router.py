"""
Digital Twin REST API router for the KoreNet FastAPI service.

Exposes the isolated, synthetic-data digital-twin lifecycle over HTTP:

  POST   /api/v1/twin/provision              provision an isolated synthetic twin
  GET    /api/v1/twin                          list twins
  GET    /api/v1/twin/{twin_id}                get one twin
  GET    /api/v1/twin/{twin_id}/dataset        get the synthetic dataset
  POST   /api/v1/twin/{twin_id}/experiments    run an experiment
  GET    /api/v1/twin/{twin_id}/experiments    list experiments
  POST   /api/v1/twin/verify-isolation         dry-run the isolation guard
  DELETE /api/v1/twin/{twin_id}                tear the twin down (enforced)

The router is backed by a process-wide ``DigitalTwinManager`` (in-memory dev
mode). Every mutating call fails CLOSED on an isolation breach and never touches
production or moves money. In production these routes are included behind the
auth dependency (see app.py); the isolation guard is enforced regardless.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..services.digital_twin import DigitalTwinManager, IsolationError, verify_isolation

digital_twin_router = APIRouter(prefix="/api/v1/twin", tags=["Digital Twin"])

# Process-wide manager (in-memory). Isolated from production by construction.
_manager = DigitalTwinManager()


def get_manager() -> DigitalTwinManager:
    """Accessor so tests / callers can share the same manager instance."""
    return _manager


class ProvisionRequest(BaseModel):
    dataProfile: str = Field(default="synthetic", description="synthetic | anonymized")
    twinSubscription: str = Field(
        ..., description="Non-prod Azure subscription for the twin"
    )
    sourceConfig: Optional[Dict[str, Any]] = Field(default=None)
    sourceTopology: Optional[Dict[str, Any]] = Field(default=None)
    records: int = Field(default=25, ge=1, le=10_000)
    correlationId: Optional[str] = None


class IsolationCheckRequest(BaseModel):
    dataProfile: str = "synthetic"
    twinSubscription: str
    sourceConfig: Optional[Dict[str, Any]] = None


class ExperimentRequest(BaseModel):
    name: str
    kind: str = Field(default="replay", description="replay | load-shape | what-if")
    parameters: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None


@digital_twin_router.post("/verify-isolation")
async def verify_isolation_endpoint(req: IsolationCheckRequest) -> Dict[str, Any]:
    """Dry-run the isolation guard without provisioning anything."""
    return verify_isolation(
        data_profile=req.dataProfile,
        twin_subscription=req.twinSubscription,
        source_config=req.sourceConfig,
    )


@digital_twin_router.post("/provision")
async def provision_twin(req: ProvisionRequest) -> Dict[str, Any]:
    try:
        return _manager.provision(
            data_profile=req.dataProfile,
            twin_subscription=req.twinSubscription,
            source_config=req.sourceConfig,
            source_topology=req.sourceTopology,
            records=req.records,
            correlation_id=req.correlationId,
        )
    except IsolationError as exc:
        # Fail-closed: an isolation breach is a hard 422 with the reasons.
        raise HTTPException(
            status_code=422, detail={"isolationBreach": str(exc)}
        ) from exc


@digital_twin_router.get("")
async def list_twins() -> Dict[str, Any]:
    twins = _manager.list()
    return {"count": len(twins), "twins": twins}


@digital_twin_router.get("/{twin_id}")
async def get_twin(twin_id: str) -> Dict[str, Any]:
    rec = _manager.get(twin_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"twin '{twin_id}' not found")
    return rec


@digital_twin_router.get("/{twin_id}/dataset")
async def get_dataset(twin_id: str) -> Dict[str, Any]:
    ds = _manager.get_dataset(twin_id)
    if ds is None:
        raise HTTPException(
            status_code=404, detail=f"dataset for twin '{twin_id}' not found"
        )
    return ds


@digital_twin_router.post("/{twin_id}/experiments")
async def run_experiment(twin_id: str, req: ExperimentRequest) -> Dict[str, Any]:
    try:
        return _manager.run_experiment(
            twin_id,
            name=req.name,
            kind=req.kind,
            parameters=req.parameters,
            correlation_id=req.correlationId,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@digital_twin_router.get("/{twin_id}/experiments")
async def list_experiments(twin_id: str) -> Dict[str, Any]:
    if _manager.get(twin_id) is None:
        raise HTTPException(status_code=404, detail=f"twin '{twin_id}' not found")
    experiments = _manager.list_experiments(twin_id)
    return {"twinId": twin_id, "count": len(experiments), "experiments": experiments}


@digital_twin_router.delete("/{twin_id}")
async def teardown_twin(twin_id: str) -> Dict[str, Any]:
    try:
        return _manager.teardown(twin_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
