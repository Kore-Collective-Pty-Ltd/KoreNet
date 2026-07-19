"""Domain models for Config Drift Intelligence.

Compares the DESIRED configuration of a resource (from Git/Helm/Kustomize/
Terraform) against its ACTUAL live state, key by key, and classifies the drift.
Every authoritative report is LICK-signed downstream.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Resource(_Base):
    """A managed resource with its desired and actual flattened key/value config."""

    kind: str = "Resource"
    name: str
    namespace: str = "default"
    managed_by: str = Field(default="unknown", alias="managedBy")
    desired: Dict[str, str] = Field(default_factory=dict)
    actual: Dict[str, str] = Field(default_factory=dict)
    # Keys that must never drift (a change/removal is a hard violation).
    immutable_keys: List[str] = Field(default_factory=list, alias="immutableKeys")


class DriftSnapshot(_Base):
    resources: List[Resource] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class DriftStatus(str, Enum):
    IN_SYNC = "IN_SYNC"
    DRIFTED = "DRIFTED"
    CRITICAL = "CRITICAL"


class ResourceDrift(_Base):
    kind: str
    name: str
    namespace: str
    managed_by: str = Field(alias="managedBy")
    status: DriftStatus
    drift_count: int = Field(alias="driftCount")
    changed_keys: List[str] = Field(default_factory=list, alias="changedKeys")
    missing_keys: List[str] = Field(default_factory=list, alias="missingKeys")
    extra_keys: List[str] = Field(default_factory=list, alias="extraKeys")
    immutable_violations: List[str] = Field(
        default_factory=list, alias="immutableViolations"
    )
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ConfigDriftReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    resource_count: int = Field(alias="resourceCount")
    all_in_sync: bool = Field(alias="allInSync")
    critical_count: int = Field(alias="criticalCount")
    drifted_count: int = Field(alias="driftedCount")
    resources: List[ResourceDrift] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
