"""Domain models for Sanctions & Watchlist Screening Intelligence.

SHADOW-MODE / read-only screening. Compares screenable parties against watchlist
entries (OFAC / UN / EU / HMT) using deterministic fuzzy-match scoring and
PROPOSES (never files, blocks, holds, or freezes anything) remediation. Match
scores use exact Decimal. PII is minimised — only caller-supplied party
identifiers are echoed in outputs; raw party names are inputs only and are never
returned in results, logs, or events. Watchlist names are published sanctions
data, not PII.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class WatchlistSource(str, Enum):
    OFAC = "ofac"  # US Treasury OFAC SDN / consolidated
    UN = "un"  # UN Security Council consolidated
    EU = "eu"  # EU consolidated financial sanctions
    HMT = "hmt"  # UK HM Treasury / OFSI consolidated
    UK = "uk"  # UK Sanctions List (FCDO) — sole UK source since OFSI list closed 28 Jan 2026
    OTHER = "other"


class MatchClass(str, Enum):
    TRUE = "true"  # confirmed name match (>= true threshold)
    POTENTIAL = "potential"  # potential match requiring adjudication
    FALSE = "false"  # weak near-miss above the floor; likely a false positive


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class WatchlistEntry(_Base):
    """A single sanctions / watchlist entry (public list data, not PII)."""

    id: str
    name: str
    source: WatchlistSource = WatchlistSource.OTHER
    program: str = ""
    country: str = ""
    aliases: List[str] = Field(default_factory=list)


class Party(_Base):
    """A screenable party (customer / counterparty / originator / beneficiary).

    ``name`` is a screening input only and is never echoed to outputs.
    """

    id: str
    name: str
    country: str = ""
    identifiers: List[str] = Field(default_factory=list)


class ScreeningSnapshot(_Base):
    parties: List[Party] = Field(default_factory=list)
    watchlist: List[WatchlistEntry] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class PartyStatus(str, Enum):
    CLEAR = "CLEAR"
    REVIEW = "REVIEW"
    HIT = "HIT"


class WatchlistMatch(_Base):
    entry_id: str = Field(alias="entryId")
    list_name: str = Field(alias="listName")
    source: WatchlistSource
    match_score: Decimal = Field(alias="matchScore")
    match_class: MatchClass = Field(alias="matchClass")
    matched_name: str = Field(alias="matchedName")
    detail: str


class PartyAlert(_Base):
    party: str
    status: PartyStatus
    score: Decimal
    matches: List[WatchlistMatch] = Field(default_factory=list)
    match_count: int = Field(alias="matchCount")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class SancReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    party_count: int = Field(alias="partyCount")
    clear: bool
    hit_count: int = Field(alias="hitCount")
    review_count: int = Field(alias="reviewCount")
    parties: List[PartyAlert] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
