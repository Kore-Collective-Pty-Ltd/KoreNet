"""Domain models for Cross-Agent Collective Intelligence.

Inputs mirror fleet cognition: agent profiles (capabilities + reputation +
load), agent insights (stance + confidence + evidence on a topic), proposals
(a topic with options), and votes. Outputs are reputation-weighted consensus
results, insight clusters, capability routes, and collective recommendations,
plus PROPOSE-ONLY escalation/assignment runbooks.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Stance(str, Enum):
    SUPPORT = "SUPPORT"
    OPPOSE = "OPPOSE"
    NEUTRAL = "NEUTRAL"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class AgentProfile(_Base):
    agent_id: str = Field(alias="agentId")
    display_name: str = Field(default="", alias="displayName")
    capabilities: List[str] = Field(default_factory=list)
    reputation: float = 0.5  # 0..1
    tier: str = "standard"
    active_tasks: int = Field(default=0, alias="activeTasks")


class Insight(_Base):
    id: str
    agent_id: str = Field(alias="agentId")
    topic: str
    statement: str = ""
    stance: Stance = Stance.NEUTRAL
    confidence: float = 0.5  # 0..1
    evidence: List[str] = Field(default_factory=list)
    ts: datetime = Field(default_factory=datetime.utcnow)


class Proposal(_Base):
    id: str
    topic: str
    options: List[str] = Field(default_factory=list)


class Vote(_Base):
    proposal_id: str = Field(alias="proposalId")
    agent_id: str = Field(alias="agentId")
    option: str
    confidence: float = 1.0  # 0..1 weight on the vote


class CollectiveSnapshot(_Base):
    agents: List[AgentProfile] = Field(default_factory=list)
    insights: List[Insight] = Field(default_factory=list)
    proposals: List[Proposal] = Field(default_factory=list)
    votes: List[Vote] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class OptionScore(_Base):
    option: str
    weighted_score: float = Field(alias="weightedScore")
    raw_votes: int = Field(alias="rawVotes")
    supporting_agents: List[str] = Field(default_factory=list, alias="supportingAgents")


class ConsensusResult(_Base):
    proposal_id: str = Field(alias="proposalId")
    topic: str
    options: List[OptionScore] = Field(default_factory=list)
    winning_option: Optional[str] = Field(default=None, alias="winningOption")
    consensus_strength: float = Field(alias="consensusStrength")  # 0..1 margin
    quorum: float  # reputation-weighted participation share 0..1
    decisive: bool
    dissenting_agents: List[str] = Field(default_factory=list, alias="dissentingAgents")


class InsightCluster(_Base):
    topic: str
    size: int
    mean_confidence: float = Field(alias="meanConfidence")
    dominant_stance: Stance = Field(alias="dominantStance")
    agent_ids: List[str] = Field(default_factory=list, alias="agentIds")
    synthesized_statement: str = Field(alias="synthesizedStatement")


class RankedAgent(_Base):
    agent_id: str = Field(alias="agentId")
    score: float
    reputation: float
    active_tasks: int = Field(alias="activeTasks")


class CapabilityRoute(_Base):
    capability: str
    ranked_agents: List[RankedAgent] = Field(default_factory=list, alias="rankedAgents")


class CollectiveRecommendation(_Base):
    topic: str
    recommendation: str
    confidence: float
    supporting_agents: List[str] = Field(default_factory=list, alias="supportingAgents")
    dissenting_agents: List[str] = Field(default_factory=list, alias="dissentingAgents")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class CollectiveReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    overall_confidence: float = Field(alias="overallConfidence")
    consensus: List[ConsensusResult] = Field(default_factory=list)
    clusters: List[InsightCluster] = Field(default_factory=list)
    routes: List[CapabilityRoute] = Field(default_factory=list)
    recommendations: List[CollectiveRecommendation] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
