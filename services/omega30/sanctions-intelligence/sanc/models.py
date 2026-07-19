"""Pydantic models for sanctions & watchlist screening.

Inputs (screening subjects and watchlist entries) and outputs (matches, list
freshness, per-subject screens, runbook proposals and the signed report).
External JSON is camelCase; internal fields are snake_case via aliases.
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class SubjectStatus(str, Enum):
    """Screening outcome for a single subject."""

    CLEAR = "CLEAR"
    REVIEW = "REVIEW"
    HIT = "HIT"


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
class WatchlistEntry(_Base):
    """A single sanctions / watchlist entry to screen subjects against."""

    list_source: str = Field(alias="listSource")
    entry_id: str = Field(alias="entryId")
    name: str
    aliases: List[str] = Field(default_factory=list)
    program: str = ""
    entity_type: str = Field(default="", alias="entityType")
    dob: str = ""
    country: str = ""
    active: bool = True
    published_hours_ago: int = Field(default=0, alias="publishedHoursAgo")


class ScreeningSubject(_Base):
    """A party (individual or organisation) to be screened."""

    subject_id: str = Field(alias="subjectId")
    name: str
    aliases: List[str] = Field(default_factory=list)
    dob: str = ""
    country: str = ""
    entity_type: str = Field(default="", alias="entityType")


class WatchlistBatch(_Base):
    """A batch of subjects screened against a set of watchlist entries."""

    subjects: List[ScreeningSubject] = Field(default_factory=list)
    entries: List[WatchlistEntry] = Field(default_factory=list)
    captured_at: str = Field(default="", alias="capturedAt")


# --------------------------------------------------------------------------- #
# Outputs
# --------------------------------------------------------------------------- #
class Match(_Base):
    """A candidate match between a subject and a watchlist entry."""

    entry_id: str = Field(alias="entryId")
    list_source: str = Field(alias="listSource")
    program: str
    match_tier: str = Field(alias="matchTier")
    score: Decimal
    matched_name: str = Field(alias="matchedName")
    on_active_list: bool = Field(alias="onActiveList")
    disambiguated: bool = False
    disambiguation_reason: str = Field(default="", alias="disambiguationReason")

    @field_serializer("score")
    def _ser_score(self, value: Decimal) -> str:
        return str(value)


class ListFreshness(_Base):
    """Refresh recency of a single watchlist source."""

    list_source: str = Field(alias="listSource")
    entry_count: int = Field(alias="entryCount")
    oldest_hours: int = Field(alias="oldestHours")
    newest_hours: int = Field(alias="newestHours")
    stale: bool = False


class SubjectScreen(_Base):
    """The screening result for a single subject."""

    subject_id: str = Field(alias="subjectId")
    name: str
    status: SubjectStatus
    top_score: Decimal = Field(alias="topScore")
    match_count: int = Field(alias="matchCount")
    disambiguated_count: int = Field(alias="disambiguatedCount")
    matches: List[Match] = Field(default_factory=list)

    @field_serializer("top_score")
    def _ser_top_score(self, value: Decimal) -> str:
        return str(value)


class RunbookProposal(_Base):
    """A propose-only remediation runbook. Never executed by this service."""

    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class SanctionsReport(_Base):
    """The authoritative, LICK-signed sanctions screening report."""

    correlation_id: str = Field(alias="correlationId")
    generated_at: str = Field(alias="generatedAt")
    subject_count: int = Field(alias="subjectCount")
    all_clear: bool = Field(alias="allClear")
    hit_count: int = Field(alias="hitCount")
    review_count: int = Field(alias="reviewCount")
    stale_list_count: int = Field(alias="staleListCount")
    list_source_count: int = Field(alias="listSourceCount")
    subjects: List[SubjectScreen] = Field(default_factory=list)
    list_freshness: List[ListFreshness] = Field(
        default_factory=list, alias="listFreshness"
    )
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
