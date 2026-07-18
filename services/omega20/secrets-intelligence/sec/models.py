"""Pydantic v2 domain models for Secret & Certificate Lifecycle Intelligence.

Day counts are integers; fractional ratios use ``Decimal`` for exact arithmetic
(never IEEE-754 float for authoritative scores).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ItemKind(str, Enum):
    SECRET = "SECRET"
    CERTIFICATE = "CERTIFICATE"
    KEY = "KEY"


class LifecycleState(str, Enum):
    OK = "OK"
    EXPIRING = "EXPIRING"
    EXPIRED = "EXPIRED"
    ROTATION_STALE = "ROTATION_STALE"
    EXPOSED = "EXPOSED"


class Severity(str, Enum):
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
class SecretItem(BaseModel):
    """A single secret, certificate, or key with lifecycle metadata.

    Only non-sensitive metadata is accepted — never the secret material itself.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=256)
    kind: ItemKind
    source: str = Field(
        min_length=1, max_length=256, description="Key Vault / store name"
    )
    created_at: datetime
    expires_at: Optional[datetime] = Field(
        default=None, description="notAfter for certs, expiry for secrets/keys"
    )
    last_rotated_at: Optional[datetime] = None
    rotation_sla_days: Optional[int] = Field(default=None, ge=1, le=3650)
    exposure_hits: int = Field(
        default=0, ge=0, description="Times the value was seen in code/config/logs"
    )
    owner: Optional[str] = Field(default=None, max_length=256)

    @field_validator("name", "source")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class SecretsSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_at: datetime
    items: List[SecretItem] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot: SecretsSnapshot


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class ItemAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    kind: ItemKind
    source: str
    state: LifecycleState
    severity: Severity
    days_to_expiry: Optional[int] = None
    days_since_rotation: Optional[int] = None
    rotation_sla_days: int
    rotation_stale_ratio: Optional[Decimal] = None
    exposure_hits: int
    reasons: List[str] = Field(default_factory=list)


class RunbookProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runbook_id: str
    title: str
    rationale: str
    parameters: Dict[str, str] = Field(default_factory=dict)
    confirmation_phrase: str


class SecretsReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str
    correlation_id: str
    generated_at: datetime
    item_count: int
    healthy_count: int
    expiring_count: int
    expired_count: int
    rotation_stale_count: int
    exposed_count: int
    worst_severity: Severity
    assessments: List[ItemAssessment] = Field(default_factory=list)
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
