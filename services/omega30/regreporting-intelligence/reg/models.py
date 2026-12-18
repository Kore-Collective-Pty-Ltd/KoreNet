"""Domain models for Regulatory Reporting Intelligence.

SHADOW-MODE / read-only surveillance. Assesses report completeness and
timeliness across regulatory frameworks (Basel III/IV, CRS, FATCA, MiFIR and
generic regimes) and PROPOSES (never submits) remediation. Issues no filing,
submission, or freeze. Reported monetary values use exact Decimal. PII is
minimised — only obligation/report identifiers supplied by the caller are
echoed; no counterparty names/addresses are stored.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class FilingStatus(str, Enum):
    FILED = "filed"  # the report was submitted to the regulator
    PENDING = "pending"  # not yet due / awaiting submission
    MISSING = "missing"  # due but absent (a submission gap)


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Filing(_Base):
    id: str
    framework: str = "GENERIC"
    status: FilingStatus = FilingStatus.FILED
    reported_amount: Decimal = Field(default=Decimal("0"), alias="reportedAmount")
    fields_expected: int = Field(default=0, alias="fieldsExpected")
    fields_present: int = Field(default=0, alias="fieldsPresent")
    due_day: int = Field(default=0, alias="dueDay")  # day index the filing is due
    filed_day: Optional[int] = Field(default=None, alias="filedDay")
    jurisdiction: str = "ZA"


class Obligation(_Base):
    """A reporting obligation with its window of filings."""

    obligation: str
    regime_priority: str = Field(default="standard", alias="regimePriority")
    coverage_gaps: int = Field(default=0, alias="coverageGaps")
    filings: List[Filing] = Field(default_factory=list)


class ReportingSnapshot(_Base):
    obligations: List[Obligation] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ObligationStatus(str, Enum):
    CLEAR = "CLEAR"
    MONITOR = "MONITOR"
    ALERT = "ALERT"


class FindingHit(_Base):
    finding: str
    weight: int
    detail: str


class ObligationAlert(_Base):
    obligation: str
    status: ObligationStatus
    score: int
    findings: List[FindingHit] = Field(default_factory=list)
    filing_count: int = Field(alias="filingCount")
    fields_expected: int = Field(alias="fieldsExpected")
    fields_present: int = Field(alias="fieldsPresent")
    completeness_ratio: Decimal = Field(alias="completenessRatio")
    late_ratio: Decimal = Field(alias="lateRatio")
    reported_value_total: Decimal = Field(alias="reportedValueTotal")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class RegReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    obligation_count: int = Field(alias="obligationCount")
    clear: bool
    alert_count: int = Field(alias="alertCount")
    monitor_count: int = Field(alias="monitorCount")
    obligations: List[ObligationAlert] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
