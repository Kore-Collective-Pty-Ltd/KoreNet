<<<<<<< origin/main
"""Signals ingest and query router."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from essl_common.auth import get_current_user
from essl_common.bus import get_event_bus
from essl_common.config import get_settings
from essl_common.database import get_db
from essl_common.models import Signal, SignalCreate, SignalSchema
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.post("/", response_model=SignalSchema, status_code=status.HTTP_201_CREATED)
async def ingest_signal(
    project_id: uuid.UUID,
    body: SignalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> SignalSchema:
    signal = Signal(
        id=uuid.uuid4(),
        project_id=project_id,
        entity_id=body.entity_id,
        signal_type=body.signal_type.value,
        timestamp=body.timestamp,
        value=body.value,
        unit=body.unit,
        source=body.source,
        confidence=body.confidence,
        metadata_=body.metadata,
    )
    db.add(signal)
    await db.flush()
    await db.refresh(signal)

    try:
        settings = get_settings()
        bus = get_event_bus()
        bus.publish(
            topic=settings.kafka_topic_signals,
            key=str(signal.id),
            data={
                "signal_id": str(signal.id),
                "project_id": str(project_id),
                "entity_id": str(body.entity_id) if body.entity_id else None,
                "signal_type": body.signal_type.value,
                "timestamp": body.timestamp.isoformat(),
                "value": body.value,
            },
        )
    except Exception:
        pass

    return SignalSchema.model_validate(signal)


@router.post(
    "/bulk", response_model=list[SignalSchema], status_code=status.HTTP_201_CREATED
)
async def bulk_ingest_signals(
    project_id: uuid.UUID,
    body: list[SignalCreate],
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[SignalSchema]:
    signals = []
    for item in body:
        signal = Signal(
            id=uuid.uuid4(),
            project_id=project_id,
            entity_id=item.entity_id,
            signal_type=item.signal_type.value,
            timestamp=item.timestamp,
            value=item.value,
            unit=item.unit,
            source=item.source,
            confidence=item.confidence,
            metadata_=item.metadata,
        )
        db.add(signal)
        signals.append(signal)

    await db.flush()
    for s in signals:
        await db.refresh(s)

    return [SignalSchema.model_validate(s) for s in signals]


@router.get("/", response_model=list[SignalSchema])
async def query_signals(
    project_id: uuid.UUID,
    entity_id: uuid.UUID | None = None,
    signal_type: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(default=100, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[SignalSchema]:
    query = select(Signal).where(Signal.project_id == project_id)
    if entity_id:
        query = query.where(Signal.entity_id == entity_id)
    if signal_type:
        query = query.where(Signal.signal_type == signal_type)
    if start_time:
        query = query.where(Signal.timestamp >= start_time)
    if end_time:
        query = query.where(Signal.timestamp <= end_time)
    query = query.order_by(Signal.timestamp.desc()).limit(limit)

    result = await db.execute(query)
    signals = result.scalars().all()
    return [SignalSchema.model_validate(s) for s in signals]
=======
"""Signals ingest and query router."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from essl_common.auth import get_current_user
from essl_common.bus import get_event_bus
from essl_common.config import get_settings
from essl_common.database import get_db
from essl_common.models import Signal, SignalCreate, SignalSchema
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.post("/", response_model=SignalSchema, status_code=status.HTTP_201_CREATED)
async def ingest_signal(
    project_id: uuid.UUID,
    body: SignalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> SignalSchema:
    signal = Signal(
        id=uuid.uuid4(),
        project_id=project_id,
        entity_id=body.entity_id,
        signal_type=body.signal_type.value,
        timestamp=body.timestamp,
        value=body.value,
        unit=body.unit,
        source=body.source,
        confidence=body.confidence,
        metadata_=body.metadata,
    )
    db.add(signal)
    await db.flush()
    await db.refresh(signal)

    try:
        settings = get_settings()
        bus = get_event_bus()
        bus.publish(
            topic=settings.kafka_topic_signals,
            key=str(signal.id),
            data={
                "signal_id": str(signal.id),
                "project_id": str(project_id),
                "entity_id": str(body.entity_id) if body.entity_id else None,
                "signal_type": body.signal_type.value,
                "timestamp": body.timestamp.isoformat(),
                "value": body.value,
            },
        )
    except Exception:
        pass

    return SignalSchema.model_validate(signal)


@router.post(
    "/bulk", response_model=list[SignalSchema], status_code=status.HTTP_201_CREATED
)
async def bulk_ingest_signals(
    project_id: uuid.UUID,
    body: list[SignalCreate],
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[SignalSchema]:
    signals = []
    for item in body:
        signal = Signal(
            id=uuid.uuid4(),
            project_id=project_id,
            entity_id=item.entity_id,
            signal_type=item.signal_type.value,
            timestamp=item.timestamp,
            value=item.value,
            unit=item.unit,
            source=item.source,
            confidence=item.confidence,
            metadata_=item.metadata,
        )
        db.add(signal)
        signals.append(signal)

    await db.flush()
    for s in signals:
        await db.refresh(s)

    return [SignalSchema.model_validate(s) for s in signals]


@router.get("/", response_model=list[SignalSchema])
async def query_signals(
    project_id: uuid.UUID,
    entity_id: uuid.UUID | None = None,
    signal_type: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(default=100, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[SignalSchema]:
    query = select(Signal).where(Signal.project_id == project_id)
    if entity_id:
        query = query.where(Signal.entity_id == entity_id)
    if signal_type:
        query = query.where(Signal.signal_type == signal_type)
    if start_time:
        query = query.where(Signal.timestamp >= start_time)
    if end_time:
        query = query.where(Signal.timestamp <= end_time)
    query = query.order_by(Signal.timestamp.desc()).limit(limit)

    result = await db.execute(query)
    signals = result.scalars().all()
    return [SignalSchema.model_validate(s) for s in signals]
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
