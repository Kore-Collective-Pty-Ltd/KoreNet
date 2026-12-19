<<<<<<< origin/main
"""Alerts list and management router."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Alert, AlertCreate, AlertSchema
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[AlertSchema])
async def list_alerts(
    project_id: uuid.UUID,
    severity: str | None = None,
    resolved: bool | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[AlertSchema]:
    query = select(Alert).where(Alert.project_id == project_id)
    if severity:
        query = query.where(Alert.severity == severity)
    if resolved is not None:
        if resolved:
            query = query.where(Alert.resolved_at.isnot(None))
        else:
            query = query.where(Alert.resolved_at.is_(None))
    query = query.order_by(Alert.created_at.desc())
    result = await db.execute(query)
    alerts = result.scalars().all()
    return [AlertSchema.model_validate(a) for a in alerts]


@router.post("/", response_model=AlertSchema, status_code=status.HTTP_201_CREATED)
async def create_alert(
    project_id: uuid.UUID,
    body: AlertCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> AlertSchema:
    alert = Alert(
        id=uuid.uuid4(),
        project_id=project_id,
        severity=body.severity.value,
        title=body.title,
        body=body.body,
        metadata_=body.metadata,
    )
    db.add(alert)
    await db.flush()
    await db.refresh(alert)
    return AlertSchema.model_validate(alert)


@router.put("/{alert_id}/resolve", response_model=AlertSchema)
async def resolve_alert(
    project_id: uuid.UUID,
    alert_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> AlertSchema:
    result = await db.execute(
        select(Alert).where(Alert.id == alert_id, Alert.project_id == project_id)
    )
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found"
        )
    alert.resolved_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(alert)
    return AlertSchema.model_validate(alert)
=======
"""Alerts list and management router."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from essl_common.auth import get_current_user
from essl_common.database import get_db
from essl_common.models import Alert, AlertCreate, AlertSchema
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/", response_model=list[AlertSchema])
async def list_alerts(
    project_id: uuid.UUID,
    severity: str | None = None,
    resolved: bool | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[AlertSchema]:
    query = select(Alert).where(Alert.project_id == project_id)
    if severity:
        query = query.where(Alert.severity == severity)
    if resolved is not None:
        if resolved:
            query = query.where(Alert.resolved_at.isnot(None))
        else:
            query = query.where(Alert.resolved_at.is_(None))
    query = query.order_by(Alert.created_at.desc())
    result = await db.execute(query)
    alerts = result.scalars().all()
    return [AlertSchema.model_validate(a) for a in alerts]


@router.post("/", response_model=AlertSchema, status_code=status.HTTP_201_CREATED)
async def create_alert(
    project_id: uuid.UUID,
    body: AlertCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> AlertSchema:
    alert = Alert(
        id=uuid.uuid4(),
        project_id=project_id,
        severity=body.severity.value,
        title=body.title,
        body=body.body,
        metadata_=body.metadata,
    )
    db.add(alert)
    await db.flush()
    await db.refresh(alert)
    return AlertSchema.model_validate(alert)


@router.put("/{alert_id}/resolve", response_model=AlertSchema)
async def resolve_alert(
    project_id: uuid.UUID,
    alert_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> AlertSchema:
    result = await db.execute(
        select(Alert).where(Alert.id == alert_id, Alert.project_id == project_id)
    )
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found"
        )
    alert.resolved_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(alert)
    return AlertSchema.model_validate(alert)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
