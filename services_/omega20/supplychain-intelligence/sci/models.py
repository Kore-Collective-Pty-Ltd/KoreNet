"""Domain models for Dependency & Supply-Chain Intelligence.

Risk scores use Decimal for exact arithmetic. Every authoritative report is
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


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Vulnerability(_Base):
    id: str
    severity: Severity = Severity.UNKNOWN
    fixed_version: Optional[str] = Field(default=None, alias="fixedVersion")
    kev: bool = False  # CISA Known Exploited Vulnerability


class Component(_Base):
    name: str
    version: str = "0.0.0"
    license: str = "unknown"
    direct: bool = True
    attested: bool = False
    vulnerabilities: List[Vulnerability] = Field(default_factory=list)


class BaselineEntry(_Base):
    name: str
    version: str = "0.0.0"


class SupplyChainSnapshot(_Base):
    components: List[Component] = Field(default_factory=list)
    baseline: List[BaselineEntry] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ComponentStatus(str, Enum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


class LicenseStatus(str, Enum):
    ALLOWED = "ALLOWED"
    WARN = "WARN"
    DENIED = "DENIED"


class ComponentRisk(_Base):
    name: str
    version: str
    status: ComponentStatus
    risk_score: Decimal = Field(alias="riskScore")
    max_severity: Severity = Field(alias="maxSeverity")
    critical_count: int = Field(alias="criticalCount")
    high_count: int = Field(alias="highCount")
    medium_count: int = Field(alias="mediumCount")
    low_count: int = Field(alias="lowCount")
    kev: bool
    license_status: LicenseStatus = Field(alias="licenseStatus")
    attested: bool
    fixable: bool
    rationale: str


class SbomDiff(_Base):
    added: List[str] = Field(default_factory=list)
    removed: List[str] = Field(default_factory=list)
    version_changed: List[str] = Field(default_factory=list, alias="versionChanged")

    @property
    def has_change(self) -> bool:
        return bool(self.added or self.removed or self.version_changed)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class SupplyChainReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    component_count: int = Field(alias="componentCount")
    all_components_healthy: bool = Field(alias="allComponentsHealthy")
    failing_count: int = Field(alias="failingCount")
    components: List[ComponentRisk] = Field(default_factory=list)
    sbom_diff: SbomDiff = Field(alias="sbomDiff")
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
