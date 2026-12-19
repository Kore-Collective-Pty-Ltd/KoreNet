<<<<<<< origin/main
"""Shared Pydantic models and SQLAlchemy ORM models for ESSL."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class EntityType(str, Enum):
    BANK = "bank"
    SUPPLIER = "supplier"
    RESERVOIR = "reservoir"
    GRID = "grid"
    CORPORATION = "corporation"
    GOVERNMENT = "government"
    INSURER = "insurer"
    UTILITY = "utility"
    FARM = "farm"
    EXCHANGE = "exchange"
    DATACENTER = "datacenter"
    HOSPITAL = "hospital"
    PORT = "port"
    PIPELINE = "pipeline"
    CUSTOM = "custom"


class DependencyType(str, Enum):
    CREDIT_EXPOSURE = "credit_exposure"
    SUPPLY_RELIANCE = "supply_reliance"
    WATER_DEPENDENCY = "water_dependency"
    ENERGY_DEPENDENCY = "energy_dependency"
    DATA_DEPENDENCY = "data_dependency"
    FINANCIAL_FLOW = "financial_flow"
    LOGISTICS = "logistics"
    REGULATORY = "regulatory"
    CUSTOM = "custom"


class SignalType(str, Enum):
    MARKET = "market"
    CLIMATE = "climate"
    OPERATIONAL = "operational"
    GEOPOLITICAL = "geopolitical"
    CYBER = "cyber"
    REGULATORY = "regulatory"
    CUSTOM = "custom"


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    users: Mapped[list["User"]] = relationship(back_populates="tenant")
    projects: Mapped[list["Project"]] = relationship(back_populates="tenant")


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    username: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    roles: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=lambda: {"roles": ["user"]}
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    tenant: Mapped["Tenant"] = relationship(back_populates="users")


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    tenant: Mapped["Tenant"] = relationship(back_populates="projects")
    entities: Mapped[list["Entity"]] = relationship(back_populates="project")
    scenarios: Mapped[list["Scenario"]] = relationship(back_populates="project")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="project")


class Entity(Base):
    __tablename__ = "entities"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    buffer_capacity: Mapped[float] = mapped_column(Float, default=0.5)
    failure_threshold: Mapped[float] = mapped_column(Float, default=1.0)
    criticality_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    project: Mapped["Project"] = relationship(back_populates="entities")


class Dependency(Base):
    __tablename__ = "dependencies"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=False
    )
    target_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(String(50), nullable=False)
    strength: Mapped[float] = mapped_column(Float, default=0.5)
    lag_time: Mapped[int] = mapped_column(Integer, default=1)
    substitutability: Mapped[float] = mapped_column(Float, default=0.5)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Signal(Base):
    __tablename__ = "signals"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=True
    )
    signal_type: Mapped[str] = mapped_column(String(50), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    project: Mapped["Project"] = relationship(back_populates="scenarios")
    runs: Mapped[list["Run"]] = relationship(back_populates="scenario")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scenarios.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default=RunStatus.PENDING.value)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    outputs_location: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    errors: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    scenario: Mapped["Scenario"] = relationship(back_populates="runs")


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    project: Mapped["Project"] = relationship(back_populates="alerts")


class EntitySchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    type: EntityType
    name: str
    region: str | None = None
    buffer_capacity: float = 0.5
    failure_threshold: float = 1.0
    criticality_params: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class EntityCreate(BaseModel):
    type: EntityType
    name: str
    region: str | None = None
    buffer_capacity: float = 0.5
    failure_threshold: float = 1.0
    criticality_params: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DependencySchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    source_entity_id: uuid.UUID
    target_entity_id: uuid.UUID
    dependency_type: DependencyType
    strength: float = 0.5
    lag_time: int = 1
    substitutability: float = 0.5
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class DependencyCreate(BaseModel):
    source_entity_id: uuid.UUID
    target_entity_id: uuid.UUID
    dependency_type: DependencyType
    strength: float = 0.5
    lag_time: int = 1
    substitutability: float = 0.5
    metadata: dict[str, Any] = Field(default_factory=dict)


class SignalSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    entity_id: uuid.UUID | None = None
    signal_type: SignalType
    timestamp: datetime
    value: float
    unit: str | None = None
    source: str | None = None
    confidence: float = 1.0
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class SignalCreate(BaseModel):
    entity_id: uuid.UUID | None = None
    signal_type: SignalType
    timestamp: datetime
    value: float
    unit: str | None = None
    source: str | None = None
    confidence: float = 1.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScenarioSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    name: str
    description: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    created_by: uuid.UUID | None = None

    model_config = {"from_attributes": True}


class ScenarioCreate(BaseModel):
    name: str
    description: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class RunSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    scenario_id: uuid.UUID
    status: RunStatus = RunStatus.PENDING
    started_at: datetime | None = None
    ended_at: datetime | None = None
    outputs_location: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    errors: str | None = None

    model_config = {"from_attributes": True}


class AlertSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    severity: Severity
    title: str
    body: str | None = None
    resolved_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class AlertCreate(BaseModel):
    severity: Severity
    title: str
    body: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProjectSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    tenant_id: uuid.UUID
    name: str
    description: str | None = None
    created_by: uuid.UUID | None = None

    model_config = {"from_attributes": True}


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    version: str = "1.0.0"
    dependencies: dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    detail: str
    code: str = "INTERNAL_ERROR"
    request_id: str | None = None


IMPACT_WEIGHTS: dict[str, float] = {
    EntityType.BANK.value: 1.5,
    EntityType.GRID.value: 1.4,
    EntityType.RESERVOIR.value: 1.3,
    EntityType.UTILITY.value: 1.2,
    EntityType.GOVERNMENT.value: 1.3,
    EntityType.EXCHANGE.value: 1.4,
    EntityType.PIPELINE.value: 1.2,
    EntityType.DATACENTER.value: 1.1,
    EntityType.HOSPITAL.value: 1.3,
    EntityType.PORT.value: 1.1,
    EntityType.SUPPLIER.value: 1.0,
    EntityType.CORPORATION.value: 1.0,
    EntityType.INSURER.value: 1.1,
    EntityType.FARM.value: 0.9,
    EntityType.CUSTOM.value: 1.0,
}
=======
"""Shared Pydantic models and SQLAlchemy ORM models for ESSL."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
# Generic Uuid: UNIQUEIDENTIFIER on Azure SQL (the PG-dialect UUID type renders an
# invalid "UUID" column type on SQL Server).
from sqlalchemy import Uuid as UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class EntityType(str, Enum):
    BANK = "bank"
    SUPPLIER = "supplier"
    RESERVOIR = "reservoir"
    GRID = "grid"
    CORPORATION = "corporation"
    GOVERNMENT = "government"
    INSURER = "insurer"
    UTILITY = "utility"
    FARM = "farm"
    EXCHANGE = "exchange"
    DATACENTER = "datacenter"
    HOSPITAL = "hospital"
    PORT = "port"
    PIPELINE = "pipeline"
    CUSTOM = "custom"


