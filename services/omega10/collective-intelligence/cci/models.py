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


# --------------------------------------------------------------------------
# Collective Intelligence Fabric — digital twins + predictive ops (OMP-W011)
# --------------------------------------------------------------------------
class TwinState(str, Enum):
    ACTIVE = "ACTIVE"
    STRESSED = "STRESSED"
    DEGRADED = "DEGRADED"
    BLIND = "BLIND"  # no observed intelligence for this agent


class PredictiveKind(str, Enum):
    ESCALATION_LIKELY = "ESCALATION_LIKELY"
    LOW_QUORUM = "LOW_QUORUM"
    DISSENT_RISK = "DISSENT_RISK"
    CAPACITY_DEGRADATION = "CAPACITY_DEGRADATION"
    OBSERVABILITY_GAP = "OBSERVABILITY_GAP"


class AgentTwin(_Base):
    """Digital-twin posture for one fleet agent, derived ONLY from observed
    cognition signals. Never asserts facts the evidence does not carry."""

    agent_id: str = Field(alias="agentId")
    display_name: str = Field(default="", alias="displayName")
    tier: str = "standard"
    capabilities: List[str] = Field(default_factory=list)
    reputation: float = 0.5
    active_tasks: int = Field(default=0, alias="activeTasks")
    state: TwinState = TwinState.ACTIVE
    evidence_grade: str = Field(default="UNOBSERVED", alias="evidenceGrade")
    insight_count: int = Field(default=0, alias="insightCount")
    dissent_count: int = Field(default=0, alias="dissentCount")
    load_score: float = Field(default=0.0, alias="loadScore")  # 0..1
    twin_confidence: float = Field(default=0.0, alias="twinConfidence")  # 0..1


class TopicSignal(_Base):
    """Unified per-topic intelligence signal aggregated across the fleet."""

    topic: str
    insight_count: int = Field(alias="insightCount")
    agent_count: int = Field(alias="agentCount")
    mean_confidence: float = Field(alias="meanConfidence")
    dominant_stance: Stance = Field(alias="dominantStance")
    dissent_ratio: float = Field(default=0.0, alias="dissentRatio")  # 0..1
    risk_score: float = Field(default=0.0, alias="riskScore")  # 0..1
    decisive: Optional[bool] = None
    winning_option: Optional[str] = Field(default=None, alias="winningOption")


class PredictiveSignal(_Base):
    """A propose-only forecast/operational signal. Read-only: it recommends,
    it never acts."""

    signal_id: str = Field(alias="signalId")
    kind: PredictiveKind
    subject: str  # agentId, topic, or proposalId the signal is about
    forecast: str
    confidence: float  # 0..1
    horizon: str = "IMMEDIATE"
    evidence: List[str] = Field(default_factory=list)
    recommended_action: str = Field(default="", alias="recommendedAction")


class FabricReport(_Base):
    """Unified collective-intelligence fabric read model."""

    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    agent_count: int = Field(default=0, alias="agentCount")
    insight_count: int = Field(default=0, alias="insightCount")
    twins: List[AgentTwin] = Field(default_factory=list)
    topic_signals: List[TopicSignal] = Field(default_factory=list, alias="topicSignals")
    predictive_signals: List[PredictiveSignal] = Field(
        default_factory=list, alias="predictiveSignals"
    )
    blind_spots: List[str] = Field(default_factory=list, alias="blindSpots")
    overall_risk: float = Field(default=0.0, alias="overallRisk")  # 0..1
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
