"""Domain models for Access & Entitlement Intelligence.

Ratios use Decimal for exact arithmetic. Every authoritative report is
LICK-signed downstream.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class IdentityType(str, Enum):
    USER = "user"
    SERVICE = "service"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Identity(_Base):
    name: str
    type: IdentityType = IdentityType.USER
    roles: List[str] = Field(default_factory=list)
    baseline_roles: List[str] = Field(default_factory=list, alias="baselineRoles")
    granted_permissions: List[str] = Field(
        default_factory=list, alias="grantedPermissions"
    )
    used_permissions: List[str] = Field(default_factory=list, alias="usedPermissions")
    last_active_days_ago: int = Field(default=0, alias="lastActiveDaysAgo")
    mfa_enabled: bool = Field(default=False, alias="mfaEnabled")
    privileged: bool = False


class AccessSnapshot(_Base):
    identities: List[Identity] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class IdentityStatus(str, Enum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


class IdentityRisk(_Base):
    name: str
    type: IdentityType
    status: IdentityStatus
    risk_score: Decimal = Field(alias="riskScore")
    unused_permissions: List[str] = Field(
        default_factory=list, alias="unusedPermissions"
    )
    unused_ratio: Decimal = Field(alias="unusedRatio")
    over_privileged: bool = Field(alias="overPrivileged")
    dormant: bool
    days_inactive: int = Field(alias="daysInactive")
    mfa_gap: bool = Field(alias="mfaGap")
    extra_roles: List[str] = Field(default_factory=list, alias="extraRoles")
    missing_roles: List[str] = Field(default_factory=list, alias="missingRoles")
    privileged: bool
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class AccessReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    identity_count: int = Field(alias="identityCount")
    all_identities_healthy: bool = Field(alias="allIdentitiesHealthy")
    failing_count: int = Field(alias="failingCount")
    identities: List[IdentityRisk] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
