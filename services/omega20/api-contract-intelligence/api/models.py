"""Domain models for API Contract Intelligence.

Compares a current API surface against a previously published baseline to
detect breaking changes, track deprecations, and quantify consumer impact.
Every authoritative report is LICK-signed downstream.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Endpoint(_Base):
    """One operation in an API surface (current or baseline)."""

    operation_id: str = Field(alias="operationId")
    method: str = "GET"
    path: str = "/"
    deprecated: bool = False
    sunset_date: Optional[date] = Field(default=None, alias="sunsetDate")
    required_params: List[str] = Field(default_factory=list, alias="requiredParams")
    response_fields: List[str] = Field(default_factory=list, alias="responseFields")
    auth_required: bool = Field(default=False, alias="authRequired")


class Consumer(_Base):
    """A downstream consumer and the operationIds it depends on."""

    name: str
    uses_operations: List[str] = Field(default_factory=list, alias="usesOperations")


class ContractSnapshot(_Base):
    endpoints: List[Endpoint] = Field(default_factory=list)
    baseline: List[Endpoint] = Field(default_factory=list)
    consumers: List[Consumer] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ChangeType(str, Enum):
    NONE = "NONE"
    ADDITIVE = "ADDITIVE"
    DEPRECATION = "DEPRECATION"
    BREAKING = "BREAKING"


class ChangeStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class OperationChange(_Base):
    operation_id: str = Field(alias="operationId")
    method: str
    path: str
    change_type: ChangeType = Field(alias="changeType")
    status: ChangeStatus
    breaking_reasons: List[str] = Field(default_factory=list, alias="breakingReasons")
    impacted_consumers: List[str] = Field(
        default_factory=list, alias="impactedConsumers"
    )
    rationale: str


class Deprecation(_Base):
    operation_id: str = Field(alias="operationId")
    sunset_date: Optional[date] = Field(default=None, alias="sunsetDate")
    overdue: bool
    impacted_consumers: List[str] = Field(
        default_factory=list, alias="impactedConsumers"
    )


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ContractReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    operation_count: int = Field(alias="operationCount")
    all_compatible: bool = Field(alias="allCompatible")
    breaking_count: int = Field(alias="breakingCount")
    changes: List[OperationChange] = Field(default_factory=list)
    deprecations: List[Deprecation] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
