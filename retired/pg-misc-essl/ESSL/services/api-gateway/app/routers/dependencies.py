<<<<<<< origin/main
"""Dependencies CRUD router with bulk import."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Dependency, DependencyCreate, DependencySchema
from essl_common.neo4j_client import sync_dependency_to_graph
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[DependencySchema])
async def list_dependencies(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[DependencySchema]:
    result = await db.execute(
        select(Dependency).where(Dependency.project_id == project_id)
    )
    deps = result.scalars().all()
    return [DependencySchema.model_validate(d) for d in deps]


@router.post("/", response_model=DependencySchema, status_code=status.HTTP_201_CREATED)
async def create_dependency(
    project_id: uuid.UUID,
    body: DependencyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> DependencySchema:
    dep = Dependency(
        id=uuid.uuid4(),
        project_id=project_id,
        source_entity_id=body.source_entity_id,
        target_entity_id=body.target_entity_id,
        dependency_type=body.dependency_type.value,
        strength=body.strength,
        lag_time=body.lag_time,
        substitutability=body.substitutability,
        metadata_=body.metadata,
    )
    db.add(dep)
    await db.flush()
    await db.refresh(dep)

    await sync_dependency_to_graph(
        source_id=str(dep.source_entity_id),
        target_id=str(dep.target_entity_id),
        dependency_type=dep.dependency_type,
        strength=dep.strength,
        lag_time=dep.lag_time,
        substitutability=dep.substitutability,
        metadata=dep.metadata_,
    )

    return DependencySchema.model_validate(dep)


@router.post(
    "/bulk", response_model=list[DependencySchema], status_code=status.HTTP_201_CREATED
)
async def bulk_import_dependencies(
    project_id: uuid.UUID,
    body: list[DependencyCreate],
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[DependencySchema]:
    deps = []
    for item in body:
        dep = Dependency(
            id=uuid.uuid4(),
            project_id=project_id,
            source_entity_id=item.source_entity_id,
            target_entity_id=item.target_entity_id,
            dependency_type=item.dependency_type.value,
            strength=item.strength,
            lag_time=item.lag_time,
            substitutability=item.substitutability,
            metadata_=item.metadata,
        )
        db.add(dep)
        deps.append(dep)

    await db.flush()
    for dep in deps:
        await db.refresh(dep)
        await sync_dependency_to_graph(
            source_id=str(dep.source_entity_id),
            target_id=str(dep.target_entity_id),
            dependency_type=dep.dependency_type,
            strength=dep.strength,
            lag_time=dep.lag_time,
            substitutability=dep.substitutability,
            metadata=dep.metadata_,
        )

    return [DependencySchema.model_validate(d) for d in deps]


@router.get("/{dependency_id}", response_model=DependencySchema)
async def get_dependency(
    project_id: uuid.UUID,
    dependency_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> DependencySchema:
    result = await db.execute(
        select(Dependency).where(
            Dependency.id == dependency_id, Dependency.project_id == project_id
        )
    )
    dep = result.scalar_one_or_none()
    if dep is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dependency not found"
        )
    return DependencySchema.model_validate(dep)


@router.delete("/{dependency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dependency(
    project_id: uuid.UUID,
    dependency_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(
        select(Dependency).where(
            Dependency.id == dependency_id, Dependency.project_id == project_id
        )
    )
    dep = result.scalar_one_or_none()
    if dep is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dependency not found"
        )
    await db.delete(dep)
=======
"""Dependencies CRUD router with bulk import."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Dependency, DependencyCreate, DependencySchema
from essl_common.neo4j_client import sync_dependency_to_graph
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[DependencySchema])
async def list_dependencies(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[DependencySchema]:
    result = await db.execute(
        select(Dependency).where(Dependency.project_id == project_id)
    )
    deps = result.scalars().all()
    return [DependencySchema.model_validate(d) for d in deps]


@router.post("/", response_model=DependencySchema, status_code=status.HTTP_201_CREATED)
async def create_dependency(
    project_id: uuid.UUID,
    body: DependencyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> DependencySchema:
    dep = Dependency(
        id=uuid.uuid4(),
        project_id=project_id,
        source_entity_id=body.source_entity_id,
        target_entity_id=body.target_entity_id,
        dependency_type=body.dependency_type.value,
        strength=body.strength,
        lag_time=body.lag_time,
        substitutability=body.substitutability,
        metadata_=body.metadata,
    )
    db.add(dep)
    await db.flush()
    await db.refresh(dep)

    await sync_dependency_to_graph(
        source_id=str(dep.source_entity_id),
        target_id=str(dep.target_entity_id),
        dependency_type=dep.dependency_type,
        strength=dep.strength,
        lag_time=dep.lag_time,
        substitutability=dep.substitutability,
        metadata=dep.metadata_,
    )

    return DependencySchema.model_validate(dep)


@router.post(
    "/bulk", response_model=list[DependencySchema], status_code=status.HTTP_201_CREATED
)
async def bulk_import_dependencies(
    project_id: uuid.UUID,
    body: list[DependencyCreate],
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[DependencySchema]:
    deps = []
    for item in body:
        dep = Dependency(
            id=uuid.uuid4(),
            project_id=project_id,
            source_entity_id=item.source_entity_id,
            target_entity_id=item.target_entity_id,
            dependency_type=item.dependency_type.value,
            strength=item.strength,
            lag_time=item.lag_time,
            substitutability=item.substitutability,
            metadata_=item.metadata,
        )
        db.add(dep)
        deps.append(dep)

    await db.flush()
    for dep in deps:
        await db.refresh(dep)
        await sync_dependency_to_graph(
            source_id=str(dep.source_entity_id),
            target_id=str(dep.target_entity_id),
            dependency_type=dep.dependency_type,
            strength=dep.strength,
            lag_time=dep.lag_time,
            substitutability=dep.substitutability,
            metadata=dep.metadata_,
        )

    return [DependencySchema.model_validate(d) for d in deps]


@router.get("/{dependency_id}", response_model=DependencySchema)
async def get_dependency(
    project_id: uuid.UUID,
    dependency_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> DependencySchema:
    result = await db.execute(
        select(Dependency).where(
            Dependency.id == dependency_id, Dependency.project_id == project_id
        )
    )
    dep = result.scalar_one_or_none()
    if dep is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dependency not found"
        )
    return DependencySchema.model_validate(dep)


@router.delete("/{dependency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dependency(
    project_id: uuid.UUID,
    dependency_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(
        select(Dependency).where(
            Dependency.id == dependency_id, Dependency.project_id == project_id
        )
    )
    dep = result.scalar_one_or_none()
    if dep is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dependency not found"
        )
    await db.delete(dep)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
