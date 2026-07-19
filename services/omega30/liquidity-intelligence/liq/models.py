"""Domain models for Liquidity Risk Intelligence.

SHADOW-MODE / read-only surveillance. Assesses intraday liquidity, LCR/NSFR
proxy ratios and buffer-breach forecasts per currency bucket and PROPOSES
(never executes) prefunding / buffer / intraday-smoothing / funding-gap
remediation. Moves no funds, reserves no liquidity, executes no transfer.
Monetary values use exact Decimal. PII is minimised — only currency / bucket
identifiers supplied by the caller are echoed; no counterparty data is stored.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class FlowDirection(str, Enum):
    INFLOW = "inflow"  # settled liquidity received
    OUTFLOW = "outflow"  # settled liquidity paid away
    RESERVED = "reserved"  # committed but not yet settled (intraday obligation)


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Flow(_Base):
    """A single intraday liquidity movement within a currency bucket."""

    id: str
    category: str = "GENERIC"  # WHOLESALE / RETAIL / SECURED / INTRADAY_CREDIT / ...
    direction: FlowDirection = FlowDirection.OUTFLOW
    amount: Decimal = Field(default=Decimal("0"), alias="amount")
    expected_hour: int = Field(default=0, alias="expectedHour")  # hour it is due
    settled_hour: Optional[int] = Field(default=None, alias="settledHour")
    venue: str = "RTGS"  # settlement venue / rail


class CurrencyBucket(_Base):
    """A currency liquidity position with its intraday flow window."""

    currency: str
    tier: str = Field(default="standard", alias="tier")  # systemic / standard
    known_breaches: int = Field(default=0, alias="knownBreaches")
    hqla: Decimal = Field(default=Decimal("0"), alias="hqla")  # LCR numerator
    net_outflows_30d: Decimal = Field(
        default=Decimal("0"), alias="netOutflows30d"
    )  # LCR denominator
    available_stable_funding: Decimal = Field(
        default=Decimal("0"), alias="availableStableFunding"
    )  # NSFR numerator
    required_stable_funding: Decimal = Field(
        default=Decimal("0"), alias="requiredStableFunding"
    )  # NSFR denominator
    min_buffer: Decimal = Field(default=Decimal("0"), alias="minBuffer")
    opening_buffer: Decimal = Field(default=Decimal("0"), alias="openingBuffer")
    flows: List[Flow] = Field(default_factory=list)


class LiquiditySnapshot(_Base):
    buckets: List[CurrencyBucket] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class BucketStatus(str, Enum):
    CLEAR = "CLEAR"
    MONITOR = "MONITOR"
    ALERT = "ALERT"


class FindingHit(_Base):
    finding: str
    weight: int
    detail: str


class CurrencyAlert(_Base):
    currency: str
    status: BucketStatus
    score: int
    findings: List[FindingHit] = Field(default_factory=list)
    flow_count: int = Field(alias="flowCount")
    lcr: Decimal = Field(alias="lcr")
    nsfr: Decimal = Field(alias="nsfr")
    projected_buffer: Decimal = Field(alias="projectedBuffer")
    min_buffer: Decimal = Field(alias="minBuffer")
    peak_usage: Decimal = Field(alias="peakUsage")
    net_outflow_total: Decimal = Field(alias="netOutflowTotal")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class LiqReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    bucket_count: int = Field(alias="bucketCount")
    clear: bool
    alert_count: int = Field(alias="alertCount")
    monitor_count: int = Field(alias="monitorCount")
    buckets: List[CurrencyAlert] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
