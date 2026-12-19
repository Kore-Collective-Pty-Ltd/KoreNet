<<<<<<< origin/main
"""Scenarios CRUD router."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Scenario, ScenarioCreate, ScenarioSchema
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[ScenarioSchema])
async def list_scenarios(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[ScenarioSchema]:
    result = await db.execute(
        select(Scenario)
        .where(Scenario.project_id == project_id)
        .order_by(Scenario.created_at.desc())
    )
    scenarios = result.scalars().all()
    return [ScenarioSchema.model_validate(s) for s in scenarios]


@router.post("/", response_model=ScenarioSchema, status_code=status.HTTP_201_CREATED)
async def create_scenario(
    project_id: uuid.UUID,
    body: ScenarioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ScenarioSchema:
    user_id = current_user.get("sub")
    scenario = Scenario(
        id=uuid.uuid4(),
        project_id=project_id,
        name=body.name,
        description=body.description,
        params=body.params,
        created_by=uuid.UUID(user_id) if user_id else None,
    )
    db.add(scenario)
    await db.flush()
    await db.refresh(scenario)
    return ScenarioSchema.model_validate(scenario)


@router.get("/{scenario_id}", response_model=ScenarioSchema)
async def get_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ScenarioSchema:
    result = await db.execute(
        select(Scenario).where(
            Scenario.id == scenario_id, Scenario.project_id == project_id
        )
    )
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )
    return ScenarioSchema.model_validate(scenario)


@router.put("/{scenario_id}", response_model=ScenarioSchema)
async def update_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    body: ScenarioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ScenarioSchema:
    result = await db.execute(
        select(Scenario).where(
            Scenario.id == scenario_id, Scenario.project_id == project_id
        )
    )
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )
    scenario.name = body.name
    scenario.description = body.description
    scenario.params = body.params
    await db.flush()
    await db.refresh(scenario)
    return ScenarioSchema.model_validate(scenario)


@router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(
        select(Scenario).where(
            Scenario.id == scenario_id, Scenario.project_id == project_id
        )
    )
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )
    await db.delete(scenario)
=======
"""Scenarios CRUD router."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Scenario, ScenarioCreate, ScenarioSchema
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[ScenarioSchema])
async def list_scenarios(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[ScenarioSchema]:
    result = await db.execute(
        select(Scenario)
        .where(Scenario.project_id == project_id)
        .order_by(Scenario.created_at.desc())
    )
    scenarios = result.scalars().all()
    return [ScenarioSchema.model_validate(s) for s in scenarios]


@router.post("/", response_model=ScenarioSchema, status_code=status.HTTP_201_CREATED)
async def create_scenario(
    project_id: uuid.UUID,
    body: ScenarioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ScenarioSchema:
    user_id = current_user.get("sub")
    scenario = Scenario(
        id=uuid.uuid4(),
        project_id=project_id,
        name=body.name,
        description=body.description,
        params=body.params,
        created_by=uuid.UUID(user_id) if user_id else None,
    )
    db.add(scenario)
    await db.flush()
    await db.refresh(scenario)
    return ScenarioSchema.model_validate(scenario)


@router.get("/{scenario_id}", response_model=ScenarioSchema)
async def get_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ScenarioSchema:
    result = await db.execute(
        select(Scenario).where(
            Scenario.id == scenario_id, Scenario.project_id == project_id
        )
    )
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )
    return ScenarioSchema.model_validate(scenario)


@router.put("/{scenario_id}", response_model=ScenarioSchema)
async def update_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    body: ScenarioCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ScenarioSchema:
    result = await db.execute(
        select(Scenario).where(
            Scenario.id == scenario_id, Scenario.project_id == project_id
        )
    )
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )
    scenario.name = body.name
    scenario.description = body.description
    scenario.params = body.params
    await db.flush()
    await db.refresh(scenario)
    return ScenarioSchema.model_validate(scenario)


@router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(
        select(Scenario).where(
            Scenario.id == scenario_id, Scenario.project_id == project_id
        )
    )
    scenario = result.scalar_one_or_none()
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found"
        )
    await db.delete(scenario)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
