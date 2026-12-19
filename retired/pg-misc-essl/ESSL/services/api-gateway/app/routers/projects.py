<<<<<<< origin/main
"""Projects CRUD router."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Project, ProjectCreate, ProjectSchema
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[ProjectSchema])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[ProjectSchema]:
    tenant_id = current_user.get("tenant_id", "default")
    result = await db.execute(
        select(Project)
        .where(Project.tenant_id == uuid.UUID(tenant_id))
        .order_by(Project.created_at.desc())
    )
    projects = result.scalars().all()
    return [ProjectSchema.model_validate(p) for p in projects]


@router.post("/", response_model=ProjectSchema, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProjectSchema:
    tenant_id = current_user.get("tenant_id", "default")
    user_id = current_user.get("sub")
    project = Project(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_id),
        name=body.name,
        description=body.description,
        created_by=uuid.UUID(user_id) if user_id else None,
    )
    db.add(project)
    await db.flush()
    await db.refresh(project)
    return ProjectSchema.model_validate(project)


@router.get("/{project_id}", response_model=ProjectSchema)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProjectSchema:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    return ProjectSchema.model_validate(project)


@router.put("/{project_id}", response_model=ProjectSchema)
async def update_project(
    project_id: uuid.UUID,
    body: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProjectSchema:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    project.name = body.name
    project.description = body.description
    await db.flush()
    await db.refresh(project)
    return ProjectSchema.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    await db.delete(project)
=======
"""Projects CRUD router."""

from __future__ import annotations

import uuid
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Project, ProjectCreate, ProjectSchema
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[ProjectSchema])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[ProjectSchema]:
    tenant_id = current_user.get("tenant_id", "default")
    result = await db.execute(
        select(Project)
        .where(Project.tenant_id == uuid.UUID(tenant_id))
        .order_by(Project.created_at.desc())
    )
    projects = result.scalars().all()
    return [ProjectSchema.model_validate(p) for p in projects]


@router.post("/", response_model=ProjectSchema, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProjectSchema:
    tenant_id = current_user.get("tenant_id", "default")
    user_id = current_user.get("sub")
    project = Project(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_id),
        name=body.name,
        description=body.description,
        created_by=uuid.UUID(user_id) if user_id else None,
    )
    db.add(project)
    await db.flush()
    await db.refresh(project)
    return ProjectSchema.model_validate(project)


@router.get("/{project_id}", response_model=ProjectSchema)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProjectSchema:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    return ProjectSchema.model_validate(project)


@router.put("/{project_id}", response_model=ProjectSchema)
async def update_project(
    project_id: uuid.UUID,
    body: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProjectSchema:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    project.name = body.name
    project.description = body.description
    await db.flush()
    await db.refresh(project)
    return ProjectSchema.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    await db.delete(project)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