class DependencyType(str, Enum):
    CREDIT_EXPOSURE = "credit_exposure"
    SUPPLY_RELIANCE = "supply_reliance"
    WATER_DEPENDENCY = "water_dependency"
    ENERGY_DEPENDENCY = "energy_dependency"
    DATA_DEPENDENCY = "data_dependency"
    FINANCIAL_FLOW = "financial_flow"
    LOGISTICS = "logistics"
    REGULATORY = "regulatory"
    CUSTOM = "custom"


class SignalType(str, Enum):
    MARKET = "market"
    CLIMATE = "climate"
    OPERATIONAL = "operational"
    GEOPOLITICAL = "geopolitical"
    CYBER = "cyber"
    REGULATORY = "regulatory"
    CUSTOM = "custom"


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    users: Mapped[list["User"]] = relationship(back_populates="tenant")
    projects: Mapped[list["Project"]] = relationship(back_populates="tenant")


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    username: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    roles: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=lambda: {"roles": ["user"]}
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    tenant: Mapped["Tenant"] = relationship(back_populates="users")


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    tenant: Mapped["Tenant"] = relationship(back_populates="projects")
    entities: Mapped[list["Entity"]] = relationship(back_populates="project")
    scenarios: Mapped[list["Scenario"]] = relationship(back_populates="project")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="project")


