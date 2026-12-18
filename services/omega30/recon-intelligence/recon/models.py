"""Domain models for Settlement Reconciliation Intelligence.

SHADOW-MODE / read-only. Matches our-book (nostro/vostro) entries against the
counterparty bank statement, classifies breaks and unmatched items, ages them,
and PROPOSES (never posts) reconciliation actions. Posts no ledger entry, moves
no money. Amounts use exact Decimal.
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
class Entry(_Base):
    """A single ledger/statement entry keyed by reference."""

    reference: str
    amount: Decimal = Decimal("0")
    value_date_day: int = Field(default=0, alias="valueDateDay")
    age_days: int = Field(default=0, alias="ageDays")


class ReconAccount(_Base):
    """A nostro/vostro account with our-book vs bank-statement entries."""

    account: str
    currency: str = "USD"
    kind: str = "nostro"  # nostro | vostro
    our_entries: List[Entry] = Field(default_factory=list, alias="ourEntries")
    their_entries: List[Entry] = Field(default_factory=list, alias="theirEntries")


class ReconSnapshot(_Base):
    accounts: List[ReconAccount] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class AccountStatus(str, Enum):
    RECONCILED = "RECONCILED"
    BREAKS = "BREAKS"
    CRITICAL = "CRITICAL"


class Break(_Base):
    reference: str
    kind: str  # amount | date
    our_value: str = Field(alias="ourValue")
    their_value: str = Field(alias="theirValue")
    delta: str
    material: bool


class UnmatchedItem(_Base):
    reference: str
    side: str  # our | their
    amount: Decimal
    age_days: int = Field(alias="ageDays")
    stale: bool
    critical: bool


class AccountRecon(_Base):
    account: str
    currency: str
    kind: str
    status: AccountStatus
    matched_count: int = Field(alias="matchedCount")
    breaks: List[Break] = Field(default_factory=list)
    unmatched: List[UnmatchedItem] = Field(default_factory=list)
    oldest_unmatched_days: int = Field(alias="oldestUnmatchedDays")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ReconReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    account_count: int = Field(alias="accountCount")
    all_reconciled: bool = Field(alias="allReconciled")
    break_count: int = Field(alias="breakCount")
    unmatched_count: int = Field(alias="unmatchedCount")
    critical_count: int = Field(alias="criticalCount")
    accounts: List[AccountRecon] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
