<<<<<<< origin/main
"""Entities CRUD router with bulk import."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Entity, EntityCreate, EntitySchema
from essl_common.neo4j_client import sync_entity_to_graph
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[EntitySchema])
async def list_entities(
    project_id: uuid.UUID,
    entity_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[EntitySchema]:
    query = select(Entity).where(Entity.project_id == project_id)
    if entity_type:
        query = query.where(Entity.type == entity_type)
    result = await db.execute(query.order_by(Entity.name))
    entities = result.scalars().all()
    return [EntitySchema.model_validate(e) for e in entities]


@router.post("/", response_model=EntitySchema, status_code=status.HTTP_201_CREATED)
async def create_entity(
    project_id: uuid.UUID,
    body: EntityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EntitySchema:
    entity = Entity(
        id=uuid.uuid4(),
        project_id=project_id,
        type=body.type.value,
        name=body.name,
        region=body.region,
        buffer_capacity=body.buffer_capacity,
        failure_threshold=body.failure_threshold,
        criticality_params=body.criticality_params,
        metadata_=body.metadata,
    )
    db.add(entity)
    await db.flush()
    await db.refresh(entity)

    await sync_entity_to_graph(
        entity_id=str(entity.id),
        entity_type=entity.type,
        name=entity.name,
        region=entity.region,
        buffer_capacity=entity.buffer_capacity,
        failure_threshold=entity.failure_threshold,
        metadata=entity.metadata_,
    )

    return EntitySchema.model_validate(entity)


@router.post(
    "/bulk", response_model=list[EntitySchema], status_code=status.HTTP_201_CREATED
)
async def bulk_import_entities(
    project_id: uuid.UUID,
    body: list[EntityCreate],
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[EntitySchema]:
    entities = []
    for item in body:
        entity = Entity(
            id=uuid.uuid4(),
            project_id=project_id,
            type=item.type.value,
            name=item.name,
            region=item.region,
            buffer_capacity=item.buffer_capacity,
            failure_threshold=item.failure_threshold,
            criticality_params=item.criticality_params,
            metadata_=item.metadata,
        )
        db.add(entity)
        entities.append(entity)

    await db.flush()
    for entity in entities:
        await db.refresh(entity)
        await sync_entity_to_graph(
            entity_id=str(entity.id),
            entity_type=entity.type,
            name=entity.name,
            region=entity.region,
            buffer_capacity=entity.buffer_capacity,
            failure_threshold=entity.failure_threshold,
            metadata=entity.metadata_,
        )

    return [EntitySchema.model_validate(e) for e in entities]


@router.get("/{entity_id}", response_model=EntitySchema)
async def get_entity(
    project_id: uuid.UUID,
    entity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EntitySchema:
    result = await db.execute(
        select(Entity).where(Entity.id == entity_id, Entity.project_id == project_id)
    )
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found"
        )
    return EntitySchema.model_validate(entity)


@router.put("/{entity_id}", response_model=EntitySchema)
async def update_entity(
    project_id: uuid.UUID,
    entity_id: uuid.UUID,
    body: EntityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EntitySchema:
    result = await db.execute(
        select(Entity).where(Entity.id == entity_id, Entity.project_id == project_id)
    )
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found"
        )

    entity.type = body.type.value
    entity.name = body.name
    entity.region = body.region
    entity.buffer_capacity = body.buffer_capacity
    entity.failure_threshold = body.failure_threshold
    entity.criticality_params = body.criticality_params
    entity.metadata_ = body.metadata
    await db.flush()
    await db.refresh(entity)

    await sync_entity_to_graph(
        entity_id=str(entity.id),
        entity_type=entity.type,
        name=entity.name,
        region=entity.region,
        buffer_capacity=entity.buffer_capacity,
        failure_threshold=entity.failure_threshold,
        metadata=entity.metadata_,
    )

    return EntitySchema.model_validate(entity)


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entity(
    project_id: uuid.UUID,
    entity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(
        select(Entity).where(Entity.id == entity_id, Entity.project_id == project_id)
    )
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found"
        )
    await db.delete(entity)
=======
"""Entities CRUD router with bulk import."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Entity, EntityCreate, EntitySchema
from essl_common.neo4j_client import sync_entity_to_graph
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[EntitySchema])
async def list_entities(
    project_id: uuid.UUID,
    entity_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[EntitySchema]:
    query = select(Entity).where(Entity.project_id == project_id)
    if entity_type:
        query = query.where(Entity.type == entity_type)
    result = await db.execute(query.order_by(Entity.name))
    entities = result.scalars().all()
    return [EntitySchema.model_validate(e) for e in entities]


@router.post("/", response_model=EntitySchema, status_code=status.HTTP_201_CREATED)
async def create_entity(
    project_id: uuid.UUID,
    body: EntityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EntitySchema:
    entity = Entity(
        id=uuid.uuid4(),
        project_id=project_id,
        type=body.type.value,
        name=body.name,
        region=body.region,
        buffer_capacity=body.buffer_capacity,
        failure_threshold=body.failure_threshold,
        criticality_params=body.criticality_params,
        metadata_=body.metadata,
    )
    db.add(entity)
    await db.flush()
    await db.refresh(entity)

    await sync_entity_to_graph(
        entity_id=str(entity.id),
        entity_type=entity.type,
        name=entity.name,
        region=entity.region,
        buffer_capacity=entity.buffer_capacity,
        failure_threshold=entity.failure_threshold,
        metadata=entity.metadata_,
    )

    return EntitySchema.model_validate(entity)


@router.post(
    "/bulk", response_model=list[EntitySchema], status_code=status.HTTP_201_CREATED
)
async def bulk_import_entities(
    project_id: uuid.UUID,
    body: list[EntityCreate],
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[EntitySchema]:
    entities = []
    for item in body:
        entity = Entity(
            id=uuid.uuid4(),
            project_id=project_id,
            type=item.type.value,
            name=item.name,
            region=item.region,
            buffer_capacity=item.buffer_capacity,
            failure_threshold=item.failure_threshold,
            criticality_params=item.criticality_params,
            metadata_=item.metadata,
        )
        db.add(entity)
        entities.append(entity)

    await db.flush()
    for entity in entities:
        await db.refresh(entity)
        await sync_entity_to_graph(
            entity_id=str(entity.id),
            entity_type=entity.type,
            name=entity.name,
            region=entity.region,
            buffer_capacity=entity.buffer_capacity,
            failure_threshold=entity.failure_threshold,
            metadata=entity.metadata_,
        )

    return [EntitySchema.model_validate(e) for e in entities]


@router.get("/{entity_id}", response_model=EntitySchema)
async def get_entity(
    project_id: uuid.UUID,
    entity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EntitySchema:
    result = await db.execute(
        select(Entity).where(Entity.id == entity_id, Entity.project_id == project_id)
    )
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found"
        )
    return EntitySchema.model_validate(entity)


@router.put("/{entity_id}", response_model=EntitySchema)
async def update_entity(
    project_id: uuid.UUID,
    entity_id: uuid.UUID,
    body: EntityCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> EntitySchema:
    result = await db.execute(
        select(Entity).where(Entity.id == entity_id, Entity.project_id == project_id)
    )
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found"
        )

    entity.type = body.type.value
    entity.name = body.name
    entity.region = body.region
    entity.buffer_capacity = body.buffer_capacity
    entity.failure_threshold = body.failure_threshold
    entity.criticality_params = body.criticality_params
    entity.metadata_ = body.metadata
    await db.flush()
    await db.refresh(entity)

    await sync_entity_to_graph(
        entity_id=str(entity.id),
        entity_type=entity.type,
        name=entity.name,
        region=entity.region,
        buffer_capacity=entity.buffer_capacity,
        failure_threshold=entity.failure_threshold,
        metadata=entity.metadata_,
    )

    return EntitySchema.model_validate(entity)


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entity(
    project_id: uuid.UUID,
    entity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(
        select(Entity).where(Entity.id == entity_id, Entity.project_id == project_id)
    )
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found"
        )
    await db.delete(entity)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
