"""Pydantic v2 domain models for Config Drift Intelligence.

Configs are compared as flattened dotted-key -> string-value maps for
deterministic diffing. Counts are integers; the drift fraction uses
``Decimal`` for exact arithmetic (never IEEE-754 float for authoritative scores).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResourceKind(str, Enum):
    DEPLOYMENT = "DEPLOYMENT"
    STATEFULSET = "STATEFULSET"
    DAEMONSET = "DAEMONSET"
    CONFIGMAP = "CONFIGMAP"
    SECRET = "SECRET"
    INGRESS = "INGRESS"
    SERVICE = "SERVICE"
    HPA = "HPA"
    CRONJOB = "CRONJOB"
    OTHER = "OTHER"


class DriftState(str, Enum):
    OK = "OK"
    RECONCILE_STALE = "RECONCILE_STALE"
    DRIFTED = "DRIFTED"
    UNMANAGED = "UNMANAGED"


class ChangeType(str, Enum):
    CHANGED = "CHANGED"  # present in both, values differ
    MISSING = "MISSING"  # in desired, absent from actual
    EXTRA = "EXTRA"  # in actual, absent from desired


class Severity(str, Enum):
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
class ConfigResource(BaseModel):
    """A k8s/IaC resource with its desired (source-of-truth) and actual fields.

    ``desired`` / ``actual`` are flattened dotted-key -> string-value maps
    (e.g. ``{"spec.replicas": "3", "spec.template.spec.containers.0.image": "..."}``).
    No secret material is accepted — values are treated as opaque config strings.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=256)
    kind: ResourceKind
    namespace: str = Field(default="default", max_length=256)
    managed_by: str = Field(
        default="manual", description="helm | kustomize | bicep | terraform | manual"
    )
    desired: Dict[str, str] = Field(default_factory=dict)
    actual: Dict[str, str] = Field(default_factory=dict)
    last_reconciled_days_ago: Optional[int] = Field(default=None, ge=0)
    reconcile_sla_days: Optional[int] = Field(default=None, ge=1, le=3650)

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class DriftSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_at: datetime
    resources: List[ConfigResource] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot: DriftSnapshot


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class FieldDrift(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    change_type: ChangeType
    desired: Optional[str] = None
    actual: Optional[str] = None
    sensitive: bool = False


class ResourceAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    kind: ResourceKind
    namespace: str
    managed_by: str
    state: DriftState
    severity: Severity
    drifted_field_count: int
    total_field_count: int
    drift_fraction: Decimal
    sensitive_drift: bool
    days_since_reconcile: Optional[int] = None
    reconcile_sla_days: int
    reconcile_stale_ratio: Optional[Decimal] = None
    drifts: List[FieldDrift] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)


class RunbookProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runbook_id: str
    title: str
    rationale: str
    parameters: Dict[str, str] = Field(default_factory=dict)
    confirmation_phrase: str


class DriftReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str
    correlation_id: str
    generated_at: datetime
    resource_count: int
    healthy_count: int
    reconcile_stale_count: int
    drifted_count: int
    unmanaged_count: int
    worst_severity: Severity
    assessments: List[ResourceAssessment] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = None


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadyResponse(BaseModel):
    status: str
    service: str
    version: str
    lick_signing: bool
    persistence: bool
    event_bus: bool
    auth_enforced: bool
