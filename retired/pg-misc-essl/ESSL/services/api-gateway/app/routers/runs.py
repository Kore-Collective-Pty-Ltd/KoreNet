<<<<<<< origin/main
"""Runs management router - start, status, results."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.logging import get_logger
from essl_common.models import Run, RunSchema, RunStatus, Scenario
from essl_common.redis_client import get_run_status, set_run_status
from essl_common.storage import get_storage
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("runs")
router = APIRouter()


class RunStartRequest(BaseModel):
    scenario_id: uuid.UUID
    monte_carlo_iterations: int = 200


class RunResultResponse(BaseModel):
    run: RunSchema
    outputs: dict[str, Any] | None = None
    status_detail: dict[str, str] | None = None


@router.post("/start", response_model=RunSchema, status_code=status.HTTP_202_ACCEPTED)
async def start_run(
    body: RunStartRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> RunSchema:
    result = await db.execute(select(Scenario).where(Scenario.id == body.scenario_id))
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )

    from datetime import datetime, timezone

    run = Run(
        id=uuid.uuid4(),
        scenario_id=body.scenario_id,
        status=RunStatus.PENDING.value,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()
    await db.refresh(run)

    await set_run_status(str(run.id), RunStatus.PENDING.value, 0.0)

    try:
        from essl_common.bus import get_event_bus
        from essl_common.config import get_settings

        settings = get_settings()
        bus = get_event_bus()
        bus.publish(
            topic=settings.kafka_topic_events,
            key=str(run.id),
            data={
                "event_type": "run.started",
                "run_id": str(run.id),
                "scenario_id": str(body.scenario_id),
                "project_id": str(scenario.project_id),
                "params": scenario.params,
                "monte_carlo_iterations": body.monte_carlo_iterations,
            },
        )
        logger.info("Run dispatched", run_id=str(run.id))
    except Exception as e:
        logger.warning(
            "Failed to dispatch run to bus, will process inline", error=str(e)
        )

    return RunSchema.model_validate(run)


@router.get("/{run_id}", response_model=RunResultResponse)
async def get_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> RunResultResponse:
    result = await db.execute(select(Run).where(Run.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    status_detail = await get_run_status(str(run_id))

    outputs = None
    if run.outputs_location:
        try:
            storage = get_storage()
            key = run.outputs_location.replace(
                f"s3://{storage.settings.minio_bucket}/", ""
            )
            outputs = storage.download_json(key)
        except Exception:
            pass

    return RunResultResponse(
        run=RunSchema.model_validate(run),
        outputs=outputs,
        status_detail=status_detail,
    )


@router.get("/", response_model=list[RunSchema])
async def list_runs(
    scenario_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[RunSchema]:
    query = select(Run)
    if scenario_id:
        query = query.where(Run.scenario_id == scenario_id)
    if status_filter:
        query = query.where(Run.status == status_filter)
    query = query.order_by(Run.created_at.desc()).limit(50)
    result = await db.execute(query)
    runs = result.scalars().all()
    return [RunSchema.model_validate(r) for r in runs]
=======
"""Runs management router - start, status, results."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.logging import get_logger
from essl_common.models import Run, RunSchema, RunStatus, Scenario
from essl_common.redis_client import get_run_status, set_run_status
from essl_common.storage import get_storage
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("runs")
router = APIRouter()


class RunStartRequest(BaseModel):
    scenario_id: uuid.UUID
    monte_carlo_iterations: int = 200


class RunResultResponse(BaseModel):
    run: RunSchema
    outputs: dict[str, Any] | None = None
    status_detail: dict[str, str] | None = None


@router.post("/start", response_model=RunSchema, status_code=status.HTTP_202_ACCEPTED)
async def start_run(
    body: RunStartRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> RunSchema:
    result = await db.execute(select(Scenario).where(Scenario.id == body.scenario_id))
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )

    from datetime import datetime, timezone

    run = Run(
        id=uuid.uuid4(),
        scenario_id=body.scenario_id,
        status=RunStatus.PENDING.value,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()
    await db.refresh(run)

    await set_run_status(str(run.id), RunStatus.PENDING.value, 0.0)

    try:
        from essl_common.bus import get_event_bus
        from essl_common.config import get_settings

        settings = get_settings()
        bus = get_event_bus()
        bus.publish(
            topic=settings.kafka_topic_events,
            key=str(run.id),
            data={
                "event_type": "run.started",
                "run_id": str(run.id),
                "scenario_id": str(body.scenario_id),
                "project_id": str(scenario.project_id),
                "params": scenario.params,
                "monte_carlo_iterations": body.monte_carlo_iterations,
            },
        )
        logger.info("Run dispatched", run_id=str(run.id))
    except Exception as e:
        logger.warning(
            "Failed to dispatch run to bus, will process inline", error=str(e)
        )

    return RunSchema.model_validate(run)


@router.get("/{run_id}", response_model=RunResultResponse)
async def get_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> RunResultResponse:
    result = await db.execute(select(Run).where(Run.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    status_detail = await get_run_status(str(run_id))

    outputs = None
    if run.outputs_location:
        try:
            storage = get_storage()
            key = run.outputs_location.replace(
                f"s3://{storage.settings.minio_bucket}/", ""
            )
            outputs = storage.download_json(key)
        except Exception:
            pass

    return RunResultResponse(
        run=RunSchema.model_validate(run),
        outputs=outputs,
        status_detail=status_detail,
    )


@router.get("/", response_model=list[RunSchema])
async def list_runs(
    scenario_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[RunSchema]:
    query = select(Run)
    if scenario_id:
        query = query.where(Run.scenario_id == scenario_id)
    if status_filter:
        query = query.where(Run.status == status_filter)
    query = query.order_by(Run.created_at.desc()).limit(50)
    result = await db.execute(query)
    runs = result.scalars().all()
    return [RunSchema.model_validate(r) for r in runs]
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
