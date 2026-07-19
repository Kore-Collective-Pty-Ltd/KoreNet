"""Domain models for Sovereign Treasury Efficiency Intelligence.

SHADOW-MODE / read-only. Detects idle liquidity and corridor-cost inefficiency
and PROPOSES (never executes) rebalances. Moves no money. All monetary
quantities use Decimal for exact arithmetic (never float drift). Every
authoritative report is LICK-signed downstream.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Account(_Base):
    """A treasury account balance snapshot (read-only)."""

    name: str
    currency: str = "USD"
    balance: Decimal = Decimal("0")
    committed: Decimal = Decimal("0")
    min_operating: Decimal = Field(default=Decimal("0"), alias="minOperating")
    yield_bps: int = Field(default=0, alias="yieldBps")
    idle_days: int = Field(default=0, alias="idleDays")


class Corridor(_Base):
    """A settlement corridor's cost profile (read-only)."""

    name: str
    pair: str = "USD->USD"
    monthly_volume: Decimal = Field(default=Decimal("0"), alias="monthlyVolume")
    cost_bps: int = Field(default=0, alias="costBps")
    benchmark_bps: int = Field(default=0, alias="benchmarkBps")


class TreasurySnapshot(_Base):
    accounts: List[Account] = Field(default_factory=list)
    corridors: List[Corridor] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class AccountStatus(str, Enum):
    OPTIMAL = "OPTIMAL"
    IDLE = "IDLE"
    UNDERYIELDING = "UNDERYIELDING"


class CorridorStatus(str, Enum):
    EFFICIENT = "EFFICIENT"
    INEFFICIENT = "INEFFICIENT"


class AccountEfficiency(_Base):
    name: str
    currency: str
    status: AccountStatus
    balance: Decimal
    idle_amount: Decimal = Field(alias="idleAmount")
    idle_days: int = Field(alias="idleDays")
    yield_bps: int = Field(alias="yieldBps")
    opportunity_bps: int = Field(alias="opportunityBps")
    rationale: str


class CorridorEfficiency(_Base):
    name: str
    pair: str
    status: CorridorStatus
    cost_bps: int = Field(alias="costBps")
    benchmark_bps: int = Field(alias="benchmarkBps")
    excess_bps: int = Field(alias="excessBps")
    monthly_overspend: Decimal = Field(alias="monthlyOverspend")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class TreasuryEfficiencyReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    account_count: int = Field(alias="accountCount")
    corridor_count: int = Field(alias="corridorCount")
    all_efficient: bool = Field(alias="allEfficient")
    idle_account_count: int = Field(alias="idleAccountCount")
    underyielding_count: int = Field(alias="underyieldingCount")
    inefficient_corridor_count: int = Field(alias="inefficientCorridorCount")
    idle_by_currency: Dict[str, Decimal] = Field(
        default_factory=dict, alias="idleByCurrency"
    )
    accounts: List[AccountEfficiency] = Field(default_factory=list)
    corridors: List[CorridorEfficiency] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