class Entity(Base):
    __tablename__ = "entities"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    buffer_capacity: Mapped[float] = mapped_column(Float, default=0.5)
    failure_threshold: Mapped[float] = mapped_column(Float, default=1.0)
    criticality_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    project: Mapped["Project"] = relationship(back_populates="entities")


class Dependency(Base):
    __tablename__ = "dependencies"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=False
    )
    target_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(String(50), nullable=False)
    strength: Mapped[float] = mapped_column(Float, default=0.5)
    lag_time: Mapped[int] = mapped_column(Integer, default=1)
    substitutability: Mapped[float] = mapped_column(Float, default=0.5)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Signal(Base):
    __tablename__ = "signals"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=True
    )
    signal_type: Mapped[str] = mapped_column(String(50), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    project: Mapped["Project"] = relationship(back_populates="scenarios")
    runs: Mapped[list["Run"]] = relationship(back_populates="scenario")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scenarios.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default=RunStatus.PENDING.value)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    outputs_location: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    errors: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    scenario: Mapped["Scenario"] = relationship(back_populates="runs")


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=new_uuid
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False
    )
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    project: Mapped["Project"] = relationship(back_populates="alerts")


class EntitySchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    type: EntityType
    name: str
    region: str | None = None
    buffer_capacity: float = 0.5
    failure_threshold: float = 1.0
    criticality_params: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class EntityCreate(BaseModel):
    type: EntityType
    name: str
    region: str | None = None
    buffer_capacity: float = 0.5
    failure_threshold: float = 1.0
    criticality_params: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DependencySchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    source_entity_id: uuid.UUID
    target_entity_id: uuid.UUID
    dependency_type: DependencyType
    strength: float = 0.5
    lag_time: int = 1
    substitutability: float = 0.5
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class DependencyCreate(BaseModel):
    source_entity_id: uuid.UUID
    target_entity_id: uuid.UUID
    dependency_type: DependencyType
    strength: float = 0.5
    lag_time: int = 1
    substitutability: float = 0.5
    metadata: dict[str, Any] = Field(default_factory=dict)


class SignalSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    entity_id: uuid.UUID | None = None
    signal_type: SignalType
    timestamp: datetime
    value: float
    unit: str | None = None
    source: str | None = None
    confidence: float = 1.0
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class SignalCreate(BaseModel):
    entity_id: uuid.UUID | None = None
    signal_type: SignalType
    timestamp: datetime
    value: float
    unit: str | None = None
    source: str | None = None
    confidence: float = 1.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScenarioSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    name: str
    description: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    created_by: uuid.UUID | None = None

    model_config = {"from_attributes": True}


class ScenarioCreate(BaseModel):
    name: str
    description: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class RunSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    scenario_id: uuid.UUID
    status: RunStatus = RunStatus.PENDING
    started_at: datetime | None = None
    ended_at: datetime | None = None
    outputs_location: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    errors: str | None = None

    model_config = {"from_attributes": True}


class AlertSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    severity: Severity
    title: str
    body: str | None = None
    resolved_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")

    model_config = {"from_attributes": True, "populate_by_name": True}


class AlertCreate(BaseModel):
    severity: Severity
    title: str
    body: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProjectSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    tenant_id: uuid.UUID
    name: str
    description: str | None = None
    created_by: uuid.UUID | None = None

    model_config = {"from_attributes": True}


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    version: str = "1.0.0"
    dependencies: dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    detail: str
    code: str = "INTERNAL_ERROR"
    request_id: str | None = None


IMPACT_WEIGHTS: dict[str, float] = {
    EntityType.BANK.value: 1.5,
    EntityType.GRID.value: 1.4,
    EntityType.RESERVOIR.value: 1.3,
    EntityType.UTILITY.value: 1.2,
    EntityType.GOVERNMENT.value: 1.3,
    EntityType.EXCHANGE.value: 1.4,
    EntityType.PIPELINE.value: 1.2,
    EntityType.DATACENTER.value: 1.1,
    EntityType.HOSPITAL.value: 1.3,
    EntityType.PORT.value: 1.1,
    EntityType.SUPPLIER.value: 1.0,
    EntityType.CORPORATION.value: 1.0,
    EntityType.INSURER.value: 1.1,
    EntityType.FARM.value: 0.9,
    EntityType.CUSTOM.value: 1.0,
}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
